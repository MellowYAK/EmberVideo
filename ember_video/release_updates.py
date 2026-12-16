"""RC22 owner-triggered updates from trusted local releases or GitHub Releases.

Only official GitHub API origins are contacted. Authentication uses an
explicit environment token or the current Windows user's pre-existing GitHub
CLI login, never a credential embedded in this source, UI, URLs or logs.
Every installer is verified against its release manifest before execution.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path

import httpx

from ember_video.config import ROOT

_REPO = "MellowYAK/EmberVideo"
_API = "https://api.github.com/repos/" + _REPO
_LOCK = threading.Lock()
_CACHE = {"status": "not_checked", "available": False, "version": None,
          "error": "", "source": "github_releases"}
_MAX_SIZE = 4 * 1024 * 1024 * 1024
_CHECK_INTERVAL = 6 * 60 * 60
_LAST_CHECK = 0.0
_SCHEDULING = threading.Lock()
_VERSION = re.compile(r"^(\d+)\.(\d+)\.(\d+)-rc(\d+)$")
_ASSET = re.compile(r"EmberVideo-Setup-\d+\.\d+\.\d+-rc\d+\.exe")


def version_tuple(value):
    found = _VERSION.fullmatch(str(value))
    return tuple(map(int, found.groups())) if found else None


def installed():
    return (ROOT / "VERSION").read_text(encoding="utf-8-sig").strip()


def _current():
    return dict(_CACHE, installed=installed(), channel="rc",
                update_supported=True)


def local_status():
    return _current()


def update_status():
    """Schedule a rate-limited check without blocking dashboard or starting setup."""
    global _LAST_CHECK
    now = time.monotonic()
    if now - _LAST_CHECK >= _CHECK_INTERVAL:
        with _SCHEDULING:
            if now - _LAST_CHECK >= _CHECK_INTERVAL:
                _LAST_CHECK = now
                threading.Thread(target=check_updates, daemon=True,
                                 name="ember-update-check").start()
    return _current()


def _local_directory():
    policy = ROOT / ".tools/setup/update-source.json"
    if not policy.is_file():
        return None
    data = json.loads(policy.read_text(encoding="utf-8-sig"))
    folder = data.get("directory")
    if not isinstance(folder, str) or not folder:
        raise ValueError("Missing owner-controlled update directory")
    source = Path(folder).resolve(strict=True)
    if not source.is_dir():
        raise ValueError("Update directory is not accessible")
    return source


def _token():
    # Do not expose a credential via result fields, logging or an HTTP URL.
    explicit = os.environ.get("EMBER_VIDEO_UPDATE_GITHUB_TOKEN", "")
    if explicit:
        return explicit.strip()
    executable = shutil.which("gh")
    if not executable:
        return ""
    try:
        result = subprocess.run([executable, "auth", "token"],
                                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                timeout=5, check=False,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return result.stdout.decode("utf-8", "replace").strip() if result.returncode == 0 else ""
    except (OSError, subprocess.TimeoutExpired):
        return ""


def _headers(accept="application/vnd.github+json"):
    value = {"Accept": accept, "User-Agent": "Ember-Video-Owner-Updater",
             "X-GitHub-Api-Version": "2022-11-28"}
    token = _token()
    if token:
        value["Authorization"] = "Bearer " + token
    return value


def _github_get_json(url):
    if not url.startswith(_API + "/"):
        raise ValueError("Untrusted GitHub API origin")
    with httpx.Client(timeout=12, follow_redirects=False, trust_env=False) as client:
        response = client.get(url, headers=_headers())
        if response.status_code in (401, 403):
            raise PermissionError("GitHub release access requires authentication")
        response.raise_for_status()
        return response.json()


def _asset_bytes(asset_id, limit):
    """Stream an exact release asset through GitHub's HTTPS API.

    httpx removes Authorization on cross-origin redirects to release storage.
    No external website, filename, or URL is accepted as an API origin.
    """
    if not isinstance(asset_id, int) or asset_id < 1:
        raise ValueError("Invalid GitHub asset ID")
    url = _API + "/releases/assets/" + str(asset_id)
    headers = _headers("application/octet-stream")
    with httpx.Client(timeout=httpx.Timeout(45, connect=12),
                      follow_redirects=True, trust_env=False) as client:
        with client.stream("GET", url, headers=headers) as response:
            if response.status_code in (401, 403):
                raise PermissionError("GitHub asset download requires authentication")
            response.raise_for_status()
            count = 0
            for block in response.iter_bytes(1024 * 1024):
                count += len(block)
                if count > limit:
                    raise ValueError("GitHub release asset exceeds size limit")
                yield block


def _release_manifest():
    releases = _github_get_json(_API + "/releases?per_page=30")
    if not isinstance(releases, list):
        raise ValueError("Invalid GitHub Releases response")
    candidates = []
    for release in releases:
        tag = release.get("tag_name", "")
        match = tag.startswith("v") and version_tuple(tag[1:])
        if release.get("draft") or not match:
            continue
        assets = {asset.get("name"): asset for asset in release.get("assets", [])}
        manifest_asset = assets.get("release-manifest.json")
        if manifest_asset:
            candidates.append((version_tuple(tag[1:]), release, assets, manifest_asset))
    if not candidates:
        raise ValueError("No RC release with an installer manifest")
    version, release, assets, manifest_asset = max(candidates, key=lambda item: item[0])
    raw = b"".join(_asset_bytes(manifest_asset["id"], 128 * 1024))
    manifest = json.loads(raw.decode("utf-8-sig"))
    if manifest.get("version") != release["tag_name"][1:]:
        raise ValueError("Release manifest version does not match GitHub tag")
    filename = manifest.get("filename", "")
    if filename not in assets:
        raise ValueError("Installer not attached to GitHub release")
    return manifest, {"source": "github_releases",
                      "asset_id": assets[filename]["id"],
                      "release_tag": release["tag_name"]}


def _validate_manifest(manifest):
    version = manifest.get("version")
    filename = manifest.get("filename")
    sha = manifest.get("sha256")
    now, newer = version_tuple(installed()), version_tuple(version)
    if manifest.get("channel") != "rc" or now is None or newer is None:
        raise ValueError("Unexpected release channel or version")
    if not isinstance(filename, str) or not _ASSET.fullmatch(filename):
        raise ValueError("Invalid installer filename")
    if not isinstance(sha, str) or not re.fullmatch(r"[a-fA-F0-9]{64}", sha):
        raise ValueError("Installer SHA-256 missing")
    return newer > now


def check_updates():
    global _LAST_CHECK
    if not _LOCK.acquire(blocking=False):
        return dict(_current(), status="busy")
    try:
        _LAST_CHECK = time.monotonic()
        local = _local_directory()
        if local is not None:
            manifest = json.loads((local / "release-manifest.json").read_text(encoding="utf-8-sig"))
            candidate = (local / manifest.get("filename", "")).resolve(strict=True)
            if candidate.parent != local:
                raise ValueError("Installer path leaves trusted local release directory")
            source = {"source": "local_manifest", "source_dir": str(local)}
        else:
            manifest, source = _release_manifest()
        newer = _validate_manifest(manifest)
        _CACHE.clear()
        _CACHE.update(source)
        _CACHE.update(status="available" if newer else "current",
                      available=newer, version=manifest["version"],
                      filename=manifest["filename"], sha256=manifest["sha256"].lower(),
                      notes=str(manifest.get("notes", ""))[:1024], error="")
    except PermissionError:
        _CACHE.update(status="auth_required", available=False, error="github_auth_required")
    except (OSError, ValueError, TypeError, KeyError, httpx.HTTPError):
        _CACHE.update(status="error", available=False, error="release_source_unavailable")
    finally:
        _LOCK.release()
    return _current()


def _staging_directory():
    target = ROOT / ".tools/setup/staged-updates"
    target.mkdir(parents=True, exist_ok=True)
    return target


def stage_update():
    if not _LOCK.acquire(blocking=False):
        return dict(_current(), status="busy")
    temp = None
    try:
        if not _CACHE.get("available"):
            return dict(_current(), status="not_available")
        destination = _staging_directory() / _CACHE["filename"]
        temp = destination.with_suffix(".partial")
        digest = hashlib.sha256()
        count = 0
        if _CACHE.get("source") == "local_manifest":
            path = (Path(_CACHE["source_dir"]) / _CACHE["filename"]).resolve(strict=True)
            if path.parent != Path(_CACHE["source_dir"]):
                raise ValueError("Local source directory changed")
            if path.stat().st_size > _MAX_SIZE:
                raise ValueError("Installer exceeds size limit")
            with path.open("rb") as input_file, temp.open("wb") as output:
                while block := input_file.read(1024 * 1024):
                    digest.update(block)
                    count += len(block)
                    output.write(block)
        elif _CACHE.get("source") == "github_releases":
            with temp.open("wb") as output:
                for block in _asset_bytes(_CACHE["asset_id"], _MAX_SIZE):
                    digest.update(block)
                    count += len(block)
                    output.write(block)
        else:
            raise ValueError("Unknown update source")
        if not count or digest.hexdigest() != _CACHE["sha256"]:
            raise ValueError("Installer SHA-256 does not match trusted release")
        os.replace(temp, destination)
        _CACHE.update(status="staged", staged=str(destination), error="")
    except PermissionError:
        _CACHE.update(status="auth_required", error="github_auth_required")
    except (OSError, ValueError, TypeError, KeyError, httpx.HTTPError):
        _CACHE.update(status="error", error="installer_stage_failed")
    finally:
        if temp is not None:
            try:
                temp.unlink(missing_ok=True)
            except OSError:
                pass
        _LOCK.release()
    return _current()


def launch_update():
    """External GUI installer breaks away from tray-owned service Job Object.

    Only owner-confirmed dashboard/tray POST invokes this, never scheduled.
    """
    if not _LOCK.acquire(blocking=False):
        return dict(_current(), status="busy")
    try:
        path = Path(_CACHE.get("staged") or ROOT / ".tools/setup/staged-updates/absent.exe")
        if (_CACHE.get("status") != "staged" or not path.is_file()
                or path.resolve().parent != _staging_directory().resolve()):
            return dict(_current(), status="not_staged")
        digest = hashlib.sha256()
        with path.open("rb") as source:
            for block in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(block)
        if digest.hexdigest() != _CACHE.get("sha256"):
            raise ValueError("Staged installer integrity changed")
        subprocess.Popen([str(path), "--update-dir", str(ROOT)],
                         cwd=str(path.parent),
                         creationflags=(getattr(subprocess, "DETACHED_PROCESS", 0)
                                        | getattr(subprocess, "CREATE_BREAKAWAY_FROM_JOB", 0)))
        _CACHE["status"] = "installer_started"
    except (OSError, ValueError):
        _CACHE.update(status="error", error="installer_launch_failed")
    finally:
        _LOCK.release()
    return _current()
