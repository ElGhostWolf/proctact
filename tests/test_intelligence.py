import unittest
from proctact.intelligence import PressurePolicy, select_profile, session_summary
from proctact.icons import brand_icon

GAME=r'C:\Games\Game.exe'; OTHER=r'C:\Games\Other.exe'; APP=r'C:\Apps\Chrome.exe'

def sm(cpu=40,target=2,app=3,running=True):
    return {'cpu_percent':cpu,'target_running':running,'processes':[{'path':GAME,'target':True,'cpu_percent':target},{'path':APP,'target':False,'cpu_percent':app}]}

class IntelligenceTests(unittest.TestCase):
    def test_waits_for_two_contended_samples(self):
        p=PressurePolicy();self.assertEqual(p.select(sm(),[APP]),[]);self.assertEqual(p.select(sm(),[APP]),[APP]);self.assertEqual(p.select(sm(app=.1),[APP]),[APP]);self.assertEqual(p.select(sm(running=False),[APP]),[])
    def test_idle_no_adjustment(self):
        p=PressurePolicy();self.assertEqual(p.select(sm(target=.01,app=0),[APP]),[]);self.assertEqual(p.select(sm(target=.01,app=0),[APP]),[])
    def test_saved_profile_switch(self):
        self.assertEqual(select_profile(GAME,[GAME,OTHER],[OTHER]),OTHER);self.assertEqual(select_profile(GAME,[GAME,OTHER],[GAME,OTHER]),GAME)
        self.assertEqual(select_profile(GAME,[GAME,OTHER],[]),GAME)
    def test_summary_and_baseline(self):
        a={'cpu_percent':20,'memory_available_mib':1000,'verified_count':2,'verified_names':['chrome.exe']};b={'cpu_percent':30,'memory_available_mib':900,'verified_count':1,'verified_names':['chrome.exe']}
        r=session_summary('Game',[a,b],['adjusted'],10,[{'cpu_percent':40,'memory_available_mib':850}]);self.assertEqual(r['mean_system_cpu_percent'],25);self.assertEqual(r['peak_verified_processes'],2);self.assertEqual(r['baseline_mean_cpu_percent'],40)
        self.assertIsNone(session_summary('Game',[],[],1)['mean_system_cpu_percent'])
    def test_brand_icon(self):
        img=brand_icon();self.assertEqual(img.size,(64,64));self.assertEqual(img.mode,'RGBA')
