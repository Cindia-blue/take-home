"""D1 synchronous vertical slice. Ambiguous outcomes retain durable ownership."""
import json,os,pathlib,subprocess,time
from .artifacts import verify
from .policy import inventory,digest as inventory_digest,metadata_policy
from .execution import observe_exec
from .catalog import Catalog,Conflict
class Unknown(RuntimeError):pass
PROFILE='linux-aarch64-python3.12-ubuntu24.04-v1'
class Runner:
 def __init__(self,state):self.catalog=Catalog(state);self.root=self.catalog.root;self.commands=[];self.log=None
 def command(self,argv,timeout=30,check=True):
  try:
   p=subprocess.run([str(x) for x in argv],capture_output=True,text=True,timeout=timeout)
   row={'argv':[str(x) for x in argv],'exit_code':p.returncode,'stdout':p.stdout,'stderr':p.stderr}
  except subprocess.TimeoutExpired as e:
   row={'argv':[str(x) for x in argv],'exit_code':None,'status':'TIMEOUT','stdout':str(e.stdout or ''),'stderr':str(e.stderr or '')}
   self.commands.append(row);self.save();raise Unknown('external operation timed out; resources and refs retained')
  self.commands.append(row);self.save()
  if check and p.returncode:raise Unknown('external operation failed: '+str(argv)+' '+p.stderr)
  return p
 def save(self):
  if self.log:self.log.write_text(json.dumps(self.commands,indent=2)+'\n')
 def run(self,task,harness,request,argv=None,timeout=30,fault=None):
  if os.uname().sysname!='Linux' or os.geteuid()!=0:raise ValueError('Linux root required for runtime operations')
  tm=verify(task,self.root);hm=verify(harness,self.root);self.catalog.match(tm);self.catalog.match(hm)
  if tm['kind']!='task' or hm['kind']!='harness' or tm['compatibility']!=hm['compatibility'] or tm['compatibility']!=PROFILE:raise ValueError('incompatible component kinds/platform/profile')
  metadata_policy(tm);metadata_policy(hm)
  argv=argv or hm['entrypoint'];row,new=self.catalog.reserve(request,task,harness,argv)
  if not new:
   if row['state']=='CLEANED':return {'id':row['id'],'state':'CLEANED','exit_code':row['exit_code'],'duplicate':True}
   raise Conflict('existing request '+row['state']+'; no second launch; refs retained')
  id,op=row['id'],row['op'];r=json.loads(row['resources']);base=pathlib.Path(r['base']);base.mkdir(parents=True,mode=0o700);self.log=base/'commands.json'
  def ctr(*args,**kw):return self.command(['ctr','-n',r['namespace'],*args],**kw)
  try:
   if fault=='after-reserve':raise Unknown('injected interruption after persistent reservation')
   for n in ['lower-task','lower-harness','writable','root']:(base/n).mkdir()
   for kind,digest in [('task',task),('harness',harness)]:
    self.command(['mount','-t','erofs','-o','loop,ro',self.root/'blobs/sha256'/(digest+'.erofs'),base/('lower-'+kind)])
    marker=json.loads((base/('lower-'+kind)/'.composer-artifact.json').read_text());m=tm if kind=='task' else hm
    if marker!={k:m[k] for k in ['kind','name','version','compatibility','entrypoint','inventory_policy','inventory_sha256']}:raise Unknown('mounted metadata marker mismatch')
    if inventory_digest(inventory(base/('lower-'+kind),kind))!=m['inventory_sha256']:raise Unknown('mounted inventory policy/digest mismatch')
   self.command(['mount','-t','tmpfs','-o','size=64m,mode=0700','tmpfs',base/'writable'])
   for n in ['upper','work']:(base/'writable'/n).mkdir()
   self.command(['mount','-t','overlay','overlay','-o',f'lowerdir={base}/lower-harness:{base}/lower-task,upperdir={base}/writable/upper,workdir={base}/writable/work',base/'root'])
   self.command(['runc','spec','--bundle',base])
   spec=json.loads((base/'config.json').read_text());spec['root']={'path':str(base/'root'),'readonly':False}
   proc=spec['process'];proc['terminal']=False;proc['user']={'uid':65534,'gid':65534};proc['cwd']='/work';proc['noNewPrivileges']=True
   proc['capabilities']={k:[] for k in ['bounding','effective','inheritable','permitted','ambient']}
   proc['env']=['PATH=/usr/bin:/bin','PYTHONPATH=/opt/harness/site-packages:/opt/task','PYTHONDONTWRITEBYTECODE=1','HOME=/work','TMPDIR=/tmp']
   proc['args']=['/usr/bin/python3.12','-c','import signal,time,sys; signal.signal(signal.SIGTERM,lambda *_:sys.exit(0)); time.sleep(3600)']
   spec['linux']['cgroupsPath']='/'+r['namespace']+'/'+id
   spec['linux']['resources']={'memory':{'limit':256*1024*1024,'swap':256*1024*1024},'pids':{'limit':64},'cpu':{'quota':100000,'period':100000}}
   spec['linux']['seccomp']=json.loads((pathlib.Path(__file__).parent/'profiles/containerd-2.2.1-default-seccomp.json').read_text())
   (base/'config.json').write_text(json.dumps(spec,indent=2)+'\n')
   # Namespace creation may race in later stages; only explicit AlreadyExists is tolerated.
   p=ctr('namespaces','create',r['namespace'],check=False)
   if p.returncode and 'already exists' not in p.stderr.lower():raise Unknown(p.stderr)
   self.catalog.update(id,op,'LAUNCHING')
   ctr('run','--config',base/'config.json','--detach','--null-io',id)
   self.catalog.update(id,op,'RUNNING')
   info=ctr('containers','info',id);(base/'actual-container-info.json').write_text(info.stdout)
   actual=pathlib.Path('/run/containerd/io.containerd.runtime.v2.task')/r['namespace']/id/'config.json'
   if actual.exists():(base/'actual-oci.json').write_text(actual.read_text())
   result=observe_exec(self.command,r['namespace'],id,r['exec'],argv,base,timeout)
   self.catalog.update(id,op,'EXITED',result.returncode)
   self.catalog.update(id,op,'CLEANING',result.returncode)
   ctr('tasks','kill','--signal','SIGTERM','--all',id)
   deadline=time.monotonic()+10
   while True:
    rows=ctr('tasks','list').stdout.splitlines();status=next((x.split()[2] for x in rows if x.split() and x.split()[0]==id),None)
    if status=='STOPPED':break
    if time.monotonic()>deadline:raise Unknown('task stop not confirmed')
    time.sleep(.05)
   ctr('tasks','delete',id);ctr('containers','delete',id)
   for mount in reversed(r['mounts']):self.command(['umount',mount])
   # Shared namespace metadata is intentionally retained; no namespace deletion race.
   self.catalog.update(id,op,'CLEANED',result.returncode,release=True)
   return {'id':id,'state':'CLEANED','exit_code':result.returncode,'stdout':result.stdout,'stderr':result.stderr,'log':str(self.log),'duplicate':False}
  except BaseException as e:
   self.save()
   try:self.catalog.update(id,op,'UNKNOWN',detail=str(e))
   except Conflict:pass
   raise Unknown(str(e)) from e
