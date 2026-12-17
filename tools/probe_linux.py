#!/usr/bin/env python3
"""Read environment; create/delete only an owned empty container to capture default seccomp."""
import json,os,pathlib,subprocess,tempfile,uuid,argparse
p=argparse.ArgumentParser();p.add_argument('--output',required=True);args=p.parse_args();out=pathlib.Path(args.output);out.mkdir(parents=True,exist_ok=True)
records=[]
def run(cmd):
 r=subprocess.run(cmd,text=True,capture_output=True,timeout=20);records.append(dict(argv=cmd,exit_code=r.returncode,stdout=r.stdout,stderr=r.stderr));return r
for cmd in [['uname','-a'],['python3','--version'],['runc','--version'],['ctr','version'],['dpkg-query','-W','erofs-utils','containerd','runc','busybox-static'],['findmnt','-n','-o','FSTYPE','/'],['cat','/sys/fs/cgroup/cgroup.controllers'],['ctr','namespaces','list']]:run(cmd)
ns='composer-d0-'+uuid.uuid4().hex[:10];id='profile';root=tempfile.mkdtemp(prefix=ns+'.')
try:
 assert run(['ctr','namespaces','create',ns]).returncode==0
 caps='CHOWN DAC_OVERRIDE FSETID FOWNER MKNOD NET_RAW SETGID SETUID SETFCAP SETPCAP NET_BIND_SERVICE SYS_CHROOT KILL AUDIT_WRITE'.split()
 flags=[v for cap in caps for v in ['--cap-drop','CAP_'+cap]]
 r=run(['ctr','-n',ns,'containers','create','--rootfs','--seccomp',*flags,'--user','65534:65534',root,id,'/bin/sh']);assert r.returncode==0,r.stderr
 r=run(['ctr','-n',ns,'containers','info',id]);assert r.returncode==0
 info=json.loads(r.stdout);spec=info.get('Spec',info.get('spec'));profile=spec['linux']['seccomp'];assert profile['defaultAction']!='SCMP_ACT_ALLOW'
 (out/'containerd-default-seccomp.json').write_text(json.dumps(profile,indent=2)+'\n')
 (out/'profile-container-info.json').write_text(json.dumps(info,indent=2)+'\n')
finally:
 run(['ctr','-n',ns,'containers','delete',id]);run(['ctr','namespaces','remove',ns]);os.rmdir(root)
 (out/'environment.json').write_text(json.dumps(records,indent=2)+'\n')
print(json.dumps({'namespace':ns,'seccomp_default':profile['defaultAction'],'syscall_groups':len(profile['syscalls'])}))
