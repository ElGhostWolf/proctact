import csv
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from proctact.monitor import Sampler, ProcessInfo, public_sample, executable_key
from proctact.benchmark import compare, summarize

class MonitorTests(unittest.TestCase):
    def test_matching_cpu_delta_and_privacy(self):
        target=r'C:\\Games\\GTA.exe'; watch=r'C:\\Apps\\Browser.exe'
        a=[ProcessInfo(20,10,'GTA.exe',r'c:\\games\\gta.exe',10,100*1048576,1000),ProcessInfo(21,11,'Browser.exe',watch,10,200*1048576,None)]
        b=[ProcessInfo(20,10,'GTA.exe',target,11,100*1048576,3048),ProcessInfo(21,12,'Browser.exe',watch,30,200*1048576,None)]
        s=Sampler(clock=iter([10,12]).__next__);s.cores=4
        with patch.object(s,'processes',side_effect=[(a,1),(b,0)]):
            first=s.sample(target,[watch]);second=s.sample(target,[watch])
        self.assertTrue(first['target_running']);self.assertIsNone(first['processes'][0]['cpu_percent'])
        game=next(p for p in second['processes'] if p['target']);browser=next(p for p in second['processes'] if p['watched'])
        self.assertEqual(game['cpu_percent'],12.5);self.assertEqual(game['io_kib_s'],1);self.assertIsNone(browser['cpu_percent'])
        exported=public_sample(second,top=0);self.assertEqual(len(exported['processes']),2)
        self.assertNotIn('path',exported['processes'][0]);self.assertNotIn('pid',exported['processes'][0])
    def test_no_name_only_matching(self):
        s=Sampler(clock=lambda:1)
        p=ProcessInfo(1,1,'GTA.exe',r'D:\\Other\\GTA.exe',1,1,1)
        with patch.object(s,'processes',return_value=([p],0)):
            self.assertFalse(s.sample(r'C:\\Games\\GTA.exe')['target_running'])
    def test_live_sampling(self):
        s=Sampler();a=s.sample();b=s.sample()
        self.assertGreater(a['memory_total_mib'],0);self.assertIsInstance(b['processes'],list)

class BenchmarkTests(unittest.TestCase):
    def make_csv(self,folder,name,values,apps=None):
        p=Path(folder)/name
        with p.open('w',newline='') as f:
            writer=csv.writer(f);writer.writerow(['Application','ProcessID','SwapChainAddress','MsBetweenPresents'])
            for i,v in enumerate(values):writer.writerow([apps[i] if apps else 'Game.exe',1,'0x01',v])
        return p
    def test_compare(self):
        with tempfile.TemporaryDirectory() as d:
            a=self.make_csv(d,'a.csv',[20]*100);b=self.make_csv(d,'b.csv',[10]*100)
            r=compare(a,b);self.assertEqual(r['before']['average_fps'],50);self.assertEqual(r['after']['average_fps'],100);self.assertEqual(r['delta_after_minus_before']['p99_ms'],-10)
            self.assertTrue(compare(a,a)['unchanged_at_report_precision'])
    def test_mixed_groups_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            a=self.make_csv(d,'a.csv',[20]*200,['Game.exe']*100+['Other.exe']*100)
            with self.assertRaisesRegex(ValueError,'Multiple'):summarize(a)
            self.assertEqual(summarize(a,application='GAME.EXE')['valid_frames'],100)
    def test_invalid_rows_and_slow_frames(self):
        with tempfile.TemporaryDirectory() as d:
            a=self.make_csv(d,'a.csv',[10]*99+[60,'NaN',0])
            r=summarize(a);self.assertEqual(r['skipped_rows'],2);self.assertEqual(r['frames_over_50ms'],1);self.assertAlmostEqual(r['one_percent_low_fps'],16.67)
    def test_short_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            p=self.make_csv(d,'short.csv',[20]*99)
            with self.assertRaisesRegex(ValueError,'100'):summarize(p)

if __name__=='__main__':unittest.main()
