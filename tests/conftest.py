import os,tempfile
from pathlib import Path
TEST_DATA=Path(tempfile.mkdtemp(prefix='video-tests-'))
os.environ['EMBER_VIDEO_HOME']=str(TEST_DATA/'video')
os.environ['EMBER_VOICE_HOME']=str(TEST_DATA/'voice')
for key in ('ELEVENLABS_API_KEY','SOGNI_API_KEY','ELEVENLABS_VOICE_ID','ELEVENLABS_MODEL_ID','SOGNI_VIDEO_MODEL'):os.environ[key]=''
