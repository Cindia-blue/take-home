"""Producer evidence collection and explicit owned operator teardown; never changes catalog refs."""
import datetime,hashlib,json,pathlib,shutil,sqlite3,subprocess,time
root=pathlib.Path('/home/investigator/take-home-d2-3ea995e');out=root/'.work/d2-collected';out.mkdir(exist_ok=False);commands=[]
states={'d1':'/var/tmp/composer-d1-i4cos_0b','d2':'/var/tmp/composer-d2-5n8gkohe','review':'/var/tmp/composer-review-2f60_lr5'}
def cmd(argv,check=False):
 t=time.monotonic();p=subprocess.run(list(map(str,argv)),capture_output=True,text=True,timeout=20);commands.append(dict(argv=list(map(str,argv)),start_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),elapsed_seconds=time.monotonic()-t,exit_code=p.returncode,stdout=p.stdout,stderr=p.stderr));
 if check:assert p.returncode==0,p.stderr
 return p
def snapshot(state):
 db=sqlite3.connect('file:'+str(pathlib.Path(state)/'catalog.db')+'?mode=ro',uri=True);db.row_factory=sqlite3.Row;names=[x[0] for x in db.execute("SELECT name FROM sqlite_master WHERE type='table'")];data={name:[dict(x) for x in db.execute('SELECT * FROM '+name)] for name in names};db.close();return data
before={label:snapshot(state) for label,state in states.items()};(out/'catalogs-before.json').write_text(json.dumps(before,indent=2))
for label,state in states.items():
 state=pathlib.Path(state);dest=out/label;dest.mkdir()
 for f in [*state.glob('build-event-*.json'),*state.glob('test-*.json'),*state.glob('d2-*.json')]:shutil.copy2(f,dest/f.name)
 for f in (state/'runtimes').glob('*/*'):
  if f.is_file() and f.suffix in ('.json','.log','.stderr'):
   d=dest/f.parent.name;d.mkdir(exist_ok=True);shutil.copy2(f,d/f.name)
 for a in before[label]['artifacts']:
  p=state/'blobs/sha256'/(a['digest']+'.erofs');assert hashlib.sha256(p.read_bytes()).hexdigest()==a['digest']
fixture=pathlib.Path('/home/investigator/take-home/.work/d1-demo-second/fixtures');inputs={p.relative_to(fixture).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in fixture.rglob('*') if p.is_file() and not p.is_symlink()};(out/'input-sha256.json').write_text(json.dumps(inputs,indent=2,sort_keys=True))
(out/'observer-sha256.txt').write_text(hashlib.sha256((root/'.work/runtime-observer').read_bytes()).hexdigest()+'\n')
for argv in [['uname','-a'],['ctr','version'],['runc','--version'],['findmnt','--json'],['losetup','--list','--json'],['cat','/proc/sys/kernel/random/boot_id']]:cmd(argv)
def quiesce(data):
 for row in data['runtimes']:
  if row['state']=='CLEANED':continue
  assert row['state']=='UNKNOWN','unexpected active runtime; stop collection, no broad cleanup'
  r=json.loads(row['resources']);rid=row['id'];prefix=['ctr','-n',r['namespace']];p=cmd(prefix+['tasks','list']);line=next((x for x in p.stdout.splitlines() if x.split() and x.split()[0]==rid),None)
  if line:
   cmd(prefix+['tasks','ps',rid])
   if line.split()[2]!='STOPPED':cmd(prefix+['tasks','kill','--signal','SIGTERM','--all',rid],True)
   for _ in range(50):
    p=cmd(prefix+['tasks','list']);line=next((x for x in p.stdout.splitlines() if x.split() and x.split()[0]==rid),None)
    if line and line.split()[2]=='STOPPED':break
    time.sleep(.05)
   assert line and line.split()[2]=='STOPPED';cmd(prefix+['tasks','delete',rid],True);cmd(prefix+['containers','delete',rid],True)
  for mount in reversed(r['mounts']):
   if cmd(['mountpoint','-q',mount]).returncode==0:cmd(['umount',mount],True)
 for lower in data.get('lowers',[]):
  if cmd(['mountpoint','-q',lower['target']]).returncode==0:cmd(['umount',lower['target']],True)
for data in before.values():quiesce(data)
after={label:snapshot(state) for label,state in states.items()};assert before==after,'operator must not change catalog state/refs';(out/'catalogs-after.json').write_text(json.dumps(after,indent=2))
# Earlier producer-only exploratory states, exact paths from our debug run receipts; no reviewer paths.
preliminary=['/var/tmp/composer-d1-wd7u_v5g','/var/tmp/composer-review-9zp4e2fs','/var/tmp/composer-d1-d852hdu7','/var/tmp/composer-d2-aw6s1cbb','/var/tmp/composer-review-yenz7ut2']
for state in preliminary:
 if pathlib.Path(state,'catalog.db').is_file():
  data=snapshot(state);(out/('preliminary-'+pathlib.Path(state).name+'.json')).write_text(json.dumps(data,indent=2));quiesce(data);assert snapshot(state)==data
cmd(['findmnt','--json']);cmd(['losetup','--list','--json']);(out/'collection-and-quiescence.json').write_text(json.dumps(commands,indent=2))
shutil.copytree(root/'.work/bound-d2',out/'linux-execution');print(out)
