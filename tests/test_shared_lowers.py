"""Cross-process catalog tests; no filesystem mounts or runtime claims."""
import fcntl,json,os,pathlib,subprocess,sys,tempfile,time,unittest
from composer.catalog import Catalog,Conflict

class SharedLowerTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
  self.root=pathlib.Path(self.tmp.name);self.c=Catalog(self.root)
  self.task='a'*64;self.harness='b'*64
  for d in [self.task,self.harness]:self.c.register({'digest':d})
  self.a,_=self.c.reserve('a',self.task,self.harness,['x'],mode='detached')
  self.b,_=self.c.reserve('b',self.task,self.harness,['x'],mode='detached')
 def child(self,code,*args):
  p=subprocess.run([sys.executable,'-c',code,str(self.root),*args],capture_output=True,text=True,timeout=3)
  self.assertEqual(p.returncode,0,p.stdout+p.stderr);return json.loads(p.stdout)
 def test_pending_mount_has_one_target_and_no_held_flock(self):
  first=self.c.lower_claim(self.task,self.a['id']);self.assertEqual(first['action'],'MOUNT')
  second=self.child('import sys,json;from composer.catalog import Catalog;c=Catalog(sys.argv[1]);print(json.dumps(c.lower_claim(sys.argv[2],sys.argv[3])))',self.task,self.b['id'])
  self.assertEqual(second['action'],'WAIT');self.assertEqual(second['target'],first['target'])
  # A different process can inspect metadata while the external mount is pending.
  rows=self.child('import sys,json;from composer.catalog import Catalog;print(json.dumps(Catalog(sys.argv[1]).inspect()))')
  self.assertEqual(len(rows),2)
  self.c.lower_finish(self.task,first['op'],'READY')
  second=self.c.lower_claim(self.task,self.b['id']);self.assertEqual(second['action'],'REUSE');self.assertEqual(second['target'],first['target'])
 def test_eviction_retains_shared_ref_and_stale_result_rejected(self):
  mount=self.c.lower_claim(self.task,self.a['id']);self.c.lower_finish(self.task,mount['op'],'READY')
  self.assertEqual(self.c.lower_claim(self.task,self.a['id'],evict=True)['action'],'RETAIN')
  with self.assertRaises(Conflict):self.c.lower_finish(self.task,'stale-op','UNMOUNTED')
  self.assertEqual(next(x for x in self.c.lower_rows() if x['digest']==self.task)['state'],'READY')
 def test_duplicate_request_across_process_returns_one_uuid(self):
  result=self.child('import sys,json;from composer.catalog import Catalog;r,new=Catalog(sys.argv[1]).reserve("a","a"*64,"b"*64,["x"],mode="detached");print(json.dumps([r["id"],new]))')
  self.assertEqual(result,[self.a['id'],False]);self.assertEqual(len(self.c.inspect()),2)
 def test_unknown_mount_never_reused_or_expired(self):
  claim=self.c.lower_claim(self.task,self.a['id']);self.c.lower_finish(self.task,claim['op'],'UNKNOWN','lost mount outcome')
  for runtime in [self.a,self.b]:
   with self.assertRaises(Conflict):self.c.lower_claim(self.task,runtime['id'])
  self.assertEqual(len(self.c.inspect(self.a['id'])[0]['refs']),2)
 def test_ref_required_before_lower_side_effect(self):
  with self.assertRaises(Conflict):self.c.lower_claim(self.task,'not-reserved')
  self.assertEqual(next(x for x in self.c.lower_rows() if x['digest']==self.task)['state'],'UNMOUNTED')
 def test_concurrent_retirement_evicts_once_without_releasing_artifact_refs(self):
  mount=self.c.lower_claim(self.task,self.a['id']);self.c.lower_finish(self.task,mount['op'],'READY')
  # Retirement is forbidden while private runtime state remains active.
  with self.assertRaises(Conflict):self.c.retire_consumers(self.a['id'],self.a['op'])
  for runtime in [self.a,self.b]:
   for state in ['LAUNCHING','RUNNING','EXITED','CLEANING']:self.c.update(runtime['id'],runtime['op'],state,0)
  code='import sys,json;from composer.catalog import Catalog;c=Catalog(sys.argv[1]);c.retire_consumers(sys.argv[2],sys.argv[3]);print(json.dumps(c.lower_claim(sys.argv[4],sys.argv[2],evict=True)))'
  from concurrent.futures import ThreadPoolExecutor
  with ThreadPoolExecutor(max_workers=2) as pool:
   claims=list(pool.map(lambda runtime:self.child(code,runtime['id'],runtime['op'],self.task),[self.a,self.b]))
  # First retire may retain until second retires; no double unmount is allowed.
  unmounts=[r for r in claims if r['action']=='UNMOUNT']
  self.assertEqual(len(unmounts),1,claims)
  self.assertTrue(all(r['action'] in ['RETAIN','WAIT','UNMOUNT'] for r in claims))
  self.assertEqual(len(self.c.inspect(self.a['id'])[0]['refs']),2)
  self.assertEqual(len(self.c.inspect(self.b['id'])[0]['refs']),2)
  self.c.lower_finish(self.task,unmounts[0]['op'],'UNMOUNTED')
  for runtime in [self.a,self.b]:self.assertEqual(self.c.lower_claim(self.task,runtime['id'],evict=True)['action'],'ABSENT')

 def test_separate_process_lock_timeout_is_bounded(self):
  fd=os.open(self.root/'catalog.lock',os.O_RDWR)
  try:
   fcntl.flock(fd,fcntl.LOCK_EX)
   result=self.child('import sys,json,time;from composer.catalog import Catalog,Conflict;t=time.monotonic()\ntry:Catalog(sys.argv[1],lock_timeout=.05)\nexcept Conflict:print(json.dumps({"busy":True,"elapsed":time.monotonic()-t}))')
   self.assertTrue(result['busy']);self.assertLess(result['elapsed'],1)
  finally:os.close(fd)

if __name__=='__main__':unittest.main()
