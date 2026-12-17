"""Opt-in Linux D2 subprocess CLI tests, with owned state and exact IDs."""
import json,os,pathlib,subprocess,sys,tempfile,time,unittest,threading
from composer.artifacts import build
from composer.catalog import Catalog

@unittest.skipUnless(sys.platform=='linux' and os.geteuid()==0 and os.environ.get('COMPOSER_LIVE')=='1','NOT RUN: dedicated Linux root with COMPOSER_LIVE=1 required')
class LiveD2(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.state=pathlib.Path(tempfile.mkdtemp(prefix='composer-d2-',dir='/var/tmp'));cls.cat=Catalog(cls.state)
  fixture=pathlib.Path(os.environ['COMPOSER_FIXTURES']);idx=json.loads((fixture/'fixture-index.json').read_text());ms=[]
  for kind in ['tasks','harnesses']:
   f=idx[kind][0];m=build(fixture/f['source'],fixture/f['manifest'],cls.state);cls.cat.register(m);ms.append(m)
  cls.task,cls.harness=[m['digest'] for m in ms];cls.events=[];cls.event_lock=threading.Lock()
  print('D2_LIVE_STATE='+str(cls.state),flush=True)
 def cli(self,*args,expected=0):
  cmd=[sys.executable,'-m','composer','--state-dir',str(self.state),*args]
  p=subprocess.run(cmd,capture_output=True,text=True,timeout=45)
  with self.event_lock:
   self.events.append(dict(argv=cmd,exit_code=p.returncode,stdout=p.stdout,stderr=p.stderr));(self.state/'test-cli-events.json').write_text(json.dumps(self.events,indent=2))
  self.assertEqual(p.returncode,expected,p.stdout+p.stderr);return json.loads(p.stdout or p.stderr)
 def launch(self,key,code):return self.cli('launch','--task',self.task,'--harness',self.harness,'--request-id',key,'--','/usr/bin/python3.12','-c',code)
 def mount_id(self,target):
  lines=pathlib.Path('/proc/self/mountinfo').read_text().splitlines()
  return next(x.split()[0] for x in lines if x.split()[4]==target)
 def test_shared_lower_concurrent_lifecycle_and_duplicate(self):
  before_count=len(self.cat.inspect())
  code="import time,pathlib,signal,sys; signal.signal(signal.SIGTERM,lambda *_:sys.exit(143)); p=pathlib.Path('/work/private'); end=time.monotonic()+30\nwhile time.monotonic()<end:p.write_text(str(time.monotonic()));time.sleep(.05)"
  from concurrent.futures import ThreadPoolExecutor
  with ThreadPoolExecutor(max_workers=2) as pool:
   af=pool.submit(self.launch,'a',code);bf=pool.submit(self.launch,'b',code);a=af.result();b=bf.result()
  aid=a['id'];bid=b['id']
  ar=json.loads(self.cat.inspect(aid)[0]['resources']);br=json.loads(self.cat.inspect(bid)[0]['resources'])
  self.assertEqual(ar['lowers'],br['lowers']);self.assertNotEqual(ar['base'],br['base'])
  initial={k:self.mount_id(v) for k,v in ar['lowers'].items()}
  observation={'A':ar,'B':br,'lower_mount_ids':initial,'catalog':self.cat.inspect(),'lowers':self.cat.lower_rows(),'mountinfo':pathlib.Path('/proc/self/mountinfo').read_text()}
  (self.state/'d2-shared-observation.json').write_text(json.dumps(observation,indent=2))
  self.assertEqual(self.launch('a',code)['id'],aid)
  self.assertEqual(len(self.cat.inspect()),before_count+2)
  self.assertTrue(all(len(r['refs'])==2 for r in self.cat.inspect() if r['id'] in (aid,bid)))
  self.cli('stop',aid);self.cli('wait',aid,expected=143)
  # wait must preserve the stopped task until explicit cleanup.
  p=subprocess.run(['ctr','-n',ar['namespace'],'tasks','list'],capture_output=True,text=True,timeout=10)
  self.assertEqual(p.returncode,0,p.stderr);self.assertIn(aid,p.stdout);self.assertIn('STOPPED',p.stdout.upper())
  from concurrent.futures import ThreadPoolExecutor
  with ThreadPoolExecutor(max_workers=2) as pool:
   clean=pool.submit(self.cli,'cleanup',aid)
   new=pool.submit(self.launch,'c',"print('D2_C_ALIVE')")
   clean.result();c=new.result()
  self.assertEqual({k:self.mount_id(v) for k,v in br['lowers'].items()},initial)
  self.assertEqual(len(self.cat.inspect(bid)[0]['refs']),2)
  heartbeat=pathlib.Path(br['base'])/'root/work/private'
  before=heartbeat.read_text();deadline=time.monotonic()+3
  while heartbeat.read_text()==before and time.monotonic()<deadline:time.sleep(.02)
  self.assertNotEqual(heartbeat.read_text(),before,'B must keep executing after A cleanup')
  observation.update(B_heartbeat_before=before,B_heartbeat_after=heartbeat.read_text(),A_cleaned_B_running=self.cat.inspect(aid)[0]['state']=='CLEANED' and self.cat.inspect(bid)[0]['state']=='RUNNING',mount_ids_after_A_cleanup={k:self.mount_id(v) for k,v in br['lowers'].items()})
  (self.state/'d2-shared-observation.json').write_text(json.dumps(observation,indent=2))
  self.cli('wait',c['id']);self.cli('cleanup',c['id'])
  self.assertEqual({k:self.mount_id(v) for k,v in br['lowers'].items()},initial)
  self.cli('stop',bid);self.cli('wait',bid,expected=143);self.cli('cleanup',bid)
  self.assertTrue(all(not r['refs'] for r in self.cat.inspect()))

 def test_detached_exact_exits_and_non_destructive_wait(self):
  for code in [0,1,7,42]:
   r=self.launch('direct-exit-'+str(code),'import sys;sys.exit('+str(code)+')');rid=r['id']
   out=self.cli('wait',rid,expected=code);self.assertEqual(out['exit_code'],code);self.assertEqual(out['container_id'],rid)
   self.assertEqual(self.cli('inspect',rid)[0]['observed_task'],'STOPPED')
   self.assertEqual(len(self.cat.inspect(rid)[0]['refs']),2)
   self.cli('cleanup',rid);self.assertEqual(self.cat.inspect(rid)[0]['refs'],[])

 def test_stop_queued_during_launch(self):
  barrier=self.state/'paused-before-mount';release=self.state/'release-mount'
  script="""import sys,time,pathlib,json
from composer.runtime import Runner
class Paused(Runner):
 def command(self,argv,**kw):
  if argv[0]=='mount' and not pathlib.Path(sys.argv[4]).exists():
   pathlib.Path(sys.argv[4]).write_text('paused');deadline=time.monotonic()+5
   while not pathlib.Path(sys.argv[5]).exists() and time.monotonic()<deadline:time.sleep(.01)
  return super().command(argv,**kw)
try:
 print(json.dumps(Paused(sys.argv[1]).run(sys.argv[2],sys.argv[3],'stop-launch',['/usr/bin/python3.12','-c','print(123)'],detach=True)))
except Exception as e:
 print(json.dumps({'error':str(e)}));sys.exit(75)
"""
  p=subprocess.Popen([sys.executable,'-c',script,str(self.state),self.task,self.harness,str(barrier),str(release)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
  deadline=time.monotonic()+5
  while not barrier.exists() and time.monotonic()<deadline:time.sleep(.01)
  self.assertTrue(barrier.exists());row=next(x for x in self.cat.inspect() if x['request']=='stop-launch');self.assertEqual(row['state'],'PREPARING')
  stop=self.cli('stop',row['id']);self.assertTrue(stop['stop_queued']);release.touch();stdout,stderr=p.communicate(timeout=15)
  self.events.append(dict(case='stop-during-launch',argv=p.args,exit_code=p.returncode,stdout=stdout,stderr=stderr));(self.state/'test-cli-events.json').write_text(json.dumps(self.events,indent=2))
  self.assertEqual(p.returncode,75);row=self.cat.inspect(row['id'])[0];self.assertEqual(row['state'],'UNKNOWN');self.assertIsNone(row['exit_code']);self.assertEqual(len(row['refs']),2)
  resource=json.loads(row['resources']);tasks=subprocess.run(['ctr','-n',resource['namespace'],'tasks','list'],capture_output=True,text=True,timeout=10);self.assertNotIn(row['id'],tasks.stdout)

 def test_stop_queued_after_submission_ignores_term(self):
  barrier=self.state/'submitted-paused';release=self.state/'release-submitted'
  script="""import sys,time,pathlib,json
from composer.runtime import Runner
class Paused(Runner):
 def command(self,argv,**kw):
  result=super().command(argv,**kw)
  if argv[0]=='ctr' and 'run' in argv and '--detach' in argv:
   pathlib.Path(sys.argv[4]).write_text('submitted');deadline=time.monotonic()+10
   while not pathlib.Path(sys.argv[5]).exists() and time.monotonic()<deadline:time.sleep(.01)
  return result
try:
 code="import signal,time,pathlib;signal.signal(signal.SIGTERM,signal.SIG_IGN);pathlib.Path('/work/ignore-ready').write_text('ready');time.sleep(20)"
 print(json.dumps(Paused(sys.argv[1]).run(sys.argv[2],sys.argv[3],'stop-submitted',['/usr/bin/python3.12','-c',code],detach=True)))
except Exception as e:
 print(json.dumps({'error':str(e)}));sys.exit(75)
"""
  p=subprocess.Popen([sys.executable,'-c',script,str(self.state),self.task,self.harness,str(barrier),str(release)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
  deadline=time.monotonic()+10;row=None
  while time.monotonic()<deadline:
   row=next((x for x in self.cat.inspect() if x['request']=='stop-submitted'),None)
   if row and barrier.exists() and (pathlib.Path(json.loads(row['resources'])['base'])/'root/work/ignore-ready').exists():break
   time.sleep(.02)
  self.assertIsNotNone(row);self.assertTrue(barrier.exists());self.assertEqual(row['state'],'LAUNCHING')
  stop=self.cli('stop',row['id']);self.assertTrue(stop['stop_queued']);release.touch();stdout,stderr=p.communicate(timeout=15)
  self.events.append(dict(case='stop-submitted-ignore-term',argv=p.args,exit_code=p.returncode,stdout=stdout,stderr=stderr));(self.state/'test-cli-events.json').write_text(json.dumps(self.events,indent=2))
  self.assertEqual(p.returncode,0,stdout+stderr);outcome=json.loads(stdout);self.assertTrue(outcome['stop_completed']);self.assertEqual(outcome['state'],'EXITED');self.assertEqual(outcome['exit_code'],137)
  self.assertEqual(self.cli('inspect',row['id'])[0]['observed_task'],'STOPPED');self.cli('cleanup',row['id']);self.assertEqual(self.cat.inspect(row['id'])[0]['refs'],[])

 def test_stale_stop_snapshot_after_launch_owner_exits(self):
  launch_barrier=self.state/'stale-launch-paused';launch_release=self.state/'stale-launch-release';stop_barrier=self.state/'stale-stop-paused';stop_release=self.state/'stale-stop-release'
  launch_script="""import sys,time,pathlib,json
from composer.runtime import Runner
class Paused(Runner):
 def command(self,argv,**kw):
  r=super().command(argv,**kw)
  if argv[0]=='ctr' and 'run' in argv and '--detach' in argv:
   pathlib.Path(sys.argv[4]).touch();end=time.monotonic()+10
   while not pathlib.Path(sys.argv[5]).exists() and time.monotonic()<end:time.sleep(.01)
  return r
code="import signal,time,pathlib;signal.signal(signal.SIGTERM,signal.SIG_IGN);pathlib.Path('/work/ready-stale').touch();time.sleep(20)"
print(json.dumps(Paused(sys.argv[1]).run(sys.argv[2],sys.argv[3],'stale-stop',['/usr/bin/python3.12','-c',code],detach=True)))
"""
  launch=subprocess.Popen([sys.executable,'-c',launch_script,str(self.state),self.task,self.harness,str(launch_barrier),str(launch_release)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
  deadline=time.monotonic()+10;row=None
  while time.monotonic()<deadline:
   row=next((r for r in self.cat.inspect() if r['request']=='stale-stop'),None)
   if row and launch_barrier.exists() and (pathlib.Path(json.loads(row['resources'])['base'])/'root/work/ready-stale').exists():break
   time.sleep(.01)
  self.assertIsNotNone(row);self.assertTrue(launch_barrier.exists());self.assertEqual(row['state'],'LAUNCHING')
  stop_script="""import sys,time,pathlib,json
from composer.catalog import Catalog
from composer.runtime import Runner
original=Catalog.desire_stop
def paused(self,id):
 pathlib.Path(sys.argv[3]).touch();end=time.monotonic()+10
 while not pathlib.Path(sys.argv[4]).exists() and time.monotonic()<end:time.sleep(.01)
 return original(self,id)
Catalog.desire_stop=paused
print(json.dumps(Runner(sys.argv[1]).lifecycle(sys.argv[2],'stop')))
"""
  stop=subprocess.Popen([sys.executable,'-c',stop_script,str(self.state),row['id'],str(stop_barrier),str(stop_release)],stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True)
  deadline=time.monotonic()+5
  while not stop_barrier.exists() and time.monotonic()<deadline:time.sleep(.01)
  self.assertTrue(stop_barrier.exists());launch_release.touch();lo,le=launch.communicate(timeout=10);self.assertEqual(launch.returncode,0,lo+le);self.assertEqual(json.loads(lo)['state'],'RUNNING')
  stop_release.touch();so,se=stop.communicate(timeout=15);self.assertEqual(stop.returncode,0,so+se);self.assertEqual(json.loads(so)['observed_task'],'STOPPED');self.assertNotIn('stop_queued',json.loads(so))
  self.events.extend([dict(case='stale-stop-launch',argv=launch.args,exit_code=launch.returncode,stdout=lo,stderr=le),dict(case='stale-stop-caller',argv=stop.args,exit_code=stop.returncode,stdout=so,stderr=se)]);(self.state/'test-cli-events.json').write_text(json.dumps(self.events,indent=2))
  self.cli('wait',row['id'],expected=137);self.cli('cleanup',row['id']);self.assertEqual(self.cat.inspect(row['id'])[0]['refs'],[])

 def test_stale_wait_claim_preserves_confirmed_exit(self):
  from composer.runtime import Runner
  launched=self.launch('stale-wait','import sys;sys.exit(7)');rid=launched['id'];runner=Runner(self.state);original=runner.catalog.claim
  def raced(id,action):
   nested=Runner(self.state).lifecycle(id,'wait');self.assertEqual(nested['exit_code'],7)
   return original(id,action)
  runner.catalog.claim=raced;result=runner.lifecycle(rid,'wait');self.assertEqual(result['exit_code'],7);self.assertEqual(self.cat.inspect(rid)[0]['state'],'EXITED');self.assertEqual(len(self.cat.inspect(rid)[0]['refs']),2);self.cli('cleanup',rid)
 def test_short_wait_preserves_observable_task(self):
  launched=self.launch('short-wait','import signal,sys,time;signal.signal(signal.SIGTERM,lambda *_:sys.exit(0));time.sleep(5)');rid=launched['id']
  timeout_result=self.cli('wait',rid,'--timeout','0.05',expected=75);self.assertEqual(timeout_result['type'],'NotReady');self.assertEqual(self.cat.inspect(rid)[0]['state'],'RUNNING');self.assertEqual(len(self.cat.inspect(rid)[0]['refs']),2)
  self.cli('stop',rid);self.cli('wait',rid);self.cli('cleanup',rid)

if __name__=='__main__':unittest.main()
