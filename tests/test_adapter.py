"""Build the narrow adapter with pinned dependencies; no privileged operations."""
import os,pathlib,subprocess,unittest
class AdapterBuild(unittest.TestCase):
 @unittest.skipUnless(os.environ.get('COMPOSER_ADAPTER_BUILD')=='1','NOT RUN: opt-in Go toolchain build')
 def test_cross_compile(self):
  root=pathlib.Path(__file__).resolve().parents[1]
  p=subprocess.run(['sh','runtime_adapter/build.sh'],cwd=root,capture_output=True,text=True)
  self.assertEqual(p.returncode,0,p.stderr)
  binary=(root/'.work/runtime-observer').read_bytes()
  self.assertEqual(binary[:4],b'\x7fELF')
  self.assertEqual(int.from_bytes(binary[18:20],'little'),183)
