import unittest
import json
from proctact.library import AppEntry, local_windows_executable, decode_discovery, combined, filter_apps

class AppLibraryTests(unittest.TestCase):
    def test_windows_path_validation(self):
        self.assertEqual(local_windows_executable(r'C:\Program Files\Game\game.EXE'),r'C:\Program Files\Game\game.EXE')
        for bad in [None,'game.exe',r'C:game.exe',r'\\server\share\x.exe','steam://rungameid/123','https://example.test/game.exe',r'C:\x.bat']:
            self.assertEqual(local_windows_executable(bad),'')
    def test_decoding_names_and_unresolved(self):
        data=[{'name':'Google Chrome','path':r'C:\Chrome\chrome.exe','source':'Inicio'},{'name':'Juego Steam','path':'steam://game','source':'Acceso directo'},None,{'name':' '}]
        got=decode_discovery('\ufeff'+json.dumps(data));self.assertEqual(len(got),2);self.assertEqual(got[0].name,'Google Chrome');self.assertEqual(got[1].path,'')
    def test_friendly_names_dedup_and_active(self):
        installed=[AppEntry('Google Chrome',r'C:\Chrome\Chrome.exe','Inicio'),AppEntry('chrome',r'c:\chrome\chrome.exe','Registro'),AppEntry('Google Chrome','','Inicio / Store'),AppEntry('Juego sin iniciar','','Inicio')]
        running=[{'name':'chrome.exe','path':r'c:\chrome\chrome.exe'},{'name':'GTA.exe','path':r'D:\Games\GTA.exe'},{'name':'GTA.exe','path':r'D:\Games\GTA.exe'},{'name':'unknown','path':''}]
        got=combined(installed,running,[r'C:\Saved\App.exe']);self.assertEqual(len(got),4)
        self.assertEqual([e.name for e in filter_apps(got,'chrome')],['Google Chrome']);self.assertEqual(len(filter_apps(got,active_only=True)),2)
        self.assertTrue(filter_apps(got,'GTA')[0].running);self.assertEqual(filter_apps(got,'Juego')[0].path,'')
    def test_identical_basenames_not_merged(self):
        a=combined([], [{'name':'game.exe','path':r'C:\a\game.exe'},{'name':'game.exe','path':r'C:\b\game.exe'}]);self.assertEqual(len(a),2)
