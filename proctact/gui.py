"""ProcTact desktop launcher. Win32 discovery, reversible boost, offline benchmarks."""
from __future__ import annotations
import json, os, ntpath, queue, threading, math, time
from PIL import ImageTk
from collections import deque
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox as _messagebox, font as tkfont
import psutil
from . import __version__
from .monitor import Sampler, public_sample, executable_key
from .benchmark import COLUMNS, compare, format_comparison, localized_error
from .library import discover_installed, combined, filter_apps, AppEntry
from .automation import visible_app_pids, user_app_list, automatic_candidates, safe_target, AUTO_APPS
from .boost import Boost, WindowsBackend, Journal, ExclusiveLock
from .intelligence import PressurePolicy, select_profile, session_summary
from .icons import executable_icon, brand_icon
from .tray import Tray
from .i18n import T, L, set_language, language
from .catalog import ProfileRules, category_of, ACTIONS
from .resource_pressure import thresholds, pressure
from .profile_ui import ProfileDialog, PressureDialog, category_label, action_label
from .ui_helpers import dark_title, grouped_usage, comparison_delta, format_memory
from .session_close import GracefulSession, WinCloseBackend, ClosedApps
from .layout import flexible_column, fit_main

BG='#0b1422'; HEADER='#101d2e'; CARD='#15263a'; CARD2='#1c3349'; TXT='#eff7ff'; MUTED='#a6bacd'; ACCENT='#69e8b6'; DARK='#102b29'; BORDER='#2a4359'; WARNING='#ffd285'
FONT='Segoe UI'

class LocalMessageBox:
    def __getattr__(self,name):
        fn=getattr(_messagebox,name)
        return lambda title,message,*a,**kw:fn(T(title),T(message),*a,**kw)
messagebox=LocalMessageBox()


def text(parent, value, size=11, color=TXT, bold=False, bg=BG, **kw):
    return tk.Label(parent,text=T(value),font=(FONT,size,'bold' if bold else 'normal'),bg=bg,fg=color,anchor='w',**kw)


def rounded(c,x1,y1,x2,y2,r,fill,outline='',tags='bg'):
    r=max(0,min(r,(x2-x1)//2,(y2-y1)//2))
    return c.create_polygon(x1+r,y1,x2-r,y1,x2,y1,x2,y1+r,x2,y2-r,x2,y2,x2-r,y2,x1+r,y2,x1,y2,x1,y2-r,x1,y1+r,x1,y1,smooth=True,splinesteps=24,fill=fill,outline=outline,tags=tags)


class Pill(tk.Canvas):
    def __init__(self,parent,label,command,width=155,height=42,accent=False,bg=BG):
        metrics=tkfont.Font(root=parent,font=(FONT,11,'bold'))
        width=max(width,metrics.measure(T(label))+24);height=max(height,metrics.metrics('linespace')+12)
        super().__init__(parent,width=width,height=height,bg=bg,highlightthickness=0,bd=0,takefocus=1,cursor='hand2')
        self.label=label;self.command=command;self.accent=accent;self.hover=False;self.enabled=True;self.focused=False
        self.bind('<Configure>',lambda e:self.paint());self.bind('<Enter>',lambda e:self.mark(True));self.bind('<Leave>',lambda e:self.mark(False))
        self.bind('<Button-1>',lambda e:self.invoke());self.bind('<space>',lambda e:self.invoke());self.bind('<Return>',lambda e:self.invoke())
        self.bind('<FocusIn>',lambda e:self.focus(True));self.bind('<FocusOut>',lambda e:self.focus(False))
    def focus(self,v):self.focused=v;self.paint()
    def mark(self,v):self.hover=v;self.paint()
    def invoke(self):
        if self.enabled:self.command()
    def set(self,label=None,accent=None,enabled=None):
        if label is not None:self.label=label
        if accent is not None:self.accent=accent
        if enabled is not None:self.enabled=enabled
        self.configure(cursor='hand2' if self.enabled else 'arrow');self.paint()
    def paint(self):
        self.delete('all');w=max(2,self.winfo_width());h=max(2,self.winfo_height());
        fill=('#97f4cf' if self.hover else ACCENT) if self.accent else ('#29455d' if self.hover else CARD2)
        fg='#09241b' if self.accent else TXT
        if not self.enabled:fill='#243345';fg=MUTED
        rounded(self,2,2,w-2,h-2,min(22,h//2),fill,outline=ACCENT if self.focused else '',tags='pill')
        self.create_text(w/2,h/2,text=T(self.label),fill=fg,font=(FONT,11,'bold'))


class Stat(tk.Canvas):
    def __init__(self,parent,label,value='—',color=TXT):
        super().__init__(parent,height=100,width=190,bg=BG,bd=0,highlightthickness=0)
        self.label=label;self.value=value;self.color=color;self.subtitle='';self.progress=None
        self.bind('<Configure>',lambda e:self.paint())
    def set(self,value,subtitle='',progress=None):self.value=str(value);self.subtitle=subtitle;self.progress=progress;self.paint()
    def paint(self):
        self.delete('all');w=self.winfo_width();h=self.winfo_height();rounded(self,1,1,w-1,h-1,16,CARD,outline=BORDER)
        self.create_text(20,17,text=T(self.label),anchor='nw',font=(FONT,10,'bold'),fill=MUTED)
        self.create_text(18,35,text=self.value,anchor='nw',font=(FONT,20,'bold'),fill=self.color,width=max(80,w-36))
        self.create_text(18,65,text=self.subtitle,anchor='nw',font=(FONT,9),fill=MUTED,width=max(80,w-36))
        if self.progress is not None:
            self.create_rectangle(18,h-10,w-18,h-7,fill=CARD2,outline='')
            self.create_rectangle(18,h-10,18+(w-36)*max(0,min(100,self.progress))/100,h-7,fill=self.color,outline='')


class Hero(tk.Canvas):
    def __init__(self,parent):
        super().__init__(parent,height=166,bg=BG,bd=0,highlightthickness=0)
        self.title='Listo para jugar';self.subtitle='Selecciona un juego o launcher';self.badge='MODO AUTOMÁTICO';self.bind('<Configure>',lambda e:self.paint())
    def set(self,title,subtitle,badge):self.title=title;self.subtitle=subtitle;self.badge=badge;self.paint()
    def paint(self):
        self.delete('all');w=self.winfo_width();h=self.winfo_height()
        if w<50:return
        # Original abstract performance motif: gradient and concentric telemetry arcs.
        rounded(self,1,1,w-1,h-1,26,'#183c4a')
        for i in range(28):
            f=i/27;rgb=tuple(round(a+(b-a)*f) for a,b in zip((18,42,57),(14,77,71)))
            x=29+(w-58)*i/28;ex=29+(w-58)*(i+1)/28
            self.create_rectangle(x,2,ex+1,h-2,fill='#%02x%02x%02x'%rgb,outline='')
        cx=w*.79;cy=h*.52
        for r,col in [(76,'#328775'),(60,'#3da88a'),(44,'#55cba0'),(30,'#87dec1')]:
            self.create_arc(cx-r,cy-r,cx+r,cy+r,start=20,extent=280,style='arc',outline=col,width=3)
        pts=[]
        for i,v in enumerate([.73,.65,.76,.39,.55,.28,.49,.21,.45,.18]):pts.extend([w*.62+i*(w*.33/9),h*v])
        self.create_line(*pts,fill='#76e8b3',width=3,smooth=True)
        rounded(self,25,12,195,37,13,'#12372f');self.create_text(110,25,text=T(self.badge),fill='#9df1cd',font=(FONT,9,'bold'))
        self.create_text(28,48,text=T(self.title),anchor='nw',fill=TXT,font=(FONT,25,'bold'),width=int(w*.62))
        self.create_text(30,93,text=T(self.subtitle),anchor='nw',fill='#bbdfd9',font=(FONT,12),width=int(w*.60))
        self.create_text(30,h-16,text=L('Prioridad reversible · Cierre voluntario · Datos locales','Reversible priority · Opt-in close · Local data'),anchor='w',fill='#c2e6db',font=(FONT,10,'bold'))


class App:
    def __init__(self,root):
        self.root=root;root.title(f'ProcTact {__version__}');root.geometry('1090x820');root.configure(bg=BG)
        self.profile_file=Path(os.environ.get('LOCALAPPDATA',str(Path.home()/'.local'/'share')))/'ProcTact'/'profiles.json'
        self.profiles={};self.profile_details={};self.excluded=set();self.target='';self.target_name='';self.boost=None;self.lock=None;self.error='';self.latest=None
        self.rules=ProfileRules();self.close_manager=None;self.close_prompted=False;self.pressure_window=None;self.close_status='';self.background_candidates=[];self.profile_dialog_open=False
        self.policy=PressurePolicy();self.smart=True;self.auto_profiles=False;self.session_started=None;self.session_target='';self.event_start=0;self.last_summary=None
        self.baseline=deque(maxlen=15);self.baseline_target='';self.session_baseline=[]
        self.tray_q=queue.Queue();self.tray=Tray(self.tray_q);self.tray_pending=False;self.tray_deadline=0
        self.icon_queue=queue.Queue();self.icon_results=queue.Queue();self.icon_cache={};self.icon_pending=set()
        self.brand_image=ImageTk.PhotoImage(brand_icon(32),master=root);self.window_icon=ImageTk.PhotoImage(brand_icon(48),master=root);root.iconphoto(True,self.window_icon)
        self.installed=[];self.entries=[];self.user_apps=[];self.candidates=[];self.vis=set();self.session=deque(maxlen=3600);self.q=queue.Queue();self.discovery_busy=False;self.discovery_note='Buscando aplicaciones…';self.report=None
        try:
            if self.profile_file.exists():
                raw=json.loads(self.profile_file.read_text(encoding='utf-8'))
                if isinstance(raw,dict):self.profiles={p:v for p,v in raw.items() if isinstance(p,str) and safe_target(p) and isinstance(v,list)}
            if self.profiles:
                self.target=next(reversed(self.profiles));self.target_name=ntpath.basename(self.target)
            config=self.profile_file.with_name('automatic-settings.json')
            if config.exists():
                raw=json.loads(config.read_text(encoding='utf-8'));set_language(raw.get('language','es'))
                self.smart=bool(raw.get('smart',True));self.auto_profiles=bool(raw.get('auto_profiles',False))
                details=raw.get('profiles',{})
                if isinstance(details,dict):
                    for path,settings in details.items():
                        if isinstance(path,str) and safe_target(path) and isinstance(settings,dict):
                            self.profile_details[path]={'name':str(settings.get('name') or ntpath.basename(path)), 'excluded':[p for p in settings.get('excluded',[]) if isinstance(p,str)],'rules':settings.get('rules',{})}
                            self.profiles.setdefault(path,[])
                p=raw.get('last_target','')
                if isinstance(p,str) and safe_target(p):self.target=p;self.target_name=ntpath.basename(p);self.profiles.setdefault(p,[])
                if self.target and self.target not in self.profile_details:
                    self.profile_details[self.target]={'name':self.target_name,'excluded':[p for p in raw.get('excluded',[]) if isinstance(p,str)]}
                self.load_profile_details(self.target)
            try:self.last_summary=json.loads(self.profile_file.with_name('last-session.json').read_text(encoding='utf-8'))
            except (OSError,ValueError):pass
        except (OSError,ValueError,TypeError,AttributeError):pass
        try:
            backend=WindowsBackend()
            if backend.supported:
                self.lock=ExclusiveLock(self.profile_file.parent/'priority.lock');self.boost=Boost(Journal(self.profile_file.parent/'priority-journal.json'),backend)
                if not self.boost.restore_all():self.error='Restauración pendiente. Pulsa Restaurar.'
                try:self.close_manager=GracefulSession(WinCloseBackend(),ClosedApps(self.profile_file.parent/'closed-apps.json'))
                except (OSError,ValueError,psutil.Error):self.close_status=L('Registro de cierre no disponible; cierres deshabilitados.','Close history unavailable; closing disabled.')
            else:self.error='Modo de demostración: ajustes reales solo en Windows.'
        except (OSError,ValueError,TypeError,RuntimeError,psutil.Error) as e:self.error='Optimización no disponible: '+str(e)
        self.configure_policy();self.sampler=Sampler();root.protocol('WM_DELETE_WINDOW',self.close)
        self.build_ui();dark_title(root)
        root.after(80,self.refresh_discovery);root.after(150,self.poll);root.after(100,self.tick);root.after(150,self.poll_tray);root.after(200,self.poll_icons)
        threading.Thread(target=self.icon_worker,daemon=True).start()

    def build_ui(self):
        root=self.root
        self.setup_style()
        header=tk.Frame(root,bg=HEADER,padx=22,pady=12);header.pack(fill='x')
        logo=tk.Canvas(header,width=44,height=42,bg=HEADER,bd=0,highlightthickness=0);logo.pack(side='left');rounded(logo,2,2,42,40,12,ACCENT);logo.create_text(22,21,text='PT',font=(FONT,12,'bold'),fill=DARK)
        text(header,'ProcTact',18,bold=True,bg=HEADER).pack(side='left',padx=(7,25))
        nav=tk.Frame(header,bg=HEADER);nav.pack(side='left',expand=True)
        self.nav={};self.pages={}
        for name in ('Optimizar','Aplicaciones','Rendimiento'):
            button=Pill(nav,name,lambda n=name:self.show(n),width=140,height=40,bg=HEADER);button.pack(side='left',padx=3);self.nav[name]=button
        text(header,'v'+__version__,10,MUTED,bg=HEADER).pack(side='right')
        Pill(header,L('English','Español'),self.switch_language,width=95,height=38,bg=HEADER).pack(side='right',padx=8)
        self.body=tk.Frame(root,bg=BG,padx=24,pady=18);self.body.pack(fill='both',expand=True)
        for name in self.nav:self.pages[name]=tk.Frame(self.body,bg=BG)
        self.home(self.pages['Optimizar']);self.apps(self.pages['Aplicaciones']);self.bench(self.pages['Rendimiento'])
        self.show('Optimizar');self.window_minimum=fit_main(root,header,self.pages.values())

    def switch_language(self):
        if self.locked():messagebox.showinfo('ProcTact','Detén y restaura antes de cambiar el idioma.');return
        previous=getattr(self,'page','Optimizar');data=(self.before.get(),self.after.get(),self.column.get(),self.filter.get())
        self.tray.stop();self.tray_pending=False
        set_language('es' if language()=='en' else 'en');self.save_settings()
        for widget in self.root.winfo_children():widget.destroy()
        self.build_ui();self.before.set(data[0]);self.after.set(data[1]);self.column.set(data[2]);self.filter.set(data[3])
        if self.report:self.show_comparison()
        self.show(previous)

    def setup_style(self):
        st=ttk.Style(self.root);st.theme_use('clam')
        st.configure('.',background=CARD,foreground=TXT,font=(FONT,10),borderwidth=0,bordercolor=CARD,lightcolor=CARD,darkcolor=CARD)
        st.configure('TEntry',fieldbackground=CARD2,foreground=TXT,insertcolor=TXT,padding=10)
        st.configure('TCombobox',fieldbackground=CARD2,foreground=TXT,padding=6);st.map('TCombobox',fieldbackground=[('readonly',CARD2)],foreground=[('readonly',TXT)])
        st.configure('Treeview',background=CARD,fieldbackground=CARD,foreground=TXT,rowheight=37,borderwidth=0,relief='flat')
        st.map('Treeview',background=[('selected','#2b5361')],foreground=[('selected',TXT)])
        st.configure('Treeview.Heading',background=CARD,foreground=MUTED,borderwidth=0,relief='flat',padding=8)
        st.configure('Vertical.TScrollbar',background=CARD2,troughcolor=BG,arrowcolor=MUTED,bordercolor=CARD,lightcolor=CARD2,darkcolor=CARD2)

    def show(self,name):
        for page in self.pages.values():page.pack_forget()
        self.pages[name].pack(fill='both',expand=True)
        for n,b in self.nav.items():b.set(accent=n==name)
        self.page=name;self.update_ui()
    def home(self,p):
        self.hero=Hero(p);self.hero.pack(fill='x',pady=(0,9))
        row=tk.Frame(p,bg=BG);row.pack(fill='x',pady=(0,9))
        self.select_button=Pill(row,'Elegir juego',lambda:self.show('Aplicaciones'),width=178,height=50);self.select_button.pack(side='left')
        Pill(row,'Bandeja',self.hide_to_tray,width=105,height=50).pack(side='left',padx=8)
        self.action=Pill(row,'Activar optimización',self.toggle,width=230,height=50,accent=True);self.action.pack(side='right')
        self.restore=Pill(row,'Restaurar',self.restore_now,width=120,height=50);self.restore.pack(side='right',padx=10)
        stats=tk.Frame(p,bg=BG);stats.pack(fill='x',pady=(0,8))
        self.stat_cpu=Stat(stats,'CPU DEL EQUIPO');self.stat_ram=Stat(stats,'RAM DISPONIBLE');self.stat_apps=Stat(stats,'AJUSTES VERIFICADOS','0',ACCENT)
        for i,x in enumerate((self.stat_cpu,self.stat_ram,self.stat_apps)):x.pack(side='left',fill='x',expand=True,padx=(0,6) if i==0 else (6,0) if i==2 else 6)
        extras=tk.Frame(p,bg=BG);extras.pack(fill='x',pady=(0,6))
        self.ram_status=text(extras,'',10,MUTED);self.ram_status.pack(side='left',fill='x',expand=True)
        Pill(extras,L('Ver presión','View pressure'),self.open_pressure,width=135,height=34).pack(side='right')
        self.reopen_button=Pill(extras,L('Reabrir apps','Reopen apps'),self.reopen_apps,width=130,height=34);self.reopen_button.pack(side='right',padx=6)
        self.close_button=Pill(extras,L('Cierre limpio','Graceful close'),self.prompt_close,width=135,height=34);self.close_button.pack(side='right')
        panel=tk.Frame(p,bg=BG);panel.pack(fill='x')
        text(panel,'Modo automático',15,bold=True).pack(anchor='w')
        self.auto_status=text(panel,'Selecciona un juego para comenzar.',12,MUTED,height=2,wraplength=960,justify='left');self.auto_status.pack(fill='x',pady=(4,6))
        self.detected=text(panel,'',11,ACCENT,height=1,wraplength=960,justify='left');self.detected.pack(fill='x',pady=(0,4))
        self.last_event=text(panel,'',10,MUTED,height=1,wraplength=960,justify='left');self.last_event.pack(fill='x')
        self.last_report=text(panel,'',10,MUTED,height=1,wraplength=960,justify='left');self.last_report.pack(fill='x',pady=(5,0))
        text(p,L('Apps de fondo activas','Running background apps'),12,bold=True).pack(anchor='w',pady=(8,2))
        small=tk.Frame(p,bg=CARD);small.pack(fill='both',expand=True)
        self.quick_tree=ttk.Treeview(small,columns=('name','ram','cpu','action'),show='headings',height=4,selectmode='browse')
        for key,label,width in [('name',L('Aplicación','Application'),360),('ram','RAM RSS',115),('cpu','CPU %',100),('action',L('Acción','Action'),200)]:
            self.quick_tree.heading(key,text=label);self.quick_tree.column(key,width=width)
        self.quick_tree.pack(fill='both',expand=True,side='left');sc=ttk.Scrollbar(small,orient='vertical',command=self.quick_tree.yview);self.quick_tree.configure(yscrollcommand=sc.set);sc.pack(side='right',fill='y')
        self.quick_tree.bind('<Double-1>',lambda e:self.quick_configure());self.quick_tree.bind('<<TreeviewSelect>>',self.quick_selection)
        quick=tk.Frame(p,bg=BG);quick.pack(fill='x',pady=(4,0))
        self.quick_action=tk.StringVar(value=action_label('keep'))
        Pill(quick,L('Reglas completas','All rules'),self.open_rules,width=142,height=32).pack(side='left',padx=(0,4))
        controls=tk.Frame(quick,bg=BG);controls.pack(side='right')
        self.quick_apply=Pill(controls,L('Guardar acción','Save action'),self.quick_set,width=138,height=32);self.quick_apply.pack(side='right',padx=(6,0))
        ttk.Combobox(controls,textvariable=self.quick_action,values=[action_label(a) for a in ACTIONS],state='readonly',width=15).pack(side='right')
        self.quick_label=text(controls,L('Selecciona una app','Select an app'),9,MUTED);self.quick_label.pack(side='right',padx=6)
        self.quick_selected_path='';self.home_flexible=small;self.quick_footer=quick
        text(quick,L('RSS no equivale a RAM liberable.','RSS is not reclaimable RAM.'),9,MUTED).pack(side='left',padx=6)

        flexible_column(p,small,height=76)

    def apps(self,p):
        text(p,'Elige qué quieres optimizar',22,bold=True).pack(anchor='w')
        text(p,'Juegos y aplicaciones de escritorio. No se enumeran los servicios del sistema.',11,MUTED).pack(anchor='w',pady=(2,14))
        tools=tk.Frame(p,bg=BG);tools.pack(fill='x',pady=(0,10))
        self.search_hint=L('Buscar juego o aplicación…','Search game or application…');self.search=tk.StringVar(value=self.search_hint);self.search.trace_add('write',lambda *a:self.render_apps())
        text(tools,'⌕',16,MUTED).pack(side='left',padx=(0,5));search_entry=ttk.Entry(tools,textvariable=self.search);search_entry.pack(side='left',fill='x',expand=True)
        search_entry.bind('<FocusIn>',lambda e:self.search.set('') if self.search.get()==self.search_hint else None)
        search_entry.bind('<FocusOut>',lambda e:self.search.set(self.search_hint) if not self.search.get().strip() else None)
        self.active_only=tk.BooleanVar(value=False)
        cb=tk.Checkbutton(tools,text=T('En ejecución'),variable=self.active_only,command=self.render_apps,bg=BG,fg=MUTED,activebackground=BG,activeforeground=TXT,selectcolor=CARD2);cb.pack(side='left',padx=10)
        Pill(tools,'Actualizar',self.refresh_discovery,width=115).pack(side='left',padx=4)
        Pill(tools,'Añadir .exe',self.manual,width=125).pack(side='left',padx=(4,0))
        self.apps_note=text(p,'',10,MUTED,wraplength=940);self.apps_note.pack(anchor='w',pady=(0,8))
        box=tk.Frame(p,bg=CARD);box.pack(fill='both',expand=True)
        self.app_rows={};self.app_tree=ttk.Treeview(box,columns=('name','state','category','ram','cpu','action'),show='tree headings',selectmode='browse')
        self.app_tree.heading('#0',text='');self.app_tree.column('#0',width=48,minwidth=48,stretch=False,anchor='center')
        for key,label,width in [('name','Aplicación',230),('state','Estado',105),('category',L('Categoría','Category'),160),('ram','RAM',85),('cpu','CPU %',75),('action',L('Acción','Action'),130)]:self.app_tree.heading(key,text=T(label));self.app_tree.column(key,width=width,anchor='w')
        scroll=ttk.Scrollbar(box,orient='vertical',command=self.app_tree.yview);self.app_tree.configure(yscrollcommand=scroll.set);self.app_tree.pack(side='left',fill='both',expand=True);scroll.pack(side='right',fill='y')
        self.app_tree.bind('<Double-1>',lambda e:self.select_app());self.app_tree.bind('<Return>',lambda e:self.select_app())
        row=tk.Frame(p,bg=BG);row.pack(fill='x',pady=12)
        Pill(row,L('Reglas de fondo','Background rules'),self.open_rules,width=200).pack(side='left')
        self.mode_button=Pill(row,'Modo inteligente' if self.smart else 'Modo directo',self.toggle_mode,width=150);self.mode_button.pack(side='left',padx=8)
        self.auto_button=Pill(row,'Perfiles auto: sí' if self.auto_profiles else 'Perfiles auto: no',self.toggle_profiles,width=150);self.auto_button.pack(side='left')
        Pill(row,'Seleccionar y volver',self.select_app,width=220,accent=True).pack(side='right')
        text(p,'Si no aparece un juego portable, ábrelo, pulsa Actualizar y selecciónalo. También puedes añadir su .exe.',10,MUTED,wraplength=960).pack(anchor='w')

        self.apps_flexible=box;self.apps_footer=row;flexible_column(p,box,height=84)

    def bench(self,p):
        text(p,'Medir el rendimiento',22,bold=True).pack(anchor='w')
        text(p,'Compara dos capturas del mismo juego en PresentMon. No atribuye automáticamente los cambios al optimizador.',11,MUTED,wraplength=950).pack(anchor='w',pady=(2,12))
        self.before=tk.StringVar();self.after=tk.StringVar();self.column=tk.StringVar(value=COLUMNS[0]);self.filter=tk.StringVar()
        for label,var in [('Captura sin optimización',self.before),('Captura con optimización',self.after)]:
            text(p,label,11,bold=True).pack(anchor='w');row=tk.Frame(p,bg=BG);row.pack(fill='x',pady=(4,10));ttk.Entry(row,textvariable=var,state='readonly').pack(side='left',fill='x',expand=True);Pill(row,'Elegir CSV',lambda v=var:self.pick_csv(v),width=135).pack(side='left',padx=(8,0))
        row=tk.Frame(p,bg=BG);row.pack(fill='x',pady=4)
        text(row,'Métrica de cuadros',10,MUTED).pack(side='left',padx=(0,8));ttk.Combobox(row,textvariable=self.column,values=COLUMNS,state='readonly',width=26).pack(side='left')
        text(row,'Filtro de aplicación',10,MUTED).pack(side='left',padx=(14,6));ttk.Entry(row,textvariable=self.filter).pack(side='left',fill='x',expand=True)
        row=tk.Frame(p,bg=BG);row.pack(fill='x',pady=(8,10));Pill(row,'Comparar',self.compare,width=140,accent=True).pack(side='right');Pill(row,'Exportar sesión',self.export_session,width=155).pack(side='left');Pill(row,'Exportar A/B',self.export_comparison,width=150).pack(side='left',padx=8);Pill(row,'Último informe',self.export_last,width=145).pack(side='left')
        metrics=tk.Frame(p,bg=BG);metrics.pack(fill='x',pady=(0,7))
        self.benchmark_cards={}
        for key,label in [('average_fps',L('FPS PROMEDIO','AVERAGE FPS')),('one_percent_low_fps','1% LOW FPS'),('p99_ms','P99 FRAME (ms)')]:
            card=Stat(metrics,label);card.pack(side='left',fill='x',expand=True,padx=4);self.benchmark_cards[key]=card
        self.output=tk.Text(p,bg=CARD,fg=TXT,bd=0,highlightthickness=0,relief='flat',wrap='word',font=('Consolas',10),padx=14,pady=14,state='disabled');self.output.pack(fill='both',expand=True)
        flexible_column(p,self.output,height=70)
        self.set_output(L('No hay capturas cargadas. Selecciona dos CSV PresentMon comparables para ver las tarjetas A/B.','No captures loaded. Select two comparable PresentMon CSVs to see A/B cards.'))

    def locked(self):return bool(self.boost and self.boost.armed)
    def refresh_discovery(self):
        if self.discovery_busy:return
        self.discovery_busy=True;self.discovery_note='Buscando aplicaciones de Windows…';self.update_ui()
        def worker():
            try:self.q.put(discover_installed())
            except Exception:self.q.put(([],'Inicio no disponible. Abre el juego para detectarlo.'))
        threading.Thread(target=worker,daemon=True).start()
    def poll(self):
        try:self.installed,note=self.q.get_nowait();self.discovery_note=note or '';self.discovery_busy=False;self.rebuild();self.update_ui()
        except queue.Empty:pass
        self.root.after(300,self.poll)
    def rebuild(self):
        rows=self.latest['processes'] if self.latest else []
        saved=[*self.profiles,*self.profile_details,self.target]
        self.entries=combined(self.installed,rows,saved)
        self.user_apps=user_app_list(self.entries,rows,self.vis,saved)
        self.background_candidates=self.rules.candidates(self.entries,rows,self.target,self.vis)
        self.candidates=[(name,path) for _,name,path,action in self.background_candidates if action=='priority']
        for entry in self.user_apps:
            if executable_key(entry.path)==executable_key(self.target) and entry.source!='Perfil guardado':self.target_name=entry.name;break
    def render_apps(self):
        if not hasattr(self,'app_tree'):return
        query=self.search.get() if self.search.get()!=self.search_hint else ''
        entries=filter_apps(self.user_apps,query,self.active_only.get());usage=grouped_usage(self.latest['processes'] if self.latest else [])
        entries.sort(key=lambda e:(not e.running,category_of(e.path)[0]=='custom',e.name.casefold()))
        old=set(self.app_tree.get_children());new={};selection=set(self.app_tree.selection())
        import hashlib
        for i,e in enumerate(entries):
            ident=hashlib.sha256(executable_key(e.path).encode()).hexdigest();new[ident]=e
            u=usage.get(executable_key(e.path),{});key=executable_key(e.path);cat,_=category_of(e.path)
            data=(e.name,T('En ejecución' if e.running else 'Disponible'),category_label(cat),format_memory(u['ram']) if u else '—',f"{u['cpu']:.1f}" if u.get('cpu_known') else '—', L('Objetivo','Target') if key==executable_key(self.target) else action_label(self.rules.action(e.path,self.target)))
            img=self.icon_cache.get(executable_key(e.path))
            if img is None and executable_key(e.path) not in self.icon_pending and len(self.icon_pending)<120 and len(self.icon_cache)<512:
                self.icon_pending.add(executable_key(e.path));self.icon_queue.put(e.path)
            opts={'values':data,'image':img or self.brand_image}
            if ident in old:self.app_tree.item(ident,**opts);self.app_tree.move(ident,'',i)
            else:self.app_tree.insert('','end',iid=ident,**opts)
        for ident in old-new.keys():self.app_tree.delete(ident)
        self.app_rows=new;self.app_tree.selection_set(list(selection&new.keys()));self.apps_note.configure(text=T(f'{len(entries)} aplicaciones  ·  {self.discovery_note}'))
    def select_app(self):
        if self.locked():messagebox.showinfo('ProcTact','Detén y restaura antes de cambiar de juego.');return
        selected=self.app_tree.selection()
        if not selected:messagebox.showinfo('ProcTact','Elige una aplicación de la lista.');return
        entry=self.app_rows.get(selected[0])
        if entry:self.set_target(entry.name,entry.path)
    def manual(self):
        if self.locked():messagebox.showinfo('ProcTact','Detén antes de cambiar el juego.');return
        path=filedialog.askopenfilename(title=T('Seleccionar juego o aplicación'),filetypes=[(T('Ejecutables'),'*.exe')])
        if path:self.set_target(ntpath.basename(path),path)
    def set_target(self,name,path):
        if self.locked():return
        if not safe_target(path):messagebox.showwarning('ProcTact','No es una aplicación de escritorio elegible.');return
        self.store_profile_details();self.target=path;self.target_name=name;self.profiles.setdefault(path,[]);self.load_profile_details(path);self.target_name=name;self.policy.reset();self.session.clear();self.save_settings();self.rebuild();self.show('Optimizar')
    def load_profile_details(self,path):
        stored=next((v for p,v in self.profile_details.items() if executable_key(p)==executable_key(path)),{})
        self.rules=ProfileRules.from_dict(stored.get('rules',{}),stored.get('excluded',[]))
        self.excluded=set(self.rules.blocked_paths);self.configure_policy()
        self.target_name=stored.get('name') or ntpath.basename(path)
    def store_profile_details(self):
        if self.target:self.profile_details[self.target]={'name':self.target_name or ntpath.basename(self.target),'excluded':sorted(self.rules.blocked_paths),'rules':self.rules.to_dict()}
    def save_settings(self):
        self.store_profile_details()
        try:
            self.profile_file.parent.mkdir(parents=True,exist_ok=True)
            p=self.profile_file.with_name('automatic-settings.json');tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps({'last_target':self.target,'profiles':self.profile_details,'smart':self.smart,'auto_profiles':self.auto_profiles,'language':language()},indent=2),encoding='utf-8');tmp.replace(p)
        except OSError:self.error='No se pudo guardar la selección; el modo actual continúa.'
    def toggle_mode(self):
        if self.locked():messagebox.showinfo('ProcTact','Detén para cambiar el modo.');return
        self.smart=not self.smart;self.mode_button.set(label='Modo inteligente' if self.smart else 'Modo directo');self.save_settings();self.update_ui()
    def toggle_profiles(self):
        if self.locked():messagebox.showinfo('ProcTact','Detén para cambiar los perfiles.');return
        self.auto_profiles=not self.auto_profiles;self.auto_button.set(label='Perfiles auto: sí' if self.auto_profiles else 'Perfiles auto: no');self.save_settings()
    def icon_worker(self):
        while True:
            path=self.icon_queue.get()
            try:img=executable_icon(path)
            except Exception:img=None
            self.icon_results.put((path,img))
    def poll_icons(self):
        changed=False
        try:
            while True:
                path,img=self.icon_results.get_nowait();self.icon_pending.discard(executable_key(path))
                self.icon_cache[executable_key(path)]=ImageTk.PhotoImage(img,master=self.root) if img is not None else self.brand_image
                changed=True
        except queue.Empty:pass
        if changed and getattr(self,'page',None)=='Aplicaciones':self.render_apps()
        self.root.after(250,self.poll_icons)
    def hide_to_tray(self):
        if not self.tray.start():messagebox.showinfo('ProcTact','La bandeja no está disponible. Puedes minimizar normalmente.');return
        self.tray_pending=True;self.tray_deadline=time.monotonic()+5
    def poll_tray(self):
        try:
            while True:
                action=self.tray_q.get_nowait()
                if action=='show':self.root.deiconify();self.root.lift();self.tray_pending=False
                elif action=='restore':self.restore_now()
                elif action=='exit':
                    self.root.deiconify()
                    if self.close():return
                elif action=='tray_error':self.root.deiconify();self.tray_pending=False;self.tray.stop();messagebox.showwarning('ProcTact','No se pudo crear el icono de bandeja.')
        except queue.Empty:pass
        if self.tray_pending:
            if self.tray.ready.is_set():self.root.withdraw();self.tray_pending=False
            elif time.monotonic()>self.tray_deadline:self.tray_pending=False;messagebox.showwarning('ProcTact','La bandeja no respondió. No se ocultó la aplicación.')
        self.root.after(200,self.poll_tray)
    def finish_session(self):
        if self.session_started is None:return
        elapsed=time.monotonic()-self.session_started
        events=[T(e) for e in self.boost.messages[self.event_start:]] if self.boost else []
        self.last_summary=session_summary(self.session_target,self.session,events,elapsed,self.session_baseline)
        self.session_started=None
        try:
            p=self.profile_file.with_name('last-session.json');p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(self.last_summary,ensure_ascii=False,indent=2),encoding='utf-8');tmp.replace(p)
        except OSError:pass
    def export_last(self):
        if self.last_summary:self.save_json(self.last_summary,'proctact-last-session.json')
        else:messagebox.showinfo('ProcTact','Completa una sesión para generar su informe.')
    def configure_policy(self):
        values=thresholds(self.rules.smart_preset,self.rules.thresholds)
        self.policy=PressurePolicy(values['min_app_cpu'],values['system_threshold'],values['target_threshold'])
        if self.boost:self.boost.backend.protected_paths=tuple(self.rules.protected_launchers|self.rules.blocked_paths)
    def open_rules(self,path=''):
        if self.profile_dialog_open:return
        if self.locked():messagebox.showinfo('ProcTact',L('Detén la sesión antes de editar reglas.','Stop the session before editing rules.'));return
        if not self.target:messagebox.showinfo('ProcTact',L('Selecciona primero un juego o una app objetivo.','Choose a game or target app first.'));return
        ProfileDialog(self,path)
    def exclusions(self):self.open_rules()
    def open_pressure(self):
        if self.pressure_window and self.pressure_window.dialog.winfo_exists():self.pressure_window.dialog.lift()
        else:self.pressure_window=PressureDialog(self)
    def prompt_close(self):
        if not self.close_manager or not self.locked() or not self.latest or not self.latest.get('target_running'):return
        if self.close_manager.pending:return
        approved_target=self.target
        candidates=self.close_manager.plan(self.target,self.latest['processes'],self.rules)
        self.close_prompted=True
        if not candidates:
            if any(a=='close' for _,_,_,a in self.background_candidates):
                self.close_status=L('Sin ventanas elegibles para cierre; las apps sin ventana quedan intactas.','No eligible windows to close; apps without windows stay untouched.')
            return
        lines='\n'.join(f'• {c.name} (PID {c.pid}) — {c.path}' for c in candidates)
        warning=L('Guarda tus cambios. Se solicitará cerrar únicamente estas ventanas mediante WM_CLOSE; la aplicación puede pedir guardar o permanecer en bandeja. No se forzará el cierre ni se garantiza recuperar RAM. ¿Continuar?', 'Save your work. WM_CLOSE will be requested only for these windows; apps may ask to save or remain in the tray. Closing is never forced and RAM recovery is not guaranteed. Continue?')
        if not messagebox.askyesno(L('Confirmar cierre limpio','Confirm graceful close'),lines+'\n\n'+warning):return
        # Re-sample on the native backend at request time; stale PID and target exit are rejected.
        if not self.locked() or executable_key(self.target)!=executable_key(approved_target):return
        count=self.close_manager.start(self.target,candidates,self.rules,confirmed=True)
        self.close_status=L(f'{count} solicitudes de cierre enviadas.',f'{count} close requests sent.') if count else L('No se envió ningún cierre; seguridad o registro no disponible.','No close sent; safety check or history unavailable.')
    def reopen_apps(self):
        if not self.close_manager or self.close_manager.pending:return
        if self.locked() and self.latest and self.latest.get('target_running'):return
        rows=self.close_manager.history.records(self.target)
        paths=[r['path'] for r in rows if isinstance(r,dict) and isinstance(r.get('path'),str)]
        if not paths:return
        lines='\n'.join(paths)
        if not messagebox.askyesno(L('Reabrir aplicaciones','Reopen applications'),lines+'\n\n'+L('Se abrirán los ejecutables originales sin argumentos. No se restauran documentos ni sesiones. No se solicita elevación. ¿Continuar?','Original executables will be started without arguments. Documents and sessions are not restored. No elevation is requested. Continue?')):return
        results=self.close_manager.reopen(self.target,paths,confirmed=True)
        messagebox.showinfo('ProcTact','\n'.join(f'{name}: '+(L('solicitada reapertura','reopen requested') if ok else L('omitida (activa, modificada o no disponible)','skipped (running, changed or unavailable)')) for name,ok in results))
        self.update_ui()
    def toggle(self):
        if self.locked():self.restore_now();return
        if not self.target: self.show('Aplicaciones');return
        if not self.boost:messagebox.showwarning('ProcTact',self.error or 'Optimización no disponible.');return
        if self.boost.active_count:messagebox.showwarning('ProcTact','Hay restauraciones pendientes. Pulsa Restaurar.');return
        names=', '.join(sorted(set(n for n,p in self.candidates))) or L('Ninguna detectada','None detected')
        close_names=', '.join(sorted({n for _,n,p,a in self.background_candidates if a=='close'})) or L('Ninguna','None')
        mode=L('Inteligente' if self.smart else 'Directo','Smart' if self.smart else 'Direct')
        details=L(f'Objetivo: {self.target_name}\nModo: {mode}\nPrioridad CPU: {names}\nCierre voluntario: {close_names}\n\nSolo se ajustarán aplicaciones permitidas de tu cuenta. Los cierres necesitan confirmación separada cuando el objetivo esté activo. Al salir se restaura la prioridad y se ofrece reabrir apps cerradas. El juego y sus launchers activos quedan protegidos. ¿Activar?',
                  f'Target: {self.target_name}\nMode: {mode}\nCPU priority: {names}\nOpt-in close: {close_names}\n\nOnly allowed same-account apps can be adjusted. Closing requires a separate confirmation when the target is running. Priorities are restored on exit; closed apps may be reopened. The game and its active launchers are protected. Activate?')
        if not messagebox.askyesno('Activar modo automático',details):return
        try:self.configure_policy();self.close_prompted=False;self.boost.arm(self.target,[] if self.smart else [p for _,p in self.candidates],allow_empty=True);self.error='';self.update_ui()
        except (ValueError,RuntimeError) as e:messagebox.showwarning('ProcTact',str(e))
    def restore_now(self):
        if self.boost:
            self.boost.stop();self.finish_session();self.policy.reset();self.close_prompted=False
            if self.close_manager:self.close_manager.end()
            self.error='Restauración pendiente; intenta de nuevo.' if self.boost.active_count else '';self.update_ui()
    def close(self):
        if self.close_manager and self.close_manager.pending:
            messagebox.showinfo('ProcTact',L('Espera a que terminen las solicitudes de cierre; no se forzarán.','Wait for close requests to finish; they will not be forced.'));return False
        if self.boost:
            self.boost.stop()
            if self.boost.active_count and not messagebox.askyesno('Restauración pendiente','ProcTact volverá a intentar restaurar al abrirse. ¿Cerrar de todos modos?'):return False
        self.finish_session();self.tray.stop()
        if self.lock:self.lock.close()
        self.root.destroy();return True
    def tick(self):
        try:
            if self.close_manager:
                outcomes=self.close_manager.poll()
                if outcomes:
                    labels={'closed':L('cerrada','closed'),'timeout':L('tiempo agotado; intacta','timeout; left alone'),'still_running':L('sigue en segundo plano','still running'),'record_failed':L('no se pudo guardar reapertura','reopen record failed')}
                    self.close_status=' · '.join(name+': '+labels.get(status,status) for name,status in outcomes)
                    if self.boost:
                        for name,status in outcomes:self.boost.note(name+': '+labels.get(status,status))
            self.latest=self.sampler.sample(self.target,[])
            if self.root.state()!='withdrawn':self.vis=visible_app_pids()
            self.rebuild()
            if self.auto_profiles and self.profiles and not self.profile_dialog_open and not self.locked() and not (self.close_manager and self.close_manager.pending):
                chosen=select_profile(self.target,self.profiles,[r['path'] for r in self.latest['processes']])
                if chosen and executable_key(chosen)!=executable_key(self.target):
                    was_armed=self.locked()
                    if was_armed:self.boost.stop()
                    self.finish_session();self.policy.reset()
                    if not self.boost or not self.boost.active_count:
                        self.store_profile_details();self.target=chosen;self.load_profile_details(chosen);self.rebuild()
                        for r in self.latest['processes']:r['target']=executable_key(r['path'])==executable_key(chosen)
                        self.latest['target_running']=any(r['target'] for r in self.latest['processes'])
                        if was_armed:self.boost.arm(chosen,[],allow_empty=True)
            if self.boost:
                paths=[p for _,p in self.candidates]
                ready=self.policy.select(self.latest,paths) if self.smart and self.locked() else paths
                if self.locked() and self.latest['target_running'] and self.session_started is None:
                    self.session.clear();self.session_started=time.monotonic();self.session_target=self.target_name;self.event_start=0;self.boost.messages.clear();self.boost.note('Sesión iniciada')
                    self.session_baseline=list(self.baseline) if self.baseline_target==executable_key(self.target) else []
                    self.baseline.clear()
                if self.locked() and self.latest['target_running'] and not self.close_prompted and self.root.state()!='withdrawn' and self.close_manager:
                    self.prompt_close()
                self.boost.set_automatic_paths(ready);self.boost.tick(self.latest)
                if not self.locked() and self.latest['target_running']:
                    key=executable_key(self.target)
                    if self.baseline_target!=key:self.baseline.clear();self.baseline_target=key
                    self.baseline.append({'cpu_percent':self.latest['cpu_percent'],'memory_available_mib':self.latest['memory_available_mib']})
                elif not self.latest['target_running']:self.baseline.clear()
                if self.session_started is not None and (not self.latest['target_running'] or not self.locked()):
                    self.finish_session();self.close_prompted=False
                    if self.close_manager:self.close_manager.end()
            if self.session_started is not None and self.latest['target_running']:
                sample=public_sample(self.latest);names=self.boost.verified() if self.boost else [];sample['verified_count']=len(names);sample['verified_names']=names;self.session.append(sample)
            if self.root.state()!='withdrawn':self.update_ui()
        except (psutil.Error,OSError,RuntimeError,ValueError) as e:
            if self.boost:self.boost.stop();self.finish_session()
            self.error='No se pudo medir: '+str(e);self.update_ui()
        finally:self.root.after(3000 if self.root.state()=='withdrawn' else 2000,self.tick)
    def update_ui(self):
        if not hasattr(self,'hero'):return
        if getattr(self,'page',None)=='Aplicaciones':self.render_apps()
        running=bool(self.latest and self.latest['target_running']);verified=self.boost.verified() if self.boost else []
        pending=self.boost.active_count if self.boost else 0;armed=self.locked()
        title=('Optimizando' if verified else 'Modo activo') if armed and running else 'Esperando al juego' if armed else 'Listo para jugar'
        sub=(self.target_name or 'Selecciona un juego o launcher')+('  ·  En ejecución' if running else '')
        self.hero.set(title,sub,'AUTOMÁTICO ACTIVO' if armed else 'MODO AUTOMÁTICO')
        self.action.set(label='Detener y restaurar' if armed else 'Activar optimización',accent=True)
        self.select_button.set(enabled=not armed);self.restore.set(enabled=bool(armed or pending))
        if self.latest:
            target_rows=[row for row in self.latest['processes'] if row.get('target')]
            known=bool(target_rows and all(row.get('cpu_percent') is not None for row in target_rows))
            target_cpu=sum(row.get('cpu_percent') or 0 for row in target_rows)
            rest=max(0,self.latest['cpu_percent']-target_cpu)
            sub=L(f'Objetivo ~{target_cpu:.1f}% · resto ~{rest:.1f}%',f'Target ~{target_cpu:.1f}% · rest ~{rest:.1f}%') if known else L('CPU objetivo sin muestra','Target CPU unavailable')
            self.stat_cpu.set(f"{self.latest['cpu_percent']:.1f}%",sub,self.latest['cpu_percent']);p=pressure(self.latest,ram_alert=thresholds(self.rules.smart_preset,self.rules.thresholds)['ram_alert'])
            self.stat_ram.color=('#ff9f9f' if p.used_percent is not None and p.used_percent>=95 else WARNING if p.high_ram else ACCENT);self.stat_ram.set(format_memory(p.available_mib),L('de ','of ')+format_memory(self.latest['memory_total_mib']),p.used_percent)
            pct='—' if p.used_percent is None else f'{p.used_percent:.1f}%'
            self.ram_status.configure(text=L(f'RAM en uso {pct}',f'RAM used {pct}')+(' · '+L('PRESIÓN ALTA','HIGH PRESSURE') if p.high_ram else ''),fg=WARNING if p.high_ram else MUTED)
        has_records=bool(self.close_manager and self.close_manager.history.records(self.target))
        waiting=bool(self.close_manager and self.close_manager.pending)
        self.reopen_button.set(enabled=has_records and not waiting and not (armed and running))
        self.close_button.set(enabled=bool(self.close_manager and armed and running and not waiting))
        if self.pressure_window and self.pressure_window.dialog.winfo_exists() and not self.profile_dialog_open:self.pressure_window.update()
        self.stat_apps.set(str(len(verified)),L('Prioridad comprobada','Priority verified'));self.render_quick()
        if self.error:status=self.error
        elif pending and not armed:status='Restauración pendiente. Pulsa Restaurar.'
        elif armed and not running:status='Activado. Esperando el objetivo; no se están ajustando prioridades.'
        elif armed and verified:status=L(f'{len(verified)} procesos verificados con prioridad Por debajo de normal. Se restauran al salir.',f'{len(verified)} processes verified at Below normal priority. Restored on exit.')
        elif armed and running:status='Juego activo. Sin competencia suficiente de CPU o sin apps elegibles.' if self.smart else 'Juego activo. No hay ajustes verificados: apps no elegibles o con otra prioridad.'
        elif self.target:status=L('Todo listo. Revisa las reglas de fondo y activa la optimización.','Ready. Review background rules and activate boost.')
        else:status='Elige un juego y activa el modo automático.'
        self.auto_status.configure(text=T(status))
        names=', '.join(sorted(set(n for n,p in self.candidates))) or 'Ninguna compatible detectada'
        self.detected.configure(text=T('Apps compatibles: '+names))
        last=self.boost.messages[-1] if self.boost and self.boost.messages else ''
        self.last_event.configure(text=(T('Ajustadas: ')+', '.join(sorted(set(verified)))+'  ·  ' if verified else '')+T(last)+(' · '+self.close_status if self.close_status else ''))
        if self.last_summary:
            name=self.last_summary.get('target','—');seconds=self.last_summary.get('duration_seconds',0);peak=self.last_summary.get('peak_verified_processes',0)
            self.last_report.configure(text=L(f'Última sesión: {name} · {seconds} s · pico de {peak} ajustes verificados. Informe en Rendimiento.',f'Last session: {name} · {seconds} s · peak {peak} verified changes. Report in Performance.'))
    def render_quick(self):
        if not hasattr(self,'quick_tree'):return
        usage=grouped_usage(self.latest['processes'] if self.latest else [])
        selected=self.quick_tree.selection();old=set(self.quick_tree.get_children());new=set()
        running=[(c,n,p,a) for c,n,p,a in self.background_candidates if executable_key(p) in usage]
        running.sort(key=lambda row:usage[executable_key(row[2])]['ram'],reverse=True)
        for i,(_,name,path,action) in enumerate(running[:12]):
            key=executable_key(path);u=usage[key];new.add(key)
            v=(name,format_memory(u['ram']),f"{u['cpu']:.1f}" if u['cpu_known'] else '—',action_label(action))
            if key in old:self.quick_tree.item(key,values=v);self.quick_tree.move(key,'',i)
            else:self.quick_tree.insert('','end',iid=key,values=v)
        for key in old-new:self.quick_tree.delete(key)
        if selected and selected[0] in new and self.quick_tree.selection()!=selected:self.quick_tree.selection_set(selected[0])
        self.quick_selection()
        self.quick_apply.set(enabled=bool(not self.locked() and self.target and self.quick_tree.selection()))
    def quick_selection(self,event=None):
        if not hasattr(self,'quick_label'):return
        selected=self.quick_tree.selection();key=selected[0] if selected else ''
        if key!=self.quick_selected_path:
            self.quick_selected_path=key
            self.quick_action.set(action_label(self.rules.action(key,self.target) if key else 'keep'))
            self.quick_label.configure(text=L('Acción seleccionada:','Selected action:') if key else L('Selecciona una app','Select an app'))
        self.quick_apply.set(enabled=bool(key and not self.locked() and self.target))
    def quick_configure(self):
        sel=self.quick_tree.selection()
        if sel:self.open_rules(sel[0])
    def quick_set(self):
        if self.locked() or not self.target:return
        sel=self.quick_tree.selection()
        if not sel:return
        path=sel[0];action=next(a for a in ACTIONS if action_label(a)==self.quick_action.get())
        if category_of(path)[0]=='launchers':
            self.open_rules(path);return
        from .windows_safety import safe_action_path
        if not safe_action_path(path):return
        if path in self.rules.blocked_paths or path in self.rules.protected_launchers:
            messagebox.showinfo('ProcTact',L('La app está protegida; revisa las reglas completas.','App protected; review all rules.'));return
        self.rules.app_actions[path]=action;self.save_settings();self.rebuild();self.update_ui()
    def show_comparison(self):
        if not self.report:return
        for k,card in self.benchmark_cards.items():
            a=self.report['before'][k];b=self.report['after'][k]
            delta,state=comparison_delta(a,b,lower_better=k=='p99_ms')
            card.color={'good':ACCENT,'bad':'#ff9f9f','neutral':TXT}[state]
            card.set(f"{b:.2f}",f"{a:.2f} → {b:.2f} ({delta:+.1f}%)" if delta is not None else f"{a:.2f} → {b:.2f}")
        self.set_output(format_comparison(self.report))
    def pick_csv(self,v):
        p=filedialog.askopenfilename(filetypes=[('CSV','*.csv')]);
        if p:v.set(p)
    def set_output(self,s):self.output.configure(state='normal');self.output.delete('1.0','end');self.output.insert('end',s);self.output.configure(state='disabled')
    def compare(self):
        self.report=None
        try:self.report=compare(self.before.get(),self.after.get(),self.column.get(),self.filter.get().strip() or None);self.show_comparison()
        except (OSError,ValueError) as e:
            for card in self.benchmark_cards.values():card.color=TXT;card.set('—')
            self.set_output(L('No se pudo comparar. Comprueba los CSV.','Could not compare. Check the CSV files.'));messagebox.showerror('No se pudo comparar',localized_error(e))
    def export_comparison(self):
        if self.report:self.save_json(self.report,'proctact-benchmark.json')
        else:messagebox.showinfo('ProcTact','Compara dos CSV primero.')
    def export_session(self):
        if not self.session:messagebox.showinfo('ProcTact','Abre el objetivo para registrar muestras.');return
        self.save_json({'version':__version__,'samples':list(self.session),'optimization_events':[T(e) for e in self.boost.messages] if self.boost else []},'proctact-session.json')
    def save_json(self,data,name):
        p=filedialog.asksaveasfilename(initialfile=name,defaultextension='.json',filetypes=[('JSON','*.json')]);
        if p:
            try:Path(p).write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding='utf-8');messagebox.showinfo('ProcTact','Guardado. Revisa nombres de aplicaciones antes de compartir.')
            except OSError as e:messagebox.showerror('No se pudo guardar',str(e))


def run():
    root=tk.Tk();App(root);root.mainloop()
