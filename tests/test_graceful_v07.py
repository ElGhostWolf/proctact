import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock
import psutil
from proctact.session_close import Candidate, ClosedApps, GracefulSession
from proctact.catalog import ProfileRules
from proctact.monitor import executable_key

GAME=r'C:\Games\Game.exe'
APP=r'C:\Apps\Discord.exe'
C=Candidate(22,1.0,APP,'Discord.exe',(1,2,3))

class Backend:
    def __init__(self):
        self.permit=True;self.has_window=True;self.is_alive=True;self.is_running=False;self.requests=[];self.opens=[]
    def inspect(self,pid):return C
    def allowed(self,c,target,protected):return self.permit
    def windows(self,pid):return [123] if self.has_window else []
    def request(self,c,target,protected):self.requests.append(c);return True
    def alive(self,c):return self.is_alive
    def running_path(self,path):return self.is_running
    def reopen(self,row):self.opens.append(row['path']);return True

class GracefulTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.history=ClosedApps(Path(self.tmp.name)/'closed-apps.json')
        self.backend=Backend();self.now=0;self.session=GracefulSession(self.backend,self.history,lambda:self.now)
        self.rules=ProfileRules();self.rules.app_actions[executable_key(APP)]='close'
        self.rows=[{'pid':22,'path':APP}]
    def test_plan_only_visible_approved_apps(self):
        self.assertEqual(self.session.plan(GAME,self.rows,self.rules),[C])
        self.backend.has_window=False;self.assertEqual(self.session.plan(GAME,self.rows,self.rules),[])
        self.backend.has_window=True;self.backend.permit=False;self.assertEqual(self.session.plan(GAME,self.rows,self.rules),[])
    def test_missing_confirmation_does_nothing(self):
        self.assertEqual(self.session.start(GAME,[C],self.rules),0);self.assertEqual(self.backend.requests,[])
    def test_recheck_at_action_time(self):
        candidates=self.session.plan(GAME,self.rows,self.rules);self.backend.permit=False
        self.assertEqual(self.session.start(GAME,candidates,self.rules,True),0);self.assertEqual(self.backend.requests,[])
    def test_target_or_keep_never_close(self):
        self.assertEqual(self.session.start(APP,[C],self.rules,True),0)
        self.rules.app_actions[executable_key(APP)]='priority'
        self.assertEqual(self.session.start(GAME,[C],self.rules,True),0)
    def test_timeout_never_force_or_record(self):
        self.session.start(GAME,[C],self.rules,True);self.now=4.9
        self.assertEqual(self.session.poll(),[]);self.now=5.1
        self.assertEqual(self.session.poll(),[('Discord.exe','timeout')]);self.assertFalse(self.session.pending)
        self.assertEqual(self.history.records(GAME),[]);self.assertEqual(len(self.backend.requests),1)
        self.assertEqual(self.session.start(GAME,[C],self.rules,True),0)
    def test_confirmed_exit_saved_by_profile_and_reopen_opt_in(self):
        self.session.start(GAME,[C],self.rules,True);self.backend.is_alive=False
        self.assertEqual(self.session.poll(),[('Discord.exe','closed')])
        rows=ClosedApps(self.history.path).records(GAME);self.assertEqual(rows[0]['path'],APP)
        self.assertEqual(self.history.records(r'C:\Games\Other.exe'),[])
        self.assertEqual(self.session.reopen(GAME,[APP]),[]);self.assertEqual(self.backend.opens,[])
        self.assertEqual(self.session.reopen(GAME,[APP],True),[('Discord.exe',True)]);self.assertEqual(self.history.records(GAME),[])
    def test_tray_or_other_instance_not_recorded(self):
        self.session.start(GAME,[C],self.rules,True);self.backend.is_alive=False;self.backend.is_running=True
        self.assertEqual(self.session.poll(),[('Discord.exe','still_running')]);self.assertFalse(self.history.records(GAME))
    def test_record_write_failure_does_not_claim_success(self):
        self.session.start(GAME,[C],self.rules,True);self.backend.is_alive=False
        self.history.save=Mock(side_effect=OSError('disk'))
        self.assertEqual(self.session.poll(),[('Discord.exe','record_failed')]);self.assertFalse(self.history.records(GAME))
    def test_end_keeps_passive_pending_until_timeout(self):
        self.session.start(GAME,[C],self.rules,True);self.session.end();self.assertTrue(self.session.pending)
        self.now=10;self.session.poll();self.assertFalse(self.session.pending)
    def test_reopen_failure_keeps_record(self):
        self.history.record(GAME,C);self.backend.reopen=Mock(return_value=False)
        self.assertEqual(self.session.reopen(GAME,[APP],True),[('Discord.exe',False)]);self.assertTrue(self.history.records(GAME))

    def test_history_preflight_failure_prevents_close(self):
        self.history.save=Mock(side_effect=OSError('disk'))
        self.assertEqual(self.session.start(GAME,[C],self.rules,True),0)
        self.assertEqual(self.backend.requests,[])
    def test_corrupt_history_is_rejected(self):
        self.history.path.write_text('{"game": []}',encoding='utf-8')
        with self.assertRaises(ValueError):ClosedApps(self.history.path)
