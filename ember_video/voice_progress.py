"""Observe real decoding steps without changing inference or generated samples."""
from contextlib import contextmanager
import time

@contextmanager
def observe_generation(model,callback,index,parts):
    weights=[max(1,len(p.split())) for p in parts]
    done=sum(weights[:index]);total=sum(weights);expected=max(25,weights[index]*13)
    began=time.perf_counter();last=0;tokens=0
    callback(stage='synthesizing',completed=index,total=len(parts),fraction=.98*index/len(parts),eta_seconds=None,tokens=0)
    def token(module,inputs,output):
        nonlocal tokens,last
        tokens+=1;now=time.perf_counter()
        if now-last<.3:return
        last=now;rate=tokens/max(.01,now-began)
        remaining=(expected-tokens)+sum(weights[index+1:])*13
        callback(stage='synthesizing',tokens=tokens,expected_tokens=expected,
                 fraction=.98*(index+.9*min(.97,tokens/expected))/len(parts),
                 eta_seconds=remaining/rate+2*(len(parts)-index) if tokens>=15 and tokens<expected else None,
                 estimate=True)
    hook=model.t3.speech_head.register_forward_hook(token)
    original=model.s3gen.inference
    def decode(*args,**kwargs):
        callback(stage='decoding',eta_seconds=None)
        return original(*args,**kwargs)
    model.s3gen.inference=decode
    try:yield
    finally:hook.remove();model.s3gen.inference=original
