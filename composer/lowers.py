"""Digest-keyed shared mount authority; external effects never hold catalog locks."""
import json,pathlib,time
from .policy import inventory,digest as inventory_digest
from .catalog import Conflict
class LowerManager:
 def __init__(self,runner):self.runner=runner;self.catalog=runner.catalog
 def validate(self,target,m):
  result=self.runner.command(['findmnt','--json','--mountpoint',target,'--output','TARGET,SOURCE,FSTYPE,OPTIONS'])
  rows=json.loads(result.stdout)['filesystems']
  if len(rows)!=1 or rows[0]['fstype']!='erofs' or 'ro' not in rows[0]['options'].split(','):raise Conflict('shared lower mount identity/type/options mismatch')
  loop=self.runner.command(['losetup','--json','--list','--output','NAME,BACK-FILE'])
  expected=str(self.catalog.root/'blobs/sha256'/(m['digest']+'.erofs'))
  if not any(x['name']==rows[0]['source'] and x['back-file']==expected for x in json.loads(loop.stdout)['loopdevices']):raise Conflict('shared lower backing artifact mismatch')
  marker=json.loads((target/'.composer-artifact.json').read_text())
  if marker!={k:m[k] for k in ['kind','name','version','compatibility','entrypoint','inventory_policy','inventory_sha256']}:raise Conflict('mounted metadata marker mismatch')
  if inventory_digest(inventory(target,m['kind']))!=m['inventory_sha256']:raise Conflict('mounted inventory policy/digest mismatch')
 def acquire(self,m,runtime,timeout=10):
  deadline=time.monotonic()+timeout
  while True:
   row=self.catalog.lower_claim(m['digest'],runtime);target=pathlib.Path(row['target'])
   if row['action']=='WAIT':
    if time.monotonic()>=deadline:raise Conflict('shared lower pending; refs retained')
    time.sleep(.02);continue
   if row['action']=='REUSE':self.validate(target,m);return target
   try:
    target.mkdir(parents=True,exist_ok=True,mode=0o755)
    if self.runner.command(['mountpoint','-q',target],check=False).returncode==0:raise Conflict('unexpected pre-existing mount; no replacement')
    self.runner.command(['mount','-t','erofs','-o','loop,ro,nosuid,nodev',self.catalog.root/'blobs/sha256'/(m['digest']+'.erofs'),target]);self.validate(target,m)
    self.catalog.lower_finish(m['digest'],row['op'],'READY');return target
   except BaseException as e:
    self.catalog.lower_finish(m['digest'],row['op'],'UNKNOWN',str(e));raise
 def release(self,digest,runtime,timeout=10):
  deadline=time.monotonic()+timeout
  while True:
   row=self.catalog.lower_claim(digest,runtime,evict=True)
   if row['action'] in ('RETAIN','ABSENT'):return
   if row['action']=='WAIT':
    if time.monotonic()>=deadline:raise Conflict('shared lower pending cleanup; refs retained')
    time.sleep(.02);continue
   try:
    self.runner.command(['umount',row['target']]);self.catalog.lower_finish(digest,row['op'],'UNMOUNTED');return
   except BaseException as e:
    self.catalog.lower_finish(digest,row['op'],'UNKNOWN',str(e));raise
