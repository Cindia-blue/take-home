# First lightweight demonstration

Prepare3 task/2 harness fixture roots outside recording with tools/prepare_fixtures.py --tasks3 --harnesses2 --shared-input-files (use normal separate argument tokens). Shared input hardlinks only reduce test setup disk; every EROFS component is actually built independently.

Build the ARM64 runtime observer using sh runtime_adapter/build.sh and copy it into the target checkout .work/runtime-observer. On dedicated Linux run:

```sh
sudo python3 demo/final.py --work-dir .work/fresh-demo --fixtures .work/fixtures --pause-seconds 3
```

The script performs5 real initial builds, represents6 logical combinations (not6 full compatibility claims), runs real pinned Python/pytest dependencies, overlaps A/B copy-up and deletion of the same lower pathname, cleans A while B continues, publishes a same-name harness v2 and verifies B remains on v1, then cleans B. It counts actual mkfs journals:5 initial,6 including the update. Raw CLI commands/results and artifact identities remain in result.json and commands.json.

First video is a CORE DEMO, not a claim comparative benchmark is complete. An optional --benchmark-results path displays precomputed minimum dynamic/proposed measurements once accepted. All final deliverables still require that measurement and a two-page memo.

Record actual live terminal output with demo/record.py. Presentation dependencies are optional docs/presentation-requirements.txt; imageio-ffmpeg supplies an ARM64 encoder without altering system configuration. Output is a rendered live terminal stream, not a fabricated transcript. Store timestamped output/exit/source identity and video SHA. Recording must be under300seconds.
