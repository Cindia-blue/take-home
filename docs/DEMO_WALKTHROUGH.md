# Five-minute demonstration (target, not yet completed)

0:00–0:45 show frozen inputs and independently build20 tasks plus3 harnesses; reuse only disclosed prepared inputs. Count23 actual component builds and60 logical pairs, not60 validated application combinations.
0:45–1:45 launch selected Python/pytest combinations through containerd with no pair builds or installs; show package paths, digest identities and actual exit.
1:45–2:45 run A/B simultaneously with same layers and different writes. Publish H2, demonstrate existing H1 runtime unchanged.
2:45–3:30 clean A while B heartbeat and reads continue; inspect persistent references and retained blobs.
3:30–4:30 show actual four-method benchmark samples/caches/failures; do not assume a win.
4:30–5:00 limitations: trusted single-node scope, UNKNOWN retained, no automatic GC or production isolation claim.

D1 subset only: two task roots/three dependency-bearing harness roots, selected passing and intentionally failing runs, digest/compatibility rejection and safe cleanup. Later stages remain NOT RUN until review approval.

Fixture preparation on Linux ARM64: `sudo python3 tools/prepare_fixtures.py --output .work/fixtures --tasks 2 --harnesses 3`. Output must be empty. Index paths are relative to output; rootfs execution uses `PYTHONPATH=/opt/harness/site-packages:/opt/task`. Failure: override pytest target to `/opt/task/failure_case.py`.

Final demo: `sudo python3 demo/demo.py --work-dir .work/fresh-demo`.
It builds 20 tasks and 3 initial harnesses (23 builds / 60 logical pairs),
runs real pytest dependencies, overlaps A/B private writes and deletions,
cleans A while B remains live, publishes harness v4 (one additional update
build) and launches it while B continues on v1. Initial builds: 23; including
update: 24. Task artifact digests are reverified afterward. Comparative
results are precomputed separately; this demo does not invent timings.
