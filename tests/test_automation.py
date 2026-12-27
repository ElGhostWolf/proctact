import unittest
from proctact.automation import automatic_candidates, user_app_list, safe_target
from proctact.library import AppEntry
from proctact.boost import Boost

GAME=r'C:\Games\FortniteClient-Win64-Shipping.exe'
BROWSER=r'C:\Program Files\Google\Chrome\Application\chrome.exe'
EDITOR=r'C:\Users\User\AppData\Local\Programs\Microsoft VS Code\Code.exe'
SERVICE=r'C:\Program Files\Laser\LaserEngineService.exe'
DISCORD=r'C:\Users\User\AppData\Discord\Discord.exe'
LAUNCHER=r'C:\Program Files\Epic\EpicGamesLauncher.exe'

class AutomaticTests(unittest.TestCase):
    def test_only_safe_automatic_families(self):
        rows=[{'path':p,'pid':i} for i,p in enumerate([GAME,BROWSER,EDITOR,SERVICE,DISCORD,LAUNCHER,r'C:\Windows\System32\svchost.exe'])]
        found=automatic_candidates([],rows,GAME)
        self.assertEqual({p for _,p in found},{BROWSER,EDITOR})
        self.assertEqual({p for _,p in automatic_candidates([],rows,GAME,[BROWSER])},{EDITOR})
        self.assertEqual({p for _,p in automatic_candidates([],rows,BROWSER)},{EDITOR})
    def test_only_desktop_targets(self):
        rows=[{'path':p,'pid':i} for i,p in enumerate([GAME,BROWSER,SERVICE,DISCORD,LAUNCHER])]
        entries=[AppEntry(p.split('\\')[-1],p,'En ejecución',True) for p in [GAME,BROWSER,SERVICE,DISCORD,LAUNCHER]]
        entries.append(AppEntry('VS Code',EDITOR,'Inicio'));entries.append(AppEntry('Unknown','','Programa instalado'))
        found=user_app_list(entries,rows,{0,2,3},[LAUNCHER]);self.assertEqual({e.path for e in found},{GAME,DISCORD,LAUNCHER,EDITOR})
        self.assertFalse(safe_target(SERVICE))
    def test_installed_browsers_detected_before_start(self):
        entries=[AppEntry('Chrome',BROWSER,'Inicio'),AppEntry('Epic',LAUNCHER,'Inicio')]
        self.assertEqual(automatic_candidates(entries,[],GAME),[('Google Chrome',BROWSER)])
