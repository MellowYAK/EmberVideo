import ast,subprocess,tokenize
from pathlib import Path
root=Path(__file__).resolve().parents[1]
import json
names=(subprocess.check_output(["git","ls-files","-z"],cwd=root).decode().split(chr(0)) if (root/".git").exists() else list(json.loads((root/"delivery-files.json").read_text(encoding="utf-8"))))
for name in names:
    if name.endswith(".py"):
        with tokenize.open(root/name) as f:ast.parse(f.read(),filename=name)
print("Python syntax verified:",sum(n.endswith(".py") for n in names))
