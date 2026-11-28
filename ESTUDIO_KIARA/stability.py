"""Local process and worker diagnostics, no external dependencies or secrets."""
import os
import sys
import time
import threading
import shutil
from pathlib import Path

class WorkerHealth:
    def __init__(self, limit, clock=time.monotonic):
        self.limit=limit; self.clock=clock; self.lock=threading.Lock()
        self.running=False; self.last=None; self.began=None; self.duration=None; self.failures=0; self.ok=None
    def start(self):
        with self.lock:
            self.running=True; self.last=self.clock(); self.began=None; self.duration=None; self.ok=None; self.failures=0
    def begin(self):
        with self.lock: self.began=self.clock()
    def finish(self, ok):
        with self.lock:
            self.last=self.clock(); self.duration=round((self.last-self.began)*1000) if self.began is not None else None
            self.began=None; self.ok=ok; self.failures=0 if ok else self.failures+1
    def stop(self):
        with self.lock: self.running=False
    def snapshot(self):
        with self.lock:
            now=self.clock(); reference=self.began if self.began is not None else self.last
            age=max(0, now-reference) if reference is not None else None
            state=('stopped' if not self.running else 'delayed' if age is not None and age>self.limit else
                   'error' if self.ok is False else 'starting' if self.ok is None else 'healthy')
            return {'state':state,'seconds_since_progress':round(age,1) if age is not None else None,
                    'in_cycle':self.began is not None,'last_cycle_ms':self.duration,'failures':self.failures,'limit_seconds':self.limit}

def memory_bytes():
    try:
        if sys.platform.startswith('linux'):
            with open('/proc/self/statm',encoding='ascii') as f: return int(f.read().split()[1])*os.sysconf('SC_PAGE_SIZE')
        if sys.platform=='win32':
            import ctypes
            from ctypes import wintypes
            class Counters(ctypes.Structure):
                _fields_=[('cb',wintypes.DWORD),('PageFaultCount',wintypes.DWORD)]+[(n,ctypes.c_size_t) for n in ('PeakWorkingSetSize','WorkingSetSize','QuotaPeakPagedPoolUsage','QuotaPagedPoolUsage','QuotaPeakNonPagedPoolUsage','QuotaNonPagedPoolUsage','PagefileUsage','PeakPagefileUsage')]
            get=ctypes.windll.kernel32.GetCurrentProcess; get.restype=wintypes.HANDLE
            info=ctypes.windll.psapi.GetProcessMemoryInfo
            info.argtypes=[wintypes.HANDLE,ctypes.POINTER(Counters),wintypes.DWORD]; info.restype=wintypes.BOOL
            counters=Counters(); counters.cb=ctypes.sizeof(counters)
            if info(get(),ctypes.byref(counters),counters.cb): return counters.WorkingSetSize
    except (OSError,ValueError,IndexError,AttributeError): pass
    return None

class ProcessMetrics:
    def __init__(self,wall=time.monotonic,cpu=time.process_time,memory=memory_bytes):
        self.wall=wall; self.cpu=cpu; self.memory=memory; self.start=wall(); self.last=None; self.last_pct=None; self.lock=threading.Lock()
    def snapshot(self):
        with self.lock:
            now=self.wall(); cpu=self.cpu()
            if self.last is None: self.last=(now,cpu)
            elif now-self.last[0]>=.5:
                self.last_pct=round(max(0,cpu-self.last[1])/(now-self.last[0])*100,1); self.last=(now,cpu)
            rss=self.memory()
            return {'uptime_seconds':round(max(0,now-self.start),1),'cpu_one_core_pct':self.last_pct,'rss_mib':round(rss/1048576,1) if rss is not None else None}

def storage(path):
    try: return round(shutil.disk_usage(Path(path).parent).free/1048576,1)
    except OSError: return None
