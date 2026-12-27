"""Small optional native title styling and read-only app telemetry grouping."""
import os
from .monitor import executable_key

def dark_title(root):
    if os.name!='nt':return False
    try:
        import ctypes as c
        from ctypes import wintypes as w
        user=c.WinDLL('user32',use_last_error=True);dwm=c.WinDLL('dwmapi')
        user.GetAncestor.argtypes=[w.HWND,w.UINT];user.GetAncestor.restype=w.HWND
        dwm.DwmSetWindowAttribute.argtypes=[w.HWND,w.DWORD,c.c_void_p,w.DWORD];dwm.DwmSetWindowAttribute.restype=c.c_long
        root.update_idletasks()
        hwnd=user.GetAncestor(root.winfo_id(),2) or root.winfo_id()
        value=c.c_int(1)
        for attribute in (20,19):
            if dwm.DwmSetWindowAttribute(hwnd,attribute,c.byref(value),c.sizeof(value))==0:return True
    except (OSError,AttributeError,ValueError):pass
    return False

def grouped_usage(rows):
    result={}
    for r in rows:
        path=r.get('path')
        if not path:continue
        key=executable_key(path)
        item=result.setdefault(key,{'ram':0.,'cpu':0.,'cpu_known':False,'count':0})
        item['ram']+=r.get('rss_mib') or 0;item['count']+=1
        if r.get('cpu_percent') is not None:item['cpu']+=r['cpu_percent'];item['cpu_known']=True
    return result

def comparison_delta(before,after,lower_better=False):
    if not before:return None, 'neutral'
    percent=(after-before)*100/before
    good=percent<0 if lower_better else percent>0
    return percent, 'neutral' if abs(percent)<0.05 else ('good' if good else 'bad')

def format_memory(mib):
    """Windows-style display: GB/MB use binary units; storage/telemetry stays MiB."""
    if mib is None:return '—'
    value=max(0,float(mib))
    return f'{value/1024:.2f} GB' if value>=1024 else f'{value:,.0f} MB'
