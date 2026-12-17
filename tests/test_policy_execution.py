import json,os,pathlib,tempfile,unittest
from unittest.mock import patch
from composer.artifacts import build,ArtifactError
from composer.policy import inventory,validate_inventory,digest
from composer.execution import parse_events
class PolicyExecution(unittest.TestCase):
 def test_exact_event_identity(self):
  def event(topic,data,ns='owned'):return 'date UTC '+ns+' '+topic+' '+json.dumps(data)
  start=event('/tasks/exec-started',dict(container_id='c',exec_id='e',pid=12))
  end=event('/tasks/exit',dict(container_id='c',id='e',pid=12,exit_status=42))
  self.assertEqual(parse_events(start+'\n'+end,'owned','c','e')['exit_code'],42)
  self.assertIsNone(parse_events(end,'owned','c','e'))
  self.assertIsNone(parse_events(start+'\n'+end,'wrong','c','e'))
  self.assertIsNone(parse_events(start+'\n'+end.replace('"pid": 12','"pid": 13'),'owned','c','e'))
 def test_forbidden_harness_publish(self):
  manifest=dict(kind='harness',name='h',version='1',compatibility='same-abi',entrypoint=['/usr/bin/python3.12'])
  for path in ['usr/bin/python3.12','opt/task/tests/test_task.py','etc/passwd']:
   with tempfile.TemporaryDirectory() as d:
    root=pathlib.Path(d)/'source';p=root/path;p.parent.mkdir(parents=True);p.write_text('fake pass')
    with patch('composer.artifacts.subprocess.run') as tools:
     with self.assertRaises(ArtifactError):build(root,manifest,pathlib.Path(d)/'state')
     tools.assert_not_called();self.assertFalse((pathlib.Path(d)/'state').exists())
 def test_ancestor_and_symlink_policy(self):
  with tempfile.TemporaryDirectory() as d:
   root=pathlib.Path(d);(root/'opt').symlink_to('/opt')
   with self.assertRaises(ValueError):inventory(root,'harness')
   with self.assertRaises(ValueError):inventory(root,'task')
  entries=[dict(path='opt',type='directory',mode=0o755,uid=0,gid=0),dict(path='opt/harness',type='directory',mode=0o755,uid=0,gid=0),dict(path='opt/harness/link',type='symlink',mode=0o777,uid=0,gid=0,target='/usr/bin/python3.12')]
  with self.assertRaises(ValueError):validate_inventory('harness',entries)
  entries[1]['type']='symlink'
  with self.assertRaises(ValueError):validate_inventory('harness',entries)

 def test_harness_root_xattr_rejected(self):
  with tempfile.TemporaryDirectory() as d:
   root=pathlib.Path(d)/'h';root.mkdir()
   with patch('composer.policy.os.listxattr',return_value=['user.overlay.opaque'],create=True):
    with self.assertRaises(ValueError):inventory(root,'harness')
