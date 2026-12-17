import hashlib,json,pathlib,shutil,sqlite3,subprocess,time
root=pathlib.Path('/home/investigator/take-home-review-1c1c676');out=root/'.work/review-collected';out.mkdir(exist_ok=False)
def command(argv):
 p=subprocess.run(argv,capture_output=True,text=True,timeout=20);r=dict(argv=argv,exit_code=p.returncode,stdout=p.stdout,stderr=p.stderr);commands.append(r);return p
commands=[];ledger={}
fixture=pathlib.Path('/home/investigator/take-home/.work/d1-demo-second/fixtures')
inputs={p.relative_to(fixture).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in fixture.rglob('*') if p.is_file() and not p.is_symlink()}
(out/'input-sha256.json').write_text(json.dumps(inputs,indent=2,sort_keys=True))
for label,state in [('d1',pathlib.Path('/var/tmp/composer-d1-otvfx1mj')),('review',pathlib.Path('/var/tmp/composer-review-1207uo6f'))]:
 db=sqlite3.connect('file:'+str(state/'catalog.db')+'?mode=ro',uri=True);db.row_factory=sqlite3.Row
 data={name:[dict(x) for x in db.execute('SELECT * FROM '+name)] for name in ['artifacts','runtimes','refs']};db.close();ledger[label]=data
 for f in state.glob('build-event-*.json'):shutil.copy2(f,out/(label+'-'+f.name))
 for f in (state/'runtimes').glob('*/*'):
  if f.is_file() and f.suffix in ('.json','.log','.stderr'):
   target=out/label/f.parent.name;target.mkdir(parents=True,exist_ok=True);shutil.copy2(f,target/f.name)
(out/'catalogs-before.json').write_text(json.dumps(ledger,indent=2))
command(['uname','-a']);command(['id']);command(['ctr','version']);command(['runc','--version']);command(['mkfs.erofs','--version']);command(['findmnt','--json']);command(['losetup','--list','--json']);command(['cat','/proc/sys/kernel/random/boot_id'])
# Explicit operator quiescence after recording UNKNOWN. Do not change DB or release references.
for label,data in ledger.items():
 for row in data['runtimes']:
  if row['state']!='UNKNOWN':continue
  r=json.loads(row['resources']);rid=row['id'];prefix=['ctr','-n',r['namespace']]
  p=command(prefix+['tasks','list']);line=next((x for x in p.stdout.splitlines() if x.split() and x.split()[0]==rid),None)
  if line:
   command(prefix+['tasks','ps',rid])
   if line.split()[2]!='STOPPED':
    q=command(prefix+['tasks','kill','--signal','SIGTERM','--all',rid]);assert q.returncode==0
   for _ in range(40):
    p=command(prefix+['tasks','list']);line=next((x for x in p.stdout.splitlines() if x.split() and x.split()[0]==rid),None)
    if line and line.split()[2]=='STOPPED':break
    time.sleep(.05)
   assert line and line.split()[2]=='STOPPED','stop not confirmed; retain resources'
   assert command(prefix+['tasks','delete',rid]).returncode==0
   assert command(prefix+['containers','delete',rid]).returncode==0
  for mount in reversed(r['mounts']):
   q=subprocess.run(['mountpoint','-q',mount])
   if q.returncode==0:assert command(['umount',mount]).returncode==0
  db=sqlite3.connect('file:'+str(pathlib.Path(r['base']).parent.parent/'catalog.db')+'?mode=ro',uri=True)
  assert db.execute('SELECT COUNT(*) FROM refs WHERE runtime=?',(rid,)).fetchone()[0]==2;db.close()
command(['findmnt','--json']);(out/'collection-and-operator-quiescence.json').write_text(json.dumps(commands,indent=2))
shutil.copytree(root/'.work/bound-review',out/'linux-execution')
print(out)
