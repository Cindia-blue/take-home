import tempfile,unittest
from composer.catalog import Catalog,Conflict
class CatalogTests(unittest.TestCase):
 def test_references_idempotence_unknown(self):
  with tempfile.TemporaryDirectory() as p:
   c=Catalog(p)
   for d in ['a'*64,'b'*64]:c.register({'digest':d})
   r,new=c.reserve('key','a'*64,'b'*64,['x']);self.assertTrue(new);self.assertEqual(len(c.inspect()[0]['refs']),2)
   r2,new=c.reserve('key','a'*64,'b'*64,['x']);self.assertFalse(new);self.assertEqual(r['id'],r2['id'])
   with self.assertRaises(Conflict):c.reserve('key','a'*64,'b'*64,['y'])
   with self.assertRaises(Conflict):c.update(r['id'],r['op'],'RUNNING',release=True)
   self.assertEqual(len(c.inspect()[0]['refs']),2)
   c.update(r['id'],r['op'],'UNKNOWN',detail='timeout')
   with self.assertRaises(Conflict):c.update(r['id'],r['op'],'CLEANED',release=True)
   self.assertEqual(len(c.inspect()[0]['refs']),2)
 def test_cleanup_releases_only_own_refs(self):
  with tempfile.TemporaryDirectory() as p:
   c=Catalog(p)
   for d in ['a'*64,'b'*64]:c.register({'digest':d})
   a,_=c.reserve('a','a'*64,'b'*64,['x']);b,_=c.reserve('b','a'*64,'b'*64,['x'])
   for state in ['LAUNCHING','RUNNING','EXITED','CLEANING']:c.update(a['id'],a['op'],state,0)
   c.retire_consumers(a['id'],a['op'])
   c.update(a['id'],a['op'],'CLEANED',0,release=True)
   self.assertEqual(c.inspect(a['id'])[0]['refs'],[]);self.assertEqual(len(c.inspect(b['id'])[0]['refs']),2)

 def test_lock_acquisition_is_bounded(self):
  import os,fcntl,time
  with tempfile.TemporaryDirectory() as p:
   Catalog(p);fd=os.open(p+'/catalog.lock',os.O_RDWR)
   try:
    fcntl.flock(fd,fcntl.LOCK_EX);start=time.monotonic()
    with self.assertRaises(Conflict):Catalog(p,lock_timeout=.05)
    self.assertLess(time.monotonic()-start,.5)
   finally:os.close(fd)
