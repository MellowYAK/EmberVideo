"""One admitted GPU ASR model, released before narration; CPU on CPU-only hosts."""
import gc
import os
from contextlib import contextmanager
from pathlib import Path

DLL_HANDLES=[]

def prepare_cuda_libraries(home):
    if os.name!='nt':return
    library=home/'venv/Lib/site-packages/torch/lib'
    if (library/'cublas64_12.dll').is_file():
        value=str(library.resolve())
        if value not in os.environ.get('PATH','').split(os.pathsep):
            os.environ['PATH']=value+os.pathsep+os.environ.get('PATH','')
            DLL_HANDLES.append(os.add_dll_directory(value))

@contextmanager
def model(name,home,check,report):
    prepare_cuda_libraries(home)
    import ctranslate2
    from faster_whisper import WhisperModel
    from scripts.local_gpu_slot import acquire,release
    from ember_video.compute_backend import profile
    device='cuda' if profile()=='cuda' and ctranslate2.get_cuda_device_count() else 'cpu'
    lease=None;loaded=None
    try:
        if device=='cuda':lease=acquire(timeout=1800,check=check)
        check();report(device)
        loaded=WhisperModel(name,device=device,compute_type='int8_float16' if device=='cuda' else 'int8',cpu_threads=4,download_root=str(home/'models/whisper'),local_files_only=True)
        yield loaded
    finally:
        try:
            if loaded is not None:loaded.model.unload_model()
        finally:
            loaded=None;gc.collect()
            if lease is not None:release(lease)

def bounded_regions(regions,limit=20):
    for begin,end in regions:
        while begin<end:
            stop=min(end,begin+limit)
            yield begin,stop
            begin=stop
