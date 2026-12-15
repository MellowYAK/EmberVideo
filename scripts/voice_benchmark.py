"""Repeatable local-only speech benchmark; no campaign writes or paid calls."""
import argparse,json,os,time,hashlib
from pathlib import Path
os.environ['HF_HUB_OFFLINE']='1'
os.environ['EMBER_VOICE_DISABLE_ACCELERATION']='1'
from voice_engine import Engine,HOME
parser=argparse.ArgumentParser();parser.add_argument('--threads',type=int,default=0);parser.add_argument('--label',required=True);parser.add_argument('--amp',action='store_true');parser.add_argument('--half',action='store_true');parser.add_argument('--adapter',action='store_true');parser.add_argument('--graph',action='store_true');parser.add_argument('--no-gc',action='store_true');parser.add_argument('--repeat',type=int,default=1);parser.add_argument('--tf32',action='store_true');parser.add_argument('--batch',action='store_true');parser.add_argument('--cache',type=int,default=512);args=parser.parse_args()
import torch
if args.batch:
    import voice_engine
    original_chunks=voice_engine.chunks
    voice_engine.chunks=lambda text,**kwargs:original_chunks(text,min_sentence_chars=160)
if args.tf32:torch.backends.cuda.matmul.allow_tf32=True
if args.no_gc:
    import voice_engine
    voice_engine.gc.collect=lambda:None
if args.threads:torch.set_num_threads(args.threads)
catalog=json.loads((Path(__file__).resolve().parents[1]/'app/locales/ru.json').read_text(encoding='utf-8'))
engine=Engine();report={'threads':torch.get_num_threads(),'runs':[]}
if args.amp or args.half or args.adapter:
    original_activate=engine.activate
    def activate(model):
        original_activate(model)
        if args.adapter:
            from voice_acceleration import install
            install(model,graph=args.graph,cache_tokens=args.cache)
        if (args.amp or args.half) and hasattr(model,'t3') and not getattr(model,'_amp',False):
            if args.half:model.t3.half()
            original=model.t3.inference
            def inference(*a,**kw):
                if args.half:
                    kw['t3_cond'].to(device='cuda',dtype=torch.float16)
                    return original(*a,**kw)
                with torch.autocast('cuda',dtype=torch.float16):return original(*a,**kw)
            model.t3.inference=inference;model._amp=True
    engine.activate=activate
root=HOME/'benchmarks'/args.label;root.mkdir(parents=True,exist_ok=True)
for index in range(3):
    folder=root/str(index);folder.mkdir(exist_ok=True)
    torch.manual_seed(42);torch.cuda.manual_seed_all(42)
    wall=time.perf_counter()
    result=engine.run(dict(mode='tts',voice='general',language='he',quality='quality',text=' '.join([catalog['ui.local_voice.sample_he']]*args.repeat)),folder)
    result.update(wall_seconds=time.perf_counter()-wall,sha256=hashlib.sha256((folder/'output.wav').read_bytes()).hexdigest())
    report['runs'].append(result)
    (root/'report.json').write_text(json.dumps(report,indent=2))
    print(json.dumps(result),flush=True)
