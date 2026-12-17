#!/usr/bin/env python3
"""Two-method local-input benchmark. Never drops global caches or touches other resources."""
import datetime
import argparse,hashlib,json,os,pathlib,random,shlex,shutil,subprocess,sys,time,uuid,zipfile
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from composer.runtime import Runner
from composer.artifacts import build
REPO=pathlib.Path(__file__).resolve().parents[1]
EXPECTED={'result':42,'harness':'v1','pytest':'8.3.5'}
ORACLE='''import pytest,pluggy,packaging,iniconfig,harness_plugin,task,json,time
from pathlib import Path
assert task.compute(21)==42
assert pytest.__version__=="8.3.5"
for m in [pytest,pluggy,packaging,iniconfig]: assert m.__file__.startswith('/opt/harness/site-packages/')
Path('/work/oracle.json').write_text(json.dumps({'result':42,'harness':harness_plugin.VERSION,'pytest':pytest.__version__},sort_keys=True))
Path('/work/ready').touch()
deadline=time.monotonic()+20
while not Path('/work/release').exists():
 if time.monotonic()>deadline: raise RuntimeError('host release timeout')
 time.sleep(.01)
'''
ARGV=['/usr/bin/python3.12','-c',ORACLE]
ENV=['PATH=/usr/bin:/bin','PYTHONPATH=/opt/harness/site-packages:/opt/task','PYTHONDONTWRITEBYTECODE=1','HOME=/work','TMPDIR=/tmp']
INSTALL='PYTHONPATH=/opt/installer /usr/bin/python3.12 -m pip install --no-index --no-deps --find-links /opt/wheels --target /opt/harness/site-packages pytest==8.3.5 pluggy==1.5.0 packaging==24.2 iniconfig==2.0.0 && /bin/busybox cp /opt/bootstrap/harness_plugin.py /opt/harness/site-packages/harness_plugin.py && /bin/busybox cp /opt/bootstrap/version /opt/harness/version'
def write(p,value):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(value,indent=2)+'\n')
def new(path):
 path=pathlib.Path(path).resolve()
 if path.exists():raise ValueError('new output directory required')
 path.mkdir(parents=True);return path

def extract_installer(wheels,destination):
 with zipfile.ZipFile(next(wheels.glob('pip-24.3.1-*.whl'))) as archive:
  for name in archive.namelist():
   path=pathlib.PurePosixPath(name)
   if path.is_absolute() or '..' in path.parts:raise ValueError('unsafe pip archive')
  archive.extractall(destination)

def prepare(fixtures,output):
 f=pathlib.Path(fixtures).resolve();out=new(output);dynamic=out/'dynamic';shutil.copytree(f/'task-01',dynamic,symlinks=True)
 if os.geteuid()==0:
  for original in [f/'task-01',*(f/'task-01').rglob('*')]:
   info=original.lstat();os.chown(dynamic/original.relative_to(f/'task-01'),info.st_uid,info.st_gid,follow_symlinks=False)
 site=dynamic/'opt/harness/site-packages';site.mkdir(parents=True);bootstrap=dynamic/'opt/bootstrap';bootstrap.mkdir()
 for src,dst in [(f/'harness-01/opt/harness/site-packages/harness_plugin.py',bootstrap/'harness_plugin.py'),(f/'harness-01/opt/harness/version',bootstrap/'version')]:shutil.copy2(src,dst)
 shutil.copytree(f/'wheels',dynamic/'opt/wheels');installer=dynamic/'opt/installer';installer.mkdir()
 extract_installer(f/'wheels',installer)
 if os.geteuid()==0:
  for path in [dynamic/'work',site.parent,site]:os.chown(path,65534,65534)
 (dynamic/'tmp').chmod(0o1777)
 write(out/'inputs.json',{'condition':'locked local inputs ready; page cache uncontrolled','files':[{ 'path':p.relative_to(f).as_posix(),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()} for p in sorted((f/'wheels').glob('*.whl'))]})
 return out

def normalize(spec):
 proc=spec['process'];return {**{k:proc[k] for k in ['user','noNewPrivileges','capabilities','env','cwd']},'resources':spec['linux']['resources'],'seccomp':spec['linux']['seccomp']}

def run(prepared,state,task,harness,output,samples=3):
 if os.geteuid()!=0 or sys.platform!='linux':raise ValueError('Linux root required')
 if not 1<=samples<=10:raise ValueError('samples must be1..10')
 out=new(output);prepared=pathlib.Path(prepared).resolve();state=pathlib.Path(state).resolve();logs=[];rows=[];seed=20261217;namespaces=[]
 write(out/'oracle.json',{'argv':ARGV,'expected':EXPECTED,'condition':'local inputs ready; host page cache uncontrolled','seed':seed})
 def cmd(args):
  t=time.perf_counter();r=subprocess.run(list(map(str,args)),capture_output=True,text=True,timeout=120);logs.append(dict(argv=list(map(str,args)),seconds=time.perf_counter()-t,exit_code=r.returncode,stdout=r.stdout,stderr=r.stderr));write(out/'commands.json',logs)
  if r.returncode:raise RuntimeError(str(args)+r.stderr)
  return r
 canonical=None
 def cell(method,sample,warmup):
  nonlocal canonical
  base=out/('warmup-' if warmup else 'sample-')/(method+'-'+str(sample));base.mkdir(parents=True);ident='light-'+uuid.uuid4().hex[:12]
  write(base/'pressure.json',{n:(pathlib.Path('/proc/pressure')/n).read_text() for n in ['cpu','memory','io'] if (pathlib.Path('/proc/pressure')/n).exists()})
  started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat();start=time.perf_counter();runner=Runner(state)
  if method=='proposed':
   result=runner.run(task,harness,ident,ARGV,detach=True);rid=result['id'];resources=json.loads(runner.catalog.inspect(rid)[0]['resources']);root=pathlib.Path(resources['base'])/'root';ns=resources['namespace'];runtime_id=rid;start_done=time.perf_counter()
   write(base/'management-commands.json',runner.commands)
  else:
   ns=ident;runtime_id=ident;cmd(['ctr','namespaces','create',ns]);namespaces.append(ns);root=base/'root';root.mkdir();writable=base/'writable';writable.mkdir();cmd(['mount','-t','tmpfs','-o','size=64m,mode=0700','tmpfs',writable]);(writable/'upper').mkdir();(writable/'work').mkdir();cmd(['mount','-t','overlay','overlay','-o',f'lowerdir={prepared}/dynamic,upperdir={writable}/upper,workdir={writable}/work',root]);cmd(['runc','spec','--bundle',base]);spec=json.loads((base/'config.json').read_text());spec['root']={'path':str(root),'readonly':False};spec['process'].update(terminal=False,user={'uid':65534,'gid':65534},cwd='/work',noNewPrivileges=True,capabilities={k:[] for k in ['bounding','effective','inheritable','permitted','ambient']},env=ENV,args=['/bin/sh','-c',INSTALL+' && exec /usr/bin/python3.12 -c '+shlex.quote(ORACLE)])
   spec['linux']['resources']={'memory':{'limit':268435456,'swap':268435456},'pids':{'limit':64},'cpu':{'quota':100000,'period':100000}};spec['linux']['seccomp']=json.loads((REPO/'composer/profiles/containerd-2.2.1-default-seccomp.json').read_text());write(base/'config.json',spec);cmd(['ctr','-n',ns,'run','--config',base/'config.json','--detach','--null-io',ident]);start_done=time.perf_counter()
  deadline=time.monotonic()+15
  while not (root/'work/ready').exists():
   if time.monotonic()>deadline:raise RuntimeError('readiness timeout; resources retained')
   time.sleep(.01)
  ready=time.perf_counter();assert json.loads((root/'work/oracle.json').read_text())==EXPECTED
  actual=pathlib.Path('/run/containerd/io.containerd.runtime.v2.task')/ns/runtime_id/'config.json';spec=json.loads(actual.read_text());write(base/'actual-spec.json',spec);profile=normalize(spec)
  if canonical is None:canonical=profile;write(out/'canonical-profile.json',profile)
  else:assert profile==canonical,'actual security/resource profile mismatch'
  listing=cmd(['ctr','-n',ns,'tasks','list']).stdout;pid=int(next(x.split()[1] for x in listing.splitlines() if x.split() and x.split()[0]==runtime_id));membership=pathlib.Path(f'/proc/{pid}/cgroup').read_text();cg=pathlib.Path('/sys/fs/cgroup')/next(x.split(':',2)[2].lstrip('/') for x in membership.splitlines() if x.startswith('0::'));limits={n:(cg/n).read_text().strip() for n in ['memory.max','memory.swap.max','pids.max','cpu.max']};assert limits=={'memory.max':'268435456','memory.swap.max':'0','pids.max':'64','cpu.max':'100000 100000'},limits
  write(base/'actual-cgroup.json',dict(pid=pid,membership=membership,limits=limits,usage={n:(cg/n).read_text() for n in ['memory.current','memory.peak','cpu.stat','io.stat'] if (cg/n).exists()}));(root/'work/release').write_text('go');released=time.perf_counter()
  if method=='proposed':result=runner.lifecycle(rid,'wait')
  else:result=json.loads(cmd([runner.observer(),'--namespace',ns,'--id',ident,'--timeout','30s','wait']).stdout)
  assert result['exit_code']==0;completed=time.perf_counter()
  if method=='proposed':runner.lifecycle(rid,'cleanup')
  else:
   cmd(['ctr','-n',ns,'tasks','delete',ident]);cmd(['ctr','-n',ns,'containers','delete',ident]);cmd(['umount',root]);cmd(['umount',writable]);cmd(['ctr','namespaces','remove',ns])
  row=dict(started_utc=started_utc,completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),method=method,sample=sample,warmup=warmup,ready_seconds=ready-start,management_seconds=start_done-start,process_start_to_ready_seconds=ready-start_done,completion_seconds=completed-start,release_to_exit_seconds=completed-released,cleanup_seconds=time.perf_counter()-completed,actual_exit=result['exit_code'],oracle=EXPECTED,profile_sha256=hashlib.sha256(json.dumps(profile,sort_keys=True).encode()).hexdigest());rows.append(row);write(out/'results.json',dict(seed=seed,condition='local inputs ready; host page cache uncontrolled; true cold NOT RUN',samples=rows,limitations=['dynamic includes offline dependency installation before identical oracle; proposed verifies and mounts prebuilt artifacts','ready excludes cleanup; completion includes host validation handshake overhead; process_start_to_ready begins after ctr detach returns','no retained EROFS mount warm or global cold cache claim']))
 for method in ['dynamic','proposed']:cell(method,0,True)
 cells=[(m,i) for m in ['dynamic','proposed'] for i in range(samples)];random.Random(seed).shuffle(cells)
 for method,i in cells:cell(method,i,False)
 return rows


def size(root):return sum(p.stat().st_size for p in root.rglob('*') if p.is_file() and not p.is_symlink())

def allocated(root):return sum(p.stat().st_blocks*512 for p in root.rglob('*') if p.is_file() and not p.is_symlink())

def build_update(fixtures,output,samples=3,discard_built_fixtures=False):
 f=pathlib.Path(fixtures).resolve();output=pathlib.Path(output)
 if not 1<=samples<=10:raise ValueError('samples must be1..10')
 if output.exists():raise ValueError('new output required')
 output.mkdir(parents=True);rows=[]
 def measure(method,phase,sample,root,operation,task_jobs,harness_jobs,pair_jobs,reuse_task,reuse_harness):
  before=size(root);allocated_before=allocated(root);started_utc=datetime.datetime.now(datetime.timezone.utc).isoformat();t=time.perf_counter();operation();elapsed=time.perf_counter()-t;after=size(root)
  rows.append(dict(started_utc=started_utc,completed_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),method=method,phase=phase,sample=sample,seconds=elapsed,allocated_bytes_before=allocated_before,allocated_bytes_after=allocated(root),retained_bytes_before=before,retained_bytes_after=after,additional_bytes=after-before,task_build_jobs=task_jobs,harness_build_jobs=harness_jobs,pair_build_jobs=pair_jobs,reused_task=reuse_task,reused_harness=reuse_harness))
  (output/'results.json').write_text(json.dumps({'samples':rows,'scope':'published immutable inputs only; excludes catalog/runtime/private writable overhead; one initial pair and two independent update branches; local locked input; retained old versions','limitations':['apparent and allocated regular-file bytes; directories/catalog/runtime overhead excluded; page cache uncontrolled','dynamic measures base/wheel/recipe staging; install execution measured separately','proposed actual mkfs+fsck included; build command journals retained separately']},indent=2))
 # Equal source-read warmup outside all build timers; true cold cache is not tested.
 for path in f.rglob('*'):
  if path.is_file() and not path.is_symlink():
   with path.open('rb') as stream:
    while stream.read(1024*1024):pass
 write(output/'protocol.json',{'seed':20261217,'source_read_warmup':'one excluded read of local input files before all methods','method_order':'seeded shuffle per sample','cold_page_cache':'NOT RUN'})
 rng=random.Random(20261217)
 for sample in range(samples):
  base=output/str(sample);base.mkdir();methods=['dynamic','proposed'];rng.shuffle(methods)
  for method in methods:
   root=base/method;root.mkdir();descriptors={}
   for phase,tn,hn in [('initial','task-01','harness-01'),('harness-change','task-01','harness-02'),('task-change','task-02','harness-01')]:
    tj=int(phase!='harness-change');hj=int(phase!='task-change')
    def operation():
     if method=='dynamic':
      # Immutable task bases and shared locked wheels; harness update is only recipe/plugin publication.
      if tj:shutil.copytree(f/tn,root/tn,symlinks=True)
      if phase=='initial':
       shutil.copytree(f/'wheels',root/'wheels');installer=root/'installer';installer.mkdir()
       extract_installer(f/'wheels',installer)
      if hj:
       recipe=root/hn;recipe.mkdir();shutil.copy2(f/hn/'opt/harness/site-packages/harness_plugin.py',recipe/'harness_plugin.py');shutil.copy2(f/hn/'opt/harness/version',recipe/'version')
     elif method=='proposed':
      if tj:build(f/tn,f/(tn+'.json'),root/'state')
      if hj:build(f/hn,f/(hn+'.json'),root/'state')

    measure(method,phase,sample,root,operation,tj,hj,0,phase=='harness-change',phase=='task-change')
  if discard_built_fixtures:
   # Explicit benchmark-fixture teardown, never runtime cleanup or product GC.
   # This helper never registers artifacts or launches runtimes.
   forbidden=[p for p in base.rglob('*') if p.name.endswith(('.db','.sqlite','.sqlite3')) or p.name in ['catalog.lock','runtimes']]
   if forbidden:raise RuntimeError('refuse teardown: possible persistent runtime ownership '+str(forbidden))
   mounted=[]
   if pathlib.Path('/proc/self/mountinfo').exists():
    for line in pathlib.Path('/proc/self/mountinfo').read_text().splitlines():
     mount=line.split()[4].replace('\\040',' ')
     if mount==str(base.resolve()) or mount.startswith(str(base.resolve())+'/'):mounted.append(mount)
   if mounted:raise RuntimeError('refuse teardown: owned tree has active mounts '+str(mounted))
   evidence=output/'discarded-build-evidence'/str(sample);evidence.mkdir(parents=True)
   manifest=[]
   for path in sorted(base.rglob('*')):
    rel=path.relative_to(base).as_posix()
    if path.is_symlink():manifest.append(dict(path=rel,symlink=os.readlink(path)));continue
    if not path.is_file():continue
    digest=hashlib.sha256()
    with path.open('rb') as stream:
     for chunk in iter(lambda:stream.read(1024*1024),b''):digest.update(chunk)
    manifest.append(dict(path=rel,bytes=path.stat().st_size,allocated_bytes=path.stat().st_blocks*512,sha256=digest.hexdigest()))
    if path.name.startswith('build-event-') or path.suffix=='.json':
     dest=evidence/'metadata'/rel;dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(path,dest)
   (evidence/'files.json').write_text(json.dumps(manifest,indent=2))
   (evidence/'teardown.json').write_text(json.dumps(dict(explicit_flag=True,sample=sample,removed_relative_tree=base.relative_to(output).as_posix(),reason='unlaunched benchmark fixture outputs only; no catalog or mounts',command=sys.argv),indent=2))
   shutil.rmtree(base)
 return rows

def main():
 p=argparse.ArgumentParser();sub=p.add_subparsers(dest='action',required=True)
 prep=sub.add_parser('prepare');prep.add_argument('--fixtures',required=True);prep.add_argument('--output',required=True)
 r=sub.add_parser('run')
 for arg in ['prepared','output']:r.add_argument('--'+arg,required=True)
 for arg in ['state','task','harness','demo-result']:r.add_argument('--'+arg)
 r.add_argument('--samples',type=int,default=3)
 b=sub.add_parser('build-update');b.add_argument('--fixtures',required=True);b.add_argument('--output',required=True);b.add_argument('--samples',type=int,default=3);b.add_argument('--discard-built-fixtures',action='store_true')
 a=p.parse_args();kwargs=vars(a);action=kwargs.pop('action')
 if action=='prepare':prepare(**kwargs)
 elif action=='run':
  demo=kwargs.pop('demo_result')
  if demo:
   resources=json.loads(json.loads(pathlib.Path(demo).read_text())['pinned_B']['resources'])
   kwargs['state']=kwargs['state'] or str(pathlib.Path(resources['base']).parent.parent);kwargs['task']=kwargs['task'] or resources['task'];kwargs['harness']=kwargs['harness'] or resources['harness']
  if not all(kwargs[k] for k in ['state','task','harness']):p.error('provide --demo-result or --state/--task/--harness')
  run(**kwargs)
 else:build_update(**kwargs)
if __name__=='__main__':main()
