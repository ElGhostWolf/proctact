"""Bilingual Tk dialogs: explicit policies per profile and live pressure table."""
from __future__ import annotations
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
from .catalog import CAT_NAMES, CATALOG, ACTIONS, ProfileRules, category_of
from .resource_pressure import PRESETS, BOUNDS, thresholds, pressure
from .monitor import executable_key
from .ui_helpers import format_memory
from .windows_safety import safe_action_path
from .i18n import L
from .layout import flexible_column, fit_dialog

def category_label(key):return L(*CAT_NAMES.get(key,('Otras','Other')))
def action_label(key):return L(*{'keep':('Intacta','Keep'),'priority':('Prioridad CPU','CPU priority'),'close':('Cierre limpio','Graceful close')}.get(key,('Bloqueada','Blocked')))
PRESET_NAMES={'conservative':('Conservador','Conservative'),'balanced':('Equilibrado','Balanced'),
              'aggressive':('Agresivo','Aggressive'),'custom':('Personalizado','Custom')}

class ProfileDialog:
    def __init__(self,app,initial_path=''):
        self.app=app;self.target=app.target;self.rules=ProfileRules.from_dict(app.rules.to_dict());app.profile_dialog_open=True
        self.dialog=tk.Toplevel(app.root);self.dialog.title(L('Reglas de fondo por perfil','Per-profile background rules'))
        self.dialog.transient(app.root)
        self.dialog.grab_set();self.dialog.protocol('WM_DELETE_WINDOW',self.dialog.destroy)
        self.dialog.bind('<Destroy>',lambda e:setattr(app,'profile_dialog_open',False) if e.widget==self.dialog else None)
        frame=ttk.Frame(self.dialog,padding=12);frame.pack(fill='both',expand=True)
        ttk.Label(frame,text=L('Categorías (cada app puede sobrescribir la regla)','Categories (individual apps can override)')).pack(anchor='w')
        cats=ttk.Frame(frame);cats.pack(fill='x',pady=6)
        self.catvars={}
        choice=[action_label(a) for a in ACTIONS]
        for i,c in enumerate(k for k in CATALOG if k!='custom'):
            box=ttk.Frame(cats);box.grid(row=i//2,column=i%2,padx=(0,12),pady=2,sticky='ew');cats.columnconfigure(i%2,weight=1)
            ttk.Label(box,text=category_label(c)).pack(side='left')
            v=tk.StringVar(value=action_label(self.rules.categories[c]));self.catvars[c]=v
            cb=ttk.Combobox(box,textvariable=v,values=choice,state='readonly',width=16);cb.pack(side='right')
            cb.bind('<<ComboboxSelected>>',lambda e:self.refresh())
        ttk.Label(frame,text=L('Las apps nuevas quedan intactas salvo las categorías elegidas. Servicios, controladores y procesos elevados se bloquean.','New apps remain untouched unless opted in by category. Services, drivers and elevated processes are blocked.'),wraplength=760).pack(anchor='w')
        entryrow=ttk.Frame(frame);entryrow.pack(fill='x',pady=4)
        ttk.Button(entryrow,text=L('Añadir .exe personalizado','Add custom .exe'),command=self.add).pack(side='left')
        self.search=tk.StringVar();ttk.Entry(entryrow,textvariable=self.search).pack(side='right',fill='x',expand=True,padx=6)
        self.search.trace_add('write',lambda *_:self.refresh())
        table=ttk.Frame(frame);table.pack(fill='both',expand=True)
        self.tree=ttk.Treeview(table,columns=('name','category','action','path'),show='headings',height=7,selectmode='browse')
        for key,label,width in [('name',L('Aplicación','Application'),130),('category',L('Categoría','Category'),125),
                                ('action',L('Acción','Action'),105),('path',L('Ruta (local)','Local path'),300)]:
            self.tree.heading(key,text=label);self.tree.column(key,width=width,stretch=True)
        scroll=ttk.Scrollbar(table,orient='vertical',command=self.tree.yview);self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side='left',fill='both',expand=True);scroll.pack(side='right',fill='y')
        controls=ttk.Frame(frame);controls.pack(fill='x',pady=4)
        self.individual=tk.StringVar(value=action_label('keep'))
        ttk.Combobox(controls,textvariable=self.individual,values=choice,state='readonly',width=16).pack(side='left')
        ttk.Button(controls,text=L('Aplicar a app','Apply to app'),command=self.apply_app).pack(side='left',padx=4)
        ttk.Button(controls,text=L('Usar categoría','Use category'),command=self.inherit).pack(side='left',padx=2)
        ttk.Button(controls,text=L('Bloquear / desbloquear','Block / unblock'),command=self.block).pack(side='left',padx=2)
        launch=ttk.Frame(frame);launch.pack(fill='x')
        ttk.Button(launch,text=L('Proteger launcher activo','Protect active launcher'),command=self.protect_launcher).pack(side='left')
        ttk.Button(launch,text=L('Marcar launcher secundario','Mark secondary launcher'),command=self.independent).pack(side='left',padx=4)
        ttk.Label(frame,text=L('Los launchers requieren aprobación individual. Si la relación con el juego no se puede comprobar, quedan intactos.','Launchers require individual approval. If the game relationship cannot be checked, they stay untouched.'),wraplength=760).pack(anchor='w',pady=2)
        presetrow=ttk.Frame(frame);presetrow.pack(fill='x',pady=4)
        ttk.Label(presetrow,text='Smart:').pack(side='left')
        self.preset=tk.StringVar(value=L(*PRESET_NAMES[self.rules.smart_preset]))
        pc=ttk.Combobox(presetrow,textvariable=self.preset,values=[L(*p) for p in PRESET_NAMES.values()],state='readonly',width=15);pc.pack(side='left',padx=4);pc.bind('<<ComboboxSelected>>',self.change_preset)
        ttk.Label(presetrow,text=L('Espera cierre (s)','Close timeout (s)')).pack(side='left',padx=(8,4))
        self.timeout=tk.StringVar(value=str(self.rules.close_timeout));ttk.Entry(presetrow,textvariable=self.timeout,width=6).pack(side='left')
        row=ttk.Frame(frame);row.pack(fill='x')
        self.values={};self.entries={}
        for key,(es,en) in {'min_app_cpu':('CPU app %','App CPU %'),'system_threshold':('CPU total %','System CPU %'),
                            'target_threshold':('CPU objetivo %','Target CPU %'),'ram_alert':('Alerta RAM %','RAM alert %')}.items():
            ttk.Label(row,text=L(es,en)).pack(side='left',padx=(4,2))
            v=tk.StringVar();self.values[key]=v
            e=ttk.Entry(row,textvariable=v,width=6);e.pack(side='left');self.entries[key]=e
        buttons=ttk.Frame(frame);buttons.pack(fill='x',pady=(8,0))
        ttk.Button(buttons,text=L('Cancelar','Cancel'),command=self.dialog.destroy).pack(side='right')
        ttk.Button(buttons,text=L('Guardar reglas','Save rules'),command=self.save).pack(side='right',padx=6)
        self.footer=buttons;self.flexible=table;flexible_column(frame,table,height=90);fit_dialog(self.dialog,frame,app.root)
        if initial_path and safe_action_path(initial_path):
            key=executable_key(initial_path);self.rules.app_actions.setdefault(key,'keep')
        self.change_preset();self.refresh()
        if initial_path:
            key=executable_key(initial_path)
            if self.tree.exists(key):self.tree.selection_set(key);self.tree.see(key)
    def parse_cats(self):
        self.rules.categories.update({c:next(a for a in ACTIONS if action_label(a)==v.get()) for c,v in self.catvars.items()})
    def refresh(self):
        self.parse_cats();rows=self.app.latest.get('processes',[]) if self.app.latest else []
        candidates=self.rules.candidates(self.app.entries,rows,self.app.target,self.app.vis)
        present={executable_key(p) for _,_,p,_ in candidates}
        for path in set(self.rules.app_actions)|self.rules.blocked_paths|self.rules.protected_launchers|self.rules.independent_launchers:
            if path not in present:
                c,n=category_of(path);candidates.append((c,n,path,self.rules.action(path,self.app.target)))
        selected=self.tree.selection();self.tree.delete(*self.tree.get_children())
        for c,name,path,action in sorted(candidates):
            key=executable_key(path)
            if self.search.get().casefold() not in (name+' '+path+' '+category_label(c)).casefold():continue
            label=action_label(action)
            if key in self.rules.blocked_paths:label=L('Bloqueada','Blocked')
            if key in self.rules.protected_launchers:label=L('Launcher protegido','Protected launcher')
            if not safe_action_path(path):label=L('No elegible','Not eligible')
            if not self.tree.exists(key):self.tree.insert('','end',iid=key,values=(name,category_label(c),label,path))
        if selected and self.tree.exists(selected[0]):self.tree.selection_set(selected[0])
    def selected(self):
        sel=self.tree.selection();return sel[0] if sel else ''
    def add(self):
        path=filedialog.askopenfilename(parent=self.dialog,filetypes=[('EXE','*.exe')])
        if not path:return
        if not safe_action_path(path) or executable_key(path)==executable_key(self.app.target):messagebox.showwarning('ProcTact',L('Ruta protegida o juego activo.','Protected path or active game.'),parent=self.dialog);return
        key=executable_key(path);self.rules.app_actions.setdefault(key,'keep');self.search.set('');self.refresh()
        if self.tree.exists(key):self.tree.selection_set(key);self.tree.see(key)
    def apply_app(self):
        path=self.selected()
        if path and safe_action_path(path):self.rules.app_actions[path]=next(a for a in ACTIONS if action_label(a)==self.individual.get());self.refresh()
    def inherit(self):
        path=self.selected()
        if path:self.rules.app_actions.pop(path,None);self.refresh()
    def block(self):
        path=self.selected()
        if path:
            if path in self.rules.blocked_paths:self.rules.blocked_paths.remove(path)
            else:self.rules.blocked_paths.add(path)
            self.refresh()
    def protect_launcher(self):
        path=self.selected()
        if not path:return
        if path in self.rules.protected_launchers:
            if messagebox.askyesno('ProcTact',L('¿Quitar la protección manual de este launcher?','Remove manual protection for this launcher?'),parent=self.dialog):
                self.rules.protected_launchers.discard(path);self.rules.independent_launchers.discard(path)
        else:
            self.rules.protected_launchers.add(path);self.rules.independent_launchers.discard(path);self.rules.standalone_target=False
        self.refresh()
    def independent(self):
        path=self.selected()
        if not path or category_of(path)[0]!='launchers' or path in self.rules.protected_launchers:return
        if path in self.rules.independent_launchers:
            self.rules.independent_launchers.discard(path);self.refresh();return
        if not messagebox.askyesno('ProcTact',L('Confirma que este launcher NO inicia ni sostiene tu juego actual. Si no sabes cuál es el launcher activo, déjalo intacto. ¿Marcar como secundario?','Confirm this launcher does NOT start or sustain the current game. If you are unsure which launcher is active, leave it untouched. Mark as secondary?'),parent=self.dialog):return
        if not self.rules.protected_launchers:
            if not messagebox.askyesno('ProcTact',L('¿El juego es realmente independiente de cualquier launcher? Si no, pulsa No y protege primero el launcher activo.','Is the target truly standalone, with no launcher dependency? If not, choose No and protect its active launcher first.'),parent=self.dialog):return
            self.rules.standalone_target=True
        self.rules.independent_launchers.add(path);self.refresh()
    def change_preset(self,event=None):
        p=next(k for k,v in PRESET_NAMES.items() if L(*v)==self.preset.get())
        vals=thresholds(p,self.rules.thresholds)
        for k,v in self.values.items():
            self.entries[k].configure(state='normal');v.set(str(vals[k]));self.entries[k].configure(state='normal' if p=='custom' else 'readonly')
    def save(self):
        if self.app.locked() or executable_key(self.app.target)!=executable_key(self.target):return
        try:
            p=next(k for k,v in PRESET_NAMES.items() if L(*v)==self.preset.get())
            custom={k:float(v.get()) for k,v in self.values.items()}
            for k,v in custom.items():
                lo,hi=BOUNDS[k]
                if not lo<=v<=hi:raise ValueError(k)
            timeout=float(self.timeout.get())
            if not 1<=timeout<=30:raise ValueError('timeout')
        except ValueError:messagebox.showwarning('ProcTact',L('Valores fuera de rango. Timeout 1–30 segundos; revisa porcentajes.','Values out of range. Timeout 1–30 seconds; check percentages.'),parent=self.dialog);return
        self.parse_cats();self.rules.smart_preset=p;self.rules.thresholds=custom;self.rules.close_timeout=timeout
        self.app.rules=self.rules;self.app.excluded=set(self.rules.blocked_paths);self.app.configure_policy();self.app.save_settings();self.app.rebuild();self.app.update_ui();self.dialog.destroy()

class PressureDialog:
    def __init__(self,app):
        self.app=app;self.dialog=tk.Toplevel(app.root);self.dialog.title(L('Presión de recursos','Resource pressure'))
        self.dialog.geometry('730x490');self.dialog.transient(app.root)
        frame=ttk.Frame(self.dialog,padding=12);frame.pack(fill='both',expand=True)
        self.banner=ttk.Label(frame,text='');self.banner.pack(anchor='w',pady=(0,6))
        self.sort=tk.StringVar(value=L('RAM','RAM'));cb=ttk.Combobox(frame,textvariable=self.sort,values=('RAM','CPU'),state='readonly',width=10);cb.pack(anchor='w')
        cb.bind('<<ComboboxSelected>>',lambda _e:self.update())
        table=ttk.Frame(frame);table.pack(fill='both',expand=True,pady=6)
        self.tree=ttk.Treeview(table,columns=('name','ram','cpu','category','action'),show='headings',selectmode='browse')
        for k,l,w in [('name',L('Proceso','Process'),200),('ram','RAM RSS',110),('cpu','CPU %',75),('category',L('Categoría','Category'),125),('action',L('Regla','Rule'),105)]:
            self.tree.heading(k,text=l);self.tree.column(k,width=w)
        scroll=ttk.Scrollbar(table,orient='vertical',command=self.tree.yview);self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side='left',fill='both',expand=True);scroll.pack(side='right',fill='y');self.rows={}
        ttk.Label(frame,text=L('RSS incluye memoria compartida; no equivale a RAM recuperable. CPU normalizada por núcleos.','RSS includes shared memory; it does not equal reclaimable RAM. CPU is normalized across cores.'),wraplength=650).pack(anchor='w')
        ttk.Button(frame,text=L('Configurar app seleccionada','Configure selected app'),command=self.configure).pack(anchor='e',pady=6)
        flexible_column(frame,table,height=100);fit_dialog(self.dialog,frame,app.root,preferred=(730,490))
        self.update()
    def update(self):
        if not self.dialog.winfo_exists():return
        p=pressure(self.app.latest or {},limit=15,ram_alert=thresholds(self.app.rules.smart_preset,self.app.rules.thresholds)['ram_alert'])
        pct='—' if p.used_percent is None else f'{p.used_percent:.1f}%'
        self.banner.configure(text=L(f'RAM disponible {format_memory(p.available_mib)} · uso {pct} · CPU {p.cpu_percent:.1f}%',f'Available RAM {format_memory(p.available_mib)} · used {pct} · CPU {p.cpu_percent:.1f}%')+(' ⚠ '+L('Presión alta','High pressure') if p.high_ram else ''),foreground='#ffd285' if p.high_ram else '#eff7ff')
        selected=self.tree.selection();self.tree.delete(*self.tree.get_children());self.rows={}
        for row in p.top_ram if self.sort.get()=='RAM' else p.top_cpu:
            path=row.get('path','');ident=str(row['pid']);self.rows[ident]=path
            cpu='—' if row.get('cpu_percent') is None else f"{row['cpu_percent']:.1f}"
            action=action_label(self.app.rules.action(path,self.app.target)) if path and safe_action_path(path) else L('No elegible','Not eligible')
            self.tree.insert('','end',iid=ident,values=(row.get('name',''),format_memory(row.get('rss_mib',0)),cpu,category_label(category_of(path)[0]),action))
        if selected and self.tree.exists(selected[0]):self.tree.selection_set(selected[0])
    def configure(self):
        selected=self.tree.selection();path=self.rows.get(selected[0],'') if selected else ''
        if not path or not safe_action_path(path):messagebox.showinfo('ProcTact',L('Proceso no elegible.','Process not eligible.'),parent=self.dialog);return
        self.app.open_rules(path)
