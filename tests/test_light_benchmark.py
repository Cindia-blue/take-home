import unittest,tempfile,pathlib,json,zipfile
from unittest.mock import patch
from benchmarks import light
class LightTests(unittest.TestCase):
 def fixture(self,root):
  f=root/'fixtures';f.mkdir();w=f/'wheels';w.mkdir()
  with zipfile.ZipFile(w/'pip-24.3.1-py3-none-any.whl','w') as z:z.writestr('pip/__init__.py','')
  for name in ['task-01','task-02','harness-01','harness-02']:
   p=f/name;p.mkdir();(p/'marker').write_text(name)
   if name.startswith('task'):(p/'work').mkdir();(p/'tmp').mkdir()
   else:
    site=p/'opt/harness/site-packages';site.mkdir(parents=True);(site/'harness_plugin.py').write_text(name);(site.parent/'version').write_text(name)
  return f
 def test_prepare_dynamic_only_and_empty_install_target(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=pathlib.Path(tmp);f=self.fixture(root);out=light.prepare(f,root/'prepared');self.assertFalse((out/'oci').exists());self.assertFalse((out/'fullpair').exists());self.assertEqual(list((out/'dynamic/opt/harness/site-packages').iterdir()),[]);self.assertTrue((out/'dynamic/opt/installer/pip/__init__.py').exists())
 def test_both_updates_and_explicit_discard_preserve_evidence(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=pathlib.Path(tmp);f=self.fixture(root);calls=[]
   def fake(source,manifest,state):
    calls.append(source.name);state.mkdir(parents=True,exist_ok=True);(state/source.name).write_text('artifact');(state/('build-event-'+source.name+'.json')).write_text('{}')
   with patch.object(light,'build',fake):rows=light.build_update(f,root/'output',1,True)
   self.assertEqual(len(rows),6);self.assertEqual(calls,['task-01','harness-01','harness-02','task-02']);self.assertFalse((root/'output/0').exists());self.assertTrue((f/'task-01/marker').exists());self.assertTrue((root/'output/discarded-build-evidence/0/files.json').exists())
   for method in ['dynamic','proposed']:
    h=next(r for r in rows if r['method']==method and r['phase']=='harness-change');t=next(r for r in rows if r['method']==method and r['phase']=='task-change');self.assertEqual((h['task_build_jobs'],h['harness_build_jobs'],h['reused_task']),(0,1,True));self.assertEqual((t['task_build_jobs'],t['harness_build_jobs'],t['reused_harness']),(1,0,True))
 def test_oracle_compiles_and_profile_detects_resource_change(self):
  compile(light.ORACLE,'oracle','exec');spec={'process':dict(user={'uid':65534,'gid':65534},noNewPrivileges=True,capabilities={},env=light.ENV,cwd='/work'),'linux':{'resources':{'pids':{'limit':64}},'seccomp':{'defaultAction':'SCMP_ACT_ERRNO'}}};a=light.normalize(spec);spec['linux']['resources']={'pids':{'limit':65}};self.assertNotEqual(a,light.normalize(spec));self.assertIn('/work/ready',light.ORACLE)
