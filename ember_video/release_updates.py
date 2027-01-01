"""RC22 owner-triggered updates from trusted local releases or GitHub Releases.

Only official GitHub API origins are contacted. Authentication uses an
explicit environment token or the current Windows user's pre-existing GitHub
CLI login, never a credential embedded in this source, UI, URLs or logs.
Every installer is verified against its release manifest before execution.
"""
import html
import xml.etree.ElementTree as ET
import hashlib
import tempfile
import json
import os
import re
import shutil
import subprocess
import threading
import time
from pathlib import Path

import httpx

from ember_video import whats_new
from ember_video.config import ROOT

_REPO = "MellowYAK/EmberVideo"
_API = "https://api.github.com/repos/" + _REPO
_WEB = "https://github.com/" + _REPO
_PICTURES = {}
_RETRY_AT = 0
_LOCK = threading.Lock()
_CACHE = {"status": "not_checked", "available": False, "version": None,
          "error": "", "source": "github_releases"}
_MAX_SIZE = 4 * 1024 * 1024 * 1024
_CHECK_INTERVAL = 2 * 60 * 60
# Without an answer (for example, no internet yet) the next try comes sooner.
_RETRY_INTERVAL = 10 * 60
_LAST_CHECK = None
_SCHEDULING = threading.Lock()
_VERSION = re.compile(r"^(\d+)\.(\d+)\.(\d+)-rc(\d+)$")
_ASSET = re.compile(r"EmberVideo-Setup-\d+\.\d+\.\d+-rc\d+\.exe")


def version_tuple(value):
    found = _VERSION.fullmatch(str(value))
    return tuple(map(int, found.groups())) if found else None


def installed():
    return (ROOT / "VERSION").read_text(encoding="utf-8-sig").strip()


def audit(action):
    try:
        folder=ROOT/'.tools/setup'
        folder.mkdir(parents=True,exist_ok=True)
        row={key:_CACHE.get(key) for key in ('status','version','received','size','sha256','error')}
        row.update(action=action,installed=installed(),utc=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()))
        with (folder/'installer-live.log').open('a',encoding='utf-8') as log:
            log.write(json.dumps(row)+'\n')
    except (OSError,ValueError,TypeError):
        pass

def _valid_download(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size!=_CACHE.get('size'):
        return False
    with path.open('rb') as f:
        return hashlib.file_digest(f,'sha256').hexdigest()==_CACHE.get('sha256')

def _current():
    return dict(_CACHE, installed=installed(), channel="rc",
                update_supported=True, signal=signal())


def signal():
    """What the dashboard and the tray show: new (red), current (green) or unknown (grey)."""
    if _CACHE.get("available"):
        return "new"
    return "current" if _CACHE.get("status") == "current" else "unknown"


def _failed(status, error, **extra):
    # A failed check does not undo an update that was already found.
    if not _CACHE.get("available"):
        _CACHE.update(status=status, available=False)
    _CACHE.update(error=error, **extra)


def _due(now):
    wait = _RETRY_INTERVAL if _CACHE.get("error") else _CHECK_INTERVAL
    return _LAST_CHECK is None or now - _LAST_CHECK >= wait


def local_status():
    return _current()


def update_status():
    """Schedule a rate-limited check without blocking dashboard or starting setup."""
    global _LAST_CHECK
    if time.time() < _RETRY_AT or _CACHE.get('status') in ('staged','downloading','installer_started'):
        return _current()
    now = time.monotonic()
    if _due(now):
        with _SCHEDULING:
            if _due(now):
                _LAST_CHECK = now
                threading.Thread(target=check_updates, daemon=True,
                                 name="ember-update-check").start()
    return _current()


def _local_directory():
    policy = ROOT / ".tools/setup/update-source.json"
    if not policy.is_file():
        return None
    data = json.loads(policy.read_text(encoding="utf-8-sig"))
    if not isinstance(data,dict):raise ValueError("Invalid source")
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


class GitHubAccessError(RuntimeError):
    pass


class GitHubRateLimitError(RuntimeError):
    def __init__(self, response):
        super().__init__("GitHub API rate limit")
        now = time.time()
        try:
            delay = float(response.headers.get("Retry-After", "0"))
            reset = float(response.headers.get("X-RateLimit-Reset", "0"))
        except (TypeError, ValueError):
            delay, reset = 60, 0
        self.retry_at = max(now + 60, now + min(delay, 21600), min(reset, now + 21600))


def _access_error(response):
    if response.status_code==429 or (response.status_code==403 and
            (response.headers.get("X-RateLimit-Remaining")=="0" or response.headers.get("Retry-After"))):
        raise GitHubRateLimitError(response)
    if response.status_code in (403,404):
        raise GitHubAccessError("GitHub repository or asset unavailable")
    if response.status_code==401:
        raise PermissionError("GitHub rejected authentication")
    response.raise_for_status()


def _headers(accept="application/vnd.github+json", authenticated=False):
    value = {"Accept": accept, "User-Agent": "Ember-Video-Owner-Updater",
             "X-GitHub-Api-Version": "2022-11-28"}
    token = _token() if authenticated else ""
    if token:
        value["Authorization"] = "Bearer " + token
    return value


def _github_get_json(url):
    if not url.startswith(_API + "/"):
        raise ValueError("Untrusted GitHub API origin")
    with httpx.Client(timeout=12, follow_redirects=False, trust_env=False) as client:
        response = client.get(url, headers=_headers())
        if response.status_code in (401,403,404,429) and _token():
            response = client.get(url, headers=_headers(authenticated=True))
        _access_error(response)
        return response.json()


def _asset_bytes(asset_id, limit):
    """Stream an exact release asset through GitHub's HTTPS API.

    httpx removes Authorization on cross-origin redirects to release storage.
    No external website, filename, or URL is accepted as an API origin.
    """
    if not isinstance(asset_id, int) or asset_id < 1:
        raise ValueError("Invalid GitHub asset ID")
    url = _API + "/releases/assets/" + str(asset_id)
    with httpx.Client(timeout=httpx.Timeout(45, connect=12),
                      follow_redirects=True, trust_env=False) as client:
        for authenticated in (False, True):
            with client.stream("GET", url, headers=_headers("application/octet-stream",authenticated)) as response:
                if not authenticated and response.status_code in (401,403,404,429) and _token():
                    continue
                _access_error(response)
                count = 0
                for block in response.iter_bytes(1024 * 1024):
                    count += len(block)
                    if count > limit:
                        raise ValueError("GitHub release asset exceeds size limit")
                    yield block
                return


def _public_bytes(tag, filename, limit):
    """Fixed public release URLs bypass the shared anonymous REST quota."""
    if not isinstance(tag, str) or not tag.startswith("v") or not version_tuple(tag[1:]):
        raise ValueError("Invalid release tag")
    if filename != "release-manifest.json" and filename != f"EmberVideo-Setup-{tag[1:]}.exe":
        raise ValueError("Invalid public release asset")
    url = _WEB + "/releases/download/" + tag + "/" + filename
    with httpx.Client(timeout=httpx.Timeout(45, connect=12), follow_redirects=True,
                      trust_env=False) as client:
        with client.stream("GET", url, headers={"User-Agent": "Ember-Video-Owner-Updater"}) as response:
            _access_error(response)
            count = 0
            for block in response.iter_bytes(1024 * 1024):
                count += len(block)
                if count > limit:
                    raise ValueError("Release asset exceeds size limit")
                yield block


def _release_notes(tag, fallback):
    try:
        url = "https://raw.githubusercontent.com/" + _REPO + "/" + tag + "/release-notes.json"
        with httpx.Client(timeout=8, trust_env=False, follow_redirects=False) as client:
            response = client.get(url)
        if response.status_code != 200 or len(response.content) > 128 * 1024:
            return fallback
        data = response.json()
        if not isinstance(data, dict) or data.get("version") != tag[1:]:
            return fallback
        notes = {key: value[:16384] for key, value in data.items()
                 if key in ("ru", "he", "en") and isinstance(value, str)}
        features = _features(data)
        if features:
            notes["features"] = features
        return notes or fallback
    except (httpx.HTTPError, ValueError):
        return fallback


def _features(data):
    """New features of a release, with their texts. Unreadable rows are left out."""
    rows = []
    for value in data["features"][:40] if isinstance(data.get("features"), list) else []:
        try:
            row = whats_new.checked({**value, "version": data["version"], "link": ""})
        except (KeyError, TypeError, ValueError):
            continue
        rows.append({key: row[key] for key in ("id", "kind", "title", "text", "picture")})
    return rows


def picture(ident):
    """Picture of a feature in the found release; only names listed in that release are fetched."""
    notes = _CACHE.get("notes")
    rows = notes.get("features", []) if isinstance(notes, dict) else []
    tag = _CACHE.get("release_tag") or ""
    if not any(row["id"] == ident and row["picture"] for row in rows):
        return None
    local = whats_new.FOLDER / (ident + ".webp")
    if local.is_file():
        return local.read_bytes()
    if (tag, ident) not in _PICTURES:
        url = "https://raw.githubusercontent.com/" + _REPO + "/" + tag + "/assets/whats-new/" + ident + ".webp"
        try:
            with httpx.Client(timeout=12, trust_env=False, follow_redirects=False) as client:
                response = client.get(url)
        except httpx.HTTPError:
            return None
        content = response.content
        if response.status_code != 200 or len(content) > 1024 * 1024 or content[8:12] != b"WEBP":
            return None
        _PICTURES[tag, ident] = content
    return _PICTURES[tag, ident]


def _public_release_manifest():
    # Atom includes prereleases; /releases/latest excludes our RC channel.
    with httpx.Client(timeout=12, follow_redirects=True, trust_env=False) as client:
        response = client.get(_WEB + "/releases.atom",
                              headers={"User-Agent": "Ember-Video-Owner-Updater"})
        _access_error(response)
        if len(response.content) > 2 * 1024 * 1024:
            raise ValueError("Release feed exceeds size limit")
        root = ET.fromstring(response.content)
    ns = {"a": "http://www.w3.org/2005/Atom"}
    candidates = []
    for entry in root.findall("a:entry", ns):
        for link in entry.findall("a:link", ns):
            href = link.get("href", "")
            prefix = _WEB + "/releases/tag/v"
            if href.startswith(prefix):
                value = href[len(prefix):]
                if version_tuple(value):
                    candidates.append((version_tuple(value), value, entry))
    if not candidates:
        raise ValueError("No RC release in public feed")
    _, value, entry = max(candidates, key=lambda item: item[0])
    tag = "v" + value
    raw = b"".join(_public_bytes(tag, "release-manifest.json", 128 * 1024))
    manifest = json.loads(raw.decode("utf-8-sig"))
    if not isinstance(manifest, dict) or manifest.get("version") != value:
        raise ValueError("Public manifest version mismatch")
    _validate_manifest(manifest)
    size = manifest.get("size")
    if type(size) is not int or not 0 < size <= _MAX_SIZE:
        raise ValueError("Public manifest installer size missing")
    notes = entry.findtext("a:content", "", ns)
    notes = html.unescape(re.sub(r"<[^>]+>", "\\n", notes))
    manifest["notes"] = _release_notes(tag, manifest.get("notes") or notes)
    return manifest, dict(size=size, source="github_public", release_tag=tag)


def _release_manifest():
    # Public release delivery is independent of REST quota and optional credentials.
    try:
        return _public_release_manifest()
    except (OSError, ValueError, TypeError, KeyError, ET.ParseError, httpx.HTTPError,
            GitHubAccessError, GitHubRateLimitError, PermissionError):
        return _api_release_manifest()


def _api_release_manifest():
    releases = _github_get_json(_API + "/releases?per_page=30")
    if not isinstance(releases, list):
        raise ValueError("Invalid GitHub Releases response")
    candidates = []
    for release in releases:
        if not isinstance(release,dict) or not isinstance(release.get("tag_name"),str):continue
        tag = release.get("tag_name", "")
        match = tag.startswith("v") and version_tuple(tag[1:])
        if release.get("draft") or not match:
            continue
        assets = {asset.get("name"): asset for asset in release.get("assets", []) if isinstance(asset,dict)}
        manifest_asset = assets.get("release-manifest.json")
        if manifest_asset:
            candidates.append((version_tuple(tag[1:]), release, assets, manifest_asset))
    if not candidates:
        raise ValueError("No RC release with an installer manifest")
    version, release, assets, manifest_asset = max(candidates, key=lambda item: item[0])
    raw = b"".join(_asset_bytes(manifest_asset["id"], 128 * 1024))
    manifest = json.loads(raw.decode("utf-8-sig"))
    if not isinstance(manifest,dict):raise ValueError("Invalid manifest")
    if manifest.get("version") != release["tag_name"][1:]:
        raise ValueError("Release manifest version does not match GitHub tag")
    filename = manifest.get("filename", "")
    if filename not in assets:
        raise ValueError("Installer not attached to GitHub release")
    if not isinstance(assets[filename].get("size"),int) or not 0<assets[filename]["size"]<=_MAX_SIZE:
        raise ValueError("Invalid asset size")
    published=assets[filename].get('digest')
    if published and str(published).lower()!='sha256:'+str(manifest.get('sha256')).lower():
        raise ValueError('Release digest conflict')
    manifest["notes"] = _release_notes(release["tag_name"], manifest.get("notes") or release.get("body") or "")
    return manifest, {"size": assets[filename].get("size"),"source": "github_releases",
                      "asset_id": assets[filename]["id"],
                      "release_tag": release["tag_name"]}


def _validate_manifest(manifest):
    version = manifest.get("version")
    filename = manifest.get("filename")
    sha = manifest.get("sha256")
    now, newer = version_tuple(installed()), version_tuple(version)
    if manifest.get("channel") != "rc" or now is None or newer is None:
        raise ValueError("Unexpected release channel or version")
    if filename != f"EmberVideo-Setup-{manifest.get('version')}.exe" or not isinstance(filename, str) or not _ASSET.fullmatch(filename):
        raise ValueError("Invalid installer filename")
    if not isinstance(sha, str) or not re.fullmatch(r"[a-fA-F0-9]{64}", sha):
        raise ValueError("Installer SHA-256 missing")
    return newer > now


def check_updates():
    global _LAST_CHECK, _RETRY_AT
    if time.time() < _RETRY_AT:
        return _current()
    if not _LOCK.acquire(blocking=False):
        return dict(_current(), status="busy")
    try:
        _LAST_CHECK = time.monotonic()
        local = _local_directory()
        if local is not None:
            manifest = json.loads((local / "release-manifest.json").read_text(encoding="utf-8-sig"))
            if not isinstance(manifest,dict):raise ValueError("Invalid manifest")
            _validate_manifest(manifest)
            candidate = (local / manifest.get("filename", "")).resolve(strict=True)
            if candidate.parent != local:
                raise ValueError("Installer path leaves trusted local release directory")
            source = {"size": candidate.stat().st_size, "source": "local_manifest", "source_dir": str(local)}
        else:
            manifest, source = _release_manifest()
        newer = _validate_manifest(manifest)
        if not 0<source['size']<=_MAX_SIZE:raise ValueError('Invalid installer size')
        if (_CACHE.get('status')=='staged' and _CACHE.get('sha256')==manifest['sha256'].lower()
                and _CACHE.get('filename')==manifest['filename'] and _valid_download(_staging_directory()/manifest['filename'])):
            return _current()
        _CACHE.clear()
        _CACHE.update(source)
        _CACHE.update(status="available" if newer else "current",
                      available=newer, version=manifest["version"],
                      filename=manifest["filename"], sha256=manifest["sha256"].lower(),
                      notes=manifest.get("notes", "") if isinstance(manifest.get("notes"), dict) else str(manifest.get("notes", ""))[:16384], error="", retry_at=None,
                      checked_at=time.time())
        _RETRY_AT = 0
        if newer:
            existing=_staging_directory()/_CACHE['filename']
            if _valid_download(existing):
                _CACHE.update(status='staged',staged=str(existing),received=existing.stat().st_size)
                audit('recovered_verified_installer')
    except GitHubAccessError:
        _failed("error", "github_access_unavailable")
    except GitHubRateLimitError as error:
        _RETRY_AT = error.retry_at
        _failed("error", "github_rate_limited", retry_at=error.retry_at)
    except PermissionError:
        _failed("auth_required", "github_auth_required")
    except (OSError, ValueError, TypeError, KeyError, httpx.HTTPError):
        _failed("error", "release_source_unavailable")
    finally:
        audit("check")
        _LOCK.release()  # check
    return _current()


def _staging_directory():
    target = ROOT / ".tools/setup/staged-updates"
    target.mkdir(parents=True, exist_ok=True)
    if target.is_junction() or target.is_symlink():raise ValueError('Invalid staging directory')
    return target


def stage_update():
    global _RETRY_AT
    if not _LOCK.acquire(blocking=False):
        return dict(_current(), status="busy")
    temp = None
    try:
        if not _CACHE.get("available"):
            return dict(_current(), status="not_available")
        _CACHE.update(status='downloading',received=0,error='')
        audit('download_start')
        destination = _staging_directory() / _CACHE["filename"]
        if _valid_download(destination):
            _CACHE.update(status='staged',staged=str(destination),received=destination.stat().st_size)
            return _current()
        def stream():
            if _CACHE['source']=='github_public':
                yield from _public_bytes(_CACHE['release_tag'], _CACHE['filename'], _CACHE['size'])
            elif _CACHE['source']=='github_releases':
                yield from _asset_bytes(_CACHE['asset_id'],_CACHE['size'])
            elif _CACHE['source']=='local_manifest':
                base=Path(_CACHE['source_dir'])
                path=(base/_CACHE['filename']).resolve(strict=True)
                if path.parent!=base:raise ValueError('Invalid local file')
                with path.open('rb') as src:
                    yield from iter(lambda:src.read(1024*1024),b'')
            else:raise ValueError('Unknown source')
        for attempt in range(3):
            try:
                count=0
                _CACHE['received']=0
                digest=hashlib.sha256()
                with tempfile.NamedTemporaryFile(dir=destination.parent,delete=False,suffix='.partial') as output:
                    temp=Path(output.name)
                    for block in stream():
                        count+=len(block)
                        if count>_CACHE['size']:raise ValueError('Size exceeded')
                        output.write(block)
                        digest.update(block)
                        _CACHE['received']=count
                    output.flush()
                    os.fsync(output.fileno())
                if count!=_CACHE['size'] or digest.hexdigest()!=_CACHE['sha256']:
                    audit('verification_failed')
                    raise ValueError('Installer integrity failure')
                audit('verified_sha256')
                break
            except (httpx.TransportError,httpx.HTTPStatusError) as exc:
                if attempt==2 or (isinstance(exc,httpx.HTTPStatusError) and exc.response.status_code<500):raise
                if temp:temp.unlink(missing_ok=True)
                audit('retry_'+str(attempt+1))
                time.sleep(2**attempt)
        os.replace(temp, destination)
        _CACHE.update(status="staged", staged=str(destination), error="")
    except GitHubAccessError:
        _CACHE.update(status="error", available=False, error="github_access_unavailable")
    except GitHubRateLimitError as error:
        _RETRY_AT = error.retry_at
        _CACHE.update(status="error", available=False, error="github_rate_limited", retry_at=error.retry_at)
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
        audit("stage")
        _LOCK.release()  # stage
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
        if path.is_symlink() or path.name!=_CACHE.get('filename') or not _validate_manifest(dict(_CACHE,channel='rc')):
            raise ValueError('Release changed')
        process=subprocess.Popen([str(path), "--update-dir", str(ROOT)],
                         cwd=str(path.parent),
                         creationflags=(getattr(subprocess, "DETACHED_PROCESS", 0)
                                        | getattr(subprocess, "CREATE_BREAKAWAY_FROM_JOB", 0)))
        _CACHE["status"] = "installer_started"
        def observe():
            code=process.wait()
            with _LOCK:
                if _CACHE.get('staged')!=str(path) or _CACHE.get('status')!='installer_started':return
                if code==0 and installed()==_CACHE['version']:
                    _CACHE.update(status='current',available=False,error='')
                else:
                    _CACHE.update(status='staged',error='installer_launch_failed')
                audit('installer_exit_'+str(code))
        threading.Thread(target=observe,daemon=True,name='ember-install-result').start()
    except (OSError, ValueError):
        _CACHE.update(status="error", error="installer_launch_failed")
    finally:
        audit("launch")
        _LOCK.release()  # launch
    return _current()
