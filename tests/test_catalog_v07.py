import unittest
from proctact.catalog import ProfileRules, category_of
from proctact.monitor import executable_key
from proctact.windows_safety import safe_action_path, connected_targets, likely_launcher, WindowsSafety, Snapshot
from proctact.automation import safe_target
from proctact.library import AppEntry
from types import SimpleNamespace
from unittest.mock import Mock
import psutil

GAME=r'C:\Games\Game.exe'
CHROME=r'C:\Program Files\Google\chrome.exe'
DISCORD=r'C:\Users\User\AppData\Discord\Discord.exe'
SLACK=r'C:\Apps\Slack.exe'
STEAM=r'C:\Steam\steam.exe'
EPIC=r'C:\Epic\EpicGamesLauncher.exe'
RAZER=r'C:\Razer\Razer Synapse.exe'
CUSTOM=r'C:\Tools\Custom.exe'

class CatalogTests(unittest.TestCase):
    def test_new_categories_are_opt_in(self):
        rules=ProfileRules()
        for path,cat in [(DISCORD,'communication'),(STEAM,'launchers'),(RAZER,'peripherals'),(r'C:\Apps\OneDrive.exe','sync_media')]:
            self.assertEqual(category_of(path)[0],cat);self.assertEqual(rules.action(path,GAME),'keep')
        self.assertEqual(rules.action(CHROME,GAME),'priority')
    def test_category_and_per_app_override(self):
        rules=ProfileRules();rules.categories['communication']='priority';rules.app_actions[executable_key(DISCORD)]='close'
        self.assertEqual(rules.action(DISCORD,GAME),'close');self.assertEqual(rules.action(SLACK,GAME),'priority')
        rules.blocked_paths.add(executable_key(DISCORD))
        self.assertEqual(rules.action(DISCORD,GAME),'keep')
    def test_custom_requires_exact_path(self):
        rules=ProfileRules();rules.categories['custom']='close'
        self.assertEqual(rules.action(CUSTOM,GAME),'keep')
        rules.app_actions[executable_key(CUSTOM)]='priority'
        self.assertEqual(rules.action(CUSTOM,GAME),'priority')
        self.assertEqual(rules.action(r'D:\Other\Custom.exe',GAME),'keep')
    def test_launcher_requires_secondary_and_active_protection(self):
        rules=ProfileRules();rules.categories['launchers']='close';rules.independent_launchers.add(executable_key(EPIC))
        self.assertEqual(rules.action(EPIC,GAME),'keep')
        rules.protected_launchers.add(executable_key(STEAM))
        self.assertEqual(rules.action(EPIC,GAME),'close');self.assertEqual(rules.action(STEAM,GAME),'keep')
        self.assertEqual(rules.action(EPIC,EPIC),'keep')
        rules.protected_launchers.add(executable_key(EPIC));self.assertEqual(rules.action(EPIC,GAME),'keep')
    def test_target_and_aliases_always_keep(self):
        rules=ProfileRules();rules.app_actions[executable_key(CUSTOM)]='close'
        self.assertEqual(rules.action(CUSTOM,CUSTOM),'keep')
        self.assertEqual(rules.action(CUSTOM,r'D:\Other\Custom.exe'),'keep')
    def test_invalid_config_never_grants_wildcard(self):
        rules=ProfileRules.from_dict({'categories':{'custom':'close','communication':'kill'},
                                      'app_actions':{CUSTOM:'kill',r'C:\Windows\System32\svchost.exe':'close'},
                                      'close_timeout':999,'standalone_target':'true'})
        self.assertEqual(rules.action(CUSTOM,GAME),'keep');self.assertEqual(rules.close_timeout,5)
        self.assertFalse(rules.standalone_target)
        self.assertEqual(rules.action(DISCORD,GAME),'keep')
    def test_round_trip_and_legacy_exclusion(self):
        rules=ProfileRules.from_dict({'categories':{'communication':'close'},'app_actions':{CUSTOM:'priority'},
                                     'close_timeout':8,'smart_preset':'custom','thresholds':{'ram_alert':88}},[CHROME])
        again=ProfileRules.from_dict(rules.to_dict())
        self.assertEqual(again.to_dict(),rules.to_dict());self.assertEqual(again.action(CHROME,GAME),'keep')
    def test_candidate_custom_visible_or_explicit(self):
        rows=[{'pid':1,'path':CUSTOM},{'pid':2,'path':DISCORD},{'pid':3,'path':r'C:\Apps\SomeService.exe'}]
        rules=ProfileRules()
        self.assertEqual({x[2] for x in rules.candidates([],rows,GAME,{1,3})},{CUSTOM,DISCORD})
    def test_hard_protected_paths(self):
        for path in [r'C:\Windows\System32\svchost.exe',r'C:\Tools\vgc.exe',r'C:\Tools\audioDriver.exe',
                     r'C:\Tools\powershell.exe',r'C:\Tools\SomeService.exe',r'\\server\data\app.exe']:
            self.assertFalse(safe_action_path(path),path)
    def test_obsolete_aliases(self):
        for name in ('IEDIAG.exe','IEXPLORE.exe','mplayer2.exe','GetHelp.exe','TabTip.exe'):
            self.assertFalse(safe_target('C:\\Apps\\'+name))

class SafetyTests(unittest.TestCase):
    def setUp(self):
        self.api=Mock()
        self.api.Process.side_effect=self.process
        self.api.win_service_iter.return_value=[SimpleNamespace(pid=lambda:30)]
        self.api.process_iter.return_value=[SimpleNamespace(info=r) for r in [
            {'pid':4,'ppid':0,'exe':None},{'pid':10,'ppid':4,'exe':STEAM},{'pid':11,'ppid':10,'exe':GAME},
            {'pid':22,'ppid':4,'exe':DISCORD},{'pid':23,'ppid':11,'exe':CUSTOM},{'pid':30,'ppid':4,'exe':SLACK}]]
        self.native=Mock();self.native.safe.return_value=True
        self.safety=WindowsSafety(self.api,self.native);self.safety.refresh(GAME)
    def process(self,pid=None):
        return SimpleNamespace(create_time=lambda:1.,username=lambda:'test',exe=lambda:{10:STEAM,11:GAME,22:DISCORD,23:CUSTOM,30:SLACK}.get(pid,DISCORD))
    def test_protected_related_and_services(self):
        self.assertTrue(self.safety.allowed(22,1.,DISCORD,GAME))
        for pid,path in [(10,STEAM),(11,GAME),(23,CUSTOM),(30,SLACK)]:self.assertFalse(self.safety.allowed(pid,1.,path,GAME))
    def test_replaced_pid_and_wrong_path_blocked(self):
        self.assertFalse(self.safety.allowed(22,2.,DISCORD,GAME));self.assertFalse(self.safety.allowed(22,1.,CUSTOM,GAME))
    def test_elevated_or_unknown_native_denied(self):
        self.native.safe.return_value=False;self.assertFalse(self.safety.allowed(22,1.,DISCORD,GAME))
    def test_service_query_failure_fail_closed(self):
        self.api.win_service_iter.side_effect=psutil.AccessDenied()
        self.assertIsNone(self.safety.refresh(GAME));self.assertFalse(self.safety.allowed(22,1.,DISCORD,GAME))
    def test_missing_target_fail_closed(self):
        self.safety.refresh(r'C:\Missing\Game.exe');self.assertFalse(self.safety.allowed(22,1.,DISCORD,GAME))
    def test_unknown_parent_and_game_directory(self):
        related,targets,known=connected_targets([{'pid':1,'ppid':99,'exe':GAME}],GAME)
        self.assertFalse(known);self.assertIn(1,related);self.assertIn(1,targets)
        self.assertTrue(likely_launcher(STEAM,r'D:\SteamLibrary\steamapps\common\game.exe'))
        self.assertFalse(likely_launcher(EPIC,r'D:\SteamLibrary\steamapps\common\game.exe'))
