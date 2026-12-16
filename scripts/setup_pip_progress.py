"""Observational pip progress adapter. Never changes resolver or install decisions.
The resolver's download total is open-ended until resolution is complete.
Older pip variants still retain normal console output if a hook is unavailable.
"""
import functools
import os
import shutil
import tempfile
from pathlib import Path
import sys
import threading

gate=threading.Lock()
transfers={}
closed=False
install_count=0
install_total=0

def transfer(link,done=False):
    key=str(getattr(link,'url',link))
    with gate:
        transfers[key]=done or transfers.get(key,False)
        print(f"EMBER_TRANSFER: {sum(transfers.values())}|{len(transfers)}|{'closed' if closed else 'open'}",flush=True)

def close_transfers():
    global closed
    with gate:
        closed=True
        print(f"EMBER_TRANSFER: {sum(transfers.values())}|{len(transfers)}|closed",flush=True)

def observe():
    try:
        from pip._internal.network import download
        original=download.Downloader.__call__
        @functools.wraps(original)
        def download_one(self,link,*a,**kw):
            transfer(link)
            result=original(self,link,*a,**kw)
            transfer(link,True)
            return result
        download.Downloader.__call__=download_one
        # Pip releases that use parallel/batched artifact downloads.
        if hasattr(download,'BatchDownloader'):
            batch=download.BatchDownloader.__call__
            @functools.wraps(batch)
            def download_batch(self,links,*a,**kw):
                links=list(links)
                for link in links:transfer(link)
                for result in batch(self,links,*a,**kw):
                    if isinstance(result,tuple) and result:transfer(result[0],True)
                    yield result
            download.BatchDownloader.__call__=download_batch
    except (ImportError,AttributeError):
        pass
    try:
        from pip._internal.commands import install as command
        from pip._internal.req.req_install import InstallRequirement
        original_install=InstallRequirement.install
        original_plan=command.install_given_reqs
        @functools.wraps(original_plan)
        def install_plan(requirements,*a,**kw):
            global install_count,install_total
            requirements=list(requirements)
            close_transfers()
            install_count=0;install_total=len(requirements)
            print(f"EMBER_INSTALL_BATCH: 0|{install_total}|closed",flush=True)
            return original_plan(requirements,*a,**kw)
        @functools.wraps(original_install)
        def install_item(self,*a,**kw):
            global install_count
            result=original_install(self,*a,**kw)
            if install_total:
                install_count+=1
                print(f"EMBER_INSTALL_BATCH: {install_count}|{install_total}|closed",flush=True)
            return result
        command.install_given_reqs=install_plan
        InstallRequirement.install=install_item
    except (ImportError,AttributeError):
        pass

if __name__=='__main__':
    print('EMBER_TRANSFER: 0|0|open',flush=True)
    print('EMBER_INSTALL_BATCH: 0|0|open',flush=True)
    def invoke():
        observe()
        from pip._internal.cli.main import main
        status=main(sys.argv[1:])
        if status==0:close_transfers()
        return status
    if os.name=='nt':
        # Setup's download directory has a long GUID name. pip adds several
        # nested build names; legacy setup.py then exceeds MAX_PATH (206).
        # Use a unique short child on a writable local volume, not registry edits.
        candidates=[Path(__file__).resolve().anchor,os.environ.get('LOCALAPPDATA',''),os.environ.get('TEMP','')]
        for candidate in dict.fromkeys(candidates):
            if not candidate:continue
            base=Path(candidate)/'EmberTmp'
            try:
                base.mkdir(parents=True,exist_ok=True)
                if base.is_symlink() or base.is_junction() or shutil.disk_usage(base).free<2*1024**3:continue
                temporary=tempfile.TemporaryDirectory(prefix='p',dir=base)
                break
            except OSError:continue
        else:raise OSError('No writable local pip build directory')
        with temporary as short:
            os.environ['TEMP']=os.environ['TMP']=short
            tempfile.tempdir=short
            print('PIP_BUILD_TEMP: '+short,flush=True)
            status=invoke()
    else:status=invoke()
    raise SystemExit(status)
