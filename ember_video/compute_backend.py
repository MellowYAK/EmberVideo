"""Local inference profile. CUDA is used only with a CUDA-capable Torch runtime."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def profile():
    try:return json.loads((ROOT/'.tools/setup/compute.json').read_text(encoding='utf-8')).get('profile','cuda')
    except (OSError,ValueError):return 'cuda'
def torch_device():
    import torch
    return 'cuda' if profile()=='cuda' and torch.cuda.is_available() else 'cpu'
def clear_cuda():
    import torch
    if profile()=='cuda' and torch.cuda.is_available():torch.cuda.empty_cache()
