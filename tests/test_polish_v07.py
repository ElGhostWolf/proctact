import unittest
import ntpath
from proctact.ui_helpers import format_memory
from proctact.automation import internal_app_name, user_app_list, safe_target
from proctact.library import AppEntry
from proctact.windows_safety import safe_action_path
class PolishTests(unittest.TestCase):
    def test_format_memory(self):
        self.assertEqual(format_memory(0),'0 MB')
        self.assertEqual(format_memory(512),'512 MB')
        self.assertEqual(format_memory(1024),'1.00 GB')
        self.assertEqual(format_memory(2192),'2.14 GB')
        self.assertEqual(format_memory(None),'—')
    def test_internal_apps_filter_even_registry_labels(self):
        for name in ('IEDIAG','mplayer2','msoadfsb','msoasb','msoxmled'):
            self.assertTrue(internal_app_name(name))
            self.assertFalse(safe_target(ntpath.join(r"C:\Apps",name+".exe")))
            self.assertFalse(safe_action_path(ntpath.join(r"C:\Apps",name+".exe")))
        entries=[AppEntry('msoasb',r"C:\Office\Word.exe",'Registro de aplicaciones'),AppEntry('Microsoft Word',r"C:\Office\WINWORD.EXE",'Inicio')]
        self.assertEqual([e.name for e in user_app_list(entries,[],set())],['Microsoft Word'])
