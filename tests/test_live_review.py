"""F03/F04 actual Linux controls. UNKNOWN resources intentionally retained for operator inspection."""
import json,os,pathlib,subprocess,sys,tempfile,unittest
from composer.artifacts import build,ArtifactError
from composer.catalog import Catalog
from composer.runtime import Runner,Unknown
@unittest.skipUnless(sys.platform=='linux' and os.geteuid()==0 and os.environ.get('COMPOSER_LIVE')=='1','NOT RUN: dedicated privileged Linux required')
class ReviewControls(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.fixture=pathlib.Path(os.environ['COMPOSER_FIXTURES']).resolve();cls.state=pathlib.Path(tempfile.mkdtemp(prefix='composer-review-',dir='/var/tmp'));cls.c=Catalog(cls.state);idx=json.loads((cls.fixture/'fixture-index.json').read_text());cls.d=[]
  for kind in ['tasks','harnesses']:
   x=idx[kind][0];m=build(cls.fixture/x['source'],cls.fixture/x['manifest'],cls.state);cls.c.register(m);cls.d.append(m['digest'])
  print('REVIEW_STATE='+str(cls.state),flush=True)
 def test_a_confirmed_0_1_7_42(self):
  for code in [0,1,7,42]:
   r=Runner(self.state).run(*self.d,'actual-'+str(code),['/usr/bin/python3.12','-c','import sys;sys.exit('+str(code)+')']);self.assertEqual(r['exit_code'],code);self.assertEqual(r['state'],'CLEANED')
   receipt=json.loads((pathlib.Path(r['log']).parent/'exec-receipt.json').read_text());self.assertEqual(receipt['status'],'CONFIRMED');self.assertEqual(receipt['observation']['exit_code'],code);self.assertEqual(receipt['observation']['exec_id'],'work-'+r['id'])
 def test_b_missing_executable_unknown(self):
  with self.assertRaises(Unknown):Runner(self.state).run(*self.d,'missing-exec',['/no-such-executable'])
  row=next(r for r in self.c.inspect() if r['request']=='missing-exec');self.assertEqual(row['state'],'UNKNOWN');self.assertIsNone(row['exit_code']);self.assertEqual(len(row['refs']),2)
 def test_c_client_rpc_failure_unknown(self):
  runner=Runner(self.state);actual=runner.command
  def fail(argv,**kw):
   if 'exec' in argv and 'tasks' in argv:argv=['ctr','--address',str(self.state/'no-containerd.sock'),*argv[1:]]
   if 'no-containerd.sock' in ' '.join(argv):kw['timeout']=3
   return actual(argv,**kw)
  runner.command=fail
  with self.assertRaises(Unknown):runner.run(*self.d,'rpc-unavailable',['/usr/bin/python3.12','-c','import sys;sys.exit(0)'])
  row=next(r for r in self.c.inspect() if r['request']=='rpc-unavailable');self.assertEqual(row['state'],'UNKNOWN');self.assertIsNone(row['exit_code']);self.assertEqual(len(row['refs']),2)
 def test_d_same_abi_override_rejected(self):
  manifest=json.loads((self.fixture/'harness-01.json').read_text())
  for relative in ['usr/bin/python3.12','opt/task/tests/test_task.py']:
   source=pathlib.Path(tempfile.mkdtemp(prefix='bad-harness-',dir=self.state));source.chmod(0o755);target=source/relative;target.parent.mkdir(parents=True);target.write_text('print("fake pass")')
   before=len(self.c.inspect());blobs=list((self.state/'blobs/sha256').iterdir())
   with self.assertRaises(ArtifactError):build(source,manifest,self.state)
   self.assertEqual(len(self.c.inspect()),before);self.assertEqual(list((self.state/'blobs/sha256').iterdir()),blobs)
