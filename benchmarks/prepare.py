#!/usr/bin/env python3
"""Prepare controlled baseline inputs, not comparative measurements."""
import argparse,hashlib,io,json,pathlib,shutil,tarfile,zipfile,os

def encoded(x):return json.dumps(x,sort_keys=True,separators=(',',':')).encode()
def layer(source):
 b=io.BytesIO()
 with tarfile.open(fileobj=b,mode='w',format=tarfile.PAX_FORMAT) as t:
  for p in sorted(source.rglob('*')):
   info=t.gettarinfo(str(p),arcname=p.relative_to(source).as_posix());info.mtime=0;info.uname=info.gname=''
   if info.isfile():
    with p.open('rb') as f:t.addfile(info,f)
   else:t.addfile(info)
 return b.getvalue()
def blob(root,data,media):
 h=hashlib.sha256(data).hexdigest();p=root/'blobs/sha256'/h;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(data)
 return dict(mediaType=media,digest='sha256:'+h,size=len(data))
def runtime_permissions(root):
 for name in ['work','tmp']:
  p=root/name;p.mkdir(exist_ok=True)
  if os.geteuid()==0:os.chown(p,65534,65534)
  if name=='tmp':p.chmod(0o1777)

def prepare(task,harness,out):
 if out.exists():raise ValueError('output must not exist; preserve prior inputs')
 out.mkdir(parents=True);layout=out/'oci';layout.mkdir()
 layers=[blob(layout,layer(p),'application/vnd.oci.image.layer.v1.tar') for p in [task,harness]]
 config={'architecture':'arm64','os':'linux','config':{'Env':['PATH=/usr/bin:/bin','PYTHONPATH=/opt/harness/site-packages:/opt/task'],'WorkingDir':'/work','User':'65534:65534','Cmd':['/usr/bin/python3.12','-m','pytest','/opt/task/tests','-q','-p','no:cacheprovider']},'rootfs':{'type':'layers','diff_ids':[x['digest'] for x in layers]}}
 c=blob(layout,encoded(config),'application/vnd.oci.image.config.v1+json')
 m=blob(layout,encoded({'schemaVersion':2,'mediaType':'application/vnd.oci.image.manifest.v1+json','config':c,'layers':layers}),'application/vnd.oci.image.manifest.v1+json')
 m['annotations']={'org.opencontainers.image.ref.name':'composition-baseline:fixture'}
 (layout/'oci-layout').write_bytes(encoded({'imageLayoutVersion':'1.0.0'}));(layout/'index.json').write_bytes(encoded({'schemaVersion':2,'manifests':[m]}))
 with tarfile.open(out/'oci.tar','w') as t:
  for p in sorted(layout.rglob('*')):t.add(p,arcname=p.relative_to(layout),recursive=False)
 shutil.copytree(task,out/'fullpair',symlinks=True);shutil.copytree(harness,out/'fullpair',symlinks=True,dirs_exist_ok=True)
 runtime_permissions(out/'fullpair')
 (out/'readiness.json').write_bytes(encoded({'status':'PREPARED_NOT_BENCHMARKED','methods':{'oci':'oci.tar','full_prebuild':'fullpair','dynamic':'requires locked wheels and pip; see README','proposed':'use composer run'},'layers':layers}))
 return out
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--fixtures',type=pathlib.Path,required=True);p.add_argument('--output',type=pathlib.Path,required=True);p.add_argument('--task-source',type=pathlib.Path);p.add_argument('--harness-source',type=pathlib.Path);a=p.parse_args()
 task=a.task_source or next(x for x in sorted(a.fixtures.rglob('task*')) if x.is_dir() and (x/'usr/bin/python3.12').exists())
 harness=a.harness_source or next(x for x in sorted(a.fixtures.rglob('harness*')) if x.is_dir() and (x/'opt/harness').exists())
 print(prepare(task,harness,a.output))
 wheelhouse=a.fixtures/'wheels'
 if wheelhouse.is_dir():
  dynamic=a.output/'dynamic';shutil.copytree(task,dynamic,symlinks=True);runtime_permissions(dynamic)
  target=dynamic/'opt/harness/site-packages';target.mkdir(parents=True)
  if os.geteuid()==0:
   os.chown(target.parent,65534,65534);os.chown(target,65534,65534)
  bootstrap=dynamic/'opt/bootstrap';bootstrap.mkdir()
  shutil.copy2(harness/'opt/harness/site-packages/harness_plugin.py',bootstrap/'harness_plugin.py')
  shutil.copy2(harness/'opt/harness/version',bootstrap/'version')
  shutil.copytree(wheelhouse,dynamic/'opt/wheels')
  installer=dynamic/'opt/installer';installer.mkdir()
  pipwheel=next(wheelhouse.glob('pip-24.3.1-*.whl'))
  with zipfile.ZipFile(pipwheel) as z:
   for name in z.namelist():
    path=pathlib.PurePosixPath(name)
    if path.is_absolute() or '..' in path.parts:raise ValueError('unsafe pip wheel')
   z.extractall(installer)
  (a.output/'dynamic-command.json').write_text(json.dumps(['/bin/sh','-c','PYTHONPATH=/opt/installer /usr/bin/python3.12 -m pip install --no-index --no-deps --find-links /opt/wheels --target /opt/harness/site-packages pytest==8.3.5 pluggy==1.5.0 packaging==24.2 iniconfig==2.0.0 && /bin/busybox cp /opt/bootstrap/harness_plugin.py /opt/harness/site-packages/harness_plugin.py && /bin/busybox cp /opt/bootstrap/version /opt/harness/version && PYTHONPATH=/opt/harness/site-packages:/opt/task /usr/bin/python3.12 -m pytest /opt/task/tests -q -p no:cacheprovider']))
