"""Online Windows installer; provisions dependencies, never starts Ember."""
import argparse,hashlib,json,os,shutil,subprocess,sys,urllib.request,venv,zipfile,time,threading,queue,datetime,importlib.metadata,traceback,re
from pathlib import Path
FOCUSED='--focused' in sys.argv
ROOT=Path(os.environ['EMBER_TARGET']) if FOCUSED else Path(os.path.abspath(__file__)).parents[1]
if os.name=='nt':
    import ctypes
    for candidate in (ROOT,ROOT.resolve()):
        if ctypes.windll.kernel32.GetDriveTypeW(str(Path(candidate.anchor)))!=3:
            raise SystemExit('Ember Video requires a local fixed disk, not a network share.')
TOOLS=ROOT/'.tools'
VOICE=TOOLS/'voice'
MODELS=VOICE/'models'
LOCKS=ROOT/'requirements-windows'
OPTIONS=('audio','dubbing','image','video','training')
MODEL_OPTIONS=('chatterbox','espeech','qwen','cosyvoice','enhance','he-pronunciation','whisper','hebrew-turbo','hebrew-full','zimage','ltx','qwen-image','wan-video')
# Large image and video models. 'all' never includes them: they are installed only when named.
NAMED_ONLY={'qwen-image','wan-video'}
IMAGE_MODELS={'zimage','qwen-image'}
VIDEO_MODELS={'ltx','wan-video'}
PACK_OPTIONS=('music','sounds','voices-en','voices-he','voices-ru')
STATE=TOOLS/'setup'
import component_state as cs
import data_home
import package_reuse
CURRENT_STAGE='initializing'
CANCEL=STATE/'cancel.request'
RUN_DIR=STATE
LOW_RESOURCE=False
VERBOSE_PIP=False
VERSION=''
WORK_TEMP=None
DIRECT_SUMMARY=False
def utc():return datetime.datetime.now(datetime.timezone.utc).isoformat()
def atomic(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_name(path.name+'.tmp')
    with tmp.open('w',encoding='utf-8') as f:
        json.dump(data,f,indent=2,ensure_ascii=False);f.flush();os.fsync(f.fileno())
    os.replace(tmp,path)
def clean(value):
    if isinstance(value,dict):return {k:clean(v) for k,v in value.items()}
    if isinstance(value,(list,tuple)):return [clean(v) for v in value]
    if not isinstance(value,str):return value
    for key,secret in os.environ.items():
        if len(secret)>=8 and re.search(r'(?i)(token|password|secret|api_key|credential)',key):
            value=value.replace(secret,'[redacted]')
    value=re.sub(r"""(?i)(?:--)?(?:api[-_]key|password|access_token|token|secret)["']?\s*(?:[=:]|\s)\s*["']?[^"',}\s]+""",'[redacted]',value)
    value=re.sub(r'(?i)(https?://)[^/\s@]+@',r'\1[redacted]@',value)
    value=re.sub(r'(?i)(https?://[^?\s]+)\?\S+',r'\1?[redacted]',value)
    return re.sub(r'(?i)(?:authorization\s*[:=]\s*(?:bearer|basic)?\s*|(?:token|password|secret|api_key)\s*[:=]\s*)\S+|(?:gh[pousr]_|github_pat_|hf_)[A-Za-z0-9_]+','[redacted]',value)

import builtins
def print(*args,**options):
    safe=tuple(clean(str(x)) for x in args)
    builtins.print(*safe,**options)
    if DIRECT_SUMMARY:
        with (RUN_DIR/'summary.log').open('a',encoding='utf-8') as log:
            builtins.print(utc(),*safe,file=log)

def event(kind,**data):
    data=clean(data)
    STATE.mkdir(parents=True,exist_ok=True)
    # The native wizard captures the same stream in this attempt’s summary.
    # Avoid leaking credentials by logging only structured, locally sourced events.
    print('EMBER_EVENT: '+json.dumps(dict(timestamp=utc(),stage=CURRENT_STAGE,event=kind,**data),ensure_ascii=False,default=str),flush=True)
def checkpoint(status,**data):
    atomic(RUN_DIR/'current-operation.json',dict(timestamp=utc(),stage=CURRENT_STAGE,status=status,**clean(data)))
def _packages():
    result={}
    for folder in [ROOT/'.venv']+list(VOICE.glob('*venv'))+[TOOLS/'i2v/venv',TOOLS/'setup/reference-venv']:
        site=folder/'Lib/site-packages'
        if not site.exists():continue
        result[str(folder.relative_to(ROOT))]=sorted([{'name':d.metadata.get('Name','unknown'),'version':d.version} for d in importlib.metadata.distributions(path=[str(site)])],key=lambda x:x['name'].lower())
    atomic(STATE/'installed-packages.json',dict(timestamp=utc(),note='Distribution metadata observed; not an inference or import test',environments=result))
def packages():
    if FOCUSED:return
    try:_packages()
    except Exception as exc:print('Package inventory warning: '+str(exc),flush=True)

cancel_checked=0.0
def check_cancel():
    # Called for every file and block; one query of the disk in 0.2 seconds is enough.
    global cancel_checked
    now=time.monotonic()
    if now-cancel_checked<0.2:return
    cancel_checked=now
    if CANCEL.exists():raise InterruptedError('Installation stop requested by user')
def require_space(path,minimum=512*1024**2):
    import shutil
    free=shutil.disk_usage(path).free
    if free<minimum:raise OSError(112,f'Insufficient disk space: {free/1024**3:.2f} GiB free; free space and repair.')
def memory_available():
    if os.name!='nt':return None
    class MemoryStatus(ctypes.Structure):
        _fields_=[('length',ctypes.c_ulong),('load',ctypes.c_ulong)]+[
            (name,ctypes.c_ulonglong) for name in
            ('total','available','page_total','page_available','virtual_total','virtual_available','extended')]
    status=MemoryStatus()
    status.length=ctypes.sizeof(status)
    return status.available if ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(status)) else None

def resource_gate():
    if not LOW_RESOURCE:return
    minimum=int(os.environ.get('EMBER_SETUP_MIN_RAM_MB','512'))*1024**2
    for delay in (1,2,4,8,0):
        check_cancel()
        available=memory_available()
        if available is None or available>=minimum+(128*1024**2 if delay!=1 else 0):return
        event('resource_pressure',available_ram=available,minimum_ram=minimum,free_disk=shutil.disk_usage(ROOT).free,wait_seconds=delay)
        if not delay:raise OSError('Available memory stayed below the low-resource installation threshold')
        until=time.monotonic()+delay
        while time.monotonic()<until:
            check_cancel()
            time.sleep(0.25)

def run(*args,limit=7200,pip_detail=False):
    check_cancel()
    require_space(ROOT,2*1024**3 if pip_detail else 512*1024**2)
    system_volume=Path(os.environ.get('SystemDrive','C:')+'\\') if os.name=='nt' else ROOT
    if system_volume!=Path(ROOT.anchor):require_space(system_volume)
    resource_gate()
    args=[str(x) for x in args]
    # Commands are local installer operations. Never persist credentials in URLs.
    display=re.sub(r'(https?://)[^/\s@]+@',r'\1[redacted]@',subprocess.list2cmdline(args))
    display=clean(display)
    print('EMBER_OPERATION: '+display,flush=True)
    print('> '+display,flush=True);event('command_started',command=display,timeout_seconds=limit)
    checkpoint('running',command=display,last_output=None)
    start=last=time.monotonic();last_message=None;last_notice=0;last_checkpoint=0;batch_count=None
    child_env = os.environ.copy()
    for key in tuple(child_env):
        if key.upper() in {'PYTHONPATH','PYTHONHOME','PIP_TARGET','PIP_PREFIX','PIP_ROOT','PIP_USER','VIRTUAL_ENV'}:
            child_env.pop(key)
    child_env['PYTHONNOUSERSITE'] = '1'
    proc=subprocess.Popen(args,cwd=ROOT,env=child_env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,encoding='utf-8',errors='replace',bufsize=1)
    lines=queue.Queue(maxsize=256)
    closed=threading.Event()
    def enqueue(line):
        while not closed.is_set():
            try:
                lines.put(line,timeout=0.25)
                return
            except queue.Full:pass
    def reader():
        try:
            with proc.stdout:
                for line in proc.stdout:
                    if closed.is_set():break
                    enqueue(line.rstrip('\r\n'))
        finally:enqueue(None)
    threading.Thread(target=reader,daemon=True).start()
    detail=None
    detail_path=RUN_DIR/'pip-detail.log'
    try:
        if pip_detail:detail=detail_path.open('ab')
        while True:
            check_cancel()
            now=time.monotonic()
            if now-start>limit:raise TimeoutError('Command exceeded '+str(limit)+' seconds: '+display)
            try:line=lines.get(timeout=1)
            except queue.Empty:
                if now-last>=60 and now-last_notice>=30:
                    last_notice=now;quiet=int(now-last)
                    print('EMBER_WAIT: '+str(quiet)+'s without child output; process has not exited. Last: '+str(last_message or '(none)'),flush=True)
                    checkpoint('waiting_for_output',command=display,seconds_without_output=quiet,last_output=last_message,pid=proc.pid)
                    event('waiting_for_output',seconds=quiet,command=display,last_output=last_message)
                continue
            if line is None:
                if proc.poll() is not None:break
                while proc.poll() is None:
                    check_cancel()
                    if time.monotonic()-start>limit:raise TimeoutError('Command exceeded time limit: '+display)
                    time.sleep(1)
                break
            line=clean(line)
            if detail:
                row=(utc()+' '+line+'\n').encode('utf-8')
                if detail.tell()+len(row)>16*1024**2:
                    detail.close()
                    detail_path.replace(RUN_DIR/'pip-detail.previous.log')
                    detail=detail_path.open('ab')
                detail.write(row)
            if re.search(r'\b(?:Skipping|Found) link:',line,re.I):
                last=now
                continue
            print(line,flush=True)
            match=re.search(r'Fetching\s+\d+\s+files:.*?\b(\d+)\s*/\s*(\d+)\b',line)
            if match:print('EMBER_TRANSFER: '+match.group(1)+'|'+match.group(2)+'|closed',flush=True)
            if line.strip().startswith('Installing collected packages:'):
                batch_count=len([x for x in line.split(':',1)[1].split(',') if x.strip()])
                print(f'EMBER_INSTALL_BATCH: 0|{batch_count}|closed',flush=True)
            if batch_count is not None and line.strip().startswith('Successfully installed '):
                print(f'EMBER_INSTALL_BATCH: {batch_count}|{batch_count}|closed',flush=True)
                batch_count=None
            if line.strip():
                last=time.monotonic();last_message=line[-2000:]
                if now-last_checkpoint>=5 or line.startswith(('EMBER_INSTALL_BATCH:','EMBER_DIAG:')):
                    checkpoint('running',command=display,last_output=last_message,pid=proc.pid);last_checkpoint=now
        if proc.returncode!=0:raise subprocess.CalledProcessError(proc.returncode,args)
        event('command_completed',command=display,exit_code=proc.returncode,seconds=round(time.monotonic()-start,1))
        checkpoint('completed',command=display,exit_code=proc.returncode)
    except BaseException as exc:
        print('EMBER_DIAG: '+CURRENT_STAGE+': '+type(exc).__name__+': '+str(exc)+'; last output: '+str(last_message or '(none)'),flush=True)
        if proc.poll() is None:
            # Only the subprocess started here, and its descendants, are targeted.
            subprocess.run(['taskkill','/PID',str(proc.pid),'/T','/F'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,check=False)
            try:proc.wait(timeout=15)
            except subprocess.TimeoutExpired:proc.kill();proc.wait()
        event('command_failed',command=display,error_type=type(exc).__name__,error=str(exc),exit_code=proc.returncode,last_output=last_message)
        checkpoint('interrupted' if isinstance(exc,InterruptedError) else 'failed',command=display,error=str(exc),last_output=last_message,exit_code=proc.returncode)
        try:packages()
        except Exception as e:print('Package inventory unavailable: '+str(e),flush=True)
        raise
    finally:
        closed.set()
        if detail:detail.close()
def env(folder):
    exe=folder/'Scripts/python.exe'
    check_cancel()
    cfg=folder/'pyvenv.cfg'
    valid=False
    if exe.is_file() and cfg.is_file() and exe.stat().st_size:
        info=dict(line.split(' = ',1) for line in cfg.read_text(encoding='utf-8',errors='replace').splitlines() if ' = ' in line)
        valid=info.get('version','').startswith('3.12.') and (Path(info.get('home',''))/'python.exe').is_file()
        event('python_environment',path=str(folder),version=info.get('version'),compatible=valid)
    if valid and info.get('include-system-site-packages','false').strip().lower()!='false':
        valid=False
    if not valid:
        if folder.exists() and any(folder.iterdir()):
            if folder.is_symlink() or getattr(folder,'is_junction',lambda:False)():raise ValueError('External environment requires manual repair')
            backup=folder.with_name(folder.name+'.saved-'+str(time.time_ns()))
            folder.rename(backup)
            event('environment_preserved',backup=str(backup))
        event('venv_creation_started',path=str(folder));checkpoint('creating_environment',path=str(folder))
        try:venv.EnvBuilder(with_pip=True).create(folder)
        except Exception:
            if 'backup' in locals():
                if folder.exists():folder.rename(folder.with_name(folder.name+'.failed-'+str(time.time_ns())))
                backup.rename(folder)
            raise
        event('venv_created',path=str(folder))
    else:event('venv_reused',path=str(folder))
    return exe
def pip(py,*args,limit=7200):
    event('pip_target',interpreter=str(py),site_packages=str(py.parent.parent/'Lib/site-packages'),
          index=os.environ.get('PIP_INDEX_URL','pip configuration/default index'))
    if args and all(re.fullmatch(r'[A-Za-z0-9_.-]+==[a-zA-Z0-9.+_-]+',str(x)) for x in args):
        args=missing_pins(py,args)
        if not args:return
    def local_arg(value):
        if isinstance(value,Path):
            try:return str(value.relative_to(ROOT))
            except ValueError:return str(value)
        return value
    flags=('-vv',) if VERBOSE_PIP else ()
    run(py,ROOT/'scripts/setup_pip_progress.py',*flags,'--disable-pip-version-check','--no-input','--timeout','60','--retries','3','install','--progress-bar','off',*(local_arg(x) for x in args),limit=limit,pip_detail=True)
def installed_pins(py):
    site=py.parent.parent/'Lib/site-packages'
    return {re.sub(r'[-_.]+','-',d.metadata.get('Name','')).lower():d.version for d in importlib.metadata.distributions(path=[str(site)])}

def missing_pins(py,lines):
    actual=installed_pins(py)
    missing=[]
    for line in lines:
        m=re.fullmatch(r'([A-Za-z0-9_.-]+)(?:\[[^]]+\])?==([^\s;]+)',line.strip())
        if m and actual.get(re.sub(r'[-_.]+','-',m[1]).lower())==m[2]:
            print('Reusing '+line,flush=True)
            event('dependency_reconcile',requirement=line,found_version=actual.get(re.sub(r'[-_.]+','-',m[1]).lower()),decision='reuse',reason='exact_version_match')
        else:
            missing.append(line)
            event('dependency_reconcile',requirement=line,found_version=actual.get(re.sub(r'[-_.]+','-',m[1]).lower()) if m else None,decision='install_or_update',reason='version_missing_or_incompatible' if m else 'unparsed_requirement')
    return missing

def reuse_packages(py,lines):
    """Copy exact, verified packages already on this computer. pip installs whatever remains."""
    present=installed_pins(py);wanted={}
    for line in lines:
        m=re.fullmatch(r'([A-Za-z0-9_.-]+)(?:\[[^]]+\])?==([^\s;]+)',line.strip())
        if m and package_reuse.key(m[1]) not in present:wanted[package_reuse.key(m[1])]=m[2]
    if not wanted:return []
    own=[ROOT/'.venv',*sorted(VOICE.glob('*venv')),TOOLS/'i2v/venv']
    started=time.monotonic()
    done=package_reuse.reuse(py.parent.parent,wanted,own,ROOT,workers=1 if LOW_RESOURCE else 4,
                             cancel=check_cancel,event=event,space=lambda size:require_space(ROOT,size+2*1024**3))
    event('packages_reused',count=len(done),requested=len(wanted),seconds=round(time.monotonic()-started,1))
    # pip compiles what it installs and creates launchers, so do the same for copied packages.
    if done:run(py,Path(package_reuse.__file__),'1' if LOW_RESOURCE else '4',py.parent.parent/'Lib/site-packages',','.join(done))
    return done

def pip_cache():
    """The user's own pip cache survives reinstallation. Keep a cache that this installation already has."""
    local=TOOLS/'cache/pip';shared=os.environ.get('LOCALAPPDATA')
    if local.exists() or not shared:return local
    try:return Path(shared)/'pip/Cache' if shutil.disk_usage(shared).free>=20*1024**3 else local
    except OSError:return local

def locks(py,name,skip=()):
    excluded=set(skip)|{'pip','pytest','pytest-asyncio','torch','torchaudio','torchvision'}
    lines=[s for s in (LOCKS/(name+'.txt')).read_text(encoding='utf-8-sig').splitlines() if s.strip() and not s.lstrip().startswith('#') and s.split('==')[0].lower().replace('_','-') not in excluded]
    reuse_packages(py,lines)
    lines=missing_pins(py,lines)
    # docopt is a tiny legacy source-only distribution. Avoid its extra isolated
    # build environment by installing known build tools into the Ember venv first.
    if any(re.match(r'^docopt==0[.]6[.]2$',line.strip(),re.I) for line in lines):
        print('Preparing local build tools for docopt 0.6.2',flush=True)
        pip(py,'setuptools==78.1.0','wheel==0.45.1',limit=900)
        pip(py,'--no-deps','--no-build-isolation','docopt==0.6.2',limit=900)
        lines=[line for line in lines if not re.match(r'^docopt==0[.]6[.]2$',line.strip(),re.I)]
    # Whisper's legacy source build must not depend on the newest isolated setuptools.
    whisper=[line for line in lines if line.strip().lower()=='openai-whisper==20231117']
    if whisper:
        pip(py,'setuptools==80.9.0','wheel==0.45.1',limit=900)
        pip(py,'--no-deps','--no-build-isolation',*whisper,limit=900)
        lines=[line for line in lines if line not in whisper]
    stream=[line for line in lines if line.strip().lower()=='transformers-stream-generator==0.0.5']
    if stream:
        pip(py,'setuptools==78.1.0','wheel==0.45.1',limit=900)
        pip(py,'--no-deps','--no-build-isolation',*stream,limit=900)
        lines=[line for line in lines if line not in stream]
    file=RUN_DIR/('requirements-'+name+'.txt')
    file.write_text('\n'.join(lines)+'\n',encoding='utf-8')
    if lines:pip(py,'--no-deps','-r',file)
def link(py,paths):
    target = py.parent.parent/'Lib/site-packages/ember_runtime.pth'
    payload = ('\n'.join(str(p.resolve()) for p in paths)+'\n').encode('utf-8')
    if not target.is_file() or target.read_bytes() != payload:
        pending = target.with_suffix('.tmp')
        pending.write_bytes(payload)
        os.replace(pending, target)
def parquet_ok(path):
    if path.stat().st_size<12:return False
    with path.open('rb') as f:
        head=f.read(4);f.seek(-4,2)
        return head==f.read(4)==b'PAR1'

def fetch(url,dest,digest=None):
    dest.parent.mkdir(parents=True,exist_ok=True)
    def sha(p):
        with p.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
    stamp=dest.with_name(dest.name+'.ember-sha256.json')
    recorded={}
    try:recorded=json.loads(stamp.read_text(encoding='utf-8'))
    except (ValueError,OSError):pass
    key=hashlib.sha256(url.encode()).hexdigest()
    if not isinstance(recorded,dict):recorded={}
    if not digest and dest.is_file() and dest.stat().st_size and not recorded:
        if dest.suffix!='.parquet' or parquet_ok(dest):
            recorded={'key':key,'hash':sha(dest)}
            atomic(stamp,recorded)
            event('legacy_cache_baseline',file=str(dest),external_hash_verified=False)
    expected=digest or (recorded.get('hash') if recorded.get('key')==key else None)
    if dest.is_file() and dest.stat().st_size>0 and expected and sha(dest)==expected:
        event('download_reused',file=str(dest),bytes=dest.stat().st_size,source=url,reason='existing_integrity_match' if digest else 'local_cache_hash_match');return dest
    tmp=dest.with_name(dest.name+'.part')
    meta=tmp.with_name(tmp.name+'.json')
    for attempt in range(4):
        check_cancel()
        try:
            prior=json.loads(meta.read_text(encoding='utf-8'))
        except (OSError,ValueError):prior={}
        offset=tmp.stat().st_size if tmp.exists() and isinstance(prior,dict) and prior.get('url_key')==key and prior.get('digest')==digest and (prior.get('validator') or digest) else 0
        headers={'User-Agent':'EmberVideo-Setup','Accept-Encoding':'identity'}
        if offset:
            headers['Range']='bytes='+str(offset)+'-'
            if prior.get('validator'):headers['If-Range']=prior['validator']
        try:
            with urllib.request.urlopen(urllib.request.Request(url,headers=headers),timeout=120) as src:
                partial=src.status==206
                cr=re.fullmatch(r'bytes (\d+)-(\d+)/(\d+)',src.headers.get('Content-Range',''))
                if partial and (not cr or int(cr[1])!=offset):raise IOError('Invalid Content-Range')
                if not partial:offset=0
                validator=src.headers.get('ETag') or src.headers.get('Last-Modified')
                total=int(cr[3]) if partial else int(src.headers.get('Content-Length') or 0)
                require_space(dest.parent,max(0,total-offset)+512*1024**2)
                event('download_started',file=str(dest),source=url,expected_bytes=total,resume_offset=offset,sha256_expected=digest)
                atomic(meta,dict(url_key=key,digest=digest,validator=validator))
                done=offset;last=time.monotonic()
                print('EMBER_OPERATION: '+('Resuming ' if offset else 'Downloading ')+dest.name,flush=True)
                with tmp.open('ab' if offset else 'wb') as out:
                    while True:
                        check_cancel();chunk=src.read(1024*1024)
                        if not chunk:break
                        out.write(chunk);done+=len(chunk)
                        if time.monotonic()-last>=5:
                            print(f'EMBER_DOWNLOAD: {done}|{total}',flush=True)
                            checkpoint('downloading',file=str(dest),bytes=done,total=total);last=time.monotonic()
                    out.flush();os.fsync(out.fileno())
                if total and done!=total:raise IOError('Incomplete download')
            if dest.suffix=='.parquet' and not parquet_ok(tmp):
                tmp.unlink(missing_ok=True);raise ValueError('Incomplete parquet')
            actual_hash=sha(tmp) if digest else None
            if digest and actual_hash!=digest:
                event('download_integrity_mismatch',source=url,file=str(dest),staged_path=str(tmp),
                      expected=digest,actual=actual_hash,expected_bytes=total,actual_bytes=done)
                tmp.unlink(missing_ok=True);meta.unlink(missing_ok=True)
                raise ValueError('Hash mismatch: '+dest.name)
            os.replace(tmp,dest);meta.unlink(missing_ok=True)
            if not digest:atomic(stamp,{'key':key,'hash':sha(dest)})
            event('download_completed',file=str(dest),bytes=done,bytes_downloaded=done-offset,hash_verified=bool(digest),source=url)
            print('EMBER_TRANSFER: 1|1|closed',flush=True);return dest
        except InterruptedError:raise
        except Exception as exc:
            if getattr(exc,'code',None)==416:
                if digest and tmp.exists() and sha(tmp)==digest:
                    os.replace(tmp,dest);meta.unlink(missing_ok=True);return dest
                tmp.unlink(missing_ok=True);meta.unlink(missing_ok=True)
            if attempt==3:raise
            event('download_retry',file=str(dest),source=url,attempt=attempt+1,error_type=type(exc).__name__,error=str(exc))
            print('Download retry: '+str(exc),flush=True);time.sleep(2**attempt)
def snapshot(py,repo,revision=None,dest=None,cache=None,patterns=None):
    require_space(ROOT)
    opts={'repo_id':repo}
    if LOW_RESOURCE:opts['max_workers']=1
    if revision:opts['revision']=revision
    if dest:opts['local_dir']=str(dest)
    if cache:opts['cache_dir']=str(cache)
    if patterns:opts['allow_patterns']=patterns
    run(py,'-c','import json,sys;from huggingface_hub import snapshot_download;snapshot_download(**json.loads(sys.argv[1]))',json.dumps(opts))
def provision_pinned_snapshot(py,name,inventory):
    from urllib.parse import quote
    spec=cs.snapshot_spec(name)
    root=cs.snapshot_root(spec)
    metadata=cs.snapshot_metadata(name,inventory)
    # The previous failed capture may have left healthy downloads in the cache.
    # No download is needed if all pinned files already match.
    bad=cs.pinned_snapshot_issues(name,inventory)
    if not bad:
        event('snapshot_reused',component=name,revision=spec['revision'])
        return
    # Force only missing/corrupt paths rather than fetching the whole repository again.
    for key in bad:
        relative=(ROOT/key).relative_to(root).as_posix()
        if relative not in metadata:raise ValueError('Unrecognized snapshot repair file')
        path=root/relative
        cs.owned_parent(path)
        if path.is_junction() or (path.is_dir() and not path.is_symlink()):
            raise ValueError('Unexpected directory at model file: '+str(path))
        expected,size,git_blob=metadata[relative]
        # Download to an independent, owned regular file, never through the old link.
        # Existing external targets and shared HF blobs are not modified.
        staged=RUN_DIR/'snapshot-staging'/name/relative
        cs.owned_parent(staged)
        url='https://huggingface.co/'+spec['repo']+'/resolve/'+spec['revision']+'/'+quote(relative,safe='/')
        fetch(url,staged,None if git_blob else expected)
        if staged.stat().st_size!=size or inventory.read_hash(staged,git_blob,size)!=expected:
            raise ValueError('Staged pinned model content mismatch: '+relative)
        path.parent.mkdir(parents=True,exist_ok=True)
        journal.save(path,move=True,allow_file_link=True)
        os.replace(staged,path)
        event('snapshot_file_repaired',component=name,path=str(path),bytes=size)
    if cs.pinned_snapshot_issues(name,inventory):raise ValueError('Pinned model repair did not verify')

def core():
    py=env(ROOT/'.venv')
    pins=[x for x in (ROOT/'requirements.txt').read_text(encoding='utf-8-sig').splitlines() if x.strip() and not x.startswith('#')]
    copied=reuse_packages(py,pins)
    missing=missing_pins(py,pins)
    # Dependencies are not pinned here, so pip must complete them even if every pin was copied.
    if missing or copied:
        pip(py,'-r',ROOT/'requirements.txt')
    else:print('Reusing core packages',flush=True)
    for name in ('voice','ember-video','services','setup'):(TOOLS/name).mkdir(parents=True,exist_ok=True)
    config=TOOLS/'services/runtime.json'
    if not config.exists() and not (TOOLS/'services/host.json').exists():config.write_text('{"public_url":"http://127.0.0.1:8893"}\n',encoding='utf-8')
def base_audio(cuda,models):
    py=env(VOICE/'venv')
    suffix='+cu124' if cuda else '+cpu'
    reuse_packages(py,['torch==2.6.0'+suffix,'torchaudio==2.6.0'+suffix])
    if missing_pins(py,['torch==2.6.0'+suffix,'torchaudio==2.6.0'+suffix]):
        require_space(ROOT,(12 if cuda else 3)*1024**3)
        pip(py,'torch==2.6.0'+suffix,'torchaudio==2.6.0'+suffix,'--index-url','https://download.pytorch.org/whl/'+('cu124' if cuda else 'cpu'))
    locks(py,'voice',('torch','torchaudio')+(() if 'chatterbox' in models else ('chatterbox-tts',)))
    requirements=[x.strip() for x in (ROOT/'ember_video/requirements-video.txt').read_text(encoding='utf-8-sig').splitlines() if x.strip() and not x.lstrip().startswith('#')]
    pending=missing_pins(py,requirements)
    if pending:pip(py,'--no-deps',*pending)
    return py
def inseparable(models):
    """Chatterbox is the Hebrew voice engine, and natural Hebrew reading needs these models. They are one part."""
    return {'he-pronunciation'} if 'chatterbox' in models else set()
def hebrew_pronunciation():
    fetch('https://huggingface.co/thewh1teagle/phonikud-onnx/resolve/b806189fe1fc0085b1012b7560ffb5e8ecfd72a2/phonikud-1.0.int8.onnx',MODELS/'phonikud-1.0.int8.onnx','113afb58d3140502aa1e7691cdc6b240b56cf97e5852fc870e1a7fb5a400dd62')
    fetch('https://github.com/thewh1teagle/dicta-onnx/releases/download/model-files-v1.0/dicta-1.0.int8.onnx',MODELS/'dicta-1.0.int8.onnx')
    # Dicta's tokenizer, CC-BY-4.0. The voice service is offline and cannot fetch it on first use.
    fetch('https://huggingface.co/dicta-il/dictabert-large-char-menaked/resolve/4dfc20b94565d7868e1c8c00bf039d38c071a062/tokenizer.json',MODELS/'dictabert-large-char-menaked/tokenizer.json','8e62e3b46c924e14fc32c749ef8944c311411ce9c4dc01c5b606953a169140ba')
def russian_stress(py):
    # RUAccent downloads these on first use, which the offline voice service cannot do.
    patterns=['nn/nn_accent/*','nn/nn_stress_usage_predictor/*','nn/nn_yo_homograph_resolver/*','nn/nn_omograph/turbo3.1/*','dictionary/*']
    if not cs.OWN_FILES:snapshot(py,'ruaccent/accentuator',cs.RU_STRESS_REVISION,MODELS/'ruaccent',patterns=patterns)
    # The package loads this code and its dictionaries from its own folder.
    snapshot(py,'ruaccent/accentuator',cs.RU_STRESS_REVISION,cs.RU_STRESS_PROGRAM.parent,patterns=['koziev/*'])
prepared_voice=set()

def voice_engine(py,name,inventory=None):
    base=VOICE/'venv/Lib/site-packages'
    paths={'espeech':[base],'cosyvoice':[VOICE/'espeech-venv/Lib/site-packages',base],
           'qwen':[base],'enhance':[VOICE/'espeech-venv/Lib/site-packages',base,VOICE/'resemble-runtime']}
    if name in ('cosyvoice','enhance') and 'espeech' not in prepared_voice:
        overlay=env(VOICE/'espeech-venv');link(overlay,[base]);locks(overlay,'espeech')
        prepared_voice.add('espeech')
    exe=env(VOICE/(name+'-venv'));link(exe,paths[name]);locks(exe,name)
    if name=='enhance':
        ensure_enhance_runtime(py,inventory)
        prepared_voice.add(name)
        return
    if name!='cosyvoice':
        if not cs.OWN_FILES:run(py,ROOT/('ember_video/install_'+name+'.py'))
        prepared_voice.add(name)
        return
    folder=VOICE/'cosyvoice-source'
    if not folder.exists():run('git','clone','--no-checkout','https://github.com/QwenAudio/CosyVoice.git',folder)
    run('git','-C',folder,'checkout','--detach','074ca6dc9e80a2f424f1f74b48bdd7d3fea531cc')
    run('git','-C',folder,'submodule','update','--init','--recursive')
    if not cs.OWN_FILES:snapshot(py,'FunAudioLLM/Fun-CosyVoice3-0.5B-2512','29e01c4e8d000f4bcd70751be16fa94bf3d85a18',MODELS/'Fun-CosyVoice3-0.5B-2512')
def ensure_enhance_runtime(py,inventory):
    marker=cs.ENHANCE_RUNTIME/'source-revision'
    from ember_video.install_enhance import SOURCE
    runtime_missing=not marker.is_file() or marker.read_text(encoding='ascii')!=SOURCE
    runtime_missing=runtime_missing or not (cs.ENHANCE_RUNTIME/'resemble_enhance/enhancer/inference.py').is_file()
    if runtime_missing or any('/resemble-runtime/' in item for item in inventory.damage.get('voice-enhance',[])):
        run(py,'-c','from ember_video.install_enhance import install_runtime; install_runtime()')

def dubbing(py):
    exe=env(VOICE/'dubbing-venv');link(exe,[VOICE/'venv/Lib/site-packages']);locks(exe,'dubbing')
    if not cs.OWN_FILES:run(py,ROOT/'scripts/install_dubbing.py')
def vulkan_release():
    # Publisher digest obtained from GitHub expanded-assets for master-1025-8ee08e3.
    # No release API or mutable latest selection is needed during installation.
    local=LOCKS/'vulkan-image-manifest.json'
    return json.loads(local.read_text(encoding='utf-8-sig'))

def image(compute):
    runtime=TOOLS/'t2i';runtime.mkdir(parents=True,exist_ok=True)
    entries=json.loads((LOCKS/'text-image-manifest.json').read_text(encoding='utf-8-sig'))
    if compute!='cuda':entries=vulkan_release()+[e for e in entries if e['kind']=='model']
    for entry in entries:
        if entry['kind']=='runtime':
            archive=fetch(entry['url'],runtime/'downloads'/entry['name'],entry['sha256'])
            target=runtime/('bin-cuda' if compute=='cuda' else 'bin-vulkan');target.mkdir(exist_ok=True)
            with zipfile.ZipFile(archive) as z:
                for info in z.infolist():
                    if not (target/info.filename).resolve().is_relative_to(target.resolve()):raise ValueError('Unsafe archive')
                for info in z.infolist():
                    if info.is_dir():continue
                    dest=target/info.filename
                    dest.parent.mkdir(parents=True,exist_ok=True)
                    with z.open(info) as source:
                        expected=hashlib.file_digest(source,'sha256').hexdigest()
                    if dest.is_file() and cs.digest(dest)==expected:continue
                    partial=dest.with_name(dest.name+'.part')
                    with z.open(info) as source,partial.open('wb') as out:shutil.copyfileobj(source,out)
                    if cs.digest(partial)!=expected:raise ValueError('Runtime integrity mismatch')
                    os.replace(partial,dest)
                    event('runtime_file_updated',file=str(dest),sha256=expected)
        else:fetch(entry['url'],runtime/entry['name'],entry['sha256'])
    binary_dir=runtime/('bin-cuda' if compute=='cuda' else 'bin-vulkan')
    exe=binary_dir/'sd-cli.exe'
    nested=[f for f in binary_dir.rglob('sd-cli.exe') if f!=exe]
    if not exe.exists() or nested:
        candidates=nested
        if not candidates:raise FileNotFoundError('sd-cli.exe')
        for f in candidates[0].parent.iterdir():
            if f.is_file() and (not (binary_dir/f.name).exists() or cs.digest(f)!=cs.digest(binary_dir/f.name)):shutil.copy2(f,binary_dir/f.name)
    (runtime/'installed.json').write_text(json.dumps({'executable':str(exe),'release':'master-1025-8ee08e3','backend':'cuda' if compute=='cuda' else 'vulkan','validated':False},indent=2),encoding='utf-8')
def visual_module():
    # Focused repair runs the code of this installer, not the one of the older installation.
    import importlib.util
    spec=importlib.util.spec_from_file_location('visual_download',Path(__file__).absolute().parents[1]/'ember_video/visual_download.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module

def visual_receipt(name):
    """True while the files setup recorded are still where they were."""
    vd=visual_module();data=cs.read(cs.VISUAL/(name+'.json'));model=cs.VISUAL_MODELS[name]
    try:folder,program=Path(data['folder']),Path(data['program'])
    except (KeyError,TypeError):return False
    return program.is_file() and all(vd.present(folder/f['path'],f) for f in vd.catalog()['models'][model]['files'])

def visual(name):
    """Same pinned downloader and catalog as the Download button in Ember. Matching files on this computer are reused."""
    vd=visual_module();last=[0.0,'']
    chosen=cs.read(TOOLS/'ember-video/visual-engines.json').get('folder');common=cs.read(VOICE/'library-paths.json').get('engines')
    def progress(file,done,total):
        if file!=last[1]:print('EMBER_OPERATION: Downloading '+file,flush=True);last[1]=file
        if time.monotonic()-last[0]>=5:print(f'EMBER_DOWNLOAD: {done}|{total}',flush=True);last[0]=time.monotonic()
    print('EMBER_OPERATION: Checking files that are already on this computer',flush=True)
    folder,program=vd.install(cs.VISUAL_MODELS[name],cs.VISUAL,vd.search_roots(chosen,common),progress,check_cancel)
    print('EMBER_TRANSFER: 1|1|closed',flush=True)
    atomic(cs.VISUAL/(name+'.json'),dict(model=cs.VISUAL_MODELS[name],folder=str(folder),program=str(program)))
    event('visual_model_ready',component=name,folder=str(folder))

def selection(value,options):
    result=set(x for x in options if x not in NAMED_ONLY) if value=='all' else set([] if value in ('none','core','') else value.split(','))
    if not result<=set(options):raise ValueError('Unknown options: '+str(result-set(options)))
    return result

def cuda_present():
    candidates=[shutil.which('nvidia-smi.exe'),str(Path(os.environ.get('WINDIR',r'C:\Windows'))/'System32/nvidia-smi.exe'),str(Path(os.environ.get('ProgramFiles',r'C:\Program Files'))/'NVIDIA Corporation/NVSMI/nvidia-smi.exe')]
    for exe in candidates:
        if not exe or not Path(exe).is_file():continue
        try:
            probe=subprocess.run([exe,'--query-gpu=driver_version,compute_cap','--format=csv,noheader,nounits'],capture_output=True,text=True,timeout=8,check=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            for row in probe.stdout.splitlines():
                driver,cap=(x.strip() for x in row.split(','))
                if tuple(map(int,driver.split('.')))>=(551,61) and 5<=float(cap)<10:return True
        except (OSError,ValueError,subprocess.SubprocessError):continue
    return False

def effective_compute(requested):
    # Fail closed even when online_setup.py is invoked directly, without Setup.ps1.
    try:
        inv=json.loads(((RUN_DIR if FOCUSED else STATE)/'hardware-inventory.json').read_text(encoding='utf-8-sig'))
        supported=set(inv.get('available_profiles',['cpu']))
        if 'cuda' in supported and (not inv.get('cuda_candidates') or not cuda_present()):supported.discard('cuda')
        if requested in supported:return requested
        fallback=inv.get('profile','cpu')
        if fallback in supported:return fallback
    except (OSError,ValueError,TypeError):pass
    return 'cpu'

def main():
    global RUN_DIR, LOW_RESOURCE, VERBOSE_PIP, VERSION, WORK_TEMP, DIRECT_SUMMARY
    p=argparse.ArgumentParser()
    p.add_argument('--media-tools',action='store_true')
    p.add_argument('--focused',action='store_true')
    p.add_argument('--include-core',action='store_true')
    p.add_argument('--repair',default='',help='Comma-separated installation stage IDs to reconcile explicitly')
    p.add_argument('--components',default='all');p.add_argument('--compute',choices=['cuda','amd','intel','generic','cpu'],default='cpu')
    p.add_argument('--models',default='all');p.add_argument('--packs',default='all');p.add_argument('--package-only',action='store_true')
    p.add_argument('--resource-mode',choices=['standard','low'],default='standard')
    p.add_argument('--verbose-pip',action='store_true')
    p.add_argument('--run-dir',type=Path)
    p.add_argument('--model-files',choices=['download','own'],default='download',help='own: install engine programs without voice and speech model files')
    a=p.parse_args()
    LOW_RESOURCE=a.resource_mode=='low'
    cs.OWN_FILES=a.model_files=='own'
    own=cs.OWN_FILES
    VERBOSE_PIP=a.verbose_pip
    VERSION=((ROOT/'VERSION').read_text(encoding='utf-8-sig').strip() if (ROOT/'VERSION').exists() else 'none')
    if FOCUSED and (VERSION=='none' or not (ROOT/'ember_video/manage.py').is_file()):
        p.error('Repair requires the existing Ember Video application directory')
    stamp=datetime.datetime.now().strftime('%Y-%m-%d_%H-%M-%S')+'_'+str(os.getpid())
    RUN_DIR=a.run_dir or STATE/'runs'/stamp
    DIRECT_SUMMARY=not os.environ.get('EMBER_SETUP_RUN_DIR')
    RUN_DIR.mkdir(parents=True,exist_ok=True)
    (RUN_DIR/'pip-detail.log').touch(exist_ok=True)
    if LOW_RESOURCE:
        require_space(ROOT,2*1024**3)
        WORK_TEMP=RUN_DIR/'tmp'
        WORK_TEMP.mkdir(exist_ok=True)
        os.environ.update(TEMP=str(WORK_TEMP),TMP=str(WORK_TEMP),HF_HUB_DISABLE_XET='1',EMBER_SETUP_LOW_RESOURCE='1')
        event('resource_policy',available_ram=memory_available(),free_disk=shutil.disk_usage(ROOT).free,io_latency='unavailable',staging=str(WORK_TEMP))
    try:
        selected=selection(a.components,OPTIONS)
        models=selection(a.models,MODEL_OPTIONS)
        packs=selection(a.packs,PACK_OPTIONS)
    except ValueError as exc:p.error(str(exc))
    requested_compute=a.compute
    actual_compute=(a.compute if FOCUSED and not (selected or models-{'he-pronunciation'}) else effective_compute(a.compute))
    if a.package_only:
        try:inventory=json.loads((STATE/'hardware-inventory.json').read_text(encoding='utf-8-sig'))
        except (OSError,ValueError):p.error('VM test requires fresh hardware inventory')
        if inventory.get('virtual_machine') is not True:p.error('Package-only test requires a detected virtual machine')
        print('VM PACKAGE-ONLY: '+a.compute+'; actual hardware '+actual_compute+'; no GPU runtime validation',flush=True)
        os.environ.update(CUDA_VISIBLE_DEVICES='-1',HIP_VISIBLE_DEVICES='-1')
    else:a.compute=actual_compute
    if requested_compute!=a.compute:print('EMBER_HARDWARE_FALLBACK: '+requested_compute+' -> '+a.compute,flush=True)
    requested=sorted(selected);omitted={}
    if a.compute!='cuda':
        for item in ('video','training'):
            if item in selected:selected.remove(item);omitted[item]='CUDA-only engine: no compatible NVIDIA adapter detected'
        for item in ('ltx','qwen-image','wan-video'):
            if item not in models:continue
            if FOCUSED or item!='ltx':omitted[item]='CUDA required'
            models.discard(item)
    if a.compute=='cpu':
        if 'image' in selected:selected.remove('image');omitted['image']='CPU profile: external AI image provider remains available'
        if FOCUSED and 'zimage' in models:omitted['zimage']='GPU required'
        models.discard('zimage')
    if FOCUSED:
        for component,reason in omitted.items():print('EMBER_FAILURE: '+component+' / '+reason,flush=True)
        if 'image' in selected and not models&IMAGE_MODELS:models.add('zimage')
        if 'video' in selected and not models&VIDEO_MODELS:models.add('ltx')
        if 'dubbing' in selected:models.add('whisper')
        if models-{'zimage','he-pronunciation'}-NAMED_ONLY or 'training' in selected:selected.add('audio')
    else:
        if 'training' in selected:selected.add('audio')
        if 'audio' not in selected:models-=set(('chatterbox','espeech','qwen','cosyvoice','enhance','he-pronunciation'))
        if 'dubbing' not in selected:models-=set(('hebrew-turbo','hebrew-full'))
        if 'dubbing' in selected:models.add('whisper')
        if 'image' not in selected:models-=IMAGE_MODELS
        if 'video' not in selected:models-=VIDEO_MODELS
    models|=inseparable(models)
    if 'image' in selected and not models&IMAGE_MODELS:print('Local image weights not selected; existing weights preserved.',flush=True)
    if 'video' in selected and not models&VIDEO_MODELS:print('Local video weights not selected; existing weights preserved.',flush=True)
    if not FOCUSED:data_home.attach(ROOT,event)
    for key,path in {'HF_HOME':MODELS,'TORCH_HOME':TOOLS/'cache/torch','XDG_CACHE_HOME':TOOLS/'cache','EMBER_VOICE_HOME':VOICE,'EMBER_VIDEO_HOME':TOOLS/'ember-video'}.items():
        if not FOCUSED:path.mkdir(parents=True,exist_ok=True)
        os.environ[key]=str(path)
    for key in ('PIP_NO_CACHE_DIR','PIP_LOG','PIP_VERBOSE','PIP_TARGET','PIP_PREFIX','PIP_USER'):
        os.environ.pop(key,None)
    threads='1' if LOW_RESOURCE else '2'
    os.environ.pop('PYTHONPATH',None)
    os.environ.pop('PYTHONHOME',None)
    os.environ.update(PIP_CACHE_DIR=str(pip_cache()),PYTHONUTF8='1',PYTHONNOUSERSITE='1',
                      MAX_JOBS=threads,CMAKE_BUILD_PARALLEL_LEVEL=threads,OMP_NUM_THREADS=threads,MKL_NUM_THREADS=threads)
    suffix='+cu124' if a.compute=='cuda' else '+cpu'
    metadata=RUN_DIR if FOCUSED else STATE
    constraints=metadata/'compute-constraints.txt';constraints.parent.mkdir(parents=True,exist_ok=True)
    if not FOCUSED:journal.save(constraints)
    constraints.write_text('torch==2.6.0'+suffix+'\ntorchaudio==2.6.0'+suffix+'\ntorchvision==0.21.0'+suffix+'\n',encoding='utf-8')
    os.environ['PIP_CONSTRAINT']=constraints.resolve().as_uri()  # pip splits multi-value env options on whitespace; file URI encodes it
    os.environ['PIP_EXTRA_INDEX_URL']='https://download.pytorch.org/whl/'+('cu124' if a.compute=='cuda' else 'cpu')
    if a.compute!='cuda':os.environ.update(CUDA_VISIBLE_DEVICES='-1',HIP_VISIBLE_DEVICES='-1')
    STATE.mkdir(exist_ok=True);receipt=STATE/'online-install.json';completed=[];failed=[]
    if not FOCUSED:journal.save(STATE/'compute.json')
    if not FOCUSED:journal.save(metadata/'component-inventory.json')
    atomic(metadata/'compute.json',{'profile':actual_compute if a.package_only else a.compute,'package_profile':a.compute,'package_only':a.package_only,'requested_profile':requested_compute,'voice_backend':'cuda' if a.compute=='cuda' and not a.package_only else 'cpu','image_backend':'external' if a.package_only else ('cuda' if a.compute=='cuda' else ('vulkan' if a.compute in ('amd','intel','generic') else 'external')),'unsupported':omitted,'driver_action':'none','acceleration_verified':False})
    from setup_media_packs import inherit_access,install_music,install_voice,voice_entries
    plan=[]
    def add(name,fn,optional=False):plan.append((name,fn,optional))
    py=VOICE/'venv/Scripts/python.exe'
    if str(ROOT) not in sys.path:
        sys.path.insert(0,str(ROOT))
    if not FOCUSED or a.include_core:add('core',core)
    elif a.media_tools:
        media_pins=[line for line in (ROOT/'requirements.txt').read_text().splitlines()
                  if line.startswith(('imageio-ffmpeg==','yt-dlp=='))]
        def media_tools():
            exe=env(ROOT/'.venv')
            pins=media_pins
            if len(pins)!=2:raise ValueError('Missing bundled tool pins')
            pending=missing_pins(exe,pins)
            if pending:pip(exe,*pending)
            if missing_pins(exe,pins):raise ValueError('Media tools verification failed')
        add('media-tools',media_tools)
    if selected&{'audio','dubbing'} or models&{'ltx','whisper'}:
        add('shared-audio',lambda:base_audio(a.compute=='cuda',models))
    if 'chatterbox' in models and not own:add('model-chatterbox',lambda:provision_pinned_snapshot(py,'model-chatterbox',inventory),True)
    if 'he-pronunciation' in models and not own:add('model-he-pronunciation',hebrew_pronunciation,True)
    if models & {'chatterbox','espeech'}:add('model-ru-stress',lambda:russian_stress(py),True)
    if FOCUSED and models & {'cosyvoice','enhance'} and 'espeech' not in models:
        def overlay_runtime():
            exe=env(VOICE/'espeech-venv')
            link(exe,[VOICE/'venv/Lib/site-packages'])
            locks(exe,'espeech')
        add('espeech-runtime',overlay_runtime)
    for name in ('espeech','qwen','cosyvoice','enhance'):
        if name in models:add('voice-'+name,lambda name=name:voice_engine(py,name,inventory),True)
    if 'whisper' in models and not own:add('model-whisper',lambda:provision_pinned_snapshot(py,'model-whisper',inventory),True)
    if 'dubbing' in selected:
        add('dubbing',lambda:dubbing(py),True)
    if 'hebrew-turbo' in models and not own:add('model-hebrew-turbo',lambda:run(py,ROOT/'scripts/install_hebrew_asr.py'),True)
    if 'hebrew-full' in models and not own:add('model-hebrew-full',lambda:run(py,ROOT/'scripts/install_hebrew_asr.py','--full'),True)
    if 'zimage' in models:add('image',lambda:image(a.compute),True)
    if 'ltx' in models:add('video',lambda:run(py,ROOT/'ember_video/install_image_video.py'),True)
    for name in ('qwen-image','wan-video'):
        if name in models:add('visual-'+name,lambda name='visual-'+name:visual(name),True)
    if 'training' in selected:
        print('Training is part of compatible installed voice engines; no separate model installer.',flush=True)
    if 'music' in packs:add('pack-music',lambda:install_music(ROOT),True)
    if 'sounds' in packs:add('pack-sounds',lambda:None,True) # licensed files extracted by native setup
    want_refs=any(x.startswith('voices-') for x in packs)
    references=list(voice_entries(ROOT,packs)) if want_refs else []
    for entry in json.loads((ROOT/'assets/local_voices/manifest.json').read_text(encoding='utf-8')) if want_refs else []:
        if 'voices-'+entry.get('language','') in packs and entry not in references:
            event('reference_skipped',reason='no_approved_reconstruction_source',language=entry.get('language'))
    for entry in references:
        add('voice-ref-'+entry['id'],lambda entry=entry:install_voice(ROOT,entry,fetch,pip,run,env),True)
    ledger=STATE/'installed-items.json'
    previous=cs.read(ledger)
    if ledger.exists() and not previous and ledger.read_text(encoding='utf-8-sig').strip()!='{}':
        raise ValueError('Unreadable component ledger preserved: '+str(ledger))
    old=cs.read(receipt)
    interrupted=old.get('current_stage') if old.get('status') in ('installing','interrupted') else None
    if interrupted:
        event('resume_detected',previous_attempt=old.get('attempt'),component=interrupted)
    attempt=dict(attempt=RUN_DIR.name,version=VERSION,resource_mode=a.resource_mode,
                 started=utc(),staging=str(WORK_TEMP or RUN_DIR),previous_attempt=old.get('attempt'))
    atomic(RUN_DIR/'provisioning.json',dict(attempt,status='scanning'))
    inventory=cs.Inventory(a.compute,models,event,check_cancel)
    inventory.focused=FOCUSED
    failures={}
    attempt.update(failure_stages=failures,focused=FOCUSED)
    forced=set(filter(None,a.repair.split(',')))
    unknown=forced-{n for n,_,_ in plan}
    if unknown:raise ValueError('Unselected repair stages: '+str(sorted(unknown)))
    def observed(name):
        return any(p.exists() for p in cs.envs(name)+cs.resources(name,a.compute))
    def ready(name):
        if name=='media-tools':
            exe=ROOT/'.venv/Scripts/python.exe'
            return exe.is_file() and len(media_pins)==2 and not missing_pins(exe,media_pins)
        if name=='espeech-runtime' and name not in previous:
            base=previous.get('voice-espeech',{})
            if base.get('files') and base.get('recipe')==cs.recipe('voice-espeech',a.compute,models):
                prefix='.tools/voice/espeech-venv/'
                record=dict(base,files={k:v for k,v in base['files'].items() if k.startswith(prefix)},
                            recipe=cs.recipe(name,a.compute,models))
                return inventory.ready(name,record)
        if name in cs.VISUAL_MODELS and not visual_receipt(name):return False
        if name.startswith('voice-ref-'):
            for entry in references:
                if name=='voice-ref-'+entry['id']:
                    path=ROOT/'assets/local_voices'/entry['file']
                    cs.owned_parent(path)
                    try:
                        actual=inventory.hash(path) if not path.is_symlink() and not path.is_junction() and path.is_file() else None
                    except OSError as exc:
                        event('reference_unreadable',component=name,path=str(path),error=str(exc))
                        actual=None
                    event('reference_integrity',component=name,expected=entry['sha256'],actual=actual,valid=actual==entry['sha256'])
                    return actual==entry['sha256']
        return inventory.ready(name,previous.get(name))
    print('EMBER_OPERATION: Scanning existing installation and reconciling missing items',flush=True)
    event('installation_identity',version=((ROOT/'VERSION').read_text(encoding='utf-8-sig').strip() if (ROOT/'VERSION').exists() else 'none'),python=sys.version,executable=sys.executable,previous_status=old.get('status'),previous_omissions=old.get('unsupported',{}))
    event('reconcile_plan',requested=requested,components=sorted(selected),models=sorted(models),packs=sorted(packs),
          skipped=sorted((set(OPTIONS)-selected)|(set(MODEL_OPTIONS)-models)|(set(PACK_OPTIONS)-packs)),
          exclusions=omitted,previous_failures=old.get('failed',[]),reason='explicit_selection_and_hardware')
    inventory_rows={}
    outcomes={}
    print('EMBER_STAGE:stage_inventory',flush=True)
    for scan_index,(name,_,_) in enumerate(plan):
        check_cancel()
        print('EMBER_COUNT: inventory|'+str(scan_index)+'|'+str(len(plan))+'|0',flush=True)
        print('EMBER_SCAN: '+name+'|'+str(inventory.checked_files)+'|'+str(inventory.checked_bytes),flush=True)
        event('inventory_started',component=name,completed=scan_index,total=len(plan))
        scan_started=time.monotonic()
        initial_hash_bytes=inventory.checked_bytes
        initial_repeats=inventory.repeated_checks
        try:
            reconciled=previous.get(name,{}).get('focused_repair')==old.get('attempt','legacy')
            retry_failed=not FOCUSED and name in old.get('failed',[])
            content_only=name in cs.PINNED_MODELS or name.startswith('voice-ref-')
            existing=ready(name) and name not in forced and (content_only or reconciled or not (retry_failed or name==interrupted))
        except InterruptedError:raise
        except (OSError,ValueError) as exc:
            event('inventory_unavailable',component=name,error=str(exc))
            existing=False
        event('component_preflight_metrics',component=name,elapsed_seconds=time.monotonic()-scan_started,
              bytes_hashed=inventory.checked_bytes-initial_hash_bytes,
              repeated_checks=inventory.repeated_checks-initial_repeats)
        previous_failed=name in old.get('failed',[]) if isinstance(old,dict) else False
        status='installed' if existing else 'failed' if previous_failed else 'update' if observed(name) else 'missing'
        inventory_rows[name]={'status':status,'previous_receipt':name in previous}
        print('Inventory: '+name+' | '+status,flush=True)
        event('component_detected',component=name,status=status,previous_receipt=name in previous,decision='reuse' if existing else 'reconcile',reason='explicit_repair' if name in forced else 'verified_hashes' if existing else 'previous_failure' if previous_failed else 'files_present_compatibility_unverified' if observed(name) else 'missing_files')
    print('EMBER_COUNT: inventory|'+str(len(plan))+'|'+str(len(plan))+'|0',flush=True)
    atomic(RUN_DIR/'update-plan.json',dict(schema=1,from_version=os.environ.get('EMBER_PREVIOUS_VERSION') or old.get('version','unknown'),
           target_version=os.environ.get('EMBER_INSTALLER_VERSION',VERSION),items=inventory_rows,
           policy='compare_current_target_recipes_and_content',skip_intermediate_releases=True))
    atomic(metadata/'component-inventory.json',{'timestamp':utc(),'items':inventory_rows,'selected':sorted(selected),'models':sorted(models),'packs':sorted(packs),'compute':a.compute})
    def category(name):
        if name=='core':return 'system'
        if name=='shared-audio':return 'audio_dependencies'
        if name.startswith('voice-ref-'):return 'voices'
        if name.startswith('voice-') or name in ('model-chatterbox','model-he-pronunciation','model-ru-stress'):return 'audio_models'
        if name.startswith('model-') or name=='dubbing':return 'speech_recognition'
        if name in ('image','video') or name in cs.VISUAL_MODELS:return 'image_video'
        if name.startswith('pack-'):return 'media'
        return 'system'
    total=len(plan)
    def category_count(name):
        cat=category(name)
        names={n for n,_,_ in plan if category(n)==cat}
        print('EMBER_CATEGORY: '+cat+'|'+str(len(names.intersection(completed)))+'|'+str(len(names))+'|'+str(len(names.intersection(failed))),flush=True)
    def count():print('EMBER_COUNT: components|'+str(len(completed))+'|'+str(total)+'|'+str(len(failed)),flush=True)
    def persist(status,current=None,error=None):
        atomic(metadata/'component-inventory.json',dict(timestamp=utc(),items=inventory_rows,selected=sorted(selected),models=sorted(models),packs=sorted(packs),compute=a.compute))
        if status!='installing':
            packages()
            try:
                if not FOCUSED:event('environment_summary',packages=json.loads((STATE/'installed-packages.json').read_text(encoding='utf-8'))['environments'])
            except (OSError,ValueError,KeyError):pass
            event('final_summary',status=status,outcomes=outcomes,completed=completed,failed=failed,skipped=omitted)
        result={'installed':'complete_success','installed_with_omissions':'success_with_optional_omissions',
                'failed':'required_component_failure','interrupted':'interrupted'}.get(status,'running')
        atomic(RUN_DIR/'provisioning.json',dict(attempt,status=status,result=result,current_stage=current,
               completed=completed,failed=failed,outcomes=outcomes,runtime_verified=False,
               error=clean(error),timestamp=utc()))
        if FOCUSED:return
        atomic(receipt,dict(failure_stages=failures,attempt=RUN_DIR.name,version=VERSION,status=status,result=result,outcomes=outcomes,current_stage=current,completed=completed,failed=failed,requested=requested,models=sorted(models),packs=sorted(packs),components=sorted(selected),compute=a.compute,package_only=a.package_only,actual_compute=actual_compute,unsupported=omitted,total=total,timestamp=utc(),verified=False,error=clean(error)))
    count()
    for name,fn,optional in plan:
        global CURRENT_STAGE
        CURRENT_STAGE=name
        check_cancel()
        print('\n=== '+name+' ===',flush=True);category_count(name);event('stage_started');persist('installing',name);checkpoint('running')
        stage_started=time.monotonic()
        initial_bytes=inventory.checked_bytes
        initial_repeats=inventory.repeated_checks
        initial_scan=inventory.scan_seconds
        mark=len(journal.entries)
        overlay=()
        prior_entry=previous.get(name)
        phase="dependency"
        try:
            reuse=inventory_rows[name]['status']=='installed'
            # Its program part lives inside the shared environment, which may just have been rebuilt.
            if name=='model-ru-stress' and outcomes.get('shared-audio')!='reused':reuse=False
            if name in ('voice-enhance','voice-cosyvoice') and outcomes.get('voice-espeech') in ('failed','blocked'):
                raise RuntimeError('ESpeech dependency failed')
            if reuse:print('Reusing installed item: '+name,flush=True);event('stage_reused',reason='verified_compatible_files')
            else:
                resource_gate()
                event('component_decision',component=name,decision='install_or_repair',initiator='user_selected_component',reason='previous_failure' if name in old.get('failed',[]) else 'compatibility_not_verified')
                overlay=(VOICE/'espeech-venv',) if 'espeech' in prepared_voice and name in ('voice-cosyvoice','voice-enhance') else ()
                phase='model'
                if name=='voice-enhance' and not own:
                    # Finish the independent model repair before touching its environment.
                    repair_started=time.monotonic()
                    try:
                        cs.repair_enhance(fetch,inventory)
                    finally:
                        event('model_repair_metrics',component=name,seconds=time.monotonic()-repair_started)
                asset_only=False
                if name=='voice-enhance' and not own and overlay and name not in forced:
                    target=VOICE/'enhance-venv'
                    exe=target/'Scripts/python.exe'
                    cfg=target/'pyvenv.cfg'
                    link_file=target/'Lib/site-packages/ember_runtime.pth'
                    paths=[VOICE/'espeech-venv/Lib/site-packages',VOICE/'venv/Lib/site-packages',cs.ENHANCE_RUNTIME]
                    owned=target.relative_to(ROOT).as_posix()+'/'
                    pins=installed_pins(exe) if exe.is_file() and cfg.is_file() else {}
                    asset_only=(link_file.is_file() and
                        link_file.read_text(encoding='utf-8').splitlines()==[str(path.resolve()) for path in paths] and
                        all(pins.get(key)==value for key,value in {'omegaconf':'2.3.0','resampy':'0.4.3','tabulate':'0.9.0'}.items()) and
                        not any(key.startswith(owned) for key in inventory.damage.get(name,[])))
                phase='backup'
                if not asset_only:
                    if name in ('voice-enhance','voice-cosyvoice') and not overlay:
                        journal.save(VOICE/'espeech-venv')
                    if name=='media-tools':journal.save(ROOT/'.venv')
                    else:cs.prepare(name,inventory,journal)
                if name.startswith('voice-ref-'):
                    reference=next(x for x in references if 'voice-ref-'+x['id']==name)
                    path=ROOT/'assets/local_voices'/reference['file']
                    # Rename the old managed leaf instead of opening/copying an unreadable file.
                    # The original remains in the rollback journal if reconstruction fails.
                    cs.owned_parent(path)
                    if path.is_junction() or (path.is_dir() and not path.is_symlink()):
                        raise ValueError('Unexpected directory at reference file: '+str(path))
                    if not ready(name):journal.save(path,move=True,allow_file_link=True)
                phase='provision'
                if name=='video':env(TOOLS/'i2v/venv')
                if asset_only:
                    ensure_enhance_runtime(py,inventory)
                    event('environment_preserved',component=name,reason='asset_only_repair')
                else:
                    fn()
                phase='verification'
                if name.startswith('voice-ref-') and not ready(name):raise ValueError('Reference SHA-256 failed')
                if name!='media-tools' and not name.startswith('voice-ref-'):
                    snapshot_record=inventory.capture(name)
                    previous[name]=dict(snapshot_record,compute=a.compute,version=2,timestamp=utc())
                else:previous[name]=dict(version=2,timestamp=utc())
            if reuse and name.startswith('voice-ref-'):
                # Earlier elevated installs left valid recordings closed to the normal user.
                reference=next(x for x in references if 'voice-ref-'+x['id']==name)
                path=ROOT/'assets/local_voices'/reference['file']
                event('reference_access_reset',component=name,path=str(path),success=inherit_access(path))
            if reuse and (name not in previous or name in cs.PINNED_MODELS):
                # Reference evidence is the exact manifest digest, not a directory scan.
                if name.startswith('voice-ref-'):
                    previous[name]=dict(version=2,timestamp=utc())
                else:
                    previous[name]=dict(inventory.capture(name),compute=a.compute,version=2,timestamp=utc())
            if name == 'core':
                from scripts.configure_mcp import configure
                configure(ROOT)
                event('standard_mcp_configured',transport='streamable-http',runtime_verified=False)
            if name in previous and 'files' in previous[name]:
                record=previous[name]
                record['tokens']={k:inventory.tokens[ROOT/k] for k in record['files'] if ROOT/k in inventory.tokens}
                if reuse and name!='pack-sounds':
                    record['recipe']=cs.recipe(name,a.compute,models)
                if FOCUSED:record['focused_repair']=old.get('attempt','legacy')
                else:record.pop('focused_repair',None)
                record['installer']=os.environ.get('EMBER_INSTALLER_VERSION',VERSION)
            if not reuse:
                atomic(ledger,previous)
                journal.commit_component(mark)
            outcomes[name]=('reused' if reuse else 'repaired' if inventory.damage.get(name) or
                            name in old.get('failed',[]) else 'updated' if
                            inventory_rows[name]['status']=='update' else 'installed')
            inventory_rows[name].update(status='installed',outcome=outcomes[name])
            event('component_result',component=name,outcome=outcomes[name])

            if name in ('voice-espeech','espeech-runtime') or name in ('voice-cosyvoice','voice-enhance') and not reuse:prepared_voice.add('espeech')
            completed.append(name);event('stage_completed');persist('installing');count();category_count(name)
        except BaseException as exc:
            if phase in ('backup','provision','verification','model'):
                if prior_entry is None:previous.pop(name,None)
                else:previous[name]=prior_entry
            failures[name]=phase
            print('EMBER_FAILURE: '+name+' / '+phase,flush=True)
            event('component_rollback',component=name,files=len(journal.entries)-mark)
            rollback_started=time.monotonic()
            journal.restore(mark)
            event('component_rollback_completed',component=name,seconds=time.monotonic()-rollback_started)
            if name=='voice-espeech' or name in ('voice-cosyvoice','voice-enhance') and not overlay:
                prepared_voice.discard('espeech')
            if name in old.get('failed',[]):event('repair_incomplete',component=name)
            outcome='blocked' if str(exc)=='ESpeech dependency failed' else 'failed'
            outcomes[name]=outcome
            inventory_rows[name].update(status=outcome,outcome=outcome)
            failed.append(name);omitted[name]=clean(str(exc))
            print('EMBER_DIAG: '+name+': '+type(exc).__name__+': '+str(exc),flush=True)
            event('stage_failed',error_type=type(exc).__name__,error=str(exc),traceback=traceback.format_exc())
            count();category_count(name);persist('interrupted' if isinstance(exc,(InterruptedError,KeyboardInterrupt)) else 'installing' if optional else 'failed',name,str(exc));packages()
            if not optional or isinstance(exc,(InterruptedError,KeyboardInterrupt)):raise
            persist('installing');print('OPTIONAL ITEM INCOMPLETE: '+name+'; continuing',flush=True)
        finally:
            event('component_metrics',component=name,elapsed_seconds=time.monotonic()-stage_started,
                  bytes_hashed=inventory.checked_bytes-initial_bytes,
                  repeated_checks=inventory.repeated_checks-initial_repeats,
                  scan_seconds=inventory.scan_seconds-initial_scan)
    if completed and previous:atomic(ledger,previous)
    event('verification_totals',prior_hits=inventory.prior_hits,saved_bytes=inventory.saved_bytes,unique_files=len(inventory.unique_paths),bytes_hashed=inventory.checked_bytes,
          repeated_checks=inventory.repeated_checks,hash_seconds=inventory.scan_seconds)
    if not FOCUSED and 'audio' in selected and models.intersection({'chatterbox','espeech','qwen','cosyvoice'}) and all('voice-'+n in completed for n in ('espeech','qwen','cosyvoice','enhance') if n in models) and ('chatterbox' not in models or own or 'model-chatterbox' in completed):completed.append('voice-engines')
    persist('installed_with_omissions' if omitted else 'installed')
    if not FOCUSED or a.include_core:
        atomic(STATE/'installed-release.json',dict(schema=1,
               version=os.environ.get('EMBER_INSTALLER_VERSION',VERSION),
               previous_version=os.environ.get('EMBER_PREVIOUS_VERSION') or old.get('version','unknown'),
               status='installed_with_omissions' if omitted else 'installed',
               components={name:dict(recipe=entry.get('recipe'),installer=entry.get('installer'))
                           for name,entry in previous.items()},
               outcomes=outcomes,timestamp=utc(),runtime_verified=False))
    event('provisioning_completed',completed=completed,omitted=omitted,failed=failed)
    checkpoint('completed');packages()
    print('Installation actions completed. Ember was not started.',flush=True)
if __name__=='__main__':
    journal=cs.Journal(event)
    try:
        main()
        if journal.folder.exists():cs.persist(journal.folder/'completed.json',dict(timestamp=utc()))
    except BaseException as exc:
        event('attempt_failed',reason=type(exc).__name__,detail=str(exc))
        if RUN_DIR!=STATE:
            current=cs.read(RUN_DIR/'provisioning.json')
            current.setdefault('result','interrupted' if isinstance(exc,(InterruptedError,KeyboardInterrupt)) else 'fatal_failure')
            if current['result']=='running':current['result']='interrupted' if isinstance(exc,(InterruptedError,KeyboardInterrupt)) else 'fatal_failure'
            current.update(attempt=RUN_DIR.name,version=VERSION,
                           status='interrupted' if isinstance(exc,(InterruptedError,KeyboardInterrupt)) else 'failed',
                           error=clean(str(exc)),timestamp=utc())
            atomic(RUN_DIR/'provisioning.json',current)
        journal.restore()
        event('attempt_rolled_back')
        sys.exit(1)
    finally:
        if WORK_TEMP:shutil.rmtree(WORK_TEMP,ignore_errors=True)
