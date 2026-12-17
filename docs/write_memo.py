#!/usr/bin/env python3
"""Render an evidence-fed, two-page memo. Missing measurements remain NOT RUN."""
import argparse,json,pathlib,html
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle,PageBreak
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors
from pypdf import PdfReader
p=argparse.ArgumentParser();p.add_argument('--data',required=True);p.add_argument('--output',required=True);a=p.parse_args();data=json.loads(pathlib.Path(a.data).read_text());out=pathlib.Path(a.output);out.parent.mkdir(parents=True,exist_ok=True)
styles=getSampleStyleSheet();styles['BodyText'].fontSize=9;styles['BodyText'].leading=12;styles['Heading2'].fontSize=11;styles['Heading2'].spaceBefore=9
story=[]
def text(s):story.append(Paragraph(html.escape(str(s)),styles['BodyText']));story.append(Spacer(1,5))
def heading(s):story.append(Paragraph(s,styles['Heading2']))
def value(k):return data.get(k,'NOT RUN')
story.append(Paragraph('Runtime image composition: build components, not pairs',styles['Title']))
text('Single-node Linux prototype | Evidence date: '+str(value('date')))
heading('Design and reason')
text('Build each task and harness once as an immutable EROFS artifact. Address artifacts by SHA-256. At launch, mount the selected task and harness read-only, compose them with OverlayFS, and give each runtime a private writable layer. Run the composed root through containerd. This moves dependency installation out of sandbox startup without building every task-harness pair.')
text('A CLI owns each operation. SQLite stores artifact references before external side effects. Short cross-process locks protect catalog changes; mounts and runtime waits happen outside those locks. Shared artifact bytes are immutable. Version selection uses digests, so publishing a new harness cannot change an existing runtime.')
heading('What runs, and what is synthetic')
text(value('implementation_evidence'))
text('The Linux mounts, EROFS files, OverlayFS roots, containerd tasks, persistent references and dependency-bearing Python workload are real. Tasks and harnesses are synthetic fixtures, not customer images or real AI agents. Matching a declared compatibility profile does not prove arbitrary ABI or dependency compatibility.')
heading('Alternatives and costs')
text('Our dynamic baseline stages locked wheels and installs them at launch; it models one loader, not an observed production implementation. Full pair pre-build moves work earlier but repeats pair builds and update fan-out. Standard OCI composition already shares layers and is the strongest simpler baseline; it must be measured rather than dismissed. VM snapshots can reduce ready-state startup but add kernel/state versioning and broader snapshot lifecycle costs. This prototype does not build a custom snapshotter or replace containerd.')
heading('Measurement contract')
text(value('methodology'))
text('Startup means request-to-ready, including input validation. These samples are not p95 or ML inference performance. Full pair pre-build and standard OCI remain conceptual alternatives; their measurements are deferred.')
text('Numbers below are actual samples only when supplied by the benchmark evidence. NOT RUN means no measurement. Build and update include the stated preparation work; storage accounting must distinguish logical bytes from physically shared bytes. Tiny synthetic fixtures do not predict production model-loading latency.')
story.append(PageBreak())
story.append(Paragraph('Results, limits and next steps',styles['Title']))
heading('Measured comparison: two methods only')
rows=[['Method','Startup','Build','Storage','Task update','Harness update']]
for key,label in [('proposed','EROFS + Overlay'),('dynamic','Dynamic loading')]:
 d=data.get('measurements',{}).get(key,{})
 rows.append([label]+[str(d.get(k,'NOT RUN')) for k in ['startup','build','storage','task_update','harness_update']])
table=Table([[Paragraph(html.escape(x),styles['BodyText']) for x in row] for row in rows],colWidths=[92,73,73,73,73,73]);table.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e9eef4')),('GRID',(0,0),(-1,-1),.4,colors.lightgrey),('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),5),('RIGHTPADDING',(0,0),(-1,-1),5)]));story.append(table);story.append(Spacer(1,7))
text(value('result_interpretation'))
heading('Scaling to 1,000 tasks x 10 harnesses')
text('There are 10,000 logical pairs but 1,010 independent component builds. At the measured roughly 38 MiB per task, 1,000 task artifacts alone need about 37 GiB; this whole-artifact format does not deduplicate a common task userspace. This is build-count arithmetic, not a measured 10,000-runtime capacity claim. One task update rebuilds one task component; one harness update rebuilds one harness component. Compatibility may still require pair-level checks. Active runtimes still need private writable state, mounts, containerd metadata and memory. Lower-layer reuse reduces repeated bytes, not those per-runtime costs.')
text('The prototype hashes artifacts and scans mounted inventories at launch; at high launch rates, that validation bandwidth can dominate before the catalog lock. Large artifacts also stress transfer and local cache capacity. Those scale effects are not measured here. With many active runtimes, mount/loop-device pressure, metadata serialization and memory can fail first. EROFS generation itself also costs time. Measure on representative artifacts before choosing cache sizes or node density.')
heading('Correctness and recovery boundary')
text(value('correctness_evidence'))
text('Cleanup releases references only after confirmed exit and normal unmount. Uncertain observation or cleanup enters UNKNOWN and retains ownership. There is no automatic artifact GC. Private filesystems and restricted OCI settings are not proof of hostile multi-tenant isolation; production needs a separate security review and possibly stronger VM isolation.')
heading('Migration and deliberate omissions')
text('Migration requires reproducible component packaging, a compatibility contract, content-store population and benchmark integration. Existing pair-image consumers need a new launch path. We deferred scheduling, a daemon, distributed control, a custom snapshotter, automatic GC and production hardening. The next decision is whether measured startup and update savings justify this extra lifecycle machinery over standard OCI.')
text('Evidence: '+str(value('evidence_paths')))
SimpleDocTemplate(str(out),pagesize=(612,792),rightMargin=43,leftMargin=43,topMargin=35,bottomMargin=35).build(story)
pages=len(PdfReader(str(out)).pages)
if pages!=2:out.unlink();raise SystemExit(f'Expected exactly two pages, got {pages}; shorten supplied evidence text')
print(json.dumps({'output':str(out),'pages':pages}))
