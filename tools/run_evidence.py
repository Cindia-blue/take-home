#!/usr/bin/env python3
"""Run one check bound to an owner-frozen source manifest and preserve raw evidence."""
import argparse,datetime,hashlib,json,os,pathlib,subprocess,sys,time
p=argparse.ArgumentParser();p.add_argument('--identity',required=True);p.add_argument('--output',required=True);p.add_argument('command',nargs=argparse.REMAINDER);a=p.parse_args();root=pathlib.Path(__file__).resolve().parents[1];identity=json.loads(pathlib.Path(a.identity).read_text());out=pathlib.Path(a.output);out.mkdir(parents=True,exist_ok=False)
actual={name:hashlib.sha256((root/name).read_bytes()).hexdigest() for name in identity['files']}
if actual!=identity['files']:raise SystemExit('source manifest mismatch; no tests executed')
cmd=a.command[1:] if a.command[:1]==['--'] else a.command
record={'source_identity':identity,'actual_source_files':actual,'source_manifest_sha256':hashlib.sha256(pathlib.Path(a.identity).read_bytes()).hexdigest(),'cwd':str(root),'argv':cmd,'env':{k:os.environ[k] for k in ['COMPOSER_LIVE','COMPOSER_FIXTURES','PATH'] if k in os.environ},'start_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'boot_id':pathlib.Path('/proc/sys/kernel/random/boot_id').read_text().strip() if sys.platform=='linux' else None}
start=time.monotonic();r=subprocess.run(cmd,cwd=root,capture_output=True,text=True);record.update(end_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),elapsed_seconds=time.monotonic()-start,exit_code=r.returncode,stdout=r.stdout,stderr=r.stderr)
(out/'execution.json').write_text(json.dumps(record,indent=2)+'\n');(out/'stdout.txt').write_text(r.stdout);(out/'stderr.txt').write_text(r.stderr)
for relative in ['composer','tests','tools','fixtures']:
 current={p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in (root/relative).rglob('*') if p.is_file() and '__pycache__' not in p.parts}
 for name,value in current.items():
  if name in actual and actual[name]!=value:raise SystemExit('source changed during execution')
print(r.stdout,end='');print(r.stderr,end='',file=sys.stderr);sys.exit(r.returncode)
