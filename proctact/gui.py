"""ProcTact desktop launcher. Win32 discovery, reversible boost, offline benchmarks."""
from __future__ import annotations
import json, os, ntpath, queue, threading, math, time
from PIL import ImageTk
from collections import deque
from pathlib import Path
import tkinter as tk
from tkinter import ttk, filedialog, messagebox as _messagebox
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
        super().__init__(parent,height=88,width=190,bg=BG,bd=0,highlightthickness=0)
        self.label=label;self.value=value;self.color=color
        self.bind('<Configure>',lambda e:self.paint())
    def set(self,value):self.value=str(value);self.paint()
    def paint(self):
        self.delete('all');w=self.winfo_width();h=self.winfo_height();rounded(self,1,1,w-1,h-1,16,CARD)
        self.create_text(20,17,text=T(self.label),anchor='nw',font=(FONT,10,'bold'),fill=MUTED)
        self.create_text(20,39,text=self.value,anchor='nw',font=(FONT,21,'bold'),fill=self.color,width=max(80,w-36))


class Hero(tk.Canvas):
    def __init__(self,parent):
        super().__init__(parent,height=252,bg=BG,bd=0,highlightthickness=0)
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
        for r,col in [(110,'#328775'),(91,'#3da88a'),(70,'#55cba0'),(48,'#87dec1')]:
            self.create_arc(cx-r,cy-r,cx+r,cy+r,start=20,extent=280,style='arc',outline=col,width=3)
        pts=[]
        for i,v in enumerate([.73,.65,.76,.39,.55,.28,.49,.21,.45,.18]):pts.extend([w*.62+i*(w*.33/9),h*v])
        self.create_line(*pts,fill='#76e8b3',width=3,smooth=True)
        rounded(self,25,23,195,54,15,'#12372f');self.create_text(110,39,text=T(self.badge),fill='#9df1cd',font=(FONT,9,'bold'))
        self.create_text(28,86,text=T(self.title),anchor='nw',fill=TXT,font=(FONT,31,'bold'),width=int(w*.62))
        self.create_text(30,146,text=T(self.subtitle),anchor='nw',fill='#bbdfd9',font=(FONT,12),width=int(w*.60))
        self.create_text(30,h-30,text=T('Prioridad reversible  ·  Sin cerrar aplicaciones  ·  Datos locales'),anchor='w',fill='#c2e6db',font=(FONT,10,'bold'))


class App:
    def __init__(self,root):
        self.root=root;root.title(f'ProcTact {__version__}');root.geometry('1060x790');root.minsize(850,700);root.configure(bg=BG)
        self.profile_file=Path(os.environ.get('LOCALAPPDATA',str(Path.home()/'.local'/'share')))/'ProcTact'/'profiles.json'
        self.profiles={};self.profile_details={};self.excluded=set();self.target='';self.target_name='';self.boost=None;self.lock=None;self.error='';self.latest=None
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
                            self.profile_details[path]={'name':str(settings.get('name') or ntpath.basename(path)), 'excluded':[p for p in settings.get('excluded',[]) if isinstance(p,str)]}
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
            else:self.error='Modo de demostración: ajustes reales solo en Windows.'
        except (OSError,ValueError,TypeError,RuntimeError,psutil.Error) as e:self.error='Optimización no disponible: '+str(e)
        self.sampler=Sampler();root.protocol('WM_DELETE_WINDOW',self.close)
        self.build_ui()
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
        self.show('Optimizar')

    def switch_language(self):
        if self.locked():messagebox.showinfo('ProcTact','Detén y restaura antes de cambiar el idioma.');return
        previous=getattr(self,'page','Optimizar');data=(self.before.get(),self.after.get(),self.column.get(),self.filter.get())
        self.tray.stop();self.tray_pending=False
        set_language('es' if language()=='en' else 'en');self.save_settings()
        for widget in self.root.winfo_children():widget.destroy()
        self.build_ui();self.before.set(data[0]);self.after.set(data[1]);self.column.set(data[2]);self.filter.set(data[3])
        if self.report:self.set_output(format_comparison(self.report))
        self.show(previous)

    def setup_style(self):
        st=ttk.Style(self.root);st.theme_use('clam')
        st.configure('.',background=CARD,foreground=TXT,font=(FONT,10),borderwidth=0,bordercolor=CARD,lightcolor=CARD,darkcolor=CARD)
        st.configure('TEntry',fieldbackground=CARD2,foreground=TXT,insertcolor=TXT,padding=10)
        st.configure('TCombobox',fieldbackground=CARD2,foreground=TXT,padding=6);st.map('TCombobox',fieldbackground=[('readonly',CARD2)],foreground=[('readonly',TXT)])
        st.configure('Treeview',background=CARD,fieldbackground=CARD,foreground=TXT,rowheight=37,borderwidth=0,relief='flat')
        st.map('Treeview',background=[('selected','#2b5361')],foreground=[('selected',TXT)])
        st.configure('Treeview.Heading',background=CARD,foreground=MUTED,borderwidth=0,relief='flat',padding=8)

    def show(self,name):
        for page in self.pages.values():page.pack_forget()
        self.pages[name].pack(fill='both',expand=True)
        for n,b in self.nav.items():b.set(accent=n==name)
        self.page=name;self.update_ui()
    def home(self,p):
        self.hero=Hero(p);self.hero.pack(fill='x',pady=(0,15))
        row=tk.Frame(p,bg=BG);row.pack(fill='x',pady=(0,15))
        self.select_button=Pill(row,'Elegir juego',lambda:self.show('Aplicaciones'),width=178,height=50);self.select_button.pack(side='left')
        Pill(row,'Bandeja',self.hide_to_tray,width=105,height=50).pack(side='left',padx=8)
        self.action=Pill(row,'Activar optimización',self.toggle,width=230,height=50,accent=True);self.action.pack(side='right')
        self.restore=Pill(row,'Restaurar',self.restore_now,width=120,height=50);self.restore.pack(side='right',padx=10)
        stats=tk.Frame(p,bg=BG);stats.pack(fill='x',pady=(0,16))
        self.stat_cpu=Stat(stats,'CPU DEL EQUIPO');self.stat_ram=Stat(stats,'RAM DISPONIBLE');self.stat_apps=Stat(stats,'AJUSTES VERIFICADOS','0',ACCENT)
        for i,x in enumerate((self.stat_cpu,self.stat_ram,self.stat_apps)):x.pack(side='left',fill='x',expand=True,padx=(0,6) if i==0 else (6,0) if i==2 else 6)
        panel=tk.Frame(p,bg=BG);panel.pack(fill='x')
        text(panel,'Modo automático',15,bold=True).pack(anchor='w')
        self.auto_status=text(panel,'Selecciona un juego para comenzar.',12,MUTED,wraplength=960,justify='left');self.auto_status.pack(fill='x',pady=(4,6))
        self.detected=text(panel,'',11,ACCENT,wraplength=960,justify='left');self.detected.pack(fill='x',pady=(0,4))
        self.last_event=text(panel,'',10,MUTED,wraplength=960,justify='left');self.last_event.pack(fill='x')
        self.last_report=text(panel,'',10,MUTED,wraplength=960,justify='left');self.last_report.pack(fill='x',pady=(5,0))
        text(p,'Solo aplicaciones compatibles de fondo; servicios, antivirus, voz y launchers quedan fuera.',10,MUTED,wraplength=960,justify='left').pack(anchor='w',side='bottom',pady=(8,0))

    def apps(self,p):
        text(p,'Elige qué quieres optimizar',22,bold=True).pack(anchor='w')
        text(p,'Juegos y aplicaciones de escritorio. No se enumeran los servicios del sistema.',11,MUTED).pack(anchor='w',pady=(2,14))
        tools=tk.Frame(p,bg=BG);tools.pack(fill='x',pady=(0,10))
        self.search=tk.StringVar();self.search.trace_add('write',lambda *a:self.render_apps())
        ttk.Entry(tools,textvariable=self.search).pack(side='left',fill='x',expand=True)
        self.active_only=tk.BooleanVar(value=False)
        cb=tk.Checkbutton(tools,text=T('En ejecución'),variable=self.active_only,command=self.render_apps,bg=BG,fg=MUTED,activebackground=BG,activeforeground=TXT,selectcolor=CARD2);cb.pack(side='left',padx=10)
        Pill(tools,'Actualizar',self.refresh_discovery,width=115).pack(side='left',padx=4)
        Pill(tools,'Añadir .exe',self.manual,width=125).pack(side='left',padx=(4,0))
        self.apps_note=text(p,'',10,MUTED,wraplength=940);self.apps_note.pack(anchor='w',pady=(0,8))
        box=tk.Frame(p,bg=CARD);box.pack(fill='both',expand=True)
        self.app_rows={};self.app_tree=ttk.Treeview(box,columns=('name','state','source'),show='tree headings',selectmode='browse')
        self.app_tree.heading('#0',text='');self.app_tree.column('#0',width=48,minwidth=48,stretch=False,anchor='center')
        for key,label,width in [('name','Aplicación',332),('state','Estado',150),('source','Origen',170)]:self.app_tree.heading(key,text=T(label));self.app_tree.column(key,width=width,anchor='w')
        scroll=ttk.Scrollbar(box,orient='vertical',command=self.app_tree.yview);self.app_tree.configure(yscrollcommand=scroll.set);self.app_tree.pack(side='left',fill='both',expand=True);scroll.pack(side='right',fill='y')
        self.app_tree.bind('<Double-1>',lambda e:self.select_app());self.app_tree.bind('<Return>',lambda e:self.select_app())
        row=tk.Frame(p,bg=BG);row.pack(fill='x',pady=12)
        Pill(row,'Exclusiones de fondo',self.exclusions,width=200).pack(side='left')
        self.mode_button=Pill(row,'Modo inteligente' if self.smart else 'Modo directo',self.toggle_mode,width=150);self.mode_button.pack(side='left',padx=8)
        self.auto_button=Pill(row,'Perfiles auto: sí' if self.auto_profiles else 'Perfiles auto: no',self.toggle_profiles,width=150);self.auto_button.pack(side='left')
        Pill(row,'Seleccionar y volver',self.select_app,width=220,accent=True).pack(side='right')
        text(p,'Si no aparece un juego portable, ábrelo, pulsa Actualizar y selecciónalo. También puedes añadir su .exe.',10,MUTED,wraplength=960).pack(anchor='w')

    def bench(self,p):
        text(p,'Medir el rendimiento',22,bold=True).pack(anchor='w')
        text(p,'Compara dos capturas del mismo juego en PresentMon. No atribuye automáticamente los cambios al optimizador.',11,MUTED,wraplength=950).pack(anchor='w',pady=(2,12))
        self.before=tk.StringVar();self.after=tk.StringVar();self.column=tk.StringVar(value=COLUMNS[0]);self.filter=tk.StringVar()
        for label,var in [('Captura sin optimización',self.before),('Captura con optimización',self.after)]:
            text(p,label,11,bold=True).pack(anchor='w');row=tk.Frame(p,bg=BG);row.pack(fill='x',pady=(4,10));ttk.Entry(row,textvariable=var,state='readonly').pack(side='left',fill='x',expand=True);Pill(row,'Elegir CSV',lambda v=var:self.pick_csv(v),width=135).pack(side='left',padx=(8,0))
        row=tk.Frame(p,bg=BG);row.pack(fill='x',pady=4)
        text(row,'Métrica de cuadros',10,MUTED).pack(side='left',padx=(0,8));ttk.Combobox(row,textvariable=self.column,values=COLUMNS,state='readonly',width=26).pack(side='left')
        text(row,'Filtro de aplicación',10,MUTED).pack(side='left',padx=(14,6));ttk.Entry(row,textvariable=self.filter).pack(side='left',fill='x',expand=True)
        row=tk.Frame(p,bg=BG);row.pack(fill='x',pady=(8,10));Pill(row,'Comparar',self.compare,width=140,accent=True).pack(side='left');Pill(row,'Exportar sesión',self.export_session,width=170).pack(side='right');Pill(row,'Exportar A/B',self.export_comparison,width=155).pack(side='right',padx=8);Pill(row,'Último informe',self.export_last,width=155).pack(side='right',padx=8)
        self.output=tk.Text(p,bg=CARD,fg=TXT,bd=0,highlightthickness=0,relief='flat',wrap='word',font=('Consolas',10),padx=14,pady=14,state='disabled');self.output.pack(fill='both',expand=True)
        self.set_output('Las métricas en directo se ven en Optimizar. Aquí se comparan CSV de PresentMon y se exporta el registro local.')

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
        self.candidates=automatic_candidates(self.entries,rows,self.target,self.excluded)
        for entry in self.user_apps:
            if executable_key(entry.path)==executable_key(self.target) and entry.source!='Perfil guardado':self.target_name=entry.name;break
    def render_apps(self):
        if not hasattr(self,'app_tree'):return
        entries=filter_apps(self.user_apps,self.search.get(),self.active_only.get())
        old=set(self.app_tree.get_children());new={};selection=set(self.app_tree.selection())
        import hashlib
        for i,e in enumerate(entries):
            ident=hashlib.sha256(executable_key(e.path).encode()).hexdigest();new[ident]=e
            data=(e.name,T('En ejecución' if e.running else 'Disponible'),T(e.source))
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
        self.excluded={executable_key(p) for p in stored.get('excluded',[]) if isinstance(p,str)}
        self.target_name=stored.get('name') or ntpath.basename(path)
    def store_profile_details(self):
        if self.target:self.profile_details[self.target]={'name':self.target_name or ntpath.basename(self.target),'excluded':sorted(self.excluded)}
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
    def exclusions(self):
        if self.locked():messagebox.showinfo('ProcTact','Detén la optimización antes de editar exclusiones.');return
        rows=self.latest['processes'] if self.latest else []
        all_candidates=automatic_candidates(self.entries,rows,self.target)
        if not all_candidates:messagebox.showinfo('ProcTact','No hay aplicaciones compatibles detectadas todavía.');return
        dlg=tk.Toplevel(self.root);dlg.title(T('Excluir aplicaciones'));dlg.configure(bg=BG);dlg.geometry('570x430');dlg.transient(self.root)
        text(dlg,'No ajustar estas aplicaciones',17,bold=True).pack(anchor='w',padx=20,pady=(16,8))
        body=tk.Frame(dlg,bg=BG);body.pack(fill='both',expand=True,padx=20)
        cv=tk.Canvas(body,bg=BG,highlightthickness=0);scroll=ttk.Scrollbar(body,orient='vertical',command=cv.yview);cv.configure(yscrollcommand=scroll.set);scroll.pack(side='right',fill='y');cv.pack(side='left',fill='both',expand=True);fr=tk.Frame(cv,bg=BG);cv.create_window((0,0),window=fr,anchor='nw');fr.bind('<Configure>',lambda e:cv.configure(scrollregion=cv.bbox('all')))
        values={}
        for name,path in all_candidates:
            key=executable_key(path);v=tk.BooleanVar(value=key in self.excluded);values[key]=v;tk.Checkbutton(fr,text=f'{name} ({ntpath.basename(path)})',variable=v,bg=BG,fg=TXT,activebackground=BG,activeforeground=TXT,selectcolor=CARD2,pady=5).pack(anchor='w')
        def save():
            for key,v in values.items():
                if v.get():self.excluded.add(key)
                else:self.excluded.discard(key)
            self.save_settings();dlg.destroy();self.rebuild();self.update_ui()
        Pill(dlg,'Guardar exclusiones',save,width=220,accent=True).pack(pady=15)
    def toggle(self):
        if self.locked():self.restore_now();return
        if not self.target: self.show('Aplicaciones');return
        if not self.boost:messagebox.showwarning('ProcTact',self.error or 'Optimización no disponible.');return
        if self.boost.active_count:messagebox.showwarning('ProcTact','Hay restauraciones pendientes. Pulsa Restaurar.');return
        names=', '.join(sorted(set(n for n,p in self.candidates))) or 'Ninguna compatible detectada por ahora.'
        mode_text='Inteligente: solo aplica tras dos muestras de presión de CPU.' if self.smart else 'Directo: ajusta todas las apps compatibles de fondo.'
        profile_text=('También detectará estos perfiles guardados: '+', '.join(self.profile_details.get(p,{}).get('name') or ntpath.basename(p) for p in self.profiles)) if self.auto_profiles else 'Solo detectará este objetivo.'
        details=L(f'Objetivo: {self.target_name}\n\nCompatibles detectadas: {names}\n{mode_text}\n{profile_text}\n\nMientras este objetivo esté en ejecución, ProcTact reduce de Normal a Por debajo de normal la prioridad CPU de aplicaciones de fondo compatibles de tu cuenta. No modifica el juego, no cierra apps ni toca servicios, antivirus o launchers. Se restauran al cerrar el objetivo o pulsar Detener y restaurar. ¿Activar?',
                  f'Target: {self.target_name}\n\nCompatible apps: {T(names)}\n{T(mode_text)}\n{T(profile_text)}\n\nWhile the target is running, ProcTact changes compatible background apps in your account from Normal to Below normal CPU priority. It does not modify the game, close apps, or touch services, antivirus or launchers. Priorities are restored when the target exits or when you click Stop and restore. Activate?')
        if not messagebox.askyesno('Activar modo automático',details):return
        try:self.policy.reset();self.boost.arm(self.target,[] if self.smart else [p for _,p in self.candidates],allow_empty=True);self.error='';self.update_ui()
        except (ValueError,RuntimeError) as e:messagebox.showwarning('ProcTact',str(e))
    def restore_now(self):
        if self.boost:
            self.boost.stop();self.finish_session();self.policy.reset();self.error='Restauración pendiente; intenta de nuevo.' if self.boost.active_count else '';self.update_ui()
    def close(self):
        if self.boost:
            self.boost.stop()
            if self.boost.active_count and not messagebox.askyesno('Restauración pendiente','ProcTact volverá a intentar restaurar al abrirse. ¿Cerrar de todos modos?'):return False
        self.finish_session();self.tray.stop()
        if self.lock:self.lock.close()
        self.root.destroy();return True
    def tick(self):
        try:
            self.latest=self.sampler.sample(self.target,[])
            if self.root.state()!='withdrawn':self.vis=visible_app_pids()
            self.rebuild()
            if self.auto_profiles and self.profiles:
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
                self.boost.set_automatic_paths(ready);self.boost.tick(self.latest)
                if not self.locked() and self.latest['target_running']:
                    key=executable_key(self.target)
                    if self.baseline_target!=key:self.baseline.clear();self.baseline_target=key
                    self.baseline.append({'cpu_percent':self.latest['cpu_percent'],'memory_available_mib':self.latest['memory_available_mib']})
                elif not self.latest['target_running']:self.baseline.clear()
                if self.session_started is not None and (not self.latest['target_running'] or not self.locked()):self.finish_session()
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
        if self.latest:self.stat_cpu.set(f"{self.latest['cpu_percent']:.1f}%");self.stat_ram.set(f"{self.latest['memory_available_mib']/1024:.1f} GB")
        self.stat_apps.set(str(len(verified)))
        if self.error:status=self.error
        elif pending and not armed:status='Restauración pendiente. Pulsa Restaurar.'
        elif armed and not running:status='Activado. Esperando el objetivo; no se están ajustando prioridades.'
        elif armed and verified:status=L(f'{len(verified)} procesos verificados con prioridad Por debajo de normal. Se restauran al salir.',f'{len(verified)} processes verified at Below normal priority. Restored on exit.')
        elif armed and running:status='Juego activo. Sin competencia suficiente de CPU o sin apps elegibles.' if self.smart else 'Juego activo. No hay ajustes verificados: apps no elegibles o con otra prioridad.'
        elif self.target:status='Todo listo. Pulsa Activar optimización; no necesitas marcar programas.'
        else:status='Elige un juego y activa el modo automático.'
        self.auto_status.configure(text=T(status))
        names=', '.join(sorted(set(n for n,p in self.candidates))) or 'Ninguna compatible detectada'
        self.detected.configure(text=T('Apps compatibles: '+names))
        last=self.boost.messages[-1] if self.boost and self.boost.messages else ''
        self.last_event.configure(text=(T('Ajustadas: ')+', '.join(sorted(set(verified)))+'  ·  ' if verified else '')+T(last))
        if self.last_summary:
            name=self.last_summary.get('target','—');seconds=self.last_summary.get('duration_seconds',0);peak=self.last_summary.get('peak_verified_processes',0)
            self.last_report.configure(text=L(f'Última sesión: {name} · {seconds} s · pico de {peak} ajustes verificados. Informe en Rendimiento.',f'Last session: {name} · {seconds} s · peak {peak} verified changes. Report in Performance.'))
    def pick_csv(self,v):
        p=filedialog.askopenfilename(filetypes=[('CSV','*.csv')]);
        if p:v.set(p)
    def set_output(self,s):self.output.configure(state='normal');self.output.delete('1.0','end');self.output.insert('end',s);self.output.configure(state='disabled')
    def compare(self):
        self.report=None
        try:self.report=compare(self.before.get(),self.after.get(),self.column.get(),self.filter.get().strip() or None);self.set_output(format_comparison(self.report))
        except (OSError,ValueError) as e:messagebox.showerror('No se pudo comparar',localized_error(e))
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
