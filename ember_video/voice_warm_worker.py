"""Single-client local subprocess; cancellation discards all cached state."""
import json
import subprocess
import time
from ember_video.voice_job_io import read_json


class WarmWorker:
    def __init__(self, command, cwd, log, prefix="espeech"):
        self.prefix = prefix
        self.command, self.cwd, self.log_path = command, cwd, log
        self.process = None
        self.log = None

    def close(self):
        if self.process:
            if self.process.poll() is None:
                self.process.kill()
            self.process.wait()
            self.process.stdin.close()
            self.process = None
        if self.log:
            self.log.close()
            self.log = None

    def run(self, folder, progress, timeout=1800, retain_gpu=False, park_only=False):
        done = folder / (self.prefix+'-result.json')
        done.unlink(missing_ok=True)
        try:
            if self.process is None or self.process.poll() is not None:
                self.close()
                self.log = self.log_path.open('a', encoding='utf-8')
                self.process = subprocess.Popen(self.command, cwd=self.cwd,
                    stdin=subprocess.PIPE, stdout=self.log, stderr=self.log,
                    text=True, encoding='utf-8',
                    creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
            command = dict(folder=str(folder.resolve()), retain_gpu=retain_gpu, park_only=park_only) if retain_gpu or park_only else str(folder.resolve())
            self.process.stdin.write(json.dumps(command) + '\n')
            self.process.stdin.flush()
            deadline = time.monotonic() + timeout
            while True:
                # Always check cancellation, even before the first progress file.
                progress()
                if done.exists():
                    result = read_json(done)
                    if not result.get('ok'):
                        raise RuntimeError(self.prefix+'_failed')
                    return
                if self.process.poll() is not None:
                    raise RuntimeError(self.prefix+'_failed')
                if time.monotonic() >= deadline:
                    raise TimeoutError(self.prefix+'_timeout')
                snapshot = folder / (self.prefix+'-progress.json')
                if snapshot.exists():
                    progress(**read_json(snapshot))
                time.sleep(.25)
        except BaseException:
            self.close()
            raise
