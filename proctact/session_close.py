"""User-confirmed WM_CLOSE only, nonblocking timeout, explicit reopen.
Separate from the CPU recovery journal. A timeout is never escalated to kill.
"""
from __future__ import annotations
from dataclasses import dataclass, asdict
import json
import os
import ntpath
from pathlib import Path
import subprocess
import time
import psutil
from .monitor import executable_key
from .windows_safety import WindowsSafety, safe_action_path

@dataclass(frozen=True)
class Candidate:
    pid:int
    started:float
    path:str
    name:str
    fingerprint:tuple

def file_identity(path):
    st=os.stat(path)
    return (st.st_size,st.st_mtime_ns,st.st_ino)

class ClosedApps:
    """Persist confirmed exits by profile, independently of priority-journal.json."""
    def __init__(self,path):
        self.path=Path(path);self.data={}
        if self.path.exists():
            raw=json.loads(self.path.read_text(encoding='utf-8'))
            if not isinstance(raw,dict) or any(not isinstance(k,str) or not isinstance(v,dict) or any(not isinstance(row,dict) for row in v.values()) for k,v in raw.items()):raise ValueError('Invalid closed-apps record')
            self.data=raw
    def save(self):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        temp=self.path.with_suffix('.tmp')
        with temp.open('w',encoding='utf-8') as f:
            json.dump(self.data,f,indent=2);f.flush();os.fsync(f.fileno())
        temp.replace(self.path)
    def record(self,target,candidate):
        key=executable_key(target);path=executable_key(candidate.path)
        old=self.data.get(key,{}).copy()
        self.data.setdefault(key,{})[path]={'path':candidate.path,'name':candidate.name,'fingerprint':list(candidate.fingerprint)}
        try:self.save()
        except OSError:self.data[key]=old;raise
    def records(self,target):
        rows=self.data.get(executable_key(target),{})
        return list(rows.values()) if isinstance(rows,dict) else []
    def forget(self,target,path):
        key=executable_key(target);row=self.data.get(key,{})
        old=row.pop(executable_key(path),None)
        try:self.save()
        except OSError:
            if old is not None:row[executable_key(path)]=old
            raise

class WinCloseBackend:
    def __init__(self,safety=None):
        self.safety=safety or WindowsSafety()
        self.supported=os.name=='nt'
    def inspect(self,pid):
        p=psutil.Process(pid);path=p.exe()
        return Candidate(pid,p.create_time(),path,p.name(),file_identity(path))
    def windows(self,pid):
        if not self.supported:return []
        import ctypes as c
        from ctypes import wintypes as w
        u=c.WinDLL('user32',use_last_error=True)
        cbtype=c.WINFUNCTYPE(w.BOOL,w.HWND,w.LPARAM)
        u.EnumWindows.argtypes=[cbtype,w.LPARAM];u.EnumWindows.restype=w.BOOL
        u.IsWindowVisible.argtypes=[w.HWND];u.IsWindowVisible.restype=w.BOOL
        u.GetWindowTextLengthW.argtypes=[w.HWND];u.GetWindowTextLengthW.restype=c.c_int
        u.GetWindowThreadProcessId.argtypes=[w.HWND,c.POINTER(w.DWORD)];u.GetWindowThreadProcessId.restype=w.DWORD
        handles=[]
        @cbtype
        def visit(hwnd,lparam):
            owner=w.DWORD();u.GetWindowThreadProcessId(hwnd,c.byref(owner))
            if owner.value==pid and u.IsWindowVisible(hwnd) and u.GetWindowTextLengthW(hwnd)>0:handles.append(hwnd)
            return True
        return handles if u.EnumWindows(visit,0) else []
    def allowed(self,c,target,protected_paths):
        return self.supported and self.safety.allowed(c.pid,c.started,c.path,target,
                   snapshot=self.safety.refresh(target),protected_paths=protected_paths)
    def request(self,c,target,protected_paths):
        """Re-query identity and HWND ownership just before posting. Never SendMessage/kill."""
        if not self.allowed(c,target,protected_paths):return False
        import ctypes as ct
        from ctypes import wintypes as w
        u=ct.WinDLL('user32',use_last_error=True)
        u.GetWindowThreadProcessId.argtypes=[w.HWND,ct.POINTER(w.DWORD)];u.GetWindowThreadProcessId.restype=w.DWORD
        u.PostMessageW.argtypes=[w.HWND,w.UINT,w.WPARAM,w.LPARAM];u.PostMessageW.restype=w.BOOL
        posted=False
        for hwnd in self.windows(c.pid):
            try:
                if self.inspect(c.pid)!=c:return posted
                owner=w.DWORD()
                if u.GetWindowThreadProcessId(hwnd,ct.byref(owner)) and owner.value==c.pid:
                    posted=bool(u.PostMessageW(hwnd,0x0010,0,0)) or posted
            except (OSError,psutil.Error):break
        return posted
    def alive(self,c):
        try:
            p=psutil.Process(c.pid)
            # A reused PID does not represent the original closed process.
            return p.create_time()==c.started and executable_key(p.exe())==executable_key(c.path)
        except psutil.NoSuchProcess:return False
        except (OSError,psutil.Error):return True
    def running_path(self,path):
        key=executable_key(path)
        # Unknown process paths are not treated as a confirmed match, but a
        # same-name inaccessible process is conservatively considered running.
        for p in psutil.process_iter(['exe','name'],ad_value=None):
            r=p.info
            if executable_key(r.get('exe') or '')==key or (not r.get('exe') and (r.get('name') or '').casefold()==ntpath.basename(path).casefold()):
                return True
        return False
    def reopen(self,row):
        path=row['path']
        # Never reopen from elevated ProcTact, network/relative/system paths,
        # a modified binary, or a process that has already reopened itself.
        if not self.supported or not safe_action_path(path,self.safety.system_root):return False
        try:
            from .windows_safety import NativeChecks
            if not NativeChecks().safe(os.getpid()):return False
            if executable_key(os.path.realpath(path))!=executable_key(path):return False
            if tuple(row['fingerprint'])!=file_identity(path) or self.running_path(path):return False
            subprocess.Popen([path],cwd=str(Path(path).parent),shell=False)
            return True
        except (OSError,ValueError,TypeError,KeyError,psutil.Error):return False

class GracefulSession:
    def __init__(self,backend,history,clock=time.monotonic):
        self.backend=backend;self.history=history;self.clock=clock
        self.pending={};self.attempted=set();self.events=[]
    def plan(self,target,rows,rules):
        out=[]
        for row in rows:
            try:
                path=row.get('path','');pid=row['pid']
                if rules.action(path,target)!='close' or not safe_action_path(path):continue
                c=self.backend.inspect(pid)
                if executable_key(c.path)!=executable_key(path) or (c.pid,c.started) in self.attempted:continue
                if self.backend.allowed(c,target,rules.protected_launchers) and self.backend.windows(c.pid):out.append(c)
            except (psutil.Error,OSError,ValueError,TypeError,KeyError):continue
        return out
    def start(self,target,candidates,rules,confirmed=False):
        """Caller must present the exact candidates and obtain explicit confirmation."""
        if not confirmed:return 0
        # No closes if durable history cannot be written at all.
        try:self.history.save()
        except OSError:
            self.events.append(('ProcTact','record_failed'));return 0
        attempts=0
        for c in candidates:
            key=(c.pid,c.started)
            if key in self.attempted or key in self.pending or rules.action(c.path,target)!='close' or not safe_action_path(c.path):continue
            self.attempted.add(key)
            try:
                if self.backend.allowed(c,target,rules.protected_launchers) and self.backend.windows(c.pid) and self.backend.request(c,target,rules.protected_launchers):
                    self.pending[key]=(target,c,self.clock()+rules.close_timeout);attempts+=1
                else:self.events.append((c.name,'blocked'))
            except (OSError,psutil.Error,ValueError):self.events.append((c.name,'blocked'))
        return attempts
    def poll(self):
        """Non-blocking: a closed process is recorded, a timed-out one is left alone."""
        events=[]
        for key,(target,c,deadline) in list(self.pending.items()):
            try:alive=self.backend.alive(c)
            except (OSError,psutil.Error):alive=True
            if not alive:
                try:
                    if not self.backend.running_path(c.path):
                        self.history.record(target,c);event=(c.name,'closed')
                    else:event=(c.name,'still_running')
                except (OSError,psutil.Error,ValueError):event=(c.name,'record_failed')
            elif self.clock()>=deadline:event=(c.name,'timeout')
            else:continue
            self.pending.pop(key);events.append(event)
        self.events.extend(events);return events
    def end(self):
        # Pending WM_CLOSE messages cannot be withdrawn; continue passive polling.
        self.attempted.clear()
    def reopen(self,target,selected_paths,confirmed=False):
        if not confirmed:return []
        selected={executable_key(p) for p in selected_paths};results=[]
        for row in self.history.records(target):
            if not isinstance(row,dict) or executable_key(row.get('path','')) not in selected:continue
            try:
                ok=self.backend.reopen(row)
                if ok:self.history.forget(target,row['path'])
                results.append((row.get('name',''),ok))
            except (OSError,psutil.Error,ValueError,TypeError,KeyError):results.append((row.get('name',''),False))
        return results
