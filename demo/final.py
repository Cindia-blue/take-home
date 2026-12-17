#!/usr/bin/env python3
"""Five-minute correctness demonstration. Benchmark results are precomputed, never inferred."""
import argparse,json,pathlib,sys,subprocess,time,shutil,hashlib
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from composer.artifacts import build,verify
from composer.catalog import Catalog

def main():
 p=argparse.ArgumentParser();p.add_argument('--work-dir',required=True);p.add_argument('--fixtures',required=True,help='Prepared locked offline fixtures:3 tasks,2 harnesses');p.add_argument('--benchmark-results');p.add_argument('--pause-seconds',type=float,default=0);a=p.parse_args();assert 0<=a.pause_seconds<=5
 w=pathlib.Path(a.work_dir).resolve();w.mkdir(parents=True,exist_ok=False);f=pathlib.Path(a.fixtures).resolve();state=w/'state';cat=Catalog(state);start=time.monotonic();commands=[];milestones=[]
 def mark(name):
  elapsed=time.monotonic()-start;milestones.append({'scenario':name,'elapsed_seconds':elapsed});print(f'{name}: PASS ({elapsed:.2f}s cumulative)',flush=True);time.sleep(a.pause_seconds)
 def cli(*args):
  argv=[sys.executable,'-m','composer','--state-dir',str(state),*map(str,args)];t=time.monotonic();r=subprocess.run(argv,cwd=ROOT,text=True,capture_output=True);commands.append(dict(argv=argv,exit_code=r.returncode,stdout=r.stdout,stderr=r.stderr,seconds=time.monotonic()-t));(w/'commands.json').write_text(json.dumps(commands,indent=2));assert r.returncode==0,r.stderr;return json.loads(r.stdout)
 index=json.loads((f/'fixture-index.json').read_text());assert len(index['tasks'])==3 and len(index['harnesses'])==2
 groups={}
 def actual_builds():
  return sum(json.loads(path.read_text())['argv'][0]=='mkfs.erofs' for path in state.glob('build-event-*.json'))
 for kind in ['tasks','harnesses']:
  groups[kind]=[]
  for x in index[kind]:
   built=cli('build','--source',f/x['source'],'--manifest',f/x['manifest']);groups[kind].append(built);count=sum(map(len,groups.values()));print(f"BUILD {count}/5 {built['name']} {built['digest'][:12]} {commands[-1]['seconds']:.3f}s",flush=True)
 assert actual_builds()==5
 mark('1 Independent build: 5 builds / 6 logical pairs, not 6 executed')
 task=groups['tasks'][0]['digest'];h=groups['harnesses'][0]['digest'];initial=cat.publish_alias('harness/demo',h,expected_revision=0);selected=cli('run','--task',task,'--harness',h,'--request-id','selected');assert selected['exit_code']==0;assert actual_builds()==5;print(selected.get('stdout',''),flush=True);mark('2 On-demand dependency-bearing containerd run')
 def launch(label,hold):
  code=f'''from pathlib import Path
import time,harness_plugin
p=Path('/work/shared.txt');assert p.read_text()=='from-task';p.write_text('{label}')
Path('/work/version').write_text(harness_plugin.VERSION)
for _ in range({900 if hold else 20}):
 assert p.read_text()=='{label}'
 if Path('/work/release').exists(): break
 time.sleep(.1)
else:
 {'raise RuntimeError("release timeout")' if hold else 'pass'}
p.unlink()
Path('/work/version-after').write_text(harness_plugin.VERSION)
Path('/work/done').write_text('ok')
'''
  return cli('launch','--task',task,'--harness','harness/demo','--request-id',label,'--','/usr/bin/python3.12','-c',code)
 b=launch('B',True);ar=launch('A',False);pinned_B=cat.inspect(b['id'])[0];pinned_A=cat.inspect(ar['id'])[0];assert json.loads(pinned_A['resources'])['lowers']==json.loads(pinned_B['resources'])['lowers']
 def root(id):return pathlib.Path(json.loads(cat.inspect(id)[0]['resources'])['base'])/'root'
 br=root(b['id']);aa=root(ar['id']);deadline=time.monotonic()+10
 def mount_ids():
  wanted=json.loads(cat.inspect(b['id'])[0]['resources'])['lowers'];lines=pathlib.Path('/proc/self/mountinfo').read_text().splitlines()
  return {kind:next(x.split()[0] for x in lines if x.split()[4]==target) for kind,target in wanted.items()}
 initial_mount_ids=mount_ids()
 old_file=br/'opt/harness/site-packages/harness_plugin.py';old_bytes=old_file.read_bytes()
 assert old_bytes==(f/index['harnesses'][0]['source']/'opt/harness/site-packages/harness_plugin.py').read_bytes()
 while not (br/'work/version').exists() or not (aa/'work/version').exists():
  assert time.monotonic()<deadline;time.sleep(.02)
 assert (br/'work/shared.txt').read_text()=='B' and (aa/'work/shared.txt').read_text()=='A'
 mark('3 Concurrent same-path filesystem isolation');lowers=cat.lower_rows();assert all(x['state']=='READY' for x in lowers if x['digest'] in (task,h))
 cli('wait',ar['id']);cli('cleanup',ar['id']);assert cli('inspect',b['id'])[0]['observed_task']=='RUNNING';assert (br/'work/shared.txt').read_text()=='B'
 actual_A=cat.inspect(ar['id'])[0];actual_B=cat.inspect(b['id'])[0];assert actual_A['state']=='CLEANED' and not actual_A['refs'];assert actual_B['state']=='RUNNING' and len(actual_B['refs'])==2;assert mount_ids()==initial_mount_ids
 print('REFS A='+str(len(actual_A['refs']))+' B='+str(len(actual_B['refs']))+'; identical lower mounts remain protected',flush=True);mark('5 A cleaned while B continues running')
 # Same harness identity, new immutable version; sources of existing artifacts untouched.
 src=w/'updated-harness';shutil.copytree(f/index['harnesses'][0]['source'],src);(src/'opt/harness/site-packages/harness_plugin.py').write_text("VERSION='v2-update'\n")
 m=json.loads((f/index['harnesses'][0]['manifest']).read_text());m['version']='2';mf=w/'updated.json';mf.write_text(json.dumps(m));updated=cli('build','--source',src,'--manifest',mf)
 # Alias publication API is revision-checked; running runtime keeps its pinned digest.
 revision=initial['revision'];published=cat.publish_alias('harness/demo',updated['digest'],expected_revision=revision)
 new=cli('run','--task',task,'--harness','harness/demo','--request-id','updated','--','/usr/bin/python3.12','-c','import harness_plugin;from pathlib import Path;assert Path("/work/shared.txt").read_text()=="from-task";print(harness_plugin.VERSION);import hashlib;print(hashlib.sha256(Path(harness_plugin.__file__).read_bytes()).hexdigest())');new_lines=new['stdout'].strip().splitlines();assert new_lines[0]=='v2-update';assert new_lines[1]==hashlib.sha256((src/'opt/harness/site-packages/harness_plugin.py').read_bytes()).hexdigest();assert old_file.read_bytes()==old_bytes;assert mount_ids()==initial_mount_ids;updated_selection=json.loads(cat.inspect(new['id'])[0]['resources'])['selection'];assert updated_selection['harness']['digest']==updated['digest'];assert (br/'work/version').read_text()=='v1';assert h in cat.inspect(b['id'])[0]['refs'] and updated['digest'] not in cat.inspect(b['id'])[0]['refs']
 (br/'work/release').write_text('go');cli('wait',b['id']);assert (br/'work/version-after').read_text()=='v1';cli('cleanup',b['id'])
 for t in groups['tasks']+groups['harnesses']:verify(t['digest'],state)
 assert actual_builds()==6
 print('H1',h[:16],'-> H2',updated['digest'][:16],'; old runtime saw v1; new runtime saw v2-update',flush=True);mark('4 Independent harness update; old runtime pinned; tasks unchanged')
 results={'milestones':milestones,'physical_H1_sha_after_publish':hashlib.sha256(old_bytes).hexdigest(),'physical_H2_sha_observed_by_new_runtime':new_lines[1],'shared_mount_ids_before_and_after_A_cleanup':initial_mount_ids,'actual_refs_after_A_cleanup':{'A':len(actual_A['refs']),'B':len(actual_B['refs'])},'pinned_B':pinned_B,'updated_selection':updated_selection,'mkfs_erofs_invocations':actual_builds(),'initial_builds':5,'logical_combinations':6,'update_builds':1,'initial_selected':selected,'concurrent_runtimes':[ar,b],'shared_lowers':lowers,'published':published,'updated':new,'task_digests_unchanged':True,'seconds':time.monotonic()-start,'benchmark':'NOT PROVIDED'}
 if a.benchmark_results:
  results['benchmark']=json.loads(pathlib.Path(a.benchmark_results).read_text())
  print('6 Measured comparison: 3 samples/method, local inputs ready, true cold NOT RUN',flush=True)
  for method,metrics in results['benchmark']['summary'].items():
   print(f"{method}: ready {metrics['ready_median_seconds']:.3f}s | build {metrics['initial_build_median_seconds']:.3f}s | inputs {metrics['initial_immutable_input_MiB']:.1f}MiB | task update {metrics['task_update_seconds']:.3f}s | harness update {metrics['harness_update_seconds']:.5f}s",flush=True)
  print('Tiny samples: no compelling startup win; EROFS build/update costs are higher. Raw:',a.benchmark_results,flush=True)
  time.sleep(max(3,a.pause_seconds))
 results['seconds']=time.monotonic()-start
 (w/'result.json').write_text(json.dumps(results,indent=2));print('CORE DEMO PASS',results['seconds'],'seconds; comparative benchmark',('LOADED' if a.benchmark_results else 'PENDING'),flush=True);assert results['seconds']<300
if __name__=='__main__':main()
