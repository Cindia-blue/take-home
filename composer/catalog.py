"""Short catalog transactions; persistent runtime reservations survive CLI death."""
import contextlib,fcntl,hashlib,json,os,pathlib,sqlite3,uuid,time,re
class Conflict(ValueError):pass
class Catalog:
 def __init__(self,state,lock_timeout=5):
  self.lock_timeout=lock_timeout;self.root=pathlib.Path(state).resolve();self.root.mkdir(parents=True,exist_ok=True,mode=0o700)
  if pathlib.Path(state).is_symlink():raise Conflict('symlink state')
  with self.tx() as db:
   db.executescript('''CREATE TABLE IF NOT EXISTS artifacts(digest TEXT PRIMARY KEY, metadata TEXT NOT NULL);
   CREATE TABLE IF NOT EXISTS runtimes(id TEXT PRIMARY KEY,request TEXT UNIQUE NOT NULL,fingerprint TEXT NOT NULL,state TEXT NOT NULL,op TEXT NOT NULL,resources TEXT NOT NULL,exit_code INTEGER,detail TEXT);
   CREATE TABLE IF NOT EXISTS versions(kind TEXT,name TEXT,version TEXT,compatibility TEXT,digest TEXT NOT NULL,PRIMARY KEY(kind,name,version,compatibility));
   CREATE TABLE IF NOT EXISTS aliases(name TEXT PRIMARY KEY,digest TEXT NOT NULL,revision INTEGER NOT NULL);
   CREATE TABLE IF NOT EXISTS lowers(digest TEXT PRIMARY KEY REFERENCES artifacts(digest),target TEXT NOT NULL,state TEXT NOT NULL,op TEXT NOT NULL,owner TEXT NOT NULL,detail TEXT);
   CREATE TABLE IF NOT EXISTS consumers(runtime TEXT NOT NULL,digest TEXT NOT NULL,PRIMARY KEY(runtime,digest));
   CREATE TABLE IF NOT EXISTS controls(runtime TEXT PRIMARY KEY,pid INTEGER,start TEXT,boot TEXT,mode TEXT,desired TEXT NOT NULL);
   CREATE TABLE IF NOT EXISTS operations(runtime TEXT NOT NULL,kind TEXT NOT NULL,token TEXT NOT NULL,PRIMARY KEY(runtime,kind));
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
   if all(k in m for k in ['kind','name','version','compatibility']):
    key=tuple(m[k] for k in ['kind','name','version','compatibility'])
    prior=db.execute('SELECT digest FROM versions WHERE kind=? AND name=? AND version=? AND compatibility=?',key).fetchone()
    if prior and prior['digest']!=m['digest']:raise Conflict('immutable component version already published with different bytes')
    db.execute('INSERT OR IGNORE INTO versions VALUES(?,?,?,?,?)',(*key,m['digest']))
   db.execute('INSERT OR IGNORE INTO artifacts VALUES(?,?)',(m['digest'],data))
 def match(self,m):
  with self.tx() as db:r=db.execute('SELECT metadata FROM artifacts WHERE digest=?',(m['digest'],)).fetchone()
  if not r or json.loads(r['metadata'])!=m:raise Conflict('unregistered or changed artifact metadata')
 def reserve(self,request,task,harness,argv,mode="foreground",selection=None):
  if not request or len(request)>128:raise Conflict('request ID must be 1..128 characters')
  fingerprint=hashlib.sha256(json.dumps([task,harness,argv,mode],sort_keys=True).encode()).hexdigest()
  with self.tx() as db:
   for descriptor in (selection or {}).values():
    if descriptor.get('alias'):
     current=db.execute('SELECT digest,revision FROM aliases WHERE name=?',(descriptor['alias'],)).fetchone()
     if not current or current['digest']!=descriptor['digest'] or current['revision']!=descriptor['revision']:raise Conflict('alias changed before reservation; no side effects')
   old=db.execute('SELECT * FROM runtimes WHERE request=?',(request,)).fetchone()
   if old:
    if old['fingerprint']!=fingerprint:raise Conflict('request ID already used for different inputs')
    return dict(old),False
   id='r-'+uuid.uuid4().hex;op=uuid.uuid4().hex;base=self.root/'runtimes'/id
   resources={'selection':selection or {},'base':str(base),'namespace':'composer-'+hashlib.sha256(str(self.root).encode()).hexdigest()[:12],'container':id,'exec':'work-'+id,'task':task,'harness':harness,'lowers':{k:str(self.root/'lowers'/d) for k,d in [('task',task),('harness',harness)]},'mounts':[str(base/n) for n in ['writable','root']]}
   db.execute('INSERT INTO runtimes VALUES(?,?,?,?,?,?,NULL,NULL)',(id,request,fingerprint,'PREPARING',op,json.dumps(resources)))
   db.execute('INSERT INTO controls VALUES(?,?,?,?,?,?)',(id,os.getpid(),self.process_start(os.getpid()),self.boot_id(),mode,'RUNNING'))
   for digest in [task,harness]:
    db.execute('INSERT INTO refs VALUES(?,?)',(id,digest))
    db.execute('INSERT INTO consumers VALUES(?,?)',(id,digest))
    db.execute('INSERT OR IGNORE INTO lowers VALUES(?,?,?,?,?,NULL)',(digest,str(self.root/'lowers'/digest),'UNMOUNTED',uuid.uuid4().hex,op))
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
    if db.execute('SELECT 1 FROM consumers WHERE runtime=?',(id,)).fetchone():raise Conflict('private mounts still consume shared lowers')
    if state!='CLEANED':raise Conflict('cannot release before CLEANED')
    db.execute('DELETE FROM refs WHERE runtime=?',(id,))
 def inspect(self,id=None):
  with self.tx() as db:
   rows=db.execute('SELECT * FROM runtimes'+(' WHERE id=?' if id else ''),((id,) if id else ())).fetchall()
   return [dict(r,refs=[x[0] for x in db.execute('SELECT digest FROM refs WHERE runtime=?',(r['id'],))]) for r in rows]

 @staticmethod
 def boot_id():
  try:return pathlib.Path('/proc/sys/kernel/random/boot_id').read_text().strip()
  except OSError:return 'unavailable'
 @staticmethod
 def process_start(pid):
  try:return pathlib.Path('/proc/'+str(pid)+'/stat').read_text().rsplit(')',1)[1].split()[19]
  except (OSError,IndexError):return None
 def lower_claim(self,digest,runtime,evict=False):
  with self.tx() as db:
   if not db.execute('SELECT 1 FROM refs WHERE runtime=? AND digest=?',(runtime,digest)).fetchone():raise Conflict('lower operation requires persistent ref')
   row=dict(db.execute('SELECT * FROM lowers WHERE digest=?',(digest,)).fetchone())
   if row['state']=='UNKNOWN':raise Conflict('shared lower UNKNOWN; refs retained')
   if evict and db.execute('SELECT COUNT(*) FROM consumers WHERE digest=? AND runtime!=?',(digest,runtime)).fetchone()[0]>0:return dict(row,action='RETAIN')
   if row['state'] in ('MOUNTING','EVICTING'):return dict(row,action='WAIT')
   if (not evict and row['state']=='READY') or (evict and row['state']=='UNMOUNTED'):return dict(row,action='REUSE' if not evict else 'ABSENT')
   token=uuid.uuid4().hex;state='EVICTING' if evict else 'MOUNTING'
   db.execute('UPDATE lowers SET state=?,op=?,owner=?,detail=NULL WHERE digest=?',(state,token,runtime,digest))
   return dict(row,state=state,op=token,owner=runtime,action='UNMOUNT' if evict else 'MOUNT')
 def lower_finish(self,digest,op,state,detail=None):
  if state not in ('READY','UNMOUNTED','UNKNOWN'):raise Conflict('invalid shared lower result')
  with self.tx() as db:
   row=db.execute('SELECT * FROM lowers WHERE digest=?',(digest,)).fetchone()
   if not row or row['op']!=op or row['state'] not in ('MOUNTING','EVICTING'):raise Conflict('stale shared lower observation')
   if state=='READY' and row['state']!='MOUNTING':raise Conflict('unexpected READY')
   if state=='UNMOUNTED' and row['state']!='EVICTING':raise Conflict('unexpected UNMOUNTED')
   db.execute('UPDATE lowers SET state=?,detail=? WHERE digest=? AND op=?',(state,detail,digest,op))
 def lower_rows(self):
  with self.tx() as db:return [dict(r) for r in db.execute('SELECT * FROM lowers')]
 def claim(self,id,kind):
  token=uuid.uuid4().hex
  with self.tx() as db:
   row=db.execute('SELECT * FROM runtimes WHERE id=?',(id,)).fetchone()
   if not row or row['state']=='UNKNOWN':raise Conflict('runtime unavailable')
   if row['state']=='CLEANED' or kind in ('wait','stop') and row['state']=='EXITED':return dict(row),None
   expected={'wait':'RUNNING','stop':'RUNNING','cleanup':'EXITED'}.get(kind)
   if expected is None or row['state']!=expected:raise Conflict('runtime state changed; no side effects')
   active=[r['kind'] for r in db.execute('SELECT kind FROM operations WHERE runtime=?',(id,))]
   if kind in active or kind=='cleanup' and active or 'cleanup' in active:raise Conflict('runtime operation BUSY')
   db.execute('INSERT INTO operations VALUES(?,?,?)',(id,kind,token))
   return dict(row),token
 def finish(self,id,kind,token):
  with self.tx() as db:db.execute('DELETE FROM operations WHERE runtime=? AND kind=? AND token=?',(id,kind,token))
 def desire_stop(self,id):
  with self.tx() as db:
   row=db.execute('SELECT * FROM runtimes WHERE id=?',(id,)).fetchone()
   control=db.execute('SELECT mode FROM controls WHERE runtime=?',(id,)).fetchone()
   if not row or not control:raise Conflict('unknown runtime')
   if control['mode']!='detached':raise Conflict('external stop is supported only for detached launch; no intent changed')
   db.execute("UPDATE controls SET desired='STOPPED' WHERE runtime=?",(id,))
   return dict(row)
 def control(self,id):
  with self.tx() as db:
   row=db.execute('SELECT * FROM controls WHERE runtime=?',(id,)).fetchone()
   return dict(row) if row else None
 def reconcile(self,id):
  with self.tx() as db:
   row=db.execute('SELECT * FROM runtimes WHERE id=?',(id,)).fetchone();owner=db.execute('SELECT * FROM controls WHERE runtime=?',(id,)).fetchone()
   if not row:raise Conflict('unknown runtime')
   if row['state'] in ('CLEANED','UNKNOWN','EXITED'):return row['state']
   if owner and owner['mode']=='detached' and row['state']=='RUNNING':return row['state']
   if owner and owner['boot']==self.boot_id() and owner['start'] is not None and owner['start']==self.process_start(owner['pid']):raise Conflict('owner still alive; no reconciliation')
   db.execute("UPDATE runtimes SET state='UNKNOWN',detail=? WHERE id=?",('owner absent; pending effects need operator inspection; refs retained',id))
   return 'UNKNOWN'

 def retire_consumers(self,id,op):
  with self.tx() as db:
   row=db.execute('SELECT state,op FROM runtimes WHERE id=?',(id,)).fetchone()
   if not row or row['state']!='CLEANING' or row['op']!=op:raise Conflict('only confirmed private cleanup can retire mount consumers')
   db.execute('DELETE FROM consumers WHERE runtime=?',(id,))

 def publish_alias(self,name,digest,expected_revision):
  if not re.fullmatch(r'(task|harness)/[A-Za-z0-9][A-Za-z0-9_.-]{0,119}',name):raise Conflict('alias must be task/name or harness/name')
  with self.tx() as db:
   artifact=db.execute('SELECT metadata FROM artifacts WHERE digest=?',(digest,)).fetchone()
   if not artifact or json.loads(artifact['metadata']).get('kind')!=name.split('/')[0]:raise Conflict('alias artifact kind mismatch or unregistered')
   old=db.execute('SELECT * FROM aliases WHERE name=?',(name,)).fetchone();revision=old['revision'] if old else 0
   if type(expected_revision) is not int or expected_revision!=revision:raise Conflict('stale alias revision')
   db.execute('INSERT INTO aliases VALUES(?,?,?) ON CONFLICT(name) DO UPDATE SET digest=excluded.digest,revision=excluded.revision',(name,digest,revision+1))
   return {'alias':name,'digest':digest,'revision':revision+1}
 def resolve_pair(self,task,harness):
  result={}
  with self.tx() as db:
   for kind,value in [('task',task),('harness',harness)]:
    if re.fullmatch('[a-f0-9]{64}',value):result[kind]={'digest':value};continue
    if not value.startswith(kind+'/'):raise Conflict('alias kind mismatch')
    row=db.execute('SELECT * FROM aliases WHERE name=?',(value,)).fetchone()
    if not row:raise Conflict('unknown alias '+value)
    result[kind]={'digest':row['digest'],'alias':value,'revision':row['revision']}
  return result
 def alias_rows(self):
  with self.tx() as db:return [dict(x) for x in db.execute('SELECT * FROM aliases ORDER BY name')]
