"""Private standalone tunnel configuration."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def config():
    return json.loads((ROOT/'.tools/services/host.json').read_text(encoding='utf-8'))
