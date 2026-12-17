import importlib.util,pathlib,tempfile,unittest,zipfile,json,hashlib
s=importlib.util.spec_from_file_location('fixtures',pathlib.Path(__file__).resolve().parents[1]/'tools/prepare_fixtures.py');m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
class Fixtures(unittest.TestCase):
 def test_zip_escape(self):
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d)/'bad.whl'
   with zipfile.ZipFile(p,'w') as z:z.writestr('../escape','bad')
   with self.assertRaises(ValueError):m.extract(p,pathlib.Path(d)/'target')
 def test_lock(self):
  lock=json.loads((m.ROOT/'fixtures/wheels.lock.json').read_text());self.assertEqual(len(lock),5)
  for x in lock:self.assertEqual(len(x['sha256']),64);self.assertTrue(x['url'].startswith('https://files.pythonhosted.org/'))

 def test_index_group_counts(self):
  index={'tasks':[],'harnesses':[]}
  for kind,count in [('task',2),('harness',3)]:
   for n in range(count):m.add_component(index,kind,f'{kind}-{n}',f'{kind}-{n}.json')
  self.assertEqual(len(index['tasks']),2)
  self.assertEqual(len(index['harnesses']),3)
  self.assertEqual(index['harnesses'][2],{'source':'harness-2','manifest':'harness-2.json'})
  self.assertEqual(set(index),{'tasks','harnesses'})
