import argparse,json,pathlib,sys
from . import artifacts
from .catalog import Catalog
from .runtime import Runner

def main():
 p=argparse.ArgumentParser(description='Single-node immutable image composition prototype (D1 slice)');p.add_argument('--state-dir',default='.state')
 sub=p.add_subparsers(dest='action',required=True)
 b=sub.add_parser('build');b.add_argument('--source',required=True);b.add_argument('--manifest',required=True)
 v=sub.add_parser('verify');v.add_argument('digest')
 u=sub.add_parser('publish');u.add_argument('--alias',required=True);u.add_argument('--digest',required=True);u.add_argument('--expected-revision',type=int,required=True)
 sub.add_parser('aliases')
 r=sub.add_parser('run',aliases=['launch']);r.add_argument('--task',required=True);r.add_argument('--harness',required=True);r.add_argument('--request-id',required=True);r.add_argument('--timeout',type=float,default=30);r.add_argument('--fault',choices=['after-reserve'],help='explicit test-only failure injection');r.add_argument('argv',nargs=argparse.REMAINDER)
 for action in ['wait','stop','cleanup','reconcile']:
  q=sub.add_parser(action);q.add_argument('id');q.add_argument('--timeout',type=float,default=30)
 i=sub.add_parser('inspect');i.add_argument('id',nargs='?')
 from simulation.cli import add_commands
 add_commands(sub.add_parser('simulate',help='Offline scale/filesystem models; no root, VM or state required'))
 a=p.parse_args()
 try:
  if a.action=='simulate':
   from simulation.cli import run
   return run(a)
  if a.action=='build':
   result=artifacts.build(a.source,a.manifest,a.state_dir);Catalog(a.state_dir).register(result)
  elif a.action=='verify':result=artifacts.verify(a.digest,a.state_dir)
  elif a.action=='publish':
   metadata=artifacts.verify(a.digest,a.state_dir);catalog=Catalog(a.state_dir);catalog.match(metadata);result=catalog.publish_alias(a.alias,a.digest,a.expected_revision)
  elif a.action=='aliases':result=Catalog(a.state_dir).alias_rows()
  elif a.action=='inspect':result=Runner(a.state_dir).inspect(a.id)
  elif a.action in ['wait','stop','cleanup','reconcile']:result=Runner(a.state_dir).lifecycle(a.id,a.action,a.timeout)
  else:
   argv=a.argv[1:] if a.argv[:1]==['--'] else a.argv
   result=Runner(a.state_dir).run(a.task,a.harness,a.request_id,argv or None,a.timeout,a.fault,detach=a.action=='launch')
  print(json.dumps(result,sort_keys=True));return (result.get('exit_code') or 0) if a.action in ('run','wait') and isinstance(result,dict) else 0
 except Exception as e:print(json.dumps({'error':str(e),'type':type(e).__name__}),file=sys.stderr);return 75
if __name__=='__main__':sys.exit(main())
