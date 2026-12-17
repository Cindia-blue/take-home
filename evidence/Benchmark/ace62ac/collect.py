import pathlib,json,hashlib,subprocess,sqlite3,shutil
root=pathlib.Path.cwd();out=root/'.work/final-proof';out.mkdir();identity=json.loads((root/'SOURCE.json').read_text());actual={p:hashlib.sha256((root/p).read_bytes()).hexdigest() for p in identity['files']};assert actual==identity['files'];(out/'source-binding.json').write_text(json.dumps({'identity':identity,'actual':actual},indent=2))
for name in ['preparation-proof','run-proof','build-proof']:shutil.copytree(root/'.work'/name,out/name)
shutil.copy2(root/'.work/dynamic-input/inputs.json',out/'wheel-inputs.json')
state=pathlib.Path('/home/investigator/take-home-demo-v1-63db7b2/.work/first-demo/state');db=sqlite3.connect('file:'+str(state/'catalog.db')+'?mode=ro',uri=True);db.row_factory=sqlite3.Row;data={t:[dict(x) for x in db.execute('SELECT * FROM '+t)] for t in ['artifacts','runtimes','refs','lowers','controls','consumers','operations','aliases','versions']};assert all(x['state']=='CLEANED' for x in data['runtimes']);assert not data['refs'] and not data['consumers'] and not data['operations'];assert all(x['state']=='UNMOUNTED' for x in data['lowers']);(out/'catalog-final.json').write_text(json.dumps(data,indent=2))
for f in (state/'runtimes').glob('*/*'):
 if f.is_file() and f.suffix in ('.json','.log','.stderr'):
  d=out/'runtime-logs'/f.parent.name;d.mkdir(parents=True,exist_ok=True);shutil.copy2(f,d/f.name)
from composer.policy import inventory,digest
fixture=pathlib.Path('/home/investigator/take-home-demo-v1-63db7b2/.work/fixtures')
for row in data['artifacts']:
 m=json.loads(row['metadata']);assert hashlib.sha256((state/'blobs/sha256'/(m['digest']+'.erofs')).read_bytes()).hexdigest()==m['digest']
 if m['version']=='1':assert digest(inventory(fixture/m['name'],m['kind']))==m['inventory_sha256']
(out/'fixture-sha256.json').write_text(json.dumps({p.relative_to(fixture).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in fixture.rglob('*') if p.is_file() and not p.is_symlink()},indent=2,sort_keys=True))
commands=[]
for argv in [['uname','-a'],['ctr','version'],['runc','--version'],['findmnt','--json'],['losetup','--list','--json'],['ctr','namespaces','list'],['df','-B1','/']]:
 p=subprocess.run(argv,capture_output=True,text=True);commands.append({'argv':argv,'exit_code':p.returncode,'stdout':p.stdout,'stderr':p.stderr});assert p.returncode==0
(out/'environment-and-final-inventory.json').write_text(json.dumps(commands,indent=2));print(json.dumps({'source':identity['commit'],'all_source_matches':True,'all_runtimes_cleaned':len(data['runtimes']),'refs':len(data['refs']),'consumers':len(data['consumers']),'artifacts_verified':len(data['artifacts'])}))
