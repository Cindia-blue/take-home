#!/usr/bin/env python3
"""D1 runnable subset of the final six-scenario demo; not a completed final demo."""
import argparse,json,pathlib,sys,time,subprocess
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
from composer.artifacts import build
from composer.catalog import Catalog
from composer.runtime import Runner

def main():
 p=argparse.ArgumentParser();p.add_argument('--work-dir',default='.work/demo');p.add_argument('--tasks',type=int,default=2);p.add_argument('--harnesses',type=int,default=3);p.add_argument('--reuse-fixtures',action='store_true');a=p.parse_args()
 work=pathlib.Path(a.work_dir).resolve();work.mkdir(parents=True,exist_ok=True);fixtures=work/'fixtures';start=time.monotonic()
 if not a.reuse_fixtures:subprocess.run([sys.executable,str(ROOT/'tools/prepare_fixtures.py'),'--output',str(fixtures),'--tasks',str(a.tasks),'--harnesses',str(a.harnesses)],check=True)
 index=json.loads((fixtures/'fixture-index.json').read_text());state=work/'state';cat=Catalog(state);groups={};builds=[]
 for kind in ['tasks','harnesses']:
  groups[kind]=[]
  for f in index[kind]:
   t=time.monotonic();m=build(fixtures/f['source'],fixtures/f['manifest'],state);cat.register(m);groups[kind].append(m);builds.append({'kind':m['kind'],'digest':m['digest'],'seconds':time.monotonic()-t});print('COMPONENT_BUILT',m['kind'],m['name'],m['digest'],flush=True)
 combinations=len(groups['tasks'])*len(groups['harnesses']);print('INDEPENDENT_BUILDS',len(builds),'LOGICAL_COMBINATIONS',combinations,flush=True)
 result=Runner(state).run(groups['tasks'][0]['digest'],groups['harnesses'][0]['digest'],'demo-'+str(time.time_ns()))
 print(result.get('stdout',''));assert result['state']=='CLEANED' and result['exit_code']==0
 report={'stage':'D1 subset','builds':builds,'logical_combinations':combinations,'selected_run':result,'groups':groups,'state_dir':str(state),'fixture_dir':str(fixtures),'elapsed_seconds':time.monotonic()-start,'final_demo_scenarios':{'1':'subset count demonstrated','2':'selected dependency-bearing run','3':'NOT RUN by this D1 demo','4':'NOT RUN','5':'successful single-runtime cleanup only','6':'NOT RUN; early baseline smokes separate'}}
 (work/'demo-result.json').write_text(json.dumps(report,indent=2)+'\n');print('DEMO_RESULT',work/'demo-result.json');return 0
if __name__=='__main__':raise SystemExit(main())
