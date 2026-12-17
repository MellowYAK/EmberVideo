"""Read-only owner-triggered connection diagnostics.

Network and MCP probing happens only when invoked explicitly from the dashboard,
never from a tray timer. Secrets are not included in returned diagnostics.
"""
import concurrent.futures
import datetime
import json
import os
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
                    # create_default_context checks certificate chain and hostname/SNI.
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


def _mcp_payload(response):
    """Parse actual JSON-RPC response from MCP JSON or SSE, never an HTTP-only pass."""
    content = response.headers.get("content-type", "").lower()
    if "text/event-stream" in content:
        for line in response.text.splitlines():
            if line.startswith("data:"):
                try:
                    data = json.loads(line[5:].strip())
                except ValueError:
                    continue
                if isinstance(data, dict) and ("result" in data or "error" in data):
                    return data
        return None
    if "application/json" in content:
        try:
            return response.json()
        except ValueError:
            return None
    return None


def _mcp():
    """Real authenticated initialize -> initialized -> tools/list, when available.

    The external ChatGPT token is not recoverable from the local hashed OAuth
    database. An optional owner-configured process environment credential can
    enable a read-only probe; otherwise the truthful result is auth_required.
    No credential, raw protocol body or tool metadata is returned or logged.
    """
    token = os.environ.get("EMBER_VIDEO_DIAG_MCP_TOKEN", "").strip()
    if not token:
        return _row("auth_required", "client_session_required", "reconnect_client")
    url = urlsplit(PUBLIC)
    if url.scheme != "https" and not (url.scheme == "http" and url.hostname in ("127.0.0.1", "localhost")):
        return _row("skipped", "mcp_insecure_endpoint", "check_route")
    headers = {"Authorization": "Bearer " + token,
               "Accept": "application/json, text/event-stream",
               "Content-Type": "application/json",
               "MCP-Protocol-Version": "2025-06-18"}
    endpoint = PUBLIC + "/mcp"
    initialization = {
        "jsonrpc": "2.0", "id": 1, "method": "initialize",
        "params": {
            "protocolVersion": "2025-06-18", "capabilities": {},
            "clientInfo": {"name": "EmberVideoLocalDiagnostics", "version": "0.3.440-rc23"}
        }
    }
    try:
        with httpx.Client(timeout=httpx.Timeout(12), trust_env=False,
                          follow_redirects=False) as client:
            response = client.post(endpoint, headers=headers, json=initialization)
            if response.status_code == 401:
                return _row("auth_required", "expired_or_invalid", "reconnect_client", http=401)
            if response.status_code == 403:
                return _row("auth_required", "denied", "authorize", http=403)
            if response.status_code != 200:
                return _row("error", "mcp_initialize_http", "check_route", http=response.status_code)
            initialize = _mcp_payload(response)
            if not isinstance(initialize, dict) or initialize.get("error") or not isinstance(initialize.get("result"), dict):
                return _row("error", "mcp_initialize_failed", "reconnect_client")
            negotiated = initialize["result"].get("protocolVersion")
            if negotiated != "2025-06-18":
                return _row("warning", "mcp_protocol_mismatch", "reconnect_client")
            session = response.headers.get("Mcp-Session-Id")
            if session:
                headers["Mcp-Session-Id"] = session
            notification = {"jsonrpc": "2.0", "method": "notifications/initialized"}
            notice = client.post(endpoint, headers=headers, json=notification)
            if notice.status_code not in (200, 202, 204):
                return _row("error", "mcp_session_failed", "reconnect_client", http=notice.status_code)
            listing = client.post(endpoint, headers=headers,
                                  json={"jsonrpc": "2.0", "id": 2, "method": "tools/list"})
            if listing.status_code in (401, 403):
                return _row("auth_required", "expired_or_denied", "reconnect_client", http=listing.status_code)
            if listing.status_code != 200:
                return _row("error", "mcp_tools_http", "reconnect_client", http=listing.status_code)
            payload = _mcp_payload(listing)
            if not isinstance(payload, dict) or payload.get("error"):
                return _row("error", "mcp_tools_error", "reconnect_client")
            result = payload.get("result", {})
            tools = result.get("tools") if isinstance(result, dict) else None
            if not isinstance(tools, list):
                return _row("error", "mcp_tools_invalid", "reconnect_client")
            return _row("ok", "authenticated_tools_list", tools_count=len(tools),
                        protocol=negotiated)
    except (httpx.HTTPError, OSError, ValueError) as error:
        return _row("error", type(error).__name__, "check_network")


def diagnose():
    global PUBLIC
    from scripts.configure_mcp import current_url
    PUBLIC=current_url(ROOT)
    parts = urlsplit(PUBLIC)
    host = parts.hostname
    port = parts.port or (443 if parts.scheme == "https" else 80)
    services = _services()
    remote = parts.scheme == "https" and host not in ("127.0.0.1", "localhost", "::1")
    tasks = {"dns": lambda: _network("dns", host, port),
             "tcp": lambda: _network("tcp", host, port),
             "tls": lambda: _network("tls", host, port) if parts.scheme == "https" else _row("skipped", "not_https"),
             "local": lambda: _http("http://127.0.0.1:8893/health"),
             "public": lambda: _http(PUBLIC + "/health"),
             "oauth_metadata": lambda: _http(PUBLIC + "/.well-known/oauth-protected-resource/mcp", "oauth"),
             "studio": lambda: _http("http://127.0.0.1:8890/models", "studio")}
    if not remote:
        tasks = {key: fn for key, fn in tasks.items() if key in ("local", "studio")}
    with concurrent.futures.ThreadPoolExecutor(max_workers=7) as pool:
        futures = {key: pool.submit(fn) for key, fn in tasks.items()}
        rows = {key: future.result() for key, future in futures.items()}
    if not remote:
        for name in ("dns", "tcp", "tls", "public", "oauth_metadata"):
            rows[name] = _row("skipped", "local_mcp_mode")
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
    from scripts.configure_mcp import status
    standard = status(ROOT)
    rows["mcp_server"] = _row("ok" if rows["local"]["state"]=="ok" else "warning" if standard["installed"] else "error",
                              "http_oauth_ready" if rows["local"]["state"]=="ok" else "stopped" if standard["installed"] else "http_mcp_missing",
                              "" if rows["local"]["state"]=="ok" else "start_service",
                              installed=standard["installed"],transport="streamable-http")
    for name, result in services.items():
        rows["service_" + name] = result
    # Distinguish known local problems from an external client's unauthenticated state.
    critical = ("local", "public", "identity", "relay") if remote else ("studio", "local", "mcp_server")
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
