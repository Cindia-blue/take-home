import hashlib,importlib.util,json,pathlib,tempfile,unittest
spec=importlib.util.spec_from_file_location('baseline_prepare',pathlib.Path(__file__).parents[1]/'benchmarks/prepare.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class Baselines(unittest.TestCase):
 def test_oci_digests_and_layer_reuse(self):
  with tempfile.TemporaryDirectory() as d:
   p=pathlib.Path(d);t=p/'task';h=p/'harness';t.mkdir();h.mkdir();(t/'a').write_text('task');(h/'b').write_text('harness')
   o=m.prepare(t,h,p/'out');idx=json.loads((o/'oci/index.json').read_text());desc=idx['manifests'][0];data=(o/'oci/blobs/sha256'/desc['digest'].split(':')[1]).read_bytes();self.assertEqual(hashlib.sha256(data).hexdigest(),desc['digest'].split(':')[1]);manifest=json.loads(data);self.assertEqual(len(manifest['layers']),2)
   for layer in manifest['layers']:
    raw=(o/'oci/blobs/sha256'/layer['digest'].split(':')[1]).read_bytes();self.assertEqual(len(raw),layer['size']);self.assertEqual(hashlib.sha256(raw).hexdigest(),layer['digest'].split(':')[1])
   self.assertEqual((o/'fullpair/a').read_text(),'task');self.assertEqual((o/'fullpair/b').read_text(),'harness')
   with self.assertRaises(ValueError):m.prepare(t,h,o)
 def test_runtime_permissions_and_no_cap_all(self):
  with tempfile.TemporaryDirectory() as d:
   root=pathlib.Path(d);m.runtime_permissions(root)
   self.assertEqual((root/'tmp').stat().st_mode & 0o7777,0o1777)
   self.assertTrue((root/'work').is_dir())
  source=(pathlib.Path(__file__).parents[1]/'benchmarks/smoke.py').read_text()
  self.assertNotIn("'--cap-drop','ALL'",source)
if __name__=='__main__':unittest.main()
