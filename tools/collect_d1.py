#!/usr/bin/env python3
"""Collect small JSON evidence only, not blobs/wheels/SQLite files or credentials."""
import argparse,json,pathlib,sqlite3,shutil
p=argparse.ArgumentParser();p.add_argument('--demo',required=True);p.add_argument('--live',required=True);p.add_argument('--output',required=True);a=p.parse_args();out=pathlib.Path(a.output);out.mkdir(parents=True,exist_ok=True)
demo=pathlib.Path(a.demo);shutil.copy2(demo/'demo-result.json',out/'demo-result.json')
for label,state in [('demo',demo/'state'),('live',pathlib.Path(a.live))]:
 db=sqlite3.connect(f'file:{state}/catalog.db?mode=ro',uri=True);db.row_factory=sqlite3.Row
 data={t:[dict(x) for x in db.execute('SELECT * FROM '+t)] for t in ['artifacts','runtimes','refs']};db.close();(out/(label+'-catalog.json')).write_text(json.dumps(data,indent=2)+'\n')
 for f in state.glob('build-event-*.json'):shutil.copy2(f,out/(label+'-'+f.name))
 for f in (state/'runtimes').glob('*/*.json'):
  dest=out/label/f.parent.name;dest.mkdir(parents=True,exist_ok=True);shutil.copy2(f,dest/f.name)
print('Collected D1 JSON evidence')
