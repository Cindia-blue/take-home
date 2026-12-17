"""Actual privileged Linux tests. Explicitly opt in; NOT RUN when skipped."""
import json,os,pathlib,sqlite3,sys,tempfile,unittest
from composer.artifacts import build,verify,ArtifactError
from composer.catalog import Catalog,Conflict
from composer.runtime import Runner,Unknown
@unittest.skipUnless(sys.platform=='linux' and os.geteuid()==0 and os.environ.get('COMPOSER_LIVE')=='1','NOT RUN: set COMPOSER_LIVE=1 on dedicated root Linux VM')
class LiveD1(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.fixture=pathlib.Path(os.environ['COMPOSER_FIXTURES']).resolve();cls.state=pathlib.Path(tempfile.mkdtemp(prefix='composer-d1-',dir='/var/tmp'));cls.catalog=Catalog(cls.state)
  idx=json.loads((cls.fixture/'fixture-index.json').read_text());cls.ms=[]
  for k in ['tasks','harnesses']:
   f=idx[k][0];m=build(cls.fixture/f['source'],cls.fixture/f['manifest'],cls.state);cls.catalog.register(m);cls.ms.append(m)
  cls.t,cls.h=[x['digest'] for x in cls.ms];print('LIVE_STATE='+str(cls.state),flush=True)
 def test_a_dependency_pass_failure_and_retry(self):
  runner=Runner(self.state);original=runner.command
  def observed(argv,**kwargs):
   import fcntl
   fd=os.open(self.state/'catalog.lock',os.O_RDWR)
   try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
   finally:os.close(fd)
   if argv[0]=='mount':
    self.assertTrue(any(x['state']=='PREPARING' and len(x['refs'])==2 for x in self.catalog.inspect()))
   return original(argv,**kwargs)
  runner.command=observed
  r=runner.run(self.t,self.h,'passing');self.assertEqual(r['exit_code'],0);self.assertIn('DEPENDENCY_OK',r['stdout']);self.assertIn('/opt/harness/site-packages',r['stdout']);self.assertEqual(self.catalog.inspect(r['id'])[0]['refs'],[])
  info=json.loads((pathlib.Path(r['log']).parent/'actual-oci.json').read_text());self.assertEqual(info['process']['user']['uid'],65534);self.assertEqual(info['linux']['seccomp']['defaultAction'],'SCMP_ACT_ERRNO');self.assertTrue(info['process']['noNewPrivileges'])
  write=Runner(self.state).run(self.t,self.h,'private-write',['/usr/bin/python3.12','-c','from pathlib import Path; p=Path("/work/probe"); p.write_text("private-write"); print(p.read_text())'])
  self.assertEqual(write['exit_code'],0);self.assertEqual(write['stdout'].strip(),'private-write');self.assertFalse((self.fixture/'task-01/work/probe').exists());verify(self.t,self.state)
  repeat=Runner(self.state).run(self.t,self.h,'passing');self.assertTrue(repeat['duplicate']);self.assertEqual(repeat['id'],r['id'])
  argv=['/usr/bin/python3.12','-m','pytest','/opt/task/failure_case.py','-q','-p','no:cacheprovider']
  failed=Runner(self.state).run(self.t,self.h,'expected-failure',argv);self.assertEqual(failed['exit_code'],1);self.assertIn('intentional failure',failed['stdout']);self.assertEqual(failed['state'],'CLEANED');self.assertEqual(self.catalog.inspect(failed['id'])[0]['refs'],[])
 def test_b_missing_and_incompatible_before_launch(self):
  before=len(self.catalog.inspect())
  with self.assertRaises(FileNotFoundError):Runner(self.state).run('0'*64,self.h,'missing')
  f=json.loads((self.fixture/'harness-01.json').read_text());f['compatibility']='incompatible-v1';m=build(self.fixture/'harness-01',f,self.state);self.catalog.register(m)
  with self.assertRaises(ValueError):Runner(self.state).run(self.t,m['digest'],'wrong-profile')
  self.assertEqual(len(self.catalog.inspect()),before)
 def test_c_corruption_rejected_before_launch(self):
  state=pathlib.Path(tempfile.mkdtemp(prefix='composer-corrupt-',dir='/var/tmp'));c=Catalog(state)
  f=json.loads((self.fixture/'harness-01.json').read_text());m=build(self.fixture/'harness-01',f,state);c.register(m);blob=state/'blobs/sha256'/(m['digest']+'.erofs');blob.chmod(0o644)
  with blob.open('r+b') as h:h.seek(0);h.write(b'CORRUPTED')
  with self.assertRaises(ArtifactError):verify(m['digest'],state)
  self.assertEqual(c.inspect(),[])
 def test_d_unknown_retains_reservation_without_side_effect(self):
  with self.assertRaises(Unknown):Runner(self.state).run(self.t,self.h,'unknown',fault='after-reserve')
  r=next(x for x in self.catalog.inspect() if x['request']=='unknown');self.assertEqual(r['state'],'UNKNOWN');self.assertEqual(len(r['refs']),2)
  with self.assertRaises(Conflict):Runner(self.state).run(self.t,self.h,'unknown')
  resources=json.loads(r['resources']);self.assertFalse((pathlib.Path(resources['base'])/'root').exists())

 def test_e_all_six_dependency_combinations(self):
  idx=json.loads((self.fixture/'fixture-index.json').read_text());groups={}
  for kind in ['tasks','harnesses']:
   groups[kind]=[]
   for f in idx[kind]:
    m=build(self.fixture/f['source'],self.fixture/f['manifest'],self.state);self.catalog.register(m);groups[kind].append(m)
  count=0
  for t in groups['tasks']:
   for h in groups['harnesses']:
    result=Runner(self.state).run(t['digest'],h['digest'],'matrix-'+t['name']+'-'+h['name']);self.assertEqual(result['exit_code'],0);self.assertIn('DEPENDENCY_OK',result['stdout']);count+=1
  self.assertEqual(count,6);print('REAL_DEPENDENCY_COMBINATIONS='+str(count),flush=True)
