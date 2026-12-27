"""Packaged desktop entry point and a non-mutating Windows build smoke test."""
import json
import os
import sys
from pathlib import Path
from proctact import __version__
from proctact.gui import run


def smoke(path):
    import tkinter
    import psutil
    import PIL
    from proctact.i18n import set_language, T
    from proctact.icons import executable_icon
    tcl=tkinter.Tcl().eval('info patchlevel')
    set_language('en');assert T('Optimizar')=='Optimize'
    set_language('es');assert T('Optimizar')=='Optimizar'
    report={'version':__version__,'platform':os.name,'frozen':bool(getattr(sys,'frozen',False)),'tcl_version':tcl,'psutil':psutil.__version__,'pillow':PIL.__version__,'language_switch':True}
    if os.name=='nt':
        import pystray
        report['tray_backend']=pystray.Icon.__module__
        report['executable_icon']=executable_icon(sys.executable) is not None
    Path(path).write_text(json.dumps(report,indent=2),encoding='utf-8')

if __name__=='__main__':
    if len(sys.argv)==3 and sys.argv[1]=='--smoke-check':smoke(sys.argv[2])
    elif len(sys.argv)==3 and sys.argv[1]=='--layout-check':
        from proctact.layout_check import run_checks
        run_checks(sys.argv[2])
    else:run()
