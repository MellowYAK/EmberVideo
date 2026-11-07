"""Media configuration; no game database or campaign imports."""
import json, os
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
HOME = Path(os.environ.get('EMBER_VIDEO_HOME', ROOT / '.tools/ember-video'))
try:
    _runtime=json.loads((ROOT/'.tools/services/runtime.json').read_text(encoding='utf-8'))
except (OSError,ValueError):_runtime={}
PUBLIC = os.environ.get('EMBER_VIDEO_URL', _runtime.get('public_url', 'https://video.178-128-45-70.sslip.io')).rstrip('/')
AUDIO = os.environ.get('EMBER_AUDIO_URL', 'http://127.0.0.1:8890').rstrip('/')
CATALOG = json.loads((ROOT/'app/locales/ru.json').read_text(encoding='utf-8'))
from ember_video.i18n import translate
def t(key): return translate('server.video.'+key)
