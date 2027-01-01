"""Cooperate with the existing Hunyuan file lock, without removing foreign locks."""
import os
import re
import time
from pathlib import Path
import psutil

LOCK = Path(__file__).resolve().parents[1]/'.tools/hunyuan3d/generation.lock'


def owner_alive(pid):
    if os.name!='nt':return psutil.pid_exists(pid)
    # Restricted process enumeration can hide a live process on Windows.
    # Only INVALID_PARAMETER proves a missing PID; denied/unknown means retain.
    import ctypes
    from ctypes import wintypes
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD]
    kernel.OpenProcess.restype=wintypes.HANDLE
    kernel.CloseHandle.argtypes=[wintypes.HANDLE]
    handle=kernel.OpenProcess(0x1000,False,pid)
    if not handle:return ctypes.get_last_error()!=87
    try:return True
    finally:kernel.CloseHandle(handle)


def recover_stale(lock=None):
    try:return _recover_stale(lock)
    except OSError:return False


def _recover_stale(lock=None):
    """Remove only a verifiably dead PID, serialized across recovery callers.

    Invalid/empty leases and inaccessible processes are retained conservatively.
    A persistent OS-locked guard avoids a second stale cleanup lock after crashes.
    """
    lock = Path(lock) if lock is not None else LOCK
    if not lock.exists():return False
    guard = lock.with_suffix('.recovery')
    with guard.open('a+b') as stream:
        if stream.tell()==0:stream.write(b'0');stream.flush()
        stream.seek(0)
        try:
            if os.name=='nt':
                import msvcrt
                msvcrt.locking(stream.fileno(),msvcrt.LK_NBLCK,1)
            else:
                import fcntl
                fcntl.flock(stream,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except OSError:return False
        try:
            try:
                original=lock.read_bytes();pid=int(original)
                if pid<=0 or pid>0xffffffff:return False
                if owner_alive(pid):return False
                if lock.read_bytes()!=original:return False
                lock.unlink()
                return True
            except (OSError,ValueError,psutil.Error):return False
        finally:
            stream.seek(0)
            if os.name=='nt':msvcrt.locking(stream.fileno(),msvcrt.LK_UNLCK,1)
            else:fcntl.flock(stream,fcntl.LOCK_UN)


def named_lease():
    """The lease a parent process chose for this card, or the shared one. Only a plain file name is accepted."""
    name=os.environ.get('EMBER_GPU_LEASE','')
    return LOCK.with_name(name) if re.fullmatch(r'gpu-[0-9a-fx-]{8,72}\.lock',name) else LOCK


def acquire(timeout=600,check=None,lock=None):
    lock=Path(lock) if lock is not None else named_lease()
    lock.parent.mkdir(parents=True,exist_ok=True)
    deadline=time.monotonic()+timeout
    while True:
        if check:check()
        try:
            with lock.open('x') as stream:stream.write(str(os.getpid()))
            return lock
        except FileExistsError:
            if recover_stale(lock):continue
            if time.monotonic()>=deadline:raise TimeoutError('local_gpu_busy')
            time.sleep(1)


def release(lock):
    if lock is not None:
        try:
            if lock.read_text()==str(os.getpid()):lock.unlink()
        except FileNotFoundError:pass
