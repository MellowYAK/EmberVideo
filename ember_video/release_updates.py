"""Owner-authorized update source and staged installer handoff.

The release manifest is read from an owner-controlled local folder. The public
GitHub Releases channel is informational until explicitly configured with an
authenticated trusted manifest. No tokens are read by the browser.
"""
import hashlib
import json
import os
import re
import subprocess
import threading
import urllib.request
from pathlib import Path
from ember_video.config import ROOT

_LOCK = threading.Lock()
_CACHE = {"status": "not_checked", "available": False, "version": None, "error": ""}
_MAX_SIZE = 1024 * 1024 * 1024 * 4
_VERSION = re.compile(r"^(\d+)\.(\d+)\.(\d+)-rc(\d+)$")


def version_tuple(version):
    found = _VERSION.fullmatch(str(version))
    return tuple(int(x) for x in found.groups()) if found else None


def installed():
    return (ROOT / "VERSION").read_text(encoding="utf-8-sig").strip()


def _current():
    return dict(_CACHE, installed=installed(), channel="rc",
                source="local_manifest", update_supported=True)


def local_status():
    return _current()


def update_status():
    return _current()


def _manifest_path():
    """Only local, explicit release policy, never a remote-controlled URL."""
    path = ROOT / ".tools" / "setup" / "update-source.json"
    if not path.is_file():
        return None
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    folder = data.get("directory")
    if not isinstance(folder, str) or not folder:
        return None
    source = Path(folder).resolve(strict=True)
    if not source.is_dir():
        return None
    return source


def check_updates():
    if not _LOCK.acquire(blocking=False):
        return dict(_current(), status="busy")
    try:
        source = _manifest_path()
        if source is None:
            _CACHE.update(status="not_configured", available=False, version=None,
                          error="Configure a trusted local update directory in .tools/setup/update-source.json")
            return _current()
        manifest = json.loads((source / "release-manifest.json").read_text(encoding="utf-8-sig"))
        version = manifest.get("version", "")
        file_name = manifest.get("filename", "")
        digest = manifest.get("sha256", "")
        current = version_tuple(installed())
        future = version_tuple(version)
        if manifest.get("channel") != "rc" or future is None or current is None:
            raise ValueError("Invalid release channel or version")
        if not re.fullmatch(r"EmberVideo-Setup-\d+\.\d+\.\d+-rc\d+\.exe", file_name):
            raise ValueError("Invalid installer asset")
        if not re.fullmatch("[0-9a-fA-F]{64}", digest):
            raise ValueError("Invalid installer SHA-256")
        candidate = (source / file_name).resolve(strict=True)
        if candidate.parent != source or not candidate.is_file():
            raise ValueError("Installer is outside trusted update source")
        _CACHE.update(status="available" if future > current else "current",
                      available=future > current, version=version,
                      error="", filename=file_name, sha256=digest.lower(),
                      source_dir=str(source), notes=str(manifest.get("notes", ""))[:1024])
    except (OSError, ValueError, KeyError) as exc:
        _CACHE.update(status="error", available=False, version=None,
                      error=type(exc).__name__)
    finally:
        _LOCK.release()
    return _current()


def _staging_directory():
    target = ROOT / ".tools" / "setup" / "staged-updates"
    target.mkdir(parents=True, exist_ok=True)
    return target


def stage_update():
    if not _LOCK.acquire(blocking=False):
        return dict(_current(), status="busy")
    try:
        if not _CACHE.get("available"):
            return dict(_current(), status="not_available")
        source = Path(_CACHE["source_dir"]) / _CACHE["filename"]
        destination = _staging_directory() / _CACHE["filename"]
        if source.stat().st_size > _MAX_SIZE:
            raise ValueError("Installer exceeds size limit")
        temp = destination.with_suffix(".partial")
        digest = hashlib.sha256()
        with source.open("rb") as input_file, temp.open("wb") as output_file:
            while True:
                block = input_file.read(1024 * 1024)
                if not block:
                    break
                digest.update(block)
                output_file.write(block)
        if digest.hexdigest() != _CACHE["sha256"]:
            temp.unlink(missing_ok=True)
            raise ValueError("Installer digest does not match the trusted manifest")
        os.replace(temp, destination)
        _CACHE.update(status="staged", staged=str(destination), error="")
    except (OSError, ValueError) as exc:
        _CACHE.update(status="error", error=type(exc).__name__)
    finally:
        _LOCK.release()
    return _current()


def launch_update():
    """Handoff to independent installer, outside the tray's service Job Object."""
    if not _LOCK.acquire(blocking=False):
        return dict(_current(), status="busy")
    try:
        path = Path(_CACHE.get("staged") or ROOT / ".tools" / "setup" / "staged-updates" / "not-present.exe")
        if _CACHE.get("status") != "staged" or not path.is_file() or path.resolve().parent != _staging_directory().resolve():
            return dict(_current(), status="not_staged")
        hasher = hashlib.sha256()
        with path.open("rb") as source:
            for block in iter(lambda: source.read(1024 * 1024), b""):
                hasher.update(block)
        digest = hasher.hexdigest()
        if digest != _CACHE.get("sha256"):
            raise ValueError("Staged installer digest mismatch")
        # The installer independently validates destination and asks for user consent.
        subprocess.Popen([str(path), "--update-dir", str(ROOT)],
                         cwd=str(path.parent),
                         creationflags=getattr(subprocess, "DETACHED_PROCESS", 0) | getattr(subprocess, "CREATE_BREAKAWAY_FROM_JOB", 0))
        _CACHE["status"] = "installer_started"
    except (OSError, ValueError) as exc:
        _CACHE.update(status="error", error=type(exc).__name__)
    finally:
        _LOCK.release()
    return _current()
