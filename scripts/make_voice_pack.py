"""Prepare a voice for the download catalog: make_voice_pack.py <voice id> <output folder> [voice home].

Writes the ZIP and prints its catalog row. Nothing is uploaded. Publish a voice only
with the permission of the person whose voice it is.
"""
import json,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from ember_video.voice_packs import export
if len(sys.argv) not in (3,4):sys.exit(__doc__)
print(json.dumps(export(sys.argv[3] if len(sys.argv)==4 else ROOT/'.tools/voice',sys.argv[1],sys.argv[2]),ensure_ascii=False,indent=1))
