#!/usr/bin/env python3
"""Optional SSH execution/evidence helper. Credentials are supplied, never stored."""
import argparse,pathlib,subprocess,json,datetime,sys
p=argparse.ArgumentParser();p.add_argument('--host',required=True);p.add_argument('--key',required=True);p.add_argument('--known-hosts',required=True);p.add_argument('--log',required=True);p.add_argument('command');a=p.parse_args()
argv=['ssh','-o','BatchMode=yes','-o','StrictHostKeyChecking=yes','-o','ConnectTimeout=5','-o','UserKnownHostsFile='+a.known_hosts,'-i',a.key,a.host,a.command]
start=datetime.datetime.now(datetime.timezone.utc);r=subprocess.run(argv,capture_output=True,text=True)
log=pathlib.Path(a.log);log.parent.mkdir(parents=True,exist_ok=True)
data={'start_utc':start.isoformat(),'end_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'host':a.host,'command':a.command,'exit_code':r.returncode,'stdout':r.stdout,'stderr':r.stderr}
log.write_text(json.dumps(data,indent=2)+'\n');print(r.stdout);print(r.stderr,file=sys.stderr);sys.exit(r.returncode)
