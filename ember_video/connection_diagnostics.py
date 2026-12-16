"""Read-only owner-triggered connection diagnostics.

Network and MCP probing happens only when invoked explicitly from the dashboard,
never from a tray timer. Secrets are not included in returned diagnostics.
"""
import concurrent.futures
import datetime
import json
import socket
import ssl
from pathlib import Path
from urllib.parse import urlsplit

import httpx
from ember_video import auth
from ember_video.config import PUBLIC, ROOT


def _row(state="unknown", reason="", action="", **fields):
    result = {"state": state, "reason": reason, "action": action}
    result.update(fields)
    return result


def _http(url, kind="health", headers=None):
    try:
        with httpx.Client(timeout=httpx.Timeout(6), trust_env=False, follow_redirects=False) as client:
            r = client.get(url, headers=headers)
        code = r.status_code
        if code in (401, 403):
            return _row("auth_required", "authentication" if code == 401 else "denied", "authorize", http=code)
        if code != 200:
            return _row("error", "http_error", "check_route", http=code)
        if kind == "studio":
            return _row("ok", "http_response", http=code)
        try:
            data = r.json()
        except ValueError:
            return _row("error", "invalid_json", "check_route", http=code)
        if not isinstance(data, dict):
            return _row("error", "invalid_response", "check_route", http=code)
        if kind == "oauth":
            valid = data.get("resource") == PUBLIC + "/mcp" and bool(data.get("authorization_servers"))
        else:
            valid = data.get("product") == "ember_video" and data.get("status") == "ok"
        return _row("ok" if valid else "error", "verified" if valid else "wrong_service",
                    "" if valid else "check_route", http=code,
                    instance=data.get("instance") if kind == "health" else None)
    except (httpx.HTTPError, OSError) as error:
        return _row("error", type(error).__name__, "check_network")


def _network(kind, host, port):
    if not host:
        return _row("skipped", "no_public_host", "configure_relay")
    try:
        if kind == "dns":
            socket.getaddrinfo(host, port)
            return _row("ok", "resolved")
        with socket.create_connection((host, port), timeout=5) as sock:
            if kind == "tls":
                with ssl.create_default_context().wrap_socket(sock, server_hostname=host) as secured:
                    certificate = secured.getpeercert()
                    ssl.match_hostname(certificate, host)
                return _row("ok", "trusted_certificate")
        return _row("ok", "port_reachable")
    except (OSError, ssl.SSLError, ValueError) as error:
        return _row("error", type(error).__name__, "check_network")


def _services():
    try:
        from scripts import local_services
        status = local_services.status()
        return {name: _row("ok" if item.get("running") else "warning" if item.get("installed") else "skipped",
                           "running" if item.get("running") else "stopped" if item.get("installed") else "not_installed",
                           "" if item.get("running") else "start_service")
                for name, item in status.items() if name in ("voice_service", "video_gateway", "video_panel", "video_relay")}
    except (OSError, ValueError, RuntimeError, ImportError):
        return {name: _row("unknown", "service_status_unavailable", "check_service")
                for name in ("voice_service", "video_gateway", "video_panel", "video_relay")}


def _relay(services):
    path = ROOT / ".tools/services/host.json"
    try:
        config = json.loads(path.read_text(encoding="utf-8-sig"))
    except (OSError, ValueError):
        return _row("skipped", "relay_not_configured", "configure_relay")
    if not config.get("relay_host"):
        return _row("skipped", "relay_not_configured", "configure_relay")
    relay = services.get("video_relay", {})
    if relay.get("state") != "ok":
        return _row("warning", "relay_process_not_running", "start_service")
    return _row("ok", "owned_relay_process_running")


def _oauth():
    try:
        with auth.db() as connection:
            now = __import__("time").time()
            counts = {kind: connection.execute(
                "SELECT count(*) FROM records WHERE kind=? AND (expires=0 OR expires>?)",
                (kind, now)).fetchone()[0] for kind in ("grant", "access", "refresh", "request")}
            expired = connection.execute(
                "SELECT count(*) FROM records WHERE kind='access' AND expires>0 AND expires<=?", (now,)).fetchone()[0]
        if counts["access"]:
            return _row("ok", "local_access_exists", "confirm_client_connection",
                        note="An unexpired local access record is not a live external client token")
        if counts["request"]:
            return _row("auth_required", "approval_pending", "approve_connection")
        if counts["grant"] or counts["refresh"]:
            return _row("warning", "refresh_or_reconnect", "reconnect_client")
        if expired:
            return _row("auth_required", "expired", "reconnect_client")
        return _row("auth_required", "not_configured", "authorize")
    except (OSError, ValueError):
        return _row("unknown", "authorization_status_unavailable", "reconnect_client")


def _mcp():
    """Never synthesizes a successful MCP negotiation from an HTTP health result.

    An unauthenticated local owner cannot impersonate a ChatGPT OAuth client.
    No token is read or returned. The external client must reconnect and
    negotiate its own authenticated initialize and tools/list session.
    """
    return _row("auth_required", "client_session_required", "reconnect_client")


def diagnose():
    parts = urlsplit(PUBLIC)
    host = parts.hostname
    port = parts.port or (443 if parts.scheme == "https" else 80)
    services = _services()
    tasks = {"dns": lambda: _network("dns", host, port),
             "tcp": lambda: _network("tcp", host, port),
             "tls": lambda: _network("tls", host, port) if parts.scheme == "https" else _row("skipped", "not_https"),
             "local": lambda: _http("http://127.0.0.1:8893/health"),
             "public": lambda: _http(PUBLIC + "/health"),
             "oauth_metadata": lambda: _http(PUBLIC + "/.well-known/oauth-protected-resource/mcp", "oauth"),
             "studio": lambda: _http("http://127.0.0.1:8890/models", "studio")}
    with concurrent.futures.ThreadPoolExecutor(max_workers=7) as pool:
        futures = {key: pool.submit(fn) for key, fn in tasks.items()}
        rows = {key: future.result() for key, future in futures.items()}
    local_id = rows["local"].pop("instance", None)
    public_id = rows["public"].pop("instance", None)
    if local_id and public_id:
        rows["identity"] = _row("ok" if local_id == public_id else "warning",
                                "same_instance" if local_id == public_id else "different_instances",
                                "" if local_id == public_id else "check_routing")
    else:
        rows["identity"] = _row("unknown", "instance_comparison_unavailable", "check_routing")
    rows["relay"] = _relay(services)
    rows["authorization"] = _oauth()
    rows["mcp"] = _mcp()
    for name, result in services.items():
        rows["service_" + name] = result
    # Distinguish known local problems from an external client's unauthenticated state.
    critical = ("local", "public", "identity", "relay")
    if any(rows[name]["state"] == "error" for name in critical):
        summary = "disconnected"
    elif any(rows[name]["state"] in ("warning", "unknown") for name in critical):
        summary = "partial"
    elif rows["authorization"]["state"] == "auth_required" or rows["mcp"]["state"] == "auth_required":
        summary = "partial"
    else:
        summary = "unverified"
    return {"checked_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
            "summary": summary, "steps": rows}
