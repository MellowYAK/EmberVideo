import json
import sys
import time
from pathlib import Path
import pytest
from ember_video.voice_warm_worker import WarmWorker
from ember_video.voice_job_io import read_json


@pytest.fixture
def worker(tmp_path):
    script=tmp_path/'worker.py'
    script.write_text('''import sys,json,time,os
from pathlib import Path
for line in sys.stdin:
    p=Path(json.loads(line))
    if (p/'hang').exists():time.sleep(30)
    if (p/'fail').exists():sys.exit(1)
    (p/'pid').write_text(str(os.getpid()))
    (p/'espeech-result.json').write_text(json.dumps({'ok':True}))
''')
    client=WarmWorker([sys.executable,str(script)],tmp_path,tmp_path/'worker.log')
    yield client
    client.close()


def test_reuses_process_and_recovers_after_cancel(worker,tmp_path):
    a=tmp_path/'a';a.mkdir()
    worker.run(a,lambda **kw:None)
    pid=(a/'pid').read_text()
    b=tmp_path/'b';b.mkdir()
    worker.run(b,lambda **kw:None)
    assert (b/'pid').read_text()==pid
    c=tmp_path/'c';c.mkdir();(c/'hang').touch()
    process=worker.process
    def cancel(**kw):raise RuntimeError('job_cancelled')
    with pytest.raises(RuntimeError,match='job_cancelled'):worker.run(c,cancel)
    assert process.poll() is not None
    d=tmp_path/'d';d.mkdir()
    worker.run(d,lambda **kw:None)
    assert worker.process is not process


def test_timeout_and_crash_discard_worker(worker,tmp_path):
    a=tmp_path/'a';a.mkdir();(a/'hang').touch()
    with pytest.raises(TimeoutError):worker.run(a,lambda **kw:None,timeout=.1)
    assert worker.process is None
    b=tmp_path/'b';b.mkdir();(b/'fail').touch()
    with pytest.raises(RuntimeError,match='espeech_failed'):worker.run(b,lambda **kw:None)
    assert worker.process is None


def test_status_read_retry_is_bounded(monkeypatch,tmp_path):
    path=tmp_path/'status.json';path.write_text('{"status":"ready"}')
    original=Path.read_text;calls=[]
    def transient(self,**kw):
        calls.append(1)
        if len(calls)<3:raise PermissionError()
        return original(self,**kw)
    monkeypatch.setattr(Path,'read_text',transient)
    assert read_json(path)['status']=='ready'
    assert len(calls)==3
    calls.clear()
    def denied(self,**kw):calls.append(1);raise PermissionError()
    monkeypatch.setattr(Path,'read_text',denied)
    with pytest.raises(PermissionError):read_json(path)
    assert len(calls)==20


def test_reference_cache_tracks_samples_not_voice_name():
    import numpy as np
    from ember_video.voice_espeech import REFERENCES,reference_transcript
    REFERENCES.clear();calls=[]
    def transcribe():calls.append(1);return 'reference'
    a=np.zeros(50,dtype=np.float32)
    assert reference_transcript(a,24000,transcribe)==('reference',False)
    assert reference_transcript(a.copy(),24000,transcribe)==('reference',True)
    a[-1]=.1
    assert reference_transcript(a,24000,transcribe)[1] is False
    assert reference_transcript(a,22050,transcribe)[1] is False
    assert len(calls)==3
    for i in range(12):reference_transcript(a+i,24000,transcribe)
    assert len(REFERENCES)==8
    REFERENCES.clear()
