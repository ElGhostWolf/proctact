"""Fail-closed Windows checks shared by priority changes and graceful close.
No process is killed, suspended, or elevated. Token and service queries are
read-only. Existing journal restoration is intentionally independent.
"""
from __future__ import annotations
from dataclasses import dataclass
import ntpath
import os
import psutil
from .monitor import executable_key

# Additional exclusions for application actions. The original journal guard is
# unchanged; these constraints apply only to new changes.
BLOCK_NAMES = {'cmd.exe','powershell.exe','pwsh.exe','regedit.exe','rundll32.exe','msiexec.exe',
               'wscript.exe','cscript.exe','conhost.exe','taskmgr.exe','mmc.exe','dllhost.exe',
               'ctfmon.exe','searchhost.exe','startmenuexperiencehost.exe','runtimebroker.exe',
               'applicationframehost.exe','shellexperiencehost.exe','smartscreen.exe','lsaiso.exe',
               'winlogon.exe','logonui.exe','ipconfig.exe','netsh.exe','nvidia container.exe','nvcontainer.exe',
               'rtkauduservice64.exe','nahimicservice.exe','audiodg.exe','voiceaccess.exe','iediag.exe','iexplore.exe','mplayer2.exe','gethelp.exe','tabtip.exe','control.exe','mshta.exe','msoadfsb.exe','msoasb.exe','msoxmled.exe','msohtmed.exe','msohevi.exe','msosync.exe','officec2rclient.exe','officeclicktorun.exe','integratedoffice.exe','msoia.exe','msoev.exe'}
BLOCK_TOKENS = ('anticheat','anti-cheat','battleye','easyanticheat','vanguard','punkbuster','faceit',
                'driver','service','daemon','updater','uninstall','crashreport','crashpad',
                'setup.exe','install.exe','agent.exe','helper','telemetry','realtek','nahimic',
                'audio driver','network driver','vpn service','firewall','endpoint','securityhealth',
                'credential','password manager','backup service','windows defender')
def safe_action_path(path, system_root=r'C:\Windows'):
    from .boost import protected
    if protected(path,system_root):return False
    name=ntpath.basename(path).casefold()
    normalized=ntpath.normcase(ntpath.normpath(path))
    if name in BLOCK_NAMES or any(t in name for t in BLOCK_TOKENS):return False
    if any(part in normalized for part in ('\\system volume information\\','\\$recycle.bin\\',
        '\\windows\\system32\\','\\windows\\syswow64\\','\\windows\\winsxs\\','\\drivers\\','\\systemapps\\','\\windowsapps\\microsoft.windows')):return False
    return True

@dataclass(frozen=True)
class Snapshot:
    service_pids: frozenset
    protected_pids: frozenset
    target_pids: frozenset
    launcher_tree_known: bool

def likely_launcher(path,target):
    name=ntpath.basename(path).casefold();t=ntpath.normcase(ntpath.normpath(target))
    roots={
        'steam.exe':('steamapps','steam library','steamlibrary'),
        'epicgameslauncher.exe':('epic games','epicgames','epic library'),
        'battle.net.exe':('battle.net','blizzard','world of warcraft','overwatch'),
        'eadesktop.exe':('ea games','electronic arts','ea desktop','origin games'),
        'ubisoftconnect.exe':('ubisoft','uplay'), 'upc.exe':('ubisoft','uplay'),
        'galaxyclient.exe':('gog galaxy','gog games'),
    }
    return any(mark in t for mark in roots.get(name,()))

def connected_targets(rows,target):
    """Protect live target, its parents and descendants. Unknown ancestry blocks launchers."""
    parents={r['pid']:r.get('ppid') for r in rows}
    targets={r['pid'] for r in rows if r.get('exe') and executable_key(r['exe'])==executable_key(target)}
    related=set(targets);known=bool(targets)
    for pid in targets:
        seen={pid}
        while True:
            parent=parents.get(pid)
            if parent in (0,4):break
            if parent is None or parent not in parents or parent in seen:
                known=False;break
            related.add(parent);seen.add(parent);pid=parent
    # Only descendants of actual target, not unrelated siblings under Explorer.
    descendants=set(targets)
    while True:
        new={pid for pid,parent in parents.items() if parent in descendants}-descendants
        if not new:break
        descendants.update(new)
    related.update(descendants)
    return frozenset(related),frozenset(targets),known

class NativeChecks:
    """Win32 query functions with explicit handle types and fail-closed errors."""
    def __init__(self):
        if os.name!='nt':raise OSError('Windows only')
        import ctypes as c
        from ctypes import wintypes as w
        self.c=c;self.w=w
        self.k=c.WinDLL('kernel32',use_last_error=True);self.a=c.WinDLL('advapi32',use_last_error=True)
        self.k.OpenProcess.argtypes=[w.DWORD,w.BOOL,w.DWORD];self.k.OpenProcess.restype=w.HANDLE
        self.k.CloseHandle.argtypes=[w.HANDLE];self.k.CloseHandle.restype=w.BOOL
        self.k.ProcessIdToSessionId.argtypes=[w.DWORD,c.POINTER(w.DWORD)];self.k.ProcessIdToSessionId.restype=w.BOOL
        self.k.IsProcessCritical.argtypes=[w.HANDLE,c.POINTER(w.BOOL)];self.k.IsProcessCritical.restype=w.BOOL
        self.a.OpenProcessToken.argtypes=[w.HANDLE,w.DWORD,c.POINTER(w.HANDLE)];self.a.OpenProcessToken.restype=w.BOOL
        self.a.GetTokenInformation.argtypes=[w.HANDLE,c.c_int,w.LPVOID,w.DWORD,c.POINTER(w.DWORD)];self.a.GetTokenInformation.restype=w.BOOL
        self.a.GetSidSubAuthorityCount.argtypes=[w.LPVOID];self.a.GetSidSubAuthorityCount.restype=c.POINTER(c.c_ubyte)
        self.a.GetSidSubAuthority.argtypes=[w.LPVOID,w.DWORD];self.a.GetSidSubAuthority.restype=c.POINTER(w.DWORD)
        self.session=self.session_id(os.getpid())
    def session_id(self,pid):
        out=self.w.DWORD()
        if not self.k.ProcessIdToSessionId(pid,self.c.byref(out)):raise OSError('Session lookup denied')
        return out.value
    def safe(self,pid):
        c,w=self.c,self.w
        if self.session==0 or self.session_id(pid)!=self.session:return False
        h=self.k.OpenProcess(0x1000,False,pid)
        if not h:return False
        token=w.HANDLE()
        try:
            critical=w.BOOL()
            if not self.k.IsProcessCritical(h,c.byref(critical)) or critical.value:return False
            if not self.a.OpenProcessToken(h,0x0008,c.byref(token)):return False
            elevated=w.DWORD();size=w.DWORD()
            if not self.a.GetTokenInformation(token,20,c.byref(elevated),c.sizeof(elevated),c.byref(size)) or elevated.value:return False
            ui_access=w.DWORD()
            if not self.a.GetTokenInformation(token,26,c.byref(ui_access),c.sizeof(ui_access),c.byref(size)) or ui_access.value:return False
            # TOKEN_MANDATORY_LABEL starts with SID_AND_ATTRIBUTES (SID pointer).
            needed=w.DWORD();self.a.GetTokenInformation(token,25,None,0,c.byref(needed))
            if not needed.value or needed.value>65536:return False
            buf=c.create_string_buffer(needed.value)
            if not self.a.GetTokenInformation(token,25,buf,needed,c.byref(size)):return False
            sid=c.cast(buf,c.POINTER(c.c_void_p))[0]
            if not sid:return False
            count=self.a.GetSidSubAuthorityCount(sid)
            if not count or count[0]==0:return False
            level=self.a.GetSidSubAuthority(sid,count[0]-1)
            return bool(level and level[0]<0x3000)
        finally:
            if token.value:self.k.CloseHandle(token)
            self.k.CloseHandle(h)

class WindowsSafety:
    def __init__(self,process_api=psutil,native=None):
        self.api=process_api;self.native=native
        self.owner=self.api.Process().username().casefold()
        self.own_pid=os.getpid();self.system_root=os.environ.get('SystemRoot',r'C:\Windows')
        self.snapshot=None
    def refresh(self,target):
        self.snapshot=None
        try:
            if self.native is None:self.native=NativeChecks()
            services=set()
            # If SCM queries fail for any service, refuse to change processes.
            for service in self.api.win_service_iter():
                pid=service.pid()
                if pid:services.add(pid)
            rows=[dict(p.info) for p in self.api.process_iter(['pid','ppid','exe'],ad_value=None)]
            related,targets,known=connected_targets(rows,target)
            self.snapshot=Snapshot(frozenset(services),related,targets,known)
        except (OSError,psutil.Error,AttributeError,ValueError,TypeError):pass
        return self.snapshot
    def allowed(self,pid,started,path,target,*,snapshot=None,protected_paths=()):
        from .catalog import category_of
        info=snapshot if snapshot is not None else self.snapshot
        if not info or not info.target_pids or pid==self.own_pid or pid in info.service_pids or pid in info.protected_pids:return False
        key=executable_key(path)
        if key==executable_key(target) or key in {executable_key(p) for p in protected_paths}:return False
        if not safe_action_path(path,self.system_root):return False
        if category_of(path)[0]=='launchers' and (not info.launcher_tree_known or likely_launcher(path,target)):return False
        try:
            # The selected target must still exist when an action is requested.
            live_target=False
            for target_pid in info.target_pids:
                try:
                    if executable_key(self.api.Process(target_pid).exe())==executable_key(target):live_target=True;break
                except (OSError,psutil.Error):continue
            if not live_target:return False
            p=self.api.Process(pid)
            if p.create_time()!=started or p.username().casefold()!=self.owner or executable_key(p.exe())!=key:return False
            # Protect canonical target/system path even if the original uses an alias.
            if os.name=='nt':
                resolved=os.path.realpath(path)
                if not safe_action_path(resolved,self.system_root) or executable_key(resolved)==executable_key(os.path.realpath(target)):return False
            return bool(self.native and self.native.safe(self.own_pid) and self.native.safe(pid))
        except (OSError,psutil.Error,ValueError,AttributeError):return False
