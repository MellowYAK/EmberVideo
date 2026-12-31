"""Load multilingual Chatterbox v3 with the pinned package release.

chatterbox-tts 0.1.7 hardcodes the v2 checkpoint. Upstream commit 3f35dfc added
the v3 option, removed the alignment analyzer and lowered the repetition penalty.
Remove the compatibility part once a release containing that commit is pinned.
"""
import importlib
import inspect
import json
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
V2_WEIGHTS='t3_mtl23ls_v2.safetensors'
V3_WEIGHTS='t3_mtl23ls_v3.safetensors'
# Upstream v3 default. The 0.1.7 default of 2.0 produces wordless sound with v3.
REPETITION_PENALTY=1.2

class PassthroughAnalyzer:
    """The v2 analyzer needs attention maps that v3 inference does not produce."""
    def __init__(self,tfmr,queue,text_tokens_slice,alignment_layer_idx=9,eos_idx=0):
        self.eos_idx=eos_idx

    def step(self,logits,next_token=None):
        return logits

def adapt_package():
    """Apply the upstream v3 inference behavior to the installed 0.1.7 classes once."""
    # import_module returns the submodules even where a package re-exports the same name.
    importlib.import_module('chatterbox.models.t3.t3').AlignmentStreamAnalyzer=PassthroughAnalyzer
    backend=importlib.import_module('chatterbox.models.t3.inference.t3_hf_backend').T3HuggingfaceBackend
    if getattr(backend,'_ember_v3',False):return
    original=backend.forward
    def forward(self,*args,**kwargs):
        kwargs['output_attentions']=False
        return original(self,*args,**kwargs)
    backend.forward=forward
    # Only he, ru and en are offered. The Chinese segmenter would download its own
    # model at load time, ignoring offline mode, and fail the load without a network.
    converter=importlib.import_module('chatterbox.models.tokenizers.tokenizer').ChineseCangjieConverter
    converter._init_segmenter=lambda self:None
    backend._ember_v3=True

def checkpoint(home):
    from ember_video.voice_models import snapshot_path
    path=snapshot_path(home,'model-chatterbox')
    if path:return path
    # Source-only setup without the installer: use the same pinned revision.
    from huggingface_hub import snapshot_download
    spec=json.loads((ROOT/'requirements-windows/snapshot-models.json').read_text(encoding='utf-8'))['model-chatterbox']
    return Path(snapshot_download(spec['repo'],revision=spec['revision'],allow_patterns=spec['required']))

def load(cls,home):
    path=checkpoint(home)
    if 't3_model' in inspect.signature(cls.from_local).parameters:
        return cls.from_local(path,device='cpu',t3_model='v3')
    adapt_package()
    backend=importlib.import_module('chatterbox.mtl_tts')
    read_weights=backend.load_safetensors
    def v3_weights(file,*args,**kwargs):
        file=Path(file)
        return read_weights(file.with_name(V3_WEIGHTS) if file.name==V2_WEIGHTS else file,*args,**kwargs)
    with patch.object(backend,'load_safetensors',v3_weights):
        return cls.from_local(path,device='cpu')
