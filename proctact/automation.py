"""Conservative desktop-app discovery and automatic selection policy.
Do not display or select service processes simply because they are running.
"""
from __future__ import annotations
import ntpath
import os
from .boost import protected
from .monitor import executable_key
from .library import AppEntry

# Explicitly narrow scope. No chat/voice, streaming, recording, launchers, drivers,
# synchronization, security or system services are automatically selected.
AUTO_APPS={
    'chrome.exe':'Google Chrome','msedge.exe':'Microsoft Edge','firefox.exe':'Mozilla Firefox',
    'brave.exe':'Brave','opera.exe':'Opera','vivaldi.exe':'Vivaldi',
    'code.exe':'Visual Studio Code','code-insiders.exe':'VS Code Insiders',
    'notepad++.exe':'Notepad++','sublime_text.exe':'Sublime Text','paintdotnet.exe':'Paint.NET',
    'inkscape.exe':'Inkscape','gimp.exe':'GIMP',
}
OBSOLETE_NAMES={'iediag.exe','iexplore.exe','mplayer2.exe','gethelp.exe','tabtip.exe','wordpad.exe','write.exe','mshta.exe','rundll32.exe','control.exe','msoadfsb.exe','msoasb.exe','msoxmled.exe','msohtmed.exe','msohevi.exe','msosync.exe','officec2rclient.exe','officeclicktorun.exe','integratedoffice.exe','msoia.exe','msoev.exe'}
HELPER_TOKENS=('service','daemon','updater','update.exe','uninstall','unins','crashpad','crashreport','helper','agent.exe','install.exe','setup.exe','telemetry')


def visible_app_pids():
    """Get PIDs of visible, titled top-level app windows; no titles are collected."""
    if os.name!='nt':return set()
    import ctypes
    from ctypes import wintypes
    user32=ctypes.WinDLL('user32',use_last_error=True)
    callback_type=ctypes.WINFUNCTYPE(wintypes.BOOL,wintypes.HWND,wintypes.LPARAM)
    user32.EnumWindows.argtypes=[callback_type,wintypes.LPARAM];user32.EnumWindows.restype=wintypes.BOOL
    user32.IsWindowVisible.argtypes=[wintypes.HWND];user32.IsWindowVisible.restype=wintypes.BOOL
    user32.GetWindowTextLengthW.argtypes=[wintypes.HWND];user32.GetWindowTextLengthW.restype=ctypes.c_int
    user32.GetWindowThreadProcessId.argtypes=[wintypes.HWND,ctypes.POINTER(wintypes.DWORD)];user32.GetWindowThreadProcessId.restype=wintypes.DWORD
    found=set()
    @callback_type
    def visit(hwnd,param):
        if user32.IsWindowVisible(hwnd) and user32.GetWindowTextLengthW(hwnd)>0:
            pid=wintypes.DWORD();user32.GetWindowThreadProcessId(hwnd,ctypes.byref(pid))
            if pid.value:found.add(pid.value)
        return True
    user32.EnumWindows(visit,0)
    return found


def internal_app_name(value):
    name=ntpath.basename((value or '').strip()).casefold()
    if not name.endswith('.exe'):name+='.exe'
    return name in OBSOLETE_NAMES

def safe_target(path):
    return bool(path) and not protected(path) and not internal_app_name(path) and not any(t in ntpath.basename(path).casefold() for t in HELPER_TOKENS)


def user_app_list(entries,rows,visible_pids,saved=()):
    visible={executable_key(r.get('path','')) for r in rows if r.get('pid') in visible_pids and r.get('path')}
    saved_keys={executable_key(p) for p in saved}
    active={executable_key(r.get('path','')) for r in rows if r.get('path')}
    out=[]
    for e in entries:
        if internal_app_name(e.name) or not safe_target(e.path):continue
        key=executable_key(e.path)
        # Resolved installed entries or actual app windows; saved and manually assigned targets remain available.
        if e.source!='En ejecución' or key in visible or key in saved_keys:
            out.append(AppEntry(e.name,e.path,e.source,key in active))
    return sorted(out,key=lambda e:(not e.running,e.name.casefold()))


def automatic_candidates(entries,rows,target,excluded=()):
    """Only allowlisted desktop app executable names and local paths, never all processes."""
    blocked={executable_key(p) for p in excluded};target_key=executable_key(target);target_name=ntpath.basename(target or '').casefold()
    candidates={}
    for p in [e.path for e in entries]+[r.get('path','') for r in rows]:
        key=executable_key(p);name=ntpath.basename(p).casefold()
        if name not in AUTO_APPS or not safe_target(p) or key==target_key or name==target_name or key in blocked:continue
        candidates.setdefault(key,(AUTO_APPS[name],p))
    return sorted(candidates.values(),key=lambda x:x[0].casefold())
