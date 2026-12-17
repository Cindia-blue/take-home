#!/usr/bin/env python3
"""Small-sample descriptive results, never p95 or a production speed claim."""
import argparse,json,pathlib,statistics
p=argparse.ArgumentParser();p.add_argument('--run',required=True);p.add_argument('--build',required=True);p.add_argument('--output',required=True);a=p.parse_args();runs=json.loads(pathlib.Path(a.run).read_text());builds=json.loads(pathlib.Path(a.build).read_text())
def stat(rows,key):
 values=[x[key] for x in rows];return {'n':len(values),'median':statistics.median(values),'min':min(values),'max':max(values)}
result={'condition':runs['condition'],'units':{'time':'seconds','storage':'bytes'},'methods':{},'limitations':runs['limitations']+builds['limitations']+['three samples are descriptive, not p95/SLA or statistical significance','update fixtures change task content or harness plugin/version; dependency wheel versions stay pinned','build/storage scopes immutable inputs; runtime catalog and private state are excluded']}
profiles={x['profile_sha256'] for x in runs['samples']};assert len(profiles)==1
result['actual_profile_sha256']=next(iter(profiles))
for method in ['dynamic','proposed']:
 rows=[x for x in runs['samples'] if x['method']==method and not x['warmup']];assert len(rows)==3 and all(x['actual_exit']==0 for x in rows)
 data={key:stat(rows,key) for key in ['ready_seconds','management_seconds','process_start_to_ready_seconds','completion_seconds','cleanup_seconds']};data['updates']={}
 for phase in ['initial','task-change','harness-change']:
  group=[x for x in builds['samples'] if x['method']==method and x['phase']==phase];assert len(group)==3
  data['updates'][phase]={k:stat(group,k) for k in ['seconds','additional_bytes','retained_bytes_after','allocated_bytes_after']}
 result['methods'][method]=data
result['summary']={m:{'ready_median_seconds':x['ready_seconds']['median'],'initial_build_median_seconds':x['updates']['initial']['seconds']['median'],'initial_immutable_input_MiB':x['updates']['initial']['retained_bytes_after']['median']/1048576,'task_update_seconds':x['updates']['task-change']['seconds']['median'],'harness_update_seconds':x['updates']['harness-change']['seconds']['median']} for m,x in result['methods'].items()}
path=pathlib.Path(a.output);path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result['summary'],indent=2))
