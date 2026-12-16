"""Build the installer payload from a standalone delivery without including runtime files."""
import hashlib
import json
import sys
import zipfile
from pathlib import Path

root = Path(__file__).resolve().parents[1]
index = root / 'delivery-files.json'
files = json.loads(index.read_text(encoding='utf-8'))
with zipfile.ZipFile(sys.argv[1], 'w', zipfile.ZIP_DEFLATED) as bundle:
    for name, expected in sorted(files.items()):
        path = (root/name).resolve(strict=True)
        if path.relative_to(root).as_posix()!=name:
            raise ValueError(name)
        data = path.read_bytes()
        if hashlib.sha256(data).hexdigest()!=expected:
            raise ValueError('Modified source file. Commit changes before building: '+name)
        bundle.writestr(name,data)
    bundle.write(index,index.name)
