"""Write installation-specific standard MCP client settings, without credentials."""
import json
import os
from pathlib import Path


def configuration(root):
    root = Path(root).resolve()
    python = root / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    entry = root / "ember_video/mcp_stdio.py"
    return {"mcpServers": {"ember-video": {
        "command": str(python), "args": [str(entry)]
    }}}


def configure(root):
    root = Path(root).resolve()
    folder = root / ".tools/services"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / "mcp-client.json"
    if path.is_symlink() or getattr(path, "is_junction", lambda: False)():
        raise ValueError("MCP client settings cannot be a link")
    value = configuration(root)
    # This generated file belongs to setup. Private HTTP/relay settings are separate.
    temporary = folder / "mcp-client.json.pending"
    with temporary.open("w", encoding="utf-8") as output:
        json.dump(value, output, ensure_ascii=False, indent=2)
        output.write("\n")
    os.replace(temporary, path)
    return value


def status(root):
    root = Path(root).resolve()
    config = configuration(root)
    server = config["mcpServers"]["ember-video"]
    installed = (Path(server["command"]).is_file()
                 and Path(server["args"][0]).is_file()
                 and (root / ".tools/services/mcp-client.json").is_file())
    return dict(installed=installed, transport="stdio", configuration=config,
                runtime_verified=False)


if __name__ == "__main__":
    import sys
    configure(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parents[1])
