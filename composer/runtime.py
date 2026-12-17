"""Single-node CLI runtime authority. Ambiguous outcomes retain durable ownership."""
import json,os,pathlib,subprocess,time,uuid,datetime
from .artifacts import verify
from .policy import inventory,digest as inventory_digest,metadata_policy
from .execution import observe_exec
from .lowers import LowerManager
from .catalog import Catalog,Conflict
class Unknown(RuntimeError):pass
class NotReady(RuntimeError):pass
PROFILE='linux-aarch64-python3.12-ubuntu24.04-v1'
class Runner:
 def __init__(self,state):self.catalog=Catalog(state);self.root=self.catalog.root;self.commands=[];self.log=None
 def command(self,argv,timeout=30,check=True):
  started=time.monotonic();utc=datetime.datetime.now(datetime.timezone.utc).isoformat()
  try:
   p=subprocess.run([str(x) for x in argv],capture_output=True,text=True,timeout=timeout)
   row={'argv':[str(x) for x in argv],'exit_code':p.returncode,'stdout':p.stdout,'stderr':p.stderr}
  except subprocess.TimeoutExpired as e:
   row={'argv':[str(x) for x in argv],'exit_code':None,'status':'TIMEOUT','stdout':str(e.stdout or ''),'stderr':str(e.stderr or ''),'start_utc':utc,'elapsed_seconds':time.monotonic()-started}
   self.commands.append(row);self.save();raise Unknown('external operation timed out; resources and refs retained')
  row.update(start_utc=utc,elapsed_seconds=time.monotonic()-started)
  self.commands.append(row);self.save()
  if check and p.returncode:raise Unknown('external operation failed: '+str(argv)+' '+p.stderr)
  return p
 def save(self):
  if self.log:self.log.write_text(json.dumps(self.commands,indent=2)+'\n')
 def run(self,task,harness,request,argv=None,timeout=30,fault=None,detach=False):
  if os.uname().sysname!='Linux' or os.geteuid()!=0:raise ValueError('Linux root required for runtime operations')
  selection=self.catalog.resolve_pair(task,harness);task=selection['task']['digest'];harness=selection['harness']['digest']
  tm=verify(task,self.root);hm=verify(harness,self.root);self.catalog.match(tm);self.catalog.match(hm)
  if tm['kind']!='task' or hm['kind']!='harness' or tm['compatibility']!=hm['compatibility'] or tm['compatibility']!=PROFILE:raise ValueError('incompatible component kinds/platform/profile')
  metadata_policy(tm);metadata_policy(hm)
  argv=argv or hm['entrypoint']
  if detach and not self.observer().is_file():raise ValueError('build runtime observer first: sh runtime_adapter/build.sh')
  row,new=self.catalog.reserve(request,task,harness,argv,mode='detached' if detach else 'foreground',selection=selection)
  if not new:
   if detach and row['state'] in ('RUNNING','EXITED'):return {'id':row['id'],'state':row['state'],'exit_code':row['exit_code'],'duplicate':True}
   if row['state']=='CLEANED':return {'id':row['id'],'state':'CLEANED','exit_code':row['exit_code'],'duplicate':True}
   raise Conflict('existing request '+row['state']+'; no second launch; refs retained')
  id,op=row['id'],row['op'];r=json.loads(row['resources']);base=pathlib.Path(r['base']);base.mkdir(parents=True,mode=0o700);self.log=base/'commands.json'
  def ctr(*args,**kw):return self.command(['ctr','-n',r['namespace'],*args],**kw)
  try:
   if fault=='after-reserve':raise Unknown('injected interruption after persistent reservation')
   for n in ['writable','root']:(base/n).mkdir()
   lower=LowerManager(self);lt=lower.acquire(tm,id);lh=lower.acquire(hm,id)
   self.command(['mount','-t','tmpfs','-o','size=64m,mode=0700','tmpfs',base/'writable'])
   for n in ['upper','work']:(base/'writable'/n).mkdir()
   self.command(['mount','-t','overlay','overlay','-o',f'lowerdir={lh}:{lt},upperdir={base}/writable/upper,workdir={base}/writable/work',base/'root'])
   self.command(['runc','spec','--bundle',base])
   spec=json.loads((base/'config.json').read_text());spec['root']={'path':str(base/'root'),'readonly':False}
   proc=spec['process'];proc['terminal']=False;proc['user']={'uid':65534,'gid':65534};proc['cwd']='/work';proc['noNewPrivileges']=True
   proc['capabilities']={k:[] for k in ['bounding','effective','inheritable','permitted','ambient']}
   proc['env']=['PATH=/usr/bin:/bin','PYTHONPATH=/opt/harness/site-packages:/opt/task','PYTHONDONTWRITEBYTECODE=1','HOME=/work','TMPDIR=/tmp']
   proc['args']=['/usr/bin/python3.12','-c','import signal,time,sys; signal.signal(signal.SIGTERM,lambda *_:sys.exit(0)); time.sleep(3600)']
   if detach:proc['args']=argv
   spec['linux']['cgroupsPath']='/'+r['namespace']+'/'+id
   spec['linux']['resources']={'memory':{'limit':256*1024*1024,'swap':256*1024*1024},'pids':{'limit':64},'cpu':{'quota':100000,'period':100000}}
   spec['linux']['seccomp']=json.loads((pathlib.Path(__file__).parent/'profiles/containerd-2.2.1-default-seccomp.json').read_text())
   (base/'config.json').write_text(json.dumps(spec,indent=2)+'\n')
   # Namespace creation may race in later stages; only explicit AlreadyExists is tolerated.
   p=ctr('namespaces','create',r['namespace'],check=False)
   if p.returncode and 'already exists' not in p.stderr.lower():raise Unknown(p.stderr)
   if self.catalog.control(id)['desired']=='STOPPED':raise Unknown('stop requested before submission; no workload submitted; refs retained for inspection')
   self.catalog.update(id,op,'LAUNCHING')
   ctr('run','--config',base/'config.json','--detach','--null-io',id)
   self.catalog.update(id,op,'RUNNING')
   info=ctr('containers','info',id);(base/'actual-container-info.json').write_text(info.stdout)
   actual=pathlib.Path('/run/containerd/io.containerd.runtime.v2.task')/r['namespace']/id/'config.json'
   if actual.exists():(base/'actual-oci.json').write_text(actual.read_text())
   if detach:
    if self.catalog.control(id)['desired']=='STOPPED':
     self.stop_owned(ctr,id,min(timeout,10))
     outcome=self.lifecycle(id,'wait',timeout)
     return dict(outcome,duplicate=False,stop_completed=True)
    return {'id':id,'state':'RUNNING','exit_code':None,'log':str(self.log),'duplicate':False}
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
   self.catalog.retire_consumers(id,op)
   for digest in [task,harness]:lower.release(digest,id)
   # Shared namespace metadata is intentionally retained; no namespace deletion race.
   self.catalog.update(id,op,'CLEANED',result.returncode,release=True)
   return {'id':id,'state':'CLEANED','exit_code':result.returncode,'stdout':result.stdout,'stderr':result.stderr,'log':str(self.log),'duplicate':False}
  except BaseException as e:
   self.save()
   try:self.catalog.update(id,op,'UNKNOWN',detail=str(e))
   except Conflict:pass
   raise Unknown(str(e)) from e

 def stop_owned(self,ctr,id,timeout):
  deadline=time.monotonic()+timeout
  def bounded(*args,**kwargs):
   remaining=deadline-time.monotonic()
   if remaining<=0:raise Unknown('stop deadline expired; refs retained')
   return ctr(*args,timeout=remaining,**kwargs)
  def status():
   rows=bounded('tasks','list').stdout.splitlines()
   return next((x.split()[2] for x in rows if x.split() and x.split()[0]==id),None)
  def signal(name):
   result=bounded('tasks','kill','--signal',name,'--all',id,check=False)
   if result.returncode and status()!='STOPPED':raise Unknown('signal failed and stop unconfirmed; refs retained')
  observed=status()
  if observed=='STOPPED':return
  if observed!='RUNNING':raise Unknown('owned task state unavailable; stop not confirmed')
  signal('SIGTERM')
  grace=min(deadline,time.monotonic()+2)
  while time.monotonic()<grace:
   observed=status()
   if observed=='STOPPED':return
   if observed!='RUNNING':raise Unknown('owned task disappeared before stop confirmation')
   time.sleep(.03)
  signal('SIGKILL')
  while time.monotonic()<deadline:
   observed=status()
   if observed=='STOPPED':return
   if observed!='RUNNING':raise Unknown('owned task disappeared before stop confirmation')
   time.sleep(.03)
  raise Unknown('bounded stop did not confirm STOPPED; refs retained')
 def inspect(self,id=None):
  rows=self.catalog.inspect(id)
  for row in rows:
   r=json.loads(row['resources'])
   try:
    result=self.command(['ctr','-n',r['namespace'],'tasks','list'],timeout=5,check=False)
    if result.returncode:row['observed_task']='UNKNOWN'
    else:row['observed_task']=next((x.split()[2] for x in result.stdout.splitlines() if x.split() and x.split()[0]==row['id']),'ABSENT')
   except (OSError,Unknown):row['observed_task']='UNKNOWN'
  return rows
 def observer(self):return pathlib.Path(__file__).resolve().parents[1]/'.work/runtime-observer'
 def lifecycle(self,id,action,timeout=30):
  rows=self.catalog.inspect(id)
  if not rows:raise Conflict('unknown runtime ID')
  row=self.catalog.desire_stop(id) if action=='stop' else rows[0]
  if action=='reconcile':
   if row['state']=='RUNNING' and self.catalog.control(id) and self.catalog.control(id)['mode']=='detached':
    observed=self.inspect(id)[0]['observed_task']
    if observed=='STOPPED':return self.lifecycle(id,'wait',timeout)
    if observed=='RUNNING':return {'id':id,'state':'RUNNING','observed_task':observed}
    self.catalog.update(id,row['op'],'UNKNOWN',detail='runtime task absent or observation failed; refs retained')
    return {'id':id,'state':'UNKNOWN'}
   return {'id':id,'state':self.catalog.reconcile(id)}
  if row['state']=='UNKNOWN':raise Conflict('UNKNOWN refs retained; inspect exact owned resources')
  if row['state']=='CLEANED':return {'id':id,'state':'CLEANED','exit_code':row['exit_code']}
  if action=='stop':
   if row['state'] in ('PREPARING','LAUNCHING'):return {'id':id,'state':row['state'],'stop_queued':True}
  if action=='wait' and row['state']=='EXITED':return {'id':id,'state':'EXITED','exit_code':row['exit_code']}
  control=self.catalog.control(id)
  if not control or control['mode']!='detached':raise Conflict('foreground owner controls execution; reconcile only after interruption')
  if action in ('wait','stop') and row['state']!='RUNNING':raise Conflict('runtime is not RUNNING')
  if action=='cleanup' and row['state']!='EXITED':raise Conflict('wait must confirm exit before cleanup')
  row,token=self.catalog.claim(id,action)
  if token is None:return {'id':id,'state':row['state'],'exit_code':row['exit_code']}
  r=json.loads(row['resources']);base=pathlib.Path(r['base']);self.log=base/(action+'-'+token+'.json')
  def ctr(*args,**kw):return self.command(['ctr','-n',r['namespace'],*args],**kw)
  def status():
   rows=ctr('tasks','list').stdout.splitlines()
   return next((x.split()[2] for x in rows if x.split() and x.split()[0]==id),None)
  def observed_exit():
   result=self.command([self.observer(),'--namespace',r['namespace'],'--id',id,'--timeout',str(timeout)+'s','wait'],timeout=timeout+5,check=False)
   observation=json.loads(result.stdout)
   if result.returncode and 'deadline exceeded' in observation.get('error','').lower():
    known=ctr('tasks','list',timeout=1,check=False)
    current=next((x.split()[2] for x in known.stdout.splitlines() if x.split() and x.split()[0]==id),None)
    if known.returncode==0 and current in ('RUNNING','STOPPED'):raise NotReady('read-only wait deadline; exact task remains '+current+'; state and refs unchanged')
   if result.returncode!=0 or observation.get('status')!='EXITED' or observation.get('container_id')!=id or observation.get('namespace')!=r['namespace'] or type(observation.get('exit_code')) is not int:raise Unknown('typed exit observation failed; refs retained')
   return observation
  try:
   if action=='wait':
    observation=observed_exit();self.catalog.update(id,row['op'],'EXITED',observation['exit_code'])
    return dict(observation,id=id,state='EXITED')
   if action=='stop':
    self.stop_owned(ctr,id,timeout)
    return {'id':id,'state':self.catalog.inspect(id)[0]['state'],'stop_requested':True,'observed_task':'STOPPED'}
   if action=='cleanup':
    if status()!='STOPPED':raise Unknown('task stop not confirmed; no unmount')
    observation=observed_exit()
    if observation['exit_code']!=row['exit_code']:raise Unknown('exit observation changed; refs retained')
    self.catalog.update(id,row['op'],'CLEANING',row['exit_code'])
    ctr('tasks','delete',id);ctr('containers','delete',id)
    for mount in reversed(r['mounts']):self.command(['umount',mount])
    self.catalog.retire_consumers(id,row['op'])
    lower=LowerManager(self)
    for digest in [r['task'],r['harness']]:lower.release(digest,id)
    self.catalog.update(id,row['op'],'CLEANED',row['exit_code'],release=True)
    return {'id':id,'state':'CLEANED','exit_code':row['exit_code']}
   raise ValueError('unknown lifecycle action')
  except NotReady:
   raise
  except BaseException as e:
   try:self.catalog.update(id,row['op'],'UNKNOWN',detail=str(e))
   except Conflict:pass
   raise Unknown(str(e)) from e
  finally:self.catalog.finish(id,action,token)
