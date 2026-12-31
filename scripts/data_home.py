"""Keep projects, media and accounts in the user's AppData folder, outside the program folder.

`.tools/ember-video` becomes a directory junction to `%LOCALAPPDATA%/EmberVideo/data`, so every
existing path keeps working and removing or replacing the program folder leaves the data alone.
"""
import filecmp
import os
from pathlib import Path
import shutil

LINK='.tools/ember-video'
SAVED='.tools/ember-video-before-appdata'
MARGIN=1024**3

def location():
    base=os.environ.get('LOCALAPPDATA')
    return Path(base)/'EmberVideo/data' if os.name=='nt' and base else None

def linked(path):
    return path.is_junction() or path.is_symlink()

def files(folder):
    found=[]
    for top,folders,names in os.walk(folder):
        for name in folders+names:
            if linked(Path(top)/name):raise OSError('a link inside the data folder')
        found+=[(Path(top)/name).relative_to(folder) for name in names]
    return found

def attach(root,event=lambda *a,**k:None):
    """Return the data folder in use. Existing data is copied and checked; the original is kept.

    A file that is already in the AppData folder is never replaced. Any problem leaves the
    installation exactly as it was, with its data in the program folder.
    """
    home=Path(root)/LINK;saved=Path(root)/SAVED;target=location()
    if target is None:return home
    if linked(home):
        if not home.exists():
            try:target.mkdir(parents=True,exist_ok=True)
            except OSError:pass
        return home
    # A previous attempt stopped between moving the original aside and creating the link.
    if saved.exists() and not home.exists():saved.rename(home)
    copied=[];moved=False
    try:
        target.mkdir(parents=True,exist_ok=True)
        if linked(target):raise OSError('the AppData folder is a link')
        home.parent.mkdir(parents=True,exist_ok=True)
        kept=0
        if home.exists():
            rows=files(home)
            wanted=[row for row in rows if not (target/row).exists()]
            kept=sum(1 for row in rows if (target/row).exists() and not filecmp.cmp(home/row,target/row,shallow=False))
            need=sum((home/row).stat().st_size for row in wanted)
            if shutil.disk_usage(target).free<need+MARGIN:raise OSError('not enough free space for a copy')
            if saved.exists():raise OSError('an earlier copy is still in place')
            # Windows refuses this while a service still has a file open, before anything is copied.
            home.rename(saved);moved=True
            for row in wanted:
                final=target/row;part=final.with_name(final.name+'.part')
                final.parent.mkdir(parents=True,exist_ok=True)
                try:
                    shutil.copy2(saved/row,part)
                    if not filecmp.cmp(saved/row,part,shallow=False):raise OSError('a copied file differs')
                    os.replace(part,final)
                finally:part.unlink(missing_ok=True)
                copied.append(final)
        import _winapi
        _winapi.CreateJunction(str(target),str(home))
        if not os.path.samefile(home,target):raise OSError('the link does not lead to the data folder')
        event('data_home_ready',path=str(target),copied=len(copied),already_there_kept=kept)
    except (OSError,shutil.Error) as error:
        if linked(home):os.rmdir(home)
        if moved and not home.exists():saved.rename(home)
        for path in copied:path.unlink(missing_ok=True)
        event('data_home_unchanged',path=str(home),reason=str(error)[:200])
    return home
