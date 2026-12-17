import tempfile,unittest
from composer.catalog import Catalog,Conflict
class Versions(unittest.TestCase):
 def test_revision_pin_and_rollback(self):
  with tempfile.TemporaryDirectory() as d:
   c=Catalog(d)
   for digest,kind,version in [('a'*64,'task','1'),('b'*64,'harness','1'),('c'*64,'harness','2')]:c.register(dict(digest=digest,kind=kind,name=kind,version=version,compatibility='abi'))
   c.publish_alias('task/main','a'*64,0);c.publish_alias('harness/main','b'*64,0)
   before=c.resolve_pair('task/main','harness/main');a,_=c.reserve('old','a'*64,'b'*64,['x'],selection=before)
   c.publish_alias('harness/main','c'*64,1)
   with self.assertRaises(Conflict):c.publish_alias('harness/main','b'*64,1)
   with self.assertRaises(Conflict):c.reserve('stale','a'*64,'b'*64,['x'],selection=before)
   after=c.resolve_pair('task/main','harness/main');self.assertEqual(after['harness']['digest'],'c'*64);self.assertEqual(c.inspect(a['id'])[0]['refs'],['a'*64,'b'*64])
   c.publish_alias('harness/main','b'*64,2);self.assertEqual(c.resolve_pair('task/main','harness/main')['harness']['revision'],3)
 def test_immutable_version_and_alias_kind(self):
  with tempfile.TemporaryDirectory() as d:
   c=Catalog(d);m=dict(digest='a'*64,kind='task',name='one',version='1',compatibility='abi');c.register(m)
   with self.assertRaises(Conflict):c.register(dict(m,digest='b'*64))
   with self.assertRaises(Conflict):c.publish_alias('harness/main','a'*64,0)
