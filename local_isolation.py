"""Capability probe for the same fail-closed local namespace used by PDF/OCR."""
from functools import lru_cache
from pathlib import Path
import os,subprocess

def executable(path):
    return Path(path).is_file() and os.access(path,os.X_OK)

def sandbox_command(args,*,cpu=12,memory=536870912,extra=(),single_thread=False):
    env=['--setenv','OMP_THREAD_LIMIT','1'] if single_thread else []
    return ['/usr/bin/prlimit',f'--cpu={cpu}',f'--as={memory}','--fsize=6291456','--nofile=64','--',
            '/usr/bin/bwrap','--unshare-all','--die-with-parent','--new-session',
            '--ro-bind','/usr','/usr','--symlink','usr/lib','/lib','--symlink','usr/lib64','/lib64',
            '--dir','/etc','--ro-bind-try','/etc/fonts','/etc/fonts','--dev','/dev','--proc','/proc',
            '--tmpfs','/tmp','--clearenv','--setenv','HOME','/tmp','--setenv','LANG','C.UTF-8',
            '--setenv','PATH','/usr/bin',*env,'--chdir','/tmp',*extra,*args]

@lru_cache(maxsize=1)
def sandbox_status():
    """Probe an inert command only, never a PDF or user file. Cache until restart."""
    if not all(executable(p) for p in ('/usr/bin/bwrap','/usr/bin/prlimit','/usr/bin/true')):
        return False,"bubblewrap or prlimit is not installed/executable"
    try:
        result=subprocess.run(sandbox_command(['/usr/bin/true']),stdin=subprocess.DEVNULL,
                              stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                              timeout=4,check=False,env={'PATH':'/usr/bin','LANG':'C.UTF-8'})
    except (OSError,subprocess.TimeoutExpired):
        return False,"restricted namespace probe unavailable or timed out"
    if result.returncode!=0:
        return False,"restricted namespace is not permitted in this environment"
    return True,"restricted namespace probe passed"
