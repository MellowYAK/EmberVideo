"""Where voices, trainings and engine files are kept.

Defaults stay inside the installation. The control panel can point each kind of
content, or a single engine, at a folder that already exists on this computer.
Selecting a folder only reads it: nothing is moved, renamed or deleted there.
New voices and new trainings are written to the selected folders.
"""
import json,os,re,time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
PINS=json.loads((ROOT/'requirements-windows/snapshot-models.json').read_text(encoding='utf-8'))

def _hub(name):
    spec=PINS[name];folder='models--'+spec['repo'].replace('/','--');tail='snapshots/'+spec['revision']
    return (spec['cache']+'/'+folder+'/'+tail,folder+'/'+tail,tail),tuple(spec['required'])

def _part(names,required):return dict(names=tuple(names),required=tuple(required))

# names: where the part may sit under a selected folder, the installed place first.
# '' is the selected folder itself. required: files Ember opens.
ENGINES={
    'chatterbox':dict(files=_part(*_hub('model-chatterbox'))),
    'espeech':dict(files=_part(['ESpeech-TTS-1_RL-V2'],['espeech_tts_rlv2.pt','vocab.txt']),
                   vocoder=_part(['vocos-mel-24khz'],['config.yaml','pytorch_model.bin'])),
    'qwen':dict(files=_part(['Qwen3-TTS-12Hz-1.7B-Base'],['model.safetensors','config.json','speech_tokenizer/model.safetensors'])),
    'cosyvoice':dict(files=_part(['Fun-CosyVoice3-0.5B-2512'],['llm.pt','flow.pt','hift.pt','cosyvoice3.yaml','campplus.onnx','speech_tokenizer_v3.onnx','CosyVoice-BlankEN/model.safetensors'])),
    'enhance':dict(files=_part(['resemble-enhance/enhancer_stage2','enhancer_stage2'],['hparams.yaml','ds/G/latest','ds/G/default/mp_rank_00_model_states.pt'])),
    'he-pronunciation':dict(dicta=_part([''],['dicta-1.0.int8.onnx']),
                            tokenizer=_part(['dictabert-large-char-menaked','hub/models--dicta-il--dictabert-large-char-menaked/snapshots/*'],['tokenizer.json']),
                            phonikud=_part([''],['phonikud-1.0.int8.onnx'])),
    'ru-stress':dict(files=_part(['ruaccent'],['dictionary/accents.json.gz','dictionary/omographs.json.gz','dictionary/yo_words.json.gz','dictionary/yo_homographs.json.gz','dictionary/rule_engine/accents.json','nn/nn_accent/model.onnx','nn/nn_stress_usage_predictor/model.onnx','nn/nn_yo_homograph_resolver/model.onnx','nn/nn_omograph/turbo3.1/model.onnx'])),
    'whisper':dict(files=_part(*_hub('model-whisper'))),
    'hebrew-turbo':dict(files=_part(['ivrit-large-v3-turbo'],['model.bin','config.json','tokenizer.json'])),
    'hebrew-full':dict(files=_part(['ivrit-large-v3'],['model.bin','config.json','tokenizer.json'])),
    'dubbing':dict(files=_part(['dubbing'],['sources.json','embedding.onnx','sherpa-onnx-pyannote-segmentation-3-0/model.onnx'])),
}
# Files of the engine program. They come from setup, never from a selected folder.
PROGRAMS={
    'chatterbox':['venv/Lib/site-packages/chatterbox/mtl_tts.py'],
    'espeech':['espeech-venv/Scripts/python.exe'],
    'qwen':['qwen-venv/Scripts/python.exe'],
    'cosyvoice':['cosyvoice-venv/Scripts/python.exe','cosyvoice-source/cosyvoice/cli/cosyvoice.py'],
    'enhance':['enhance-venv/Scripts/python.exe','resemble-runtime/resemble_enhance/enhancer/inference.py'],
    'ru-stress':['venv/Lib/site-packages/ruaccent/koziev/rulemma/rulemma.py'],
    'dubbing':['dubbing-venv/Scripts/python.exe'],
}
KINDS=('voices','training','engines')

def settings_file(home):return Path(home)/'library-paths.json'

def read(home):
    path=settings_file(home)
    if not path.is_file():return {}
    data=json.loads(path.read_text(encoding='utf-8'))
    return data if isinstance(data,dict) else {}

def _chosen(home,kind):
    value=(read(home).get('engine') or {}).get(kind) if kind in ENGINES else read(home).get(kind)
    return Path(value) if value else None

def voices_dir(home):return _chosen(home,'voices') or Path(home)/'voices'
def training_dir(home):return _chosen(home,'training') or Path(home)/'training'

def _match(base,part,itself=False):
    """The folder under base that holds every required file, or None."""
    names=part['names']+(('',) if itself else ())
    for name in names:
        places=sorted(base.glob(name)) if '*' in name else [base/name if name else base]
        for place in places:
            if all((place/file).is_file() for file in part['required']):return place
    return None

def _search(home,engine,part):
    spec=ENGINES[engine][part];own=_chosen(home,engine);common=_chosen(home,'engines')
    if own:
        # A second part, such as a vocoder, often lies next to the selected folder.
        for base,itself in ((own,True),(own/'models',False),(own.parent,False)):
            found=_match(base,spec,itself)
            if found:return found,'own'
    if common:
        found=_match(common,spec)
        if found:return found,'common'
    found=_match(Path(home)/'models',spec)
    return (found,'installed') if found else (None,'missing')

def find(home,engine,part='files'):return _search(home,engine,part)[0]

def folder(home,engine,part='files'):
    """Existing files if there are any, otherwise the place setup installs to."""
    return find(home,engine,part) or Path(home)/'models'/ENGINES[engine][part]['names'][0]

def whisper(home):
    """Argument for WhisperModel: a folder, or the name it resolves in its own cache."""
    found=find(home,'whisper')
    return str(found) if found else 'small'

def hebrew_asr(home):
    """Engine ID and folder. The full model wins only when it was selected explicitly."""
    order=('hebrew-full','hebrew-turbo') if _chosen(home,'hebrew-full') else ('hebrew-turbo','hebrew-full')
    for engine in order:
        found=find(home,engine)
        if found:return engine,found
    return 'hebrew-turbo',folder(home,'hebrew-turbo')

def _missing(base,engine):
    """Files not found when base is the folder of this one engine."""
    result=[]
    for spec in ENGINES[engine].values():
        if any(_match(b,spec,own) for b,own in ((base,True),(base/'models',False),(base.parent,False))):continue
        partial=[base/n if n else base for n in spec['names'] if '*' not in n]
        place=next((p for p in partial if p.is_dir()),base)
        result+=[file for file in spec['required'] if not (place/file).is_file()]
    return result

# Personal voice settings. They are copied into the installation, so the source stays as a backup.
SETTINGS=('processing.json','voice-profiles.json','library-overrides.json','favorites.json','engine-control.json')

def _settings_count(path):
    """Voices with their own saved settings, or None when this is not an Ember settings folder."""
    try:data=json.loads((path/'processing.json').read_text(encoding='utf-8'))
    except (OSError,ValueError):return None
    if not isinstance(data,dict) or not isinstance(data.get('global'),dict) or not isinstance(data.get('voices'),dict):return None
    return len(data['voices'])

def import_settings(home,source):
    """Copy personal settings, keeping the replaced ones in settings-backup-<time>."""
    from ember_video.voice_job_io import write_json
    from ember_video.voice_processing import Processing
    home=Path(home);source=Path(source);values={}
    if source==home:return
    for name in SETTINGS:
        path=source/name
        if not path.is_file():continue
        try:data=json.loads(path.read_text(encoding='utf-8'))
        except (OSError,ValueError):data=None
        if isinstance(data,dict):values[name]=data
    def valid(row):
        try:Processing(**row);return True
        except (TypeError,ValueError):return False
    saved=values['processing.json'];common=saved['global'] if valid(saved['global']) else {}
    values['processing.json']={'global':common,'voices':{k:v for k,v in saved['voices'].items() if valid(v)}}
    old=[name for name in SETTINGS if (home/name).is_file()]
    if old:
        backup=home/('settings-backup-'+time.strftime('%Y%m%d-%H%M%S'));backup.mkdir(parents=True,exist_ok=True)
        for name in old:(backup/name).write_bytes((home/name).read_bytes())
    home.mkdir(parents=True,exist_ok=True)
    for name,data in values.items():write_json(home/name,data)

def _voice_count(path):return sum(1 for p in path.glob('voice_*.json'))
def _training_count(path):return sum(1 for p in path.glob('*/session.json'))

class FolderError(ValueError):
    def __init__(self,key,detail=''):super().__init__(key);self.key=key;self.detail=detail

def resolve_choice(kind,value):
    """The exact folder for a selection. Any folder that contains it is enough."""
    try:return _exact_choice(kind,value)
    except FolderError as error:
        if error.key in ('library_path_invalid','library_path_missing'):raise
        found=scan([os.path.abspath(value.strip().strip('"'))])
        if kind in found:return Path(found[kind])
        if kind in ENGINES and found.get('engines') and all(_match(Path(found['engines']),part) for part in ENGINES[kind].values()):
            return _exact_choice(kind,found['engines'])
        raise

def _exact_choice(kind,value):
    value=value.strip().strip('"')
    path=Path(value)
    if not path.is_absolute() or value.startswith(('\\\\','//')):raise FolderError('library_path_invalid')
    if not path.is_dir():raise FolderError('library_path_missing')
    path=Path(os.path.abspath(path))
    if kind in ('voices','training'):
        count=_voice_count if kind=='voices' else _training_count
        # The parent of a voices or training folder is a common selection.
        if not count(path) and (path/kind).is_dir():path=path/kind
        if not count(path) and any(path.iterdir()):raise FolderError('library_'+kind+'_none')
        return path
    if kind=='settings':
        if _settings_count(path) is None:raise FolderError('library_settings_none')
        return path
    if kind=='engines':
        for base in (path,path/'models'):
            if any(_match(base,part) for engine in ENGINES.values() for part in engine.values()):return base
        raise FolderError('library_engines_none')
    if kind not in ENGINES:raise FolderError('library_path_invalid')
    missing=_missing(path,kind)
    if missing:raise FolderError('library_engine_missing',', '.join(missing))
    return path

def training_busy(home):
    for path in training_dir(home).glob('*/session.json'):
        try:
            if json.loads(path.read_text(encoding='utf-8')).get('status') in ('queued','preparing','training'):return True
        except (OSError,ValueError):continue
    return False

def choose(home,kind,value):
    """Save one selection. An empty value returns to the installed folder."""
    if kind=='settings':
        if not value.strip():raise FolderError('library_path_invalid')
        return import_settings(home,resolve_choice(kind,value))
    if kind not in KINDS and kind not in ENGINES:raise FolderError('library_path_invalid')
    path=resolve_choice(kind,value) if value.strip() else None
    if kind=='training' and training_busy(home):raise FolderError('busy')
    data=read(home);target=data.setdefault('engine',{}) if kind in ENGINES else data
    if path:target[kind]=str(path)
    else:target.pop(kind,None)
    from ember_video.voice_job_io import write_json
    Path(home).mkdir(parents=True,exist_ok=True)
    write_json(settings_file(home),data)

SKIP={'windows','$recycle.bin','system volume information','programdata','node_modules','site-packages','__pycache__','.git','winsxs','recovery'}
# Engines whose own folder is recognised by its files even under another name.
# Other engines share generic file names, so a renamed folder is not guessed.
RENAMED=('espeech','cosyvoice','enhance','ru-stress','dubbing')
VOICE_FILE=re.compile(r'voice_[0-9a-f]{24}\.json',re.I)
TRAINING_FOLDER=re.compile(r'[0-9a-f]{24}',re.I)

def _walk(roots,depth,seconds):
    """Folders level by level, so a limited search covers the likely places first."""
    until=time.monotonic()+seconds;level=[Path(r) for r in roots];own=os.path.normcase(str(ROOT/'.tools'))
    for step in range(depth+1):
        following=[]
        for path in level:
            if time.monotonic()>until:return
            folders=[];files=[]
            try:
                with os.scandir(path) as entries:
                    for entry in entries:
                        try:is_folder=entry.is_dir(follow_symlinks=False) and not entry.is_junction()
                        except OSError:continue
                        (folders if is_folder else files).append(entry.name)
            except OSError:continue
            yield path,folders,files
            following+=[path/name for name in folders if name.lower() not in SKIP and os.path.normcase(str(path/name))!=own]
        level=following

def scan(roots,depth=6,seconds=60):
    """Find voices, trainings and engines at any depth. Reads names only and saves nothing.

    The largest collection wins, so an old partial backup is not preferred.
    """
    voices={};training={};settings={};sets={};single={}
    for path,folders,files in _walk(roots,depth,seconds):
        count=sum(1 for name in files if VOICE_FILE.fullmatch(name))
        if count:voices[path]=count
        count=sum(1 for name in folders if TRAINING_FOLDER.fullmatch(name) and (path/name/'session.json').is_file())
        if count:training[path]=count
        if 'processing.json' in files:
            count=_settings_count(path)
            if count is not None:settings[path]=count
        entries={name.lower() for name in folders+files};complete=set()
        for engine,parts in ENGINES.items():
            near=any(name=='' and spec['required'][0].split('/')[0].lower() in entries or name.split('/')[0].lower() in entries
                     for spec in parts.values() for name in spec['names'])
            if near and all(_match(path,spec) for spec in parts.values()):complete.add(engine)
            elif engine in RENAMED and ENGINES[engine]['files']['required'][0].split('/')[0].lower() in entries and not _missing(path,engine):
                single.setdefault(engine,path)
        if complete:sets[path]=complete
    best=lambda found:str(max(found,key=lambda p:(found[p],-len(p.parts)))) if found else ''
    result={kind:best(found) for kind,found in (('voices',voices),('training',training),('settings',settings)) if found}
    covered=set()
    if sets:
        common=max(sets,key=lambda p:(len(sets[p]),-len(p.parts)))
        result['engines']=str(common);covered=set(sets[common])
    for engine in ENGINES:
        if engine in covered:continue
        place=next((p for p in sets if engine in sets[p]),None) or single.get(engine)
        if place:
            # Point at the engine itself where it has one folder of its own.
            parts=ENGINES[engine];inside=_match(place,parts['files']) if len(parts)==1 else None
            result[engine]=str(inside or place)
    return result

def drives():
    """Fixed drives of this computer."""
    if os.name!='nt':return ['/']
    import ctypes
    kernel=ctypes.windll.kernel32;mask=kernel.GetLogicalDrives()
    names=[chr(65+n)+':\\' for n in range(26) if mask>>n&1]
    return [name for name in names if kernel.GetDriveTypeW(ctypes.c_wchar_p(name))==3]

def discover(home,value):
    """detect() for the panel: a second folder adds engines instead of replacing a fuller one."""
    result=detect(value);common=_chosen(home,'engines')
    # Settings made in this installation are replaced only by an explicit selection.
    if 'settings' in result and _settings_count(Path(home)):del result['settings']
    if not result:raise FolderError('library_settings_kept')
    if 'engines' in result and common and common.is_dir():
        complete=lambda base:{e for e,parts in ENGINES.items() if all(_match(base,part) for part in parts.values())}
        new=Path(result['engines'])
        if new!=common and len(complete(common))>=len(complete(new)):
            del result['engines']
            for engine in complete(new)-complete(common):
                parts=ENGINES[engine];inside=_match(new,parts['files']) if len(parts)==1 else None
                result.setdefault(engine,str(inside or new))
            if not result:result['engines']=str(common)
    return result

def detect(value):
    """What a folder contains, or the whole computer for an empty value. Saves nothing."""
    if value.strip():
        value=value.strip().strip('"');path=Path(value)
        if not path.is_absolute() or value.startswith(('\\\\','//')):raise FolderError('library_path_invalid')
        if not path.is_dir():raise FolderError('library_path_missing')
        result=scan([os.path.abspath(path)])
    else:result=scan(drives(),depth=5,seconds=120)
    if not result:raise FolderError('library_nothing_found')
    return result

def _tree(rows):
    """Indented listing from relative file paths."""
    lines=[];seen=set()
    for row in rows:
        pieces=row.split('/')
        for depth in range(len(pieces)):
            key='/'.join(pieces[:depth+1])
            if key in seen:continue
            seen.add(key)
            lines.append('    '*(depth+1)+pieces[depth]+('\\' if depth<len(pieces)-1 else ''))
    return lines

def _engine_rows(engine):
    rows=[]
    for spec in ENGINES[engine].values():
        name=spec['names'][0]
        rows+=[(name+'/' if name else '')+file for file in spec['required']]
    return rows

def layout(kind):
    """Example of a correct folder, built from the same file lists that are checked."""
    if kind=='voices':
        return '\n'.join(['voices\\','    voice_<24 hex>.json','    voice_<24 hex>.wav','    voice_<24 hex>-extended.wav','    sources\\','        voice_<24 hex>\\','            0','            1'])
    if kind=='training':
        return '\n'.join(['training\\','    <24 hex>\\','        session.json','        adapter.pt','        reference.wav','        dataset.json','        clips\\'])
    if kind=='settings':return '\n'.join(['<folder>\\']+['    '+name for name in SETTINGS])
    if kind=='engines':return '\n'.join(['models\\']+_tree([row for engine in ENGINES for row in _engine_rows(engine)]))
    parts=ENGINES[kind]
    if len(parts)==1:
        # One part: the selected folder may be the engine folder itself.
        spec=parts['files'];title='<folder>' if kind in ('chatterbox','whisper') else spec['names'][0].split('/')[-1]
        return '\n'.join([title+'\\']+_tree(spec['required']))
    return '\n'.join(['<folder>\\']+_tree(_engine_rows(kind)))

def status(home):
    home=Path(home);rows=[]
    for kind,path,count in (('voices',voices_dir(home),_voice_count),('training',training_dir(home),_training_count)):
        exists=path.is_dir();chosen=_chosen(home,kind)
        rows.append(dict(kind=kind,selected=str(chosen or ''),path=str(path),default=str(home/kind),
                         state='missing_folder' if chosen and not exists else 'ok',count=count(path) if exists else 0,layout=layout(kind)))
    rows.append(dict(kind='settings',selected='',path=str(home),default=str(home),state='ok',count=_settings_count(home) or 0,layout=layout('settings')))
    common=_chosen(home,'engines')
    rows.append(dict(kind='engines',selected=str(common or ''),path=str(common or home/'models'),default=str(home/'models'),
                     state='missing_folder' if common and not common.is_dir() else 'ok',
                     count=sum(all(_search(home,engine,part)[0] for part in parts) for engine,parts in ENGINES.items()),
                     total=len(ENGINES),layout=layout('engines')))
    engines=[]
    for engine,parts in ENGINES.items():
        found={name:_search(home,engine,name) for name in parts}
        complete=all(path for path,_ in found.values())
        first=next(iter(found.values()))
        missing=[file for name,(path,_) in found.items() if not path for file in parts[name]['required']]
        engines.append(dict(kind=engine,selected=str(_chosen(home,engine) or ''),path=str(first[0] or ''),
                            source=first[1],complete=complete,missing=missing,
                            program=all((home/file).is_file() for file in PROGRAMS.get(engine,['venv/Scripts/python.exe'])),
                            layout=layout(engine)))
    return dict(folders=rows,engines=engines)
