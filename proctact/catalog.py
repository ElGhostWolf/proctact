"""Opt-in desktop app policy; a catalog match alone never grants permission."""
from __future__ import annotations
from dataclasses import dataclass, field
import ntpath
from .automation import AUTO_APPS, safe_target
from .monitor import executable_key
from .windows_safety import safe_action_path

ACTIONS = ('keep', 'priority', 'close')
CATALOG = {
    'browsers_editors': dict(AUTO_APPS),
    'communication': {'discord.exe':'Discord', 'teams.exe':'Microsoft Teams', 'ms-teams.exe':'Microsoft Teams',
                      'slack.exe':'Slack', 'zoom.exe':'Zoom', 'telegram.exe':'Telegram', 'signal.exe':'Signal'},
    'peripherals': {'razer synapse.exe':'Razer Synapse', 'razersynapse.exe':'Razer Synapse',
                    'razer central.exe':'Razer Central', 'razercentral.exe':'Razer Central',
                    'lghub.exe':'Logitech G HUB', 'icue.exe':'Corsair iCUE', 'steelseriesgg.exe':'SteelSeries GG',
                    'wallpaper32.exe':'Wallpaper Engine', 'wallpaper64.exe':'Wallpaper Engine'},
    'launchers': {'epicgameslauncher.exe':'Epic Games', 'battle.net.exe':'Battle.net',
                  'eadesktop.exe':'EA App', 'ubisoftconnect.exe':'Ubisoft Connect', 'upc.exe':'Ubisoft Connect',
                  'galaxyclient.exe':'GOG Galaxy', 'steam.exe':'Steam'},
    'sync_media': {'onedrive.exe':'OneDrive', 'googledrivefs.exe':'Google Drive', 'dropbox.exe':'Dropbox',
                   'spotify.exe':'Spotify', 'outlook.exe':'Outlook', 'olk.exe':'Outlook', 'thunderbird.exe':'Thunderbird'},
    'custom': {},
}
DEFAULT_CATEGORIES = {key: ('priority' if key == 'browsers_editors' else 'keep') for key in CATALOG}
CAT_NAMES = {'browsers_editors':('Navegadores y editores','Browsers and editors'),
             'communication':('Comunicación','Communication'), 'peripherals':('Periféricos y RGB','Peripherals and RGB'),
             'launchers':('Launchers secundarios','Secondary launchers'), 'sync_media':('Nube, música y correo','Cloud, music and mail'),
             'custom':('Personalizadas','Custom')}
INDEX = {exe:(category,label) for category,items in CATALOG.items() for exe,label in items.items()}

def category_of(path):
    return INDEX.get(ntpath.basename(path or '').casefold(), ('custom', ntpath.basename(path or '')))

def path_list(raw):
    return {executable_key(p) for p in raw if isinstance(p,str) and safe_target(p)} if isinstance(raw,list) else set()

@dataclass
class ProfileRules:
    categories: dict = field(default_factory=lambda:dict(DEFAULT_CATEGORIES))
    app_actions: dict = field(default_factory=dict)
    blocked_paths: set = field(default_factory=set)
    protected_launchers: set = field(default_factory=set)
    # Unlike categories, exact approvals are necessary for secondary launchers.
    independent_launchers: set = field(default_factory=set)
    standalone_target: bool = False
    smart_preset: str = 'balanced'
    thresholds: dict = field(default_factory=dict)
    close_timeout: float = 5.0

    @classmethod
    def from_dict(cls, raw=None, excluded=()):
        raw = raw if isinstance(raw,dict) else {}
        rules=cls()
        cats=raw.get('categories',{})
        if isinstance(cats,dict):
            for c,a in cats.items():
                if c in CATALOG and c!='custom' and a in ACTIONS:rules.categories[c]=a
        actions=raw.get('app_actions',{})
        if isinstance(actions,dict):
            rules.app_actions={executable_key(p):a for p,a in actions.items()
                               if isinstance(p,str) and safe_target(p) and a in ACTIONS}
        rules.blocked_paths=path_list(raw.get('blocked_paths',[]))|path_list(list(excluded))
        rules.protected_launchers=path_list(raw.get('protected_launchers',[]))
        rules.independent_launchers=path_list(raw.get('independent_launchers',[]))
        rules.standalone_target=raw.get('standalone_target') is True
        rules.smart_preset=raw.get('smart_preset') if raw.get('smart_preset') in ('conservative','balanced','aggressive','custom') else 'balanced'
        if isinstance(raw.get('thresholds'),dict):rules.thresholds=raw['thresholds']
        try:
            timeout=float(raw.get('close_timeout',5))
            if 1<=timeout<=30:rules.close_timeout=timeout
        except (ValueError,TypeError):pass
        return rules

    def to_dict(self):
        return {'categories':dict(self.categories), 'app_actions':dict(self.app_actions), 'blocked_paths':sorted(self.blocked_paths),
                'protected_launchers':sorted(self.protected_launchers),'independent_launchers':sorted(self.independent_launchers),
                'standalone_target':self.standalone_target,'smart_preset':self.smart_preset,'thresholds':dict(self.thresholds),'close_timeout':self.close_timeout}

    def action(self,path,target=''):
        key=executable_key(path)
        if (not safe_action_path(path) or key in self.blocked_paths or key in self.protected_launchers or
            key==executable_key(target) or (target and ntpath.basename(path).casefold()==ntpath.basename(target).casefold())):
            return 'keep'
        category,_=category_of(path)
        if category=='launchers' and (key not in self.independent_launchers or not (self.protected_launchers or self.standalone_target)):
            return 'keep'
        # Custom apps require exact opt-in; no category-wide custom wildcard.
        return self.app_actions.get(key, self.categories.get(category,'keep') if category!='custom' else 'keep')

    def candidates(self,entries,rows,target,visible_pids=()):
        paths={executable_key(e.path):e.path for e in entries if getattr(e,'path','')}
        paths.update({executable_key(r['path']):r['path'] for r in rows if r.get('path')})
        out=[]
        for key,path in paths.items():
            category,name=category_of(path)
            if not safe_target(path) or key==executable_key(target):continue
            if category=='custom' and key not in self.app_actions and key not in self.blocked_paths and not any(
                executable_key(r.get('path',''))==key and r.get('pid') in visible_pids for r in rows):continue
            out.append((category,name,path,self.action(path,target)))
        return sorted(out,key=lambda r:(r[0],r[1].casefold(),r[2].casefold()))
