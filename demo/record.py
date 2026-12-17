#!/usr/bin/env python3
"""Render actual live command output to video; no synthetic transcript or screen capture."""
import argparse,datetime,json,os,pathlib,queue,subprocess,threading,time,shutil

def main():
 try:
  import imageio_ffmpeg
  default_ffmpeg=imageio_ffmpeg.get_ffmpeg_exe()
 except ImportError:default_ffmpeg=shutil.which('ffmpeg') or 'ffmpeg'
 p=argparse.ArgumentParser();p.add_argument('--output',required=True);p.add_argument('--ffmpeg',default=default_ffmpeg);p.add_argument('--font',default='/System/Library/Fonts/Menlo.ttc');p.add_argument('--display',default='Actual command execution');p.add_argument('--limit',type=float,default=295);p.add_argument('command',nargs=argparse.REMAINDER);a=p.parse_args();cmd=a.command[1:] if a.command[:1]==['--'] else a.command
 if not cmd:p.error('command required')
 out=pathlib.Path(a.output).resolve();out.mkdir(parents=True,exist_ok=False);events=[];start=time.monotonic();status={'command':cmd,'display':a.display,'start_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'status':'FAILED','exit_code':None};text=out/'live.txt';text.write_text('LIVE TERMINAL RENDERING\n'+a.display+'\nStarting actual command...\n');encoder=None;process=None;error=None
 def save():
  status['seconds']=time.monotonic()-start;(out/'record.json').write_text(json.dumps(status,indent=2));(out/'events.json').write_text(json.dumps(events,indent=2))
 try:
  probe=subprocess.run([a.ffmpeg,'-hide_banner','-encoders'],capture_output=True,text=True);status['encoder_probe']={'exit_code':probe.returncode,'stdout':probe.stdout,'stderr':probe.stderr}
  if probe.returncode or 'libx264' not in probe.stdout:raise RuntimeError('libx264 encoder unavailable')
  # Paths produced by this program; reject drawtext delimiter characters.
  if any(c in str(text)+a.font for c in "':\\"):raise ValueError('unsupported drawtext path characters')
  argv=[a.ffmpeg,'-y','-re','-f','lavfi','-i','color=c=0x101820:s=1600x1000:r=10','-vf',f"drawtext=fontfile={a.font}:textfile={text}:reload=1:expansion=none:fontcolor=white:fontsize=20:x=25:y=25",'-c:v','libx264','-preset','ultrafast','-pix_fmt','yuv420p','-t','300',str(out/'live.mp4')];status['encoder_argv']=argv
  with (out/'ffmpeg.log').open('w') as log:
   encoder=subprocess.Popen(argv,stdin=subprocess.PIPE,stdout=log,stderr=log,text=True)
   process=subprocess.Popen(cmd,stdout=subprocess.PIPE,stderr=subprocess.PIPE,text=True,bufsize=1,start_new_session=True);q=queue.Queue()
   def reader(stream,name):
    for line in stream:q.put((name,line))
    q.put((name,None))
   for stream,name in [(process.stdout,'stdout'),(process.stderr,'stderr')]:threading.Thread(target=reader,args=(stream,name),daemon=True).start()
   finished=0;visible=[]
   while finished<2:
    if time.monotonic()-start>a.limit:
     import signal
     os.killpg(process.pid,signal.SIGTERM);raise TimeoutError('recording command exceeded bounded time; remote resources require explicit inspection')
    if encoder.poll() is not None:raise RuntimeError('encoder exited before command completed')
    try:name,line=q.get(timeout=.1)
    except queue.Empty:continue
    if line is None:finished+=1;continue
    events.append({'seconds':time.monotonic()-start,'stream':name,'text':line});print(line,end='',flush=True);visible.extend(line.rstrip().splitlines());visible=visible[-32:];tmp=out/'live.next';tmp.write_text('LIVE TERMINAL RENDERING\n'+a.display+'\n'+'\n'.join(x[:120] for x in visible));tmp.replace(text)
   status['exit_code']=process.wait();time.sleep(.5);encoder.communicate('q\n',timeout=10);status['encoder_exit_code']=encoder.returncode
   if status['exit_code'] or encoder.returncode:raise RuntimeError('actual command or encoder failed')
   status['status']='PASS'
 except Exception as e:error=str(e);status['error']=error
 finally:
  if process and process.poll() is None:process.terminate()
  if encoder and encoder.poll() is None:
   try:encoder.communicate('q\n',timeout=5)
   except Exception:encoder.kill();encoder.wait()
  save()
 if error:print('RECORD FAILED:',error)
 return 0 if status['status']=='PASS' else 1
if __name__=='__main__':raise SystemExit(main())
