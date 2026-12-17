#!/usr/bin/env python3
"""Prepare trusted Linux Python/pytest fixture roots; generated data stays outside Git."""
import argparse,hashlib,json,os,pathlib,re,shutil,subprocess,sys,urllib.request,zipfile
ROOT=pathlib.Path(__file__).resolve().parents[1]
PROFILE='linux-aarch64-python3.12-ubuntu24.04-v1'
def add_component(index,kind,source,manifest):
 group={'task':'tasks','harness':'harnesses'}[kind]
 index[group].append({'source':source,'manifest':manifest})
def extract(wheel,target):
 with zipfile.ZipFile(wheel) as z:
  for i in z.infolist():
   p=pathlib.PurePosixPath(i.filename)
   if p.is_absolute() or '..' in p.parts or ((i.external_attr>>16)&0o170000)==0o120000:raise ValueError('unsafe wheel member')
  z.extractall(target)
def prepare(output,tasks=2,harnesses=3,shared_inputs=False):
 if sys.platform!='linux' or os.uname().machine!='aarch64':raise RuntimeError('Linux aarch64 required')
 if not 1<=tasks<=1000 or not 1<=harnesses<=10:raise ValueError('fixture count out of bounds')
 out=pathlib.Path(output).resolve();out.mkdir(parents=True,exist_ok=True)
 if any(out.iterdir()):raise ValueError('output must be empty')
 wheels=out/'wheels';wheels.mkdir();lock=json.loads((ROOT/'fixtures/wheels.lock.json').read_text())
 for x in lock:
  data=urllib.request.urlopen(x['url'],timeout=60).read()
  if hashlib.sha256(data).hexdigest()!=x['sha256']:raise ValueError('wheel digest mismatch')
  (wheels/x['filename']).write_bytes(data)
 template=out/'python-template';template.mkdir()
 def cp(src):
  dest=template/str(src).lstrip('/');dest.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(src,dest)
 cp('/usr/bin/python3.12');cp('/bin/busybox');(template/'bin/sh').symlink_to('busybox')
 shutil.copytree('/usr/lib/python3.12',template/'usr/lib/python3.12',symlinks=True)
 for lib in re.findall(r'(/[^\s()]+)',subprocess.check_output(['ldd','/usr/bin/python3.12'],text=True)):cp(lib)
 for name in ['proc','sys','dev','tmp','work','opt/task/tests']:(template/name).mkdir(parents=True,exist_ok=True)
 os.chmod(template/'tmp',0o1777);os.chown(template/'work',65534,65534)
 (template/'work/shared.txt').write_text('from-task');os.chown(template/'work/shared.txt',65534,65534)
 index={'source_storage':'hardlinked common fixture inputs (not artifact storage savings)' if shared_inputs else 'copied fixture inputs','compatibility':PROFILE,'tasks':[],'harnesses':[],'wheelhouse':'wheels'}
 for kind,count in [('task',tasks),('harness',harnesses)]:
  for n in range(1,count+1):
   name=f'{kind}-{n:02d}';directory=out/name
   if kind=='task':
    shutil.copytree(template,directory,symlinks=True,copy_function=os.link if shared_inputs else shutil.copy2)
    os.chown(directory/'work',65534,65534)
    (directory/'opt/task/task.py').write_text(f'TASK_ID = {n}\ndef compute(x): return x * 2\n')
    (directory/'opt/task/tests/test_task.py').write_text('import sys, task, pytest, pluggy, packaging, iniconfig, harness_plugin\ndef test_compute():\n assert task.compute(21)==42\n assert sys.version_info[:2]==(3,12)\n assert pytest.__version__=="8.3.5"\n print("PYTHON_VERSION", sys.version)\n print("HARNESS_VERSION", harness_plugin.VERSION)\n for module in (pytest, pluggy, packaging, iniconfig):\n  assert module.__file__.startswith("/opt/harness/site-packages/")\n  print("DEPENDENCY_PATH", module.__name__, module.__file__)\n print("DEPENDENCY_OK", task.TASK_ID)\n')
    (directory/'opt/task/failure_case.py').write_text('def test_expected_failure(): assert False, "intentional failure"\n')
   else:
    site=directory/'opt/harness/site-packages';site.mkdir(parents=True)
    for x in lock:
     if x['name']!='pip':extract(wheels/x['filename'],site)
    (directory/'opt/harness/version').write_text(f'v{n}\n')
    (site/'harness_plugin.py').write_text(f'VERSION="v{n}"\n')
   manifest={'kind':kind,'name':name,'version':'1','compatibility':PROFILE,'entrypoint':['/usr/bin/python3.12','-m','pytest','/opt/task/tests','-q','-s','-p','no:cacheprovider']}
   mf=out/(name+'.json');mf.write_text(json.dumps(manifest,indent=2)+'\n');add_component(index,kind,name,mf.name)
 shutil.rmtree(template)
 (out/'fixture-index.json').write_text(json.dumps(index,indent=2)+'\n');return index
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--output',required=True);p.add_argument('--tasks',type=int,default=2);p.add_argument('--harnesses',type=int,default=3);p.add_argument('--shared-input-files',action='store_true',help='Hardlink common immutable fixture files only; all EROFS component builds still execute independently');a=p.parse_args();print(json.dumps(prepare(a.output,a.tasks,a.harnesses,a.shared_input_files),indent=2))
