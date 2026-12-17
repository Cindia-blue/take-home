"""Confirm exact exec start/exit from containerd events, never infer it from ctr status."""
import json,os,pathlib,subprocess,time
class ExecUnconfirmed(RuntimeError):pass

def parse_events(text,namespace,container,exec_id):
 started=[];exits=[]
 for line in text.splitlines():
  for topic in ['/tasks/exec-started','/tasks/exit']:
   split=line.split(' '+topic+' ',1)
   if len(split)!=2 or split[0].split()[-1]!=namespace:continue
   try:data=json.loads(split[1])
   except json.JSONDecodeError:continue
   if data.get('container_id')!=container:continue
   if topic=='/tasks/exec-started' and data.get('exec_id')==exec_id:started.append(data)
   if topic=='/tasks/exit' and data.get('id')==exec_id:exits.append(data)
 for start in started:
  for end in exits:
   code=end.get('exit_status',0)
   if start.get('pid',0)>0 and start['pid']==end.get('pid') and type(code) is int and 0<=code<=255:
    return {'namespace':namespace,'container_id':container,'exec_id':exec_id,'pid':start['pid'],'exit_code':code,'started':start,'exit':end}
 return None

def observe_exec(command,namespace,container,exec_id,argv,base,timeout):
 base=pathlib.Path(base);events=base/'exec-events.log';errors=base/'exec-events.stderr';receipt=base/'exec-receipt.json'
 intent={'namespace':namespace,'container_id':container,'exec_id':exec_id,'argv':argv,'event_command':['ctr','events'],'status':'UNCONFIRMED'}
 receipt.write_text(json.dumps(intent,indent=2)+'\n')
 with receipt.open('rb') as f:os.fsync(f.fileno())
 with events.open('w') as out,errors.open('w') as err:
  subscriber=subprocess.Popen(['ctr','events'],stdout=out,stderr=err,text=True)
  try:
   # Subscription is best effort; missed events cause UNKNOWN, never a fabricated exit.
   time.sleep(.1)
   result=command(['ctr','-n',namespace,'tasks','exec','--exec-id',exec_id,container,*argv],timeout=timeout,check=False)
   end=time.monotonic()+2;confirmed=None
   while time.monotonic()<end:
    confirmed=parse_events(events.read_text(),namespace,container,exec_id)
    if confirmed:break
    if subscriber.poll() is not None:break
    time.sleep(.02)
   if not confirmed or result.returncode!=confirmed['exit_code']:
    raise ExecUnconfirmed('no matching containerd exec-start/exit receipt (or client status mismatch); resources/refs retained')
   receipt.write_text(json.dumps(dict(intent,status='CONFIRMED',client_exit_code=result.returncode,observation=confirmed),indent=2)+'\n')
   with receipt.open('rb') as f:os.fsync(f.fileno())
   return result
  finally:
   subscriber.terminate()
   try:subscriber.wait(timeout=3)
   except subprocess.TimeoutExpired:subscriber.kill();subscriber.wait()
   out.flush();os.fsync(out.fileno());err.flush();os.fsync(err.fileno())
