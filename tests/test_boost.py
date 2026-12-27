import tempfile
import unittest
from pathlib import Path
import psutil
from proctact.boost import Boost, Journal, protected

GAME=r'C:\Games\Game.exe'
APP=r'C:\Apps\Browser.exe'
PROTECTED=r'C:\Windows\System32\svchost.exe'

class MockBackend:
    supported=True;normal=32;below=16384;owner='test';own_pid=100;system_root=r'C:\Windows'
    def __init__(self):self.procs={22:[1.0,APP,'test',32]};self.changes=[]
    def inspect(self,pid):
        if pid not in self.procs:raise psutil.NoSuchProcess(pid)
        return pid,*self.procs[pid]
    def set_priority(self,pid,value):self.procs[pid][-1]=value;self.changes.append((pid,value))

def sample(running=True, rows=None):
    return {'target_running':running,'processes':rows if rows is not None else [{'pid':22,'path':APP,'name':'Browser.exe'}]}

class BoostTests(unittest.TestCase):
    def setUp(self):
        self.folder=tempfile.TemporaryDirectory();self.addCleanup(self.folder.cleanup)
        self.path=Path(self.folder.name)/'journal.json';self.backend=MockBackend();self.boost=Boost(Journal(self.path),self.backend)
    def test_armed_wait_apply_restore(self):
        self.boost.arm(GAME,[APP]);self.boost.tick(sample(False));self.assertEqual(self.backend.changes,[])
        self.boost.tick(sample());self.assertEqual(self.backend.procs[22][-1],16384);self.assertEqual(len(Journal(self.path).entries),1)
        self.boost.tick(sample());self.assertEqual(len(self.backend.changes),1)
        self.boost.tick(sample(False));self.assertEqual(self.backend.procs[22][-1],32);self.assertFalse(Journal(self.path).entries)
    def test_recover_after_abrupt_close(self):
        self.boost.arm(GAME,[APP]);self.boost.tick(sample())
        fresh=Boost(Journal(self.path),self.backend);self.assertTrue(fresh.restore_all());self.assertEqual(self.backend.procs[22][-1],32)
    def test_pid_reuse_does_not_modify_replacement(self):
        self.boost.arm(GAME,[APP]);self.boost.tick(sample());self.backend.procs[22]=[2.0,APP,'test',16384]
        self.boost.stop();self.assertEqual(self.backend.procs[22][-1],16384);self.assertFalse(Journal(self.path).entries)
    def test_external_change_preserved(self):
        self.boost.arm(GAME,[APP]);self.boost.tick(sample());self.backend.procs[22][-1]=128
        self.boost.stop();self.assertEqual(self.backend.procs[22][-1],128)
    def test_skips_other_user_and_non_normal(self):
        self.boost.arm(GAME,[APP]);self.backend.procs[22][2]='other';self.boost.tick(sample());self.assertFalse(self.backend.changes)
        self.backend.procs[22][2]='test';self.backend.procs[22][3]=128;self.boost.tick(sample());self.assertFalse(self.backend.changes)
    def test_protection(self):
        self.assertTrue(protected(PROTECTED));self.assertTrue(protected(r'C:\Program Files\Some Antivirus\agent.exe'));self.assertTrue(protected(r'C:\App\MsMpEng.exe'))
        self.assertFalse(protected(APP))
        with self.assertRaises(ValueError):self.boost.arm(GAME,[GAME,PROTECTED])
    def test_write_failure_prevents_mutation(self):
        self.boost.arm(GAME,[APP]);self.boost.journal.save=lambda: (_ for _ in ()).throw(OSError('unwritable'))
        self.boost.tick(sample());self.assertFalse(self.backend.changes);self.assertFalse(self.boost.journal.entries)
    def test_restore_failure_retained_and_retried(self):
        self.boost.arm(GAME,[APP]);self.boost.tick(sample());setter=self.backend.set_priority
        self.backend.set_priority=lambda *a: (_ for _ in ()).throw(psutil.AccessDenied(22))
        self.boost.stop();self.assertEqual(len(Journal(self.path).entries),1)
        self.backend.set_priority=setter;self.assertTrue(self.boost.restore_all());self.assertEqual(self.backend.procs[22][-1],32)
    def test_stop_restores(self):
        self.boost.arm(GAME,[APP]);self.boost.tick(sample());self.boost.stop();self.assertFalse(self.boost.armed);self.assertEqual(self.backend.procs[22][-1],32)

    def test_auto_waits_and_adjusts_new_candidate(self):
        self.boost.arm(GAME,[],allow_empty=True);self.boost.tick(sample());self.assertFalse(self.backend.changes)
        self.boost.set_automatic_paths([APP]);self.boost.tick(sample());self.assertEqual(self.boost.verified(),['Browser.exe'])
        self.boost.set_automatic_paths([]);self.boost.tick(sample());self.assertEqual(self.backend.procs[22][-1],32);self.assertEqual(self.boost.verified(),[])
