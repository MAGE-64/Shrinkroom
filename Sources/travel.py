"""Local volume identity and power checks. No background service or OS settings."""
from pathlib import Path
import os,shutil,subprocess,threading
from vault import identity,require,local
RESERVE=256*1024**2

def ac_power():
    try:
        r=subprocess.run(['/usr/bin/pmset','-g','batt'],capture_output=True,text=True,timeout=4,env={'LC_ALL':'C','PATH':'/usr/bin:/bin'})
        return r.returncode==0 and "drawing from 'AC Power'" in r.stdout.splitlines()[0]
    except (IndexError,OSError,subprocess.TimeoutExpired):return False

def stable(root,out,bindings,needed=0):
    require((identity(root),identity(out))==bindings,'HOLD · 目录或磁盘已变更 / Volume or directory changed')
    require(shutil.disk_usage(out).free>RESERVE+needed,'HOLD · 输出盘空间不足 / Output volume needs more free space')

class VolumeGuard:
    def __init__(self,src,out):
        self.root=src.parent
        self.out=local(out)
        self.bindings=(identity(self.root),identity(self.out))
        self.stopped=threading.Event()
        self.problem=None
    def check(self):
        require(not self.problem,self.problem)
        stable(self.root,self.out,self.bindings)
    def watch(self):
        while not self.stopped.wait(1):
            try:self.check()
            except Exception as e:
                self.problem='HOLD · '+str(e)
                os.kill(os.getpid(),15)
                return
    def __enter__(self):
        self.check()
        self.thread=threading.Thread(target=self.watch,daemon=True)
        self.thread.start()
        return self
    def __exit__(self,*errors):
        self.stopped.set()
        self.thread.join()
        require(not self.problem,self.problem)
