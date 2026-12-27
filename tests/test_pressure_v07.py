import unittest
from proctact.resource_pressure import thresholds, pressure, memory_fields
from proctact.intelligence import PressurePolicy
from proctact.ui_helpers import grouped_usage, comparison_delta
from proctact.monitor import executable_key

class PressureTests(unittest.TestCase):
    def test_available_not_working_set(self):
        result=memory_fields(1024*1048576,8192*1048576)
        self.assertEqual(result['memory_available_mib'],1024);self.assertEqual(result['memory_used_percent'],87.5)
        self.assertIsNone(memory_fields(0,0)['memory_used_percent'])
        self.assertEqual(memory_fields(200,100)['memory_used_percent'],0)
    def test_pressure_and_rankings(self):
        rows=[{'pid':1,'rss_mib':800,'cpu_percent':None},{'pid':2,'rss_mib':200,'cpu_percent':4},{'pid':3,'rss_mib':100,'cpu_percent':20}]
        p=pressure({'memory_available_mib':100,'memory_total_mib':1000,'cpu_percent':50,'processes':rows})
        self.assertTrue(p.high_ram);self.assertEqual(p.used_percent,90)
        self.assertEqual([r['pid'] for r in p.top_ram],[1,2,3]);self.assertEqual([r['pid'] for r in p.top_cpu],[3,2])
        self.assertFalse(pressure({'memory_available_mib':300,'memory_total_mib':1000}).high_ram)
    def test_presets_and_bounds(self):
        self.assertGreater(thresholds('conservative')['min_app_cpu'],thresholds('aggressive')['min_app_cpu'])
        val=thresholds('custom',{'min_app_cpu':0,'system_threshold':80,'ram_alert':float('nan'),'target_threshold':'oops'})
        self.assertEqual(val['system_threshold'],80);self.assertEqual(val['min_app_cpu'],2);self.assertEqual(val['ram_alert'],85)
    def test_presets_change_smart_behavior(self):
        path=r'C:\Apps\Discord.exe'
        sample={'target_running':True,'cpu_percent':50,'processes':[{'path':path,'cpu_percent':1.2,'target':False}]}
        def policy(name):
            t=thresholds(name);return PressurePolicy(t['min_app_cpu'],t['system_threshold'],t['target_threshold'])
        conservative=policy('conservative');aggressive=policy('aggressive')
        for _ in range(2):a=aggressive.select(sample,[path]);c=conservative.select(sample,[path])
        self.assertEqual(a,[path]);self.assertEqual(c,[])
    def test_grouped_usage_and_p99_direction(self):
        path=r'C:\App\Discord.exe'
        rows=[{'path':path,'rss_mib':100,'cpu_percent':None},{'path':path,'rss_mib':200,'cpu_percent':3.0}]
        usage=grouped_usage(rows)[executable_key(path)]
        self.assertEqual(usage['ram'],300);self.assertEqual(usage['cpu'],3);self.assertTrue(usage['cpu_known'])
        self.assertEqual(comparison_delta(20,10,True),(-50.0,'good'))
        self.assertEqual(comparison_delta(20,10,False),(-50.0,'bad'))
