"""Local, offline comparison with identical text/seed; never edits production jobs."""
import sys, json, time, random
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT),str(ROOT/'scripts')]
import numpy as np
import torch
from local_gpu_slot import acquire,release
from ember_video import voice_cosy

def main():
    source=Path(sys.argv[1]);output=Path(sys.argv[2]);output.mkdir(parents=True,exist_ok=True)
    spec=json.loads(source.read_text(encoding='utf-8'))
    spec['text']='Сегодня мы проверяем скорость синтеза речи. Голос должен оставаться естественным и понятным.'
    default=torch.get_num_threads();results=[];lock=acquire(timeout=60)
    resident='--resident' in sys.argv
    try:
        for index,threads in enumerate([default]*6 if resident else [default,default,4,1,4,default]):
            optimized=resident and index>=3
            torch.set_num_threads(threads)
            random.seed(123);np.random.seed(123);torch.manual_seed(123);torch.cuda.manual_seed_all(123)
            folder=output/str(index);folder.mkdir(exist_ok=True)
            (folder/'spec.json').write_text(json.dumps(spec,ensure_ascii=False),encoding='utf-8')
            started=time.perf_counter();voice_cosy.run(folder)
            if not optimized:voice_cosy.park()
            import soundfile as sf
            result=dict(index=index,threads=threads,optimized=optimized,seconds=time.perf_counter()-started,duration=sf.info(folder/'output.wav').duration,**json.loads((folder/'cosy-timing.json').read_text()))
            results.append(result);print(json.dumps(result),flush=True)
            (output/'results.json').write_text(json.dumps(results,indent=2),encoding='utf-8')
    finally:voice_cosy.park();release(lock)

if __name__=='__main__':main()
