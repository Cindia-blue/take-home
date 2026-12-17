import tempfile,unittest
from composer.catalog import Catalog,Conflict
class CatalogTests(unittest.TestCase):
 def test_references_idempotence_unknown(self):
  with tempfile.TemporaryDirectory() as p:
   c=Catalog(p)
   for d in ['a'*64,'b'*64]:c.register({'digest':d})
   r,new=c.reserve('key','a'*64,'b'*64,['x']);self.assertTrue(new);self.assertEqual(len(c.inspect()[0]['refs']),2)
   r2,new=c.reserve('key','a'*64,'b'*64,['x']);self.assertFalse(new);self.assertEqual(r['id'],r2['id'])
   with self.assertRaises(Conflict):c.reserve('key','a'*64,'b'*64,['y'])
   with self.assertRaises(Conflict):c.update(r['id'],r['op'],'RUNNING',release=True)
   self.assertEqual(len(c.inspect()[0]['refs']),2)
   c.update(r['id'],r['op'],'UNKNOWN',detail='timeout')
   with self.assertRaises(Conflict):c.update(r['id'],r['op'],'CLEANED',release=True)
   self.assertEqual(len(c.inspect()[0]['refs']),2)
 def test_cleanup_releases_only_own_refs(self):
  with tempfile.TemporaryDirectory() as p:
   c=Catalog(p)
   for d in ['a'*64,'b'*64]:c.register({'digest':d})
   a,_=c.reserve('a','a'*64,'b'*64,['x']);b,_=c.reserve('b','a'*64,'b'*64,['x'])
   for state in ['LAUNCHING','RUNNING','EXITED','CLEANING']:c.update(a['id'],a['op'],state,0)
   c.retire_consumers(a['id'],a['op'])
   c.update(a['id'],a['op'],'CLEANED',0,release=True)
   self.assertEqual(c.inspect(a['id'])[0]['refs'],[]);self.assertEqual(len(c.inspect(b['id'])[0]['refs']),2)

 def test_lock_acquisition_is_bounded(self):
  import os,fcntl,time
  with tempfile.TemporaryDirectory() as p:
   Catalog(p);fd=os.open(p+'/catalog.lock',os.O_RDWR)
   try:
    fcntl.flock(fd,fcntl.LOCK_EX);start=time.monotonic()
    with self.assertRaises(Conflict):Catalog(p,lock_timeout=.05)
    self.assertLess(time.monotonic()-start,.5)
   finally:os.close(fd)

class LifecycleClaimTests(unittest.TestCase):
 def test_claim_reads_current_state_and_preserves_completed_exit(self):
  with tempfile.TemporaryDirectory() as path:
   c=Catalog(path)
   for d in ['a'*64,'b'*64]:c.register({'digest':d})
   r,_=c.reserve('race','a'*64,'b'*64,['x'],mode='detached')
   with self.assertRaises(Conflict):c.claim(r['id'],'wait')
   for state in ['LAUNCHING','RUNNING']:c.update(r['id'],r['op'],state)
   c.update(r['id'],r['op'],'EXITED',7)
   current,token=c.claim(r['id'],'wait');self.assertIsNone(token);self.assertEqual(current['exit_code'],7);self.assertEqual(c.inspect(r['id'])[0]['state'],'EXITED')
 def test_stop_deadline_reaches_each_external_call(self):
  import subprocess,time
  from composer.runtime import Runner
  with tempfile.TemporaryDirectory() as path:
   runner=Runner(path);seen=[]
   def ctr(*argv,**kwargs):
    seen.append(kwargs['timeout']);time.sleep(.01)
    return subprocess.CompletedProcess(argv,0,'TASK PID STATUS\nx 1 RUNNING\n' if argv[:2]==('tasks','list') and len(seen)==1 else 'TASK PID STATUS\nx 1 STOPPED\n','')
   runner.stop_owned(ctr,'x',.5);self.assertGreaterEqual(len(seen),3);self.assertTrue(all(0<t<=.5 for t in seen));self.assertLess(seen[-1],seen[0])

 def test_foreground_stop_never_queues_or_changes_intent(self):
  with tempfile.TemporaryDirectory() as path:
   c=Catalog(path)
   for d in ['a'*64,'b'*64]:c.register({'digest':d})
   row,_=c.reserve('foreground','a'*64,'b'*64,['x'])
   with self.assertRaises(Conflict):c.desire_stop(row['id'])
   self.assertEqual(c.control(row['id'])['desired'],'RUNNING');self.assertEqual(c.inspect(row['id'])[0]['state'],'PREPARING')
