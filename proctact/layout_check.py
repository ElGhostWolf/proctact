"""Non-mutating real-Tk resize regression for Windows, using isolated settings."""
from __future__ import annotations
import json, os, tempfile, traceback
from pathlib import Path
import tkinter as tk
from tkinter import ttk
from .gui import App, Pill
from .i18n import set_language
from .profile_ui import ProfileDialog, PressureDialog

def descendants(parent):
    for w in parent.winfo_children():
        yield w
        yield from descendants(w)

def assert_controls(container, label):
    """Every active control must have a full requested rectangle inside ancestors."""
    count=0
    for w in descendants(container):
        if not isinstance(w,(Pill,ttk.Button,ttk.Combobox,ttk.Entry,tk.Checkbutton)):continue
        count+=1
        if not w.winfo_ismapped():raise AssertionError(f'{label}: control not mapped: {w}')
        if w.winfo_width()<w.winfo_reqwidth()-2 or w.winfo_height()<w.winfo_reqheight()-2:
            # Entries may legitimately shrink horizontally; they must remain tall and usable.
            if not isinstance(w,ttk.Entry) or w.winfo_width()<42 or w.winfo_height()<w.winfo_reqheight()-2:
                raise AssertionError(f'{label}: clipped control {w}: {w.winfo_width()}x{w.winfo_height()} requested {w.winfo_reqwidth()}x{w.winfo_reqheight()}')
        x,y=w.winfo_rootx(),w.winfo_rooty();endx=x+w.winfo_width();endy=y+w.winfo_height()
        p=w.master
        while p is not None:
            px,py=p.winfo_rootx(),p.winfo_rooty()
            if x<px-2 or y<py-2 or endx>px+p.winfo_width()+2 or endy>py+p.winfo_height()+2:
                raise AssertionError(f'{label}: {w} extends outside {p}')
            if p==container:break
            p=p.master
        if isinstance(w,Pill):
            bbox=w.bbox('all')
            if bbox and (bbox[0]<-2 or bbox[1]<-2 or bbox[2]>w.winfo_width()+2 or bbox[3]>w.winfo_height()+2):
                raise AssertionError(f'{label}: button label exceeds canvas: {w.label}')
    if count==0:raise AssertionError(f'{label}: no controls found')
    return count

def resize(root,w,h):
    root.wm_state('normal');root.geometry(f'{w}x{h}');root.update_idletasks();root.update()
    assert root.wm_state()=='normal'
    return root.winfo_width(),root.winfo_height()

def check_scale(pct,folder):
    original=os.environ.get('LOCALAPPDATA')
    os.environ['LOCALAPPDATA']=str(folder)
    old_refresh=App.refresh_discovery;old_tick=App.tick
    App.refresh_discovery=lambda self:None
    App.tick=lambda self:None
    root=None;app=None
    try:
        root=tk.Tk();root.tk.call('tk','scaling',96*(pct/100)/72)
        app=App(root);root.title(f'ProcTact layout check {pct}% (isolated)')
        app.target=r'C:\LayoutTest\Game.exe';app.target_name='Layout test target'
        app.profile_details[app.target]={'name':app.target_name,'excluded':[]}
        rows=[{'pid':1000+i,'name':f'LayoutTest{i}.exe','path':fr'C:\LayoutTest\LayoutTest{i}.exe',
               'rss_mib':512+i,'cpu_percent':1.5,'target':False,'watched':False,'io_kib_s':0} for i in range(24)]
        app.latest={'processes':rows,'target_running':False,'cpu_percent':43.5,'memory_available_mib':7900,
                    'memory_total_mib':16384,'memory_used_percent':51.8,'timestamp':'fixture','skipped_processes':0}
        app.vis={row['pid'] for row in rows};app.rebuild();app.update_ui()
        minimum=app.root.minsize();w,h=minimum
        normal_w=max(w,1090);normal_h=max(h+78,820)
        assert normal_h<root.winfo_screenheight()-25,f'Minimum exceeds available screen: {minimum}'
        screen=[root.winfo_screenwidth(),root.winfo_screenheight()]
        normal=resize(root,normal_w,normal_h)
        tests={}
        for name,table in [('Optimizar',app.quick_tree),('Aplicaciones',app.app_tree),('Rendimiento',app.output)]:
            app.show(name);resize(root,normal_w,normal_h)
            initial=table.winfo_height();normal_controls=assert_controls(app.pages[name],name+' normal')
            actual=resize(root,w,h)
            assert actual[0]>=w-2 and actual[1]>=h-2
            final=table.winfo_height();min_controls=assert_controls(app.pages[name],name+' minimum')
            assert final<initial,f'{name}: flexible content did not shrink ({initial}, {final})'
            if isinstance(table,ttk.Treeview):
                yview=table.yview()
                assert table.get_children() and yview[1]<1.0,f'{name}: list should scroll at minimum {yview}'
                table.yview_moveto(1.0);root.update_idletasks()
                assert table.yview()[1]>.99,'Scrollbar could not reach bottom'
                table.yview_moveto(0)
            tests[name]={'normal_height':initial,'minimum_height':final,'controls_normal':normal_controls,'controls_minimum':min_controls}
        app.show('Optimizar');root.update()
        rule=ProfileDialog(app);root.update()
        dw,dh=rule.dialog.minsize();rule.dialog.geometry(f'{dw}x{dh}');root.update()
        count=assert_controls(rule.dialog,'Rules minimum')
        assert rule.footer.winfo_ismapped()
        rule.dialog.destroy();root.update()
        pd=PressureDialog(app);root.update()
        pw,ph=pd.dialog.minsize();pd.dialog.geometry(f'{pw}x{ph}');root.update()
        pressure_count=assert_controls(pd.dialog,'Pressure minimum');pd.dialog.destroy();root.update()
        return {'simulated_windows_scaling_percent':pct,'tk_scaling':float(root.tk.call('tk','scaling')),
                'screen':screen,'minimum_client_size':list(minimum),'normal_client_size':list(normal),
                'pages':tests,'rules_minimum':[dw,dh],'rules_controls':count,
                'pressure_minimum':[pw,ph],'pressure_controls':pressure_count,'passed':True}
    finally:
        if root:
            try:
                for callback in root.tk.call('after','info'):root.after_cancel(callback)
            except tk.TclError:pass
        if app:
            try:app.close()
            except Exception:root.destroy()
        elif root:root.destroy()
        App.refresh_discovery=old_refresh;App.tick=old_tick
        if original is None:os.environ.pop('LOCALAPPDATA',None)
        else:os.environ['LOCALAPPDATA']=original
        set_language('es')

def run_checks(path):
    result={'scaling_method':'Tk scaling at 96/120 DPI; Windows display settings unchanged','checks':[],'passed':False}
    try:
        with tempfile.TemporaryDirectory(prefix='proctact-layout-') as d:
            for pct in (100,125):
                result['checks'].append(check_scale(pct,Path(d)/str(pct)))
        result['passed']=True
    except Exception as exc:
        result['error']=str(exc);traceback.print_exc()
    Path(path).write_text(json.dumps(result,indent=2),encoding='utf-8')
    if not result['passed']:raise RuntimeError(result.get('error','Layout check failed'))
