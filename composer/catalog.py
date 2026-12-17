"""Short catalog transactions; persistent runtime reservations survive CLI death."""
import contextlib,fcntl,hashlib,json,os,pathlib,sqlite3,uuid,time
class Conflict(ValueError):pass
class Catalog:
 def __init__(self,state,lock_timeout=5):
  self.lock_timeout=lock_timeout;self.root=pathlib.Path(state).resolve();self.root.mkdir(parents=True,exist_ok=True,mode=0o700)
  if pathlib.Path(state).is_symlink():raise Conflict('symlink state')
  with self.tx() as db:
   db.executescript('''CREATE TABLE IF NOT EXISTS artifacts(digest TEXT PRIMARY KEY, metadata TEXT NOT NULL);
   CREATE TABLE IF NOT EXISTS runtimes(id TEXT PRIMARY KEY,request TEXT UNIQUE NOT NULL,fingerprint TEXT NOT NULL,state TEXT NOT NULL,op TEXT NOT NULL,resources TEXT NOT NULL,exit_code INTEGER,detail TEXT);
   CREATE TABLE IF NOT EXISTS refs(runtime TEXT NOT NULL REFERENCES runtimes(id),digest TEXT NOT NULL REFERENCES artifacts(digest),PRIMARY KEY(runtime,digest));''')
 @contextlib.contextmanager
 def tx(self):
  fd=os.open(self.root/'catalog.lock',os.O_CREAT|os.O_RDWR|os.O_CLOEXEC|os.O_NOFOLLOW,0o600)
  try:
   deadline=time.monotonic()+self.lock_timeout
   while True:
    try:fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB);break
    except BlockingIOError:
     if time.monotonic()>=deadline:raise Conflict('catalog lock BUSY; no side effects')
     time.sleep(.01)
   db=sqlite3.connect(self.root/'catalog.db',timeout=5);db.row_factory=sqlite3.Row
   try:
    db.execute('PRAGMA foreign_keys=ON');db.execute('PRAGMA synchronous=FULL');db.execute('BEGIN IMMEDIATE');yield db;db.commit()
   except BaseException:db.rollback();raise
   finally:db.close()
  finally:fcntl.flock(fd,fcntl.LOCK_UN);os.close(fd)
 def register(self,m):
  data=json.dumps(m,sort_keys=True)
  with self.tx() as db:
   old=db.execute('SELECT metadata FROM artifacts WHERE digest=?',(m['digest'],)).fetchone()
   if old and old['metadata']!=data:raise Conflict('digest metadata conflict')
   db.execute('INSERT OR IGNORE INTO artifacts VALUES(?,?)',(m['digest'],data))
 def match(self,m):
  with self.tx() as db:r=db.execute('SELECT metadata FROM artifacts WHERE digest=?',(m['digest'],)).fetchone()
  if not r or json.loads(r['metadata'])!=m:raise Conflict('unregistered or changed artifact metadata')
 def reserve(self,request,task,harness,argv):
  if not request or len(request)>128:raise Conflict('request ID must be 1..128 characters')
  fingerprint=hashlib.sha256(json.dumps([task,harness,argv],sort_keys=True).encode()).hexdigest()
  with self.tx() as db:
   old=db.execute('SELECT * FROM runtimes WHERE request=?',(request,)).fetchone()
   if old:
    if old['fingerprint']!=fingerprint:raise Conflict('request ID already used for different inputs')
    return dict(old),False
   id='r-'+uuid.uuid4().hex;op=uuid.uuid4().hex;base=self.root/'runtimes'/id
   resources={'base':str(base),'namespace':'composer-'+hashlib.sha256(str(self.root).encode()).hexdigest()[:12],'container':id,'exec':'work-'+id,'task':task,'harness':harness,'mounts':[str(base/n) for n in ['lower-task','lower-harness','writable','root']]}
   db.execute('INSERT INTO runtimes VALUES(?,?,?,?,?,?,NULL,NULL)',(id,request,fingerprint,'PREPARING',op,json.dumps(resources)))
   for digest in [task,harness]:db.execute('INSERT INTO refs VALUES(?,?)',(id,digest))
   return dict(db.execute('SELECT * FROM runtimes WHERE id=?',(id,)).fetchone()),True
 def update(self,id,op,state,exit_code=None,detail=None,release=False):
  with self.tx() as db:
   row=db.execute('SELECT * FROM runtimes WHERE id=?',(id,)).fetchone()
   if not row or row['op']!=op or row['state']=='UNKNOWN':raise Conflict('stale or UNKNOWN operation; refs retained')
   transitions={'PREPARING':{'LAUNCHING','UNKNOWN'},'LAUNCHING':{'RUNNING','UNKNOWN'},'RUNNING':{'EXITED','UNKNOWN'},'EXITED':{'CLEANING','UNKNOWN'},'CLEANING':{'CLEANED','UNKNOWN'},'CLEANED':set()}
   if state not in transitions[row['state']]:raise Conflict('invalid lifecycle transition; refs retained')
   if release and (row['state']!='CLEANING' or state!='CLEANED' or exit_code is None):raise Conflict('cleanup not established; refs retained')
   db.execute('UPDATE runtimes SET state=?,exit_code=?,detail=? WHERE id=?',(state,exit_code,detail,id))
   if release:
    if state!='CLEANED':raise Conflict('cannot release before CLEANED')
    db.execute('DELETE FROM refs WHERE runtime=?',(id,))
 def inspect(self,id=None):
  with self.tx() as db:
   rows=db.execute('SELECT * FROM runtimes'+(' WHERE id=?' if id else ''),((id,) if id else ())).fetchall()
   return [dict(r,refs=[x[0] for x in db.execute('SELECT digest FROM refs WHERE runtime=?',(r['id'],))]) for r in rows]
