"""Bounded, process-local reference conditioning; never persist private tensors."""
from collections import OrderedDict
from pathlib import Path
import hashlib


def conditioning(model, reference, instruction, limit=16):
    path = Path(reference).resolve()
    stat = path.stat()
    key = (str(path), stat.st_size, stat.st_mtime_ns, instruction)
    cache = getattr(model, '_ember_conditioning', None)
    if cache is None:
        cache = model._ember_conditioning = OrderedDict()
    if key in cache:
        cache.move_to_end(key)
        return cache[key], True
    ident = 'ember-' + hashlib.sha256(repr(key).encode()).hexdigest()
    # instruct2 reuses prompt_text from spk2info: emotion must be in the key,
    # otherwise a cached neutral prompt silently overrides a later happy prompt.
    model.add_zero_shot_spk(instruction, str(path), ident)
    cache[key] = ident
    while len(cache) > limit:
        _, expired = cache.popitem(last=False)
        model.frontend.spk2info.pop(expired, None)
    return ident, False
