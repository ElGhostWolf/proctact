"""Windows tray integration; all GUI mutations dispatched through a queue."""
import os
import threading
from .icons import brand_icon
from .i18n import T

class Tray:
    def __init__(self,queue):self.queue=queue;self.icon=None;self.ready=threading.Event()
    def start(self):
        if os.name!='nt':return False
        if self.icon:return self.ready.is_set()
        try:
            import pystray
            self.icon=pystray.Icon('ProcTact',brand_icon(),'ProcTact',menu=pystray.Menu(
                pystray.MenuItem(T('Abrir ProcTact'),lambda icon,item:self.queue.put('show'),default=True),
                pystray.MenuItem(T('Detener y restaurar'),lambda icon,item:self.queue.put('restore')),
                pystray.MenuItem(T('Salir'),lambda icon,item:self.queue.put('exit'))))
            def setup(icon):
                try:icon.visible=True;self.ready.set()
                except Exception:self.queue.put('tray_error')
            def worker():
                try:self.icon.run(setup=setup)
                except Exception:self.queue.put('tray_error')
            threading.Thread(target=worker,daemon=True).start();return True
        except (ImportError,OSError,RuntimeError):self.icon=None;return False
    def stop(self):
        if self.icon:
            try:self.icon.stop()
            except Exception:pass
            self.icon=None;self.ready.clear()
