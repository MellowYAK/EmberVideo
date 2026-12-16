"""Match existing assets without rewriting legacy studio metadata."""
import hashlib
import json
import re
import sqlite3
from contextlib import closing

def _sha(path, db):
    info = path.stat()
    key = (str(path), info.st_size, info.st_mtime_ns, info.st_ctime_ns)
    saved = db.execute('SELECT digest FROM hashes WHERE path=? AND size=? AND modified=? AND created=?', key).fetchone()
    if saved:
        return saved[0]
    with path.open('rb') as source:
        digest = hashlib.file_digest(source, 'sha256').hexdigest()
    db.execute('INSERT OR REPLACE INTO hashes VALUES(?,?,?,?,?)', (*key, digest))
    return digest

def duplicate(base, output, original_sha, rendered=None):
    # Each studio retains its own identifiers. Only active, usable entries qualify.
    wanted = {original_sha}
    if rendered is not None:
        with rendered.open('rb') as source:
            wanted.add(hashlib.file_digest(source, 'sha256').hexdigest())
    with closing(sqlite3.connect(base.parent/'import-hashes.sqlite3', timeout=15)) as db, db:
        db.execute('CREATE TABLE IF NOT EXISTS hashes(path TEXT PRIMARY KEY,size INTEGER,modified INTEGER,created INTEGER,digest TEXT)')
        for meta in base.glob('*/meta.json'):
            folder = meta.parent
            if not re.fullmatch('[a-f0-9]{32}',folder.name) or folder.is_symlink() or folder.is_junction():
                continue
            try:
                if meta.is_symlink():continue
                row=json.loads(meta.read_text(encoding='utf-8-sig'))
                target=folder/output
                if not isinstance(row,dict) or row.get('id')!=folder.name or row.get('archived'):continue
                if target.is_symlink() or not target.is_file() or not target.stat().st_size:continue
                if output=='video.mp4' and not (folder/'poster.jpg').is_file():continue
                if row.get('local_sha256')==original_sha:
                    retained=folder/'original'
                    if not retained.is_file() or retained.is_symlink():retained=target
                    if _sha(retained,db)==original_sha:return folder.name
                for candidate in (folder/'original',target):
                    if candidate.is_file() and not candidate.is_symlink() and _sha(candidate,db) in wanted:
                        return folder.name
            except (ValueError,OSError):
                continue
    return None
