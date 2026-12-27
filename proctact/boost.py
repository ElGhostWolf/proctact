"""Explicit opt-in, reversible Windows CPU-priority adjustments.
Only normal-priority, same-account selected applications are candidates.
No suspension, termination, security configuration, memory trimming or elevation.
"""
from __future__ import annotations
from dataclasses import dataclass, asdict
import json
import ntpath
import os
from pathlib import Path
import psutil
from .monitor import executable_key

PROTECTED_NAMES = {'system','idle','registry','smss.exe','csrss.exe','wininit.exe','winlogon.exe','services.exe','lsass.exe','svchost.exe','dwm.exe','explorer.exe','sihost.exe','taskhostw.exe','fontdrvhost.exe','securityhealthservice.exe','securityhealthsystray.exe','msmpeng.exe','nissrv.exe','sense.exe','mssense.exe','procmon.exe','proctact.exe','python.exe','pythonw.exe','audiodg.exe','spoolsv.exe','easyanticheat.exe','easyanticheat_eos.exe','beservice.exe','vgc.exe','vgtray.exe','vgk.exe'}
PROTECTED_TOKENS = ('antivirus','antimalware','windows defender','defender','crowdstrike','sentinelone','kaspersky','malwarebytes','bitdefender','sophos','easyanticheat','battleye','vanguard','eset','avast','avg antivirus','mcafee','symantec','norton','endpoint security','securityhealth','anticheat')


def protected(path, system_root=r'C:\Windows'):
    norm=ntpath.normcase(ntpath.normpath(path or ''))
    root=ntpath.normcase(ntpath.normpath(system_root))
    # Require a local absolute drive-letter executable and exclude the system tree.
    drive,_=ntpath.splitdrive(norm)
    if len(drive)!=2 or drive[1]!=':' or not ntpath.isabs(norm) or not norm.endswith('.exe'):return True
    if norm==root or norm.startswith(root+'\\') or ntpath.basename(norm) in PROTECTED_NAMES:return True
    return any(token in norm for token in PROTECTED_TOKENS)

@dataclass(frozen=True)
class Entry:
    pid:int
    started:float
    path:str
    name:str
    original:int
    applied:int
    @property
    def key(self):return f'{self.pid}:{self.started}'

class WindowsBackend:
    supported=os.name=='nt'
    def __init__(self):
        self.normal=getattr(psutil,'NORMAL_PRIORITY_CLASS',32)
        self.below=getattr(psutil,'BELOW_NORMAL_PRIORITY_CLASS',16384)
        self.owner=psutil.Process().username().casefold()
        self.own_pid=os.getpid()
        self.system_root=os.environ.get('SystemRoot',r'C:\Windows')
        self.safety=None;self.protected_paths=()
    def inspect(self,pid):
        p=psutil.Process(pid)
        return p,p.create_time(),p.exe(),p.username().casefold(),p.nice()
    def set_priority(self,p,value):p.nice(value)
    def prepare_safety(self,target):
        from .windows_safety import WindowsSafety
        if self.safety is None:self.safety=WindowsSafety()
        self.safety.refresh(target)
    def can_adjust(self,pid,started,path,target):
        return bool(self.safety and self.safety.allowed(pid,started,path,target,protected_paths=self.protected_paths))


class Journal:
    def __init__(self,path):
        self.path=Path(path)
        self.entries={}
        if self.path.exists():
            raw=json.loads(self.path.read_text(encoding='utf-8'))
            if not isinstance(raw,list):raise ValueError('Registro inválido; no se puede activar de forma segura.')
            for row in raw:
                e=Entry(**row);self.entries[e.key]=e
    def save(self):
        self.path.parent.mkdir(parents=True,exist_ok=True)
        temp=self.path.with_suffix('.tmp')
        with temp.open('w',encoding='utf-8') as f:
            json.dump([asdict(e) for e in self.entries.values()],f,indent=2);f.flush();os.fsync(f.fileno())
        temp.replace(self.path)
    def add(self,e):
        self.entries[e.key]=e
        try:self.save()
        except OSError:self.entries.pop(e.key,None);raise
    def remove(self,key):
        old=self.entries.pop(key)
        try:self.save()
        except OSError:self.entries[key]=old;raise

class ExclusiveLock:
    """Prevent concurrent optimizers from owning the same recovery journal."""
    def __init__(self,path):
        self.file=None
        if os.name!='nt':return
        import msvcrt
        path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
        f=path.open('a+b');f.seek(0,2)
        if f.tell()==0:f.write(b'0');f.flush()
        f.seek(0)
        try:msvcrt.locking(f.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:f.close();raise RuntimeError('Ya existe otra instancia de ProcTact. Ciérrala antes de activar.')
        self.file=f
    def close(self):
        if self.file:
            self.file.close();self.file=None

class Boost:
    def __init__(self,journal,backend=None):
        self.journal=journal;self.backend=backend or WindowsBackend()
        self.armed=False;self.target='';self.selected=set();self.messages=[]
        self.attempted=set()
    @property
    def active_count(self):return len(self.journal.entries)
    def note(self,text):
        self.messages.append(text);self.messages=self.messages[-100:]
    def arm(self,target,selected,allow_empty=False):
        if not self.backend.supported:raise RuntimeError('La optimización de prioridad solo está disponible en Windows.')
        if self.armed:raise RuntimeError('Detén la optimización antes de editar el perfil.')
        if self.journal.entries:raise RuntimeError('Hay restauraciones pendientes; intenta restaurar antes de activar.')
        if not target or protected(target,self.backend.system_root):raise ValueError('Selecciona un juego o aplicación objetivo no protegida.')
        self.target=executable_key(target)
        self.selected={executable_key(p) for p in selected if p and executable_key(p)!=self.target and not protected(p,self.backend.system_root)}
        if not self.selected and not allow_empty:raise ValueError('Marca al menos una aplicación de fondo elegible.')
        self.attempted.clear();self.armed=True;self.note('Modo automático habilitado; esperando al objetivo.')
    def set_automatic_paths(self,paths):
        if self.armed:self.selected={executable_key(p) for p in paths if p and executable_key(p)!=self.target and not protected(p,self.backend.system_root)}
    def restore_one(self,key):
        e=self.journal.entries.get(key)
        if not e:return True
        try:
            p,started,path,owner,current=self.backend.inspect(e.pid)
            if started==e.started and executable_key(path)==executable_key(e.path) and owner==self.backend.owner:
                if current==e.applied:
                    # Never promote a process other than one recorded as originally Normal.
                    if e.original!=self.backend.normal or e.applied!=self.backend.below or protected(path,self.backend.system_root):
                        self.note(f'{e.name}: recuperación bloqueada por seguridad.');return False
                    self.backend.set_priority(p,e.original)
                    self.note(f'{e.name}: prioridad restaurada.')
                elif current!=e.original:self.note(f'{e.name}: prioridad cambiada externamente, no se sobrescribe.')
            self.journal.remove(key);return True
        except psutil.NoSuchProcess:
            try:self.journal.remove(key);return True
            except OSError:return False
        except (psutil.Error,OSError,ValueError):
            self.note(f'{e.name}: restauración pendiente; volver a intentar.');return False
    def verified(self):
        names=[]
        for e in self.journal.entries.values():
            try:
                _,started,path,owner,current=self.backend.inspect(e.pid)
                if started==e.started and executable_key(path)==executable_key(e.path) and owner==self.backend.owner and current==e.applied:names.append(e.name)
            except (psutil.Error,OSError,ValueError):pass
        return names
    def restore_all(self):
        for key in list(self.journal.entries):self.restore_one(key)
        return not self.journal.entries
    def stop(self):
        self.armed=False;self.attempted.clear();self.restore_all()
    def tick(self,sample):
        if not self.armed:return
        if not sample.get('target_running'):
            self.attempted.clear()
            if not self.restore_all():self.armed=False
            return
        safety_prepared=False
        live={(r['pid'],executable_key(r['path'])) for r in sample['processes']}
        for key,e in list(self.journal.entries.items()):
            if (e.pid,executable_key(e.path)) not in live or executable_key(e.path) not in self.selected:self.restore_one(key)
        # Don't re-apply a priority the user or another program intentionally changed.
        for r in sample['processes']:
            keypath=executable_key(r['path']);pid=r['pid']
            if keypath not in self.selected or keypath==self.target or pid==self.backend.own_pid or protected(r['path'],self.backend.system_root):continue
            try:
                p,started,path,owner,current=self.backend.inspect(pid)
                if executable_key(path)!=keypath or owner!=self.backend.owner:continue
                e=Entry(pid,started,path,r['name'],self.backend.normal,self.backend.below)
                if e.key in self.attempted or e.key in self.journal.entries or current!=self.backend.normal:continue
                if hasattr(self.backend,'prepare_safety') and not safety_prepared:
                    self.backend.prepare_safety(self.target);safety_prepared=True
                if hasattr(self.backend,'can_adjust') and not self.backend.can_adjust(pid,started,path,self.target):continue
                # Recheck process identity and priority after the safety scan.
                p,again,actual,account,current=self.backend.inspect(pid)
                if again!=started or executable_key(actual)!=keypath or account!=self.backend.owner or current!=self.backend.normal:continue
                self.attempted.add(e.key)
                self.journal.add(e)  # durable before touching priority
                try:self.backend.set_priority(p,self.backend.below);self.note(f'{e.name}: Normal → Por debajo de normal.')
                except (psutil.Error,OSError,ValueError):self.restore_one(e.key);self.note(f'{e.name}: no se pudo cambiar la prioridad.')
            except (psutil.Error,OSError,ValueError):continue
