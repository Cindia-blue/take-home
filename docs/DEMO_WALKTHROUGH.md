# First lightweight demonstration

Prepare3 task/2 harness fixture roots outside recording with tools/prepare_fixtures.py --tasks3 --harnesses2 --shared-input-files (use normal separate argument tokens). Shared input hardlinks only reduce test setup disk; every EROFS component is actually built independently.

Build the ARM64 runtime observer using sh runtime_adapter/build.sh and copy it into the target checkout .work/runtime-observer. On dedicated Linux run:

```sh
sudo python3 demo/final.py --work-dir .work/fresh-demo --fixtures .work/fixtures --pause-seconds 3
```

The script performs5 real initial builds, represents6 logical combinations (not6 full compatibility claims), runs real pinned Python/pytest dependencies, overlaps A/B copy-up and deletion of the same lower pathname, cleans A while B continues, publishes a same-name harness v2 and verifies B remains on v1, then cleans B. It counts actual mkfs journals:5 initial,6 including the update. Raw CLI commands/results and artifact identities remain in result.json and commands.json.

First video is a CORE DEMO, not a claim comparative benchmark is complete. An optional --benchmark-results path displays precomputed minimum dynamic/proposed measurements once accepted. All final deliverables still require that measurement and a two-page memo.

Record actual live terminal output with demo/record.py. Presentation dependencies are optional docs/presentation-requirements.txt; imageio-ffmpeg supplies an ARM64 encoder without altering system configuration. Output is a rendered live terminal stream, not a fabricated transcript. Store timestamped output/exit/source identity and video SHA. Recording must be under300seconds.

## Combined real execution and Simulator CLI (V3)

Preserve V1/V2; use a new checkout/run/output directory for every recording.
On the prepared dedicated Linux VM, with the observer built and offline fixtures:

```sh
sudo python3 -u demo/combined.py --work-dir .work/new-combined-demo \
  --fixtures .work/fixtures \
  --benchmark-results evidence/Benchmark/ace62ac/summary.json
```

It first executes the original real 3x2 core and displays the historical measured
table (explicitly not rerun). It then executes `composer simulate scale` for
1000 tasks x10 harnesses, one start per pair, and `composer simulate filesystem`
for a 1000-MB harness,100 modeled concurrent slots,10 starts per slot. These
commands allocate no large workload or artifact. Measured small-VM input proxies
and all assumed phase rates/cache behavior are labeled separately. Reused
verification remains hypothetical; the runtime is unchanged.

Default8-second reading pauses plus the core's2-second pauses are presentation
time, not samples. The target is under2minutes and hard budget under5minutes.
Use direct streaming SSH as the command passed to `demo/record.py`; do not wrap
it in a buffered remote helper. Record to a new output/demo/v3-SOURCE directory.
Keep commands.json, result.json, generated model reports, source manifests,
actual core resource/configuration records and video hashes. The live text is
English, with no audio; a script/encoder success is not independent review of
all visible claims. Check video frames and duration after recording.
