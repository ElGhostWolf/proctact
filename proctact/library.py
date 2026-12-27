"""Discover desktop apps without launching them or scanning an entire disk.
Windows Start shortcuts provide display names; unresolved Start entries stay visible
but cannot be selected until the actual process starts. All data stays local.
"""
from __future__ import annotations
from dataclasses import dataclass
import json
import base64
import ntpath
import os
import subprocess
from .monitor import executable_key

@dataclass(frozen=True)
class AppEntry:
    name: str
    path: str
    source: str
    running: bool = False


def local_windows_executable(path):
    if not isinstance(path,str):return ''
    path=path.strip().strip('"')
    drive,_=ntpath.splitdrive(path)
    if len(drive)!=2 or drive[1]!=':' or not ntpath.isabs(path) or not path.lower().endswith('.exe'):
        return ''
    return ntpath.normpath(path)


# Fixed query, no user input or shortcut argument is executed. .lnk TargetPath only.
_PS_QUERY=r'''
$ErrorActionPreference = 'SilentlyContinue'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false)
$items = New-Object System.Collections.Generic.List[object]
$roots = @([Environment]::GetFolderPath('Programs'), [Environment]::GetFolderPath('CommonPrograms')) | Select-Object -Unique
$wsh = New-Object -ComObject WScript.Shell
foreach ($root in $roots) {
  if (-not $root -or $root -notmatch '^[A-Za-z]:\\') { continue }
  Get-ChildItem -LiteralPath $root -Recurse -File -ErrorAction SilentlyContinue | ForEach-Object {
    if ($_.Extension -eq '.lnk') {
      try {
        $link=$wsh.CreateShortcut($_.FullName); $target=$link.TargetPath; $argsText=$link.Arguments
        if ($argsText -match '(?i)(steam://|com\.epicgames\.launcher:|(?:^|\s)-applaunch(?:\s|$))' -or [IO.Path]::GetFileName($target) -match '^(steam|epicgameslauncher|explorer|cmd|powershell|pwsh|rundll32|wscript|cscript|msiexec)\.exe$') { $target='' }
        $items.Add([pscustomobject]@{ name=$_.BaseName; path=$target; source='Inicio' })
      } catch {}
    } elseif ($_.Extension -eq '.url') {
      $items.Add([pscustomobject]@{ name=$_.BaseName; path=''; source='Acceso directo' })
    }
  }
}
try { Get-StartApps | ForEach-Object { $items.Add([pscustomobject]@{name=$_.Name;path='';source='Inicio / Store'}) } } catch {}
foreach ($base in @('HKCU:\Software\Microsoft\Windows\CurrentVersion\App Paths','HKLM:\Software\Microsoft\Windows\CurrentVersion\App Paths','HKLM:\Software\WOW6432Node\Microsoft\Windows\CurrentVersion\App Paths')) {
  Get-ChildItem -LiteralPath $base -ErrorAction SilentlyContinue | ForEach-Object {
    try { $items.Add([pscustomobject]@{name=$_.PSChildName -replace '\.exe$','';path=$_.GetValue('');source='Registro de aplicaciones'}) } catch {}
  }
}
ConvertTo-Json -InputObject @($items.ToArray()) -Depth 3 -Compress
'''


def decode_discovery(output):
    raw=json.loads(output.lstrip('\ufeff').strip() or '[]')
    if isinstance(raw,dict):raw=[raw]
    if not isinstance(raw,list):raise ValueError('Formato inesperado de aplicaciones')
    entries=[]
    for item in raw:
        if not isinstance(item,dict):continue
        name=item.get('name')
        if not isinstance(name,str) or not name.strip():continue
        path=local_windows_executable(item.get('path'))
        # Do not associate launchers with the games they start when using .url links.
        entries.append(AppEntry(name.strip(),path,str(item.get('source') or 'Windows')))
    return entries


def registry_apps():
    """Independent fallback; read names and App Paths without PowerShell."""
    if os.name!='nt':return []
    import winreg
    results=[]
    for hive in (winreg.HKEY_CURRENT_USER,winreg.HKEY_LOCAL_MACHINE):
        for base in (r'Software\Microsoft\Windows\CurrentVersion\App Paths',r'Software\WOW6432Node\Microsoft\Windows\CurrentVersion\App Paths',r'Software\Microsoft\Windows\CurrentVersion\Uninstall',r'Software\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall'):
            try:
                with winreg.OpenKey(hive,base) as root:
                    for i in range(winreg.QueryInfoKey(root)[0]):
                        try:
                            name=winreg.EnumKey(root,i)
                            with winreg.OpenKey(root,name) as item:
                                if base.endswith('App Paths'):
                                    path=local_windows_executable(os.path.expandvars(str(winreg.QueryValueEx(item,'')[0])))
                                    if path:results.append(AppEntry(ntpath.splitext(name)[0],path,'Registro de aplicaciones'))
                                else:
                                    label=winreg.QueryValueEx(item,'DisplayName')[0]
                                    if isinstance(label,str) and label.strip():results.append(AppEntry(label.strip(),'','Programa instalado'))
                        except OSError:continue
            except OSError:continue
    return results


def discover_installed():
    if os.name!='nt':return [],'Biblioteca de Inicio disponible en Windows. Procesos activos disponibles en este equipo.'
    fallback=registry_apps()
    powershell=os.path.join(os.environ.get('SystemRoot',r'C:\Windows'),'System32','WindowsPowerShell','v1.0','powershell.exe')
    try:
        encoded=base64.b64encode(_PS_QUERY.encode('utf-16-le')).decode('ascii')
        proc=subprocess.run([powershell,'-NoProfile','-NonInteractive','-EncodedCommand',encoded],stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=25,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),check=True)
        return decode_discovery(proc.stdout.decode('utf-8-sig'))+fallback,None
    except (subprocess.SubprocessError,OSError,UnicodeError,ValueError):
        return fallback,'Inicio no disponible; mostrando registro de aplicaciones y procesos activos.'


def combined(installed, running, saved=()):
    by_path={}
    unresolved={}
    for e in installed:
        if e.path:
            key=executable_key(e.path)
            if key not in by_path:by_path[key]=e
        else:unresolved.setdefault(e.name.casefold(),e)
    for path in saved:
        if not path:continue
        key=executable_key(path)
        by_path.setdefault(key,AppEntry(ntpath.basename(path),path,'Perfil guardado'))
    for p in running:
        path=p.get('path') or ''
        if not path:continue
        key=executable_key(path)
        old=by_path.get(key)
        by_path[key]=AppEntry(old.name if old else (p.get('name') or ntpath.basename(path)),path,old.source if old else 'En ejecución',True)
    resolved_names={e.name.casefold() for e in by_path.values()}
    return sorted([*by_path.values(),*(e for key,e in unresolved.items() if key not in resolved_names)],key=lambda e:(not e.running,e.name.casefold(),e.path.casefold()))


def filter_apps(entries, query='', active_only=False):
    words=query.casefold().split()
    return [e for e in entries if (not active_only or e.running) and all(w in (e.name+' '+ntpath.basename(e.path)+' '+e.source).casefold() for w in words)]
