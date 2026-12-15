"""Resolve public voice selections before applying saved settings or adapter guards."""
def select_voice(value, voices, language=None, model=None):
    for voice in voices:
        if value == voice['id']:
            return value
    candidates = [voice for voice in voices if not language or voice.get('language',language) == language]
    owners = [voice for voice in candidates if voice.get('reference_revision') == value]
    if len(owners) == 1:
        return owners[0]['id']
    if model:
        candidates = [voice for voice in candidates if voice.get('training_engine') in (None,model)]
    name = value.strip().casefold()
    for field in ('selection_aliases','name'):
        matches = []
        for voice in candidates:
            labels = voice.get(field, [])
            if isinstance(labels,str):
                labels = [labels]
            if name in (label.casefold() for label in labels):
                matches.append(voice['id'])
        if len(matches) == 1:
            return matches[0]
    raise ValueError('voice_missing')
