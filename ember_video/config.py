"""Media configuration; no game database or campaign imports."""
import json, os
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
HOME = Path(os.environ.get('EMBER_VIDEO_HOME', ROOT / '.tools/ember-video'))
try:
    _runtime=json.loads((ROOT/'.tools/services/runtime.json').read_text(encoding='utf-8'))
except (OSError,ValueError):_runtime={}
try:
    _host=json.loads((ROOT/'.tools/services/host.json').read_text(encoding='utf-8-sig'))
except (OSError,ValueError):_host={}
try:
    _mcp=json.loads((ROOT/'.tools/services/mcp-endpoint.json').read_text(encoding='utf-8-sig'))
except (OSError,ValueError):_mcp={}
PUBLIC = os.environ.get('EMBER_VIDEO_URL', _mcp.get('public_url') or _host.get('public_url') or _runtime.get('public_url', 'http://127.0.0.1:8893')).rstrip('/')
AUDIO = os.environ.get('EMBER_AUDIO_URL', 'http://127.0.0.1:8890').rstrip('/')
CATALOG = json.loads((ROOT/'app/locales/ru.json').read_text(encoding='utf-8'))
from ember_video.i18n import translate
def t(key): return translate('server.video.'+key)
