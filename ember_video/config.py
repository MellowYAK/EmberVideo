"""Media configuration; no game database or campaign imports."""
import json, os
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
HOME = Path(os.environ.get('EMBER_VIDEO_HOME', ROOT / '.tools/ember-video'))
PUBLIC = os.environ.get('EMBER_VIDEO_URL', 'https://video.178-128-45-70.sslip.io').rstrip('/')
AUDIO = os.environ.get('EMBER_AUDIO_URL', 'http://127.0.0.1:8890').rstrip('/')
CATALOG = json.loads((ROOT/'app/locales/ru.json').read_text(encoding='utf-8'))
from ember_video.i18n import translate
def t(key): return translate('server.video.'+key)
