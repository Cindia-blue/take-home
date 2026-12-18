# Runta Runtime Composition

## Problem

Runta provides AI agent runtime infrastructure. The goal is to run any compatible harness in a specified task environment.

With 1,000 tasks and 10 harnesses, the system must support 10,000 logical combinations. The problem is not to reduce those combinations, but to avoid preparing a separate runtime environment for every pair.

### Existing Approaches

**Dynamic Loading**

There is no need to build every combination in advance, but each launch may repeat harness loading, file preparation and initialization. Build costs are easier to control; launch costs depend on the loading mechanism and cache policy.

**Full Pre-build**

Build a combined image for every task/harness pair ahead of time. The number of combined images to build and manage is O(MN). Updating one harness affects all related pairs. The amount of data rebuilt depends on image layering and cache reuse.

## Goals

- Reduce repeated builds and repeated preparation at launch time.
- Share identical immutable content.
- Support independent task and harness updates.
- Keep each runtime's writable state isolated.
- Support many logical combinations without materializing every environment in advance.

## Design Alternatives

### 1. Standard OCI Image Layer Composition

Build task and harness content as independent layers, then create an OCI manifest referencing the selected layers.

Independent layer builds scale as O(M+N). The containerd content store can share identical layer blobs by digest.

However, a traditional snapshotter uses an ordered parent/child snapshot chain. The same harness layer over different parent snapshots produces different snapshot chains. If all combinations are unpacked and retained, many combination snapshots may still accumulate.

This reduces duplicate image builds, but does not necessarily eliminate snapshot materialization costs.

### 2. Independent Filesystems with OverlayFS

Prepare task and harness filesystems independently, then use OverlayFS to provide a unified view at launch without copying every file into a new directory.

This can avoid pair-specific builds and advance materialization of combined filesystems, but the independent filesystems still need preparation and possibly unpacking.

### 3. EROFS with OverlayFS

Build task and harness content as independent EROFS artifacts, mount them directly at launch, and compose them with OverlayFS.

EROFS avoids the full file extraction required by traditional tar layers, potentially reducing filesystem preparation work.

This is the selected approach. Its core technical path has passed the initial feasibility investigation.

### 4. VM Snapshot

A VM snapshot can preserve an initialized operating system and some runtime state, reducing repeated boot and initialization work. MicroVMs can also provide a stronger security isolation boundary.

However, VM snapshots include memory, disk, device and operating system state. They cannot be freely combined like filesystem layers, so they are not the primary approach in this project.

## Proposed Design

| Problem | Solution |
| --- | --- |
| Repeated pair-specific builds | Independent Artifact Build |
| Repeated harness preparation at launch | Pre-built EROFS Artifacts |
| Repeated filesystem unpacking | EROFS Direct Mount |
| Many combination snapshots | On-demand OverlayFS Composition |
| Write conflicts over shared content | Private Writable Layers |
| Updates affecting many combinations | Immutable Versioned Artifacts |
| Difficult shared-resource cleanup | Persistent References |
| Cost of implementing a runtime | containerd |

## Key Design Areas

### Efficiency

Separate environment preparation for M×N logical combinations into M+N independent artifact builds. Mount EROFS artifacts directly, compose the filesystem on demand with OverlayFS, and execute the runtime through containerd.

OCI layer deduplication reduces duplicate content storage, but does not necessarily eliminate repeated unpacking or the materialization of combination snapshots.

This design aims to reduce repeated build and launch preparation through EROFS and OverlayFS. Benchmarks determine the actual benefits and applicable conditions.

### Correctness

Runtimes share immutable artifacts but have independent writable filesystems. Each runtime pins the artifact versions selected at launch. Persistent references manage the lifetime of shared resources.

Component updates do not change running instances. Cleanup is allowed only after the relevant resources are confirmed to be no longer in use.

Concurrent isolation, version update and lifecycle tests verify correctness within the stated container security boundaries.


---

## Implemented prototype and measured delivery

The original design notes above have been translated into English with their scope retained. The results below describe the reduced synthetic demonstration, not a proven production speedup.

Independent immutable EROFS components + shared read-only lowers + private OverlayFS state + containerd external rootfs. SQLite protects references and owned lifecycle operations. D2 core independently passed at source696c117; later demo/measurement changes have their own evidence. Trusted single-node ARM64 Linux prototype, not hostile multi-tenant isolation.

## Run the lightweight demo

Requirements: Linux ARM64, Python3.12, root mount permissions, EROFS/OverlayFS, cgroupv2, ext4, erofs-utils1.7.1, containerd2.2.1, runc1.3.4, busybox-static and util-linux. Go1.26.7 is needed to build the small typed exit observer; it may be cross-built on the host and copied into the Linux checkout at .work/runtime-observer. No daemon or custom snapshotter is installed.

```sh
sudo python3 tools/prepare_fixtures.py --output .work/fixtures --tasks 3 --harnesses 2 --shared-input-files
sh runtime_adapter/build.sh
sudo python3 demo/final.py --work-dir .work/fresh-demo --fixtures .work/fixtures --pause-seconds 3
```

Use new empty output directories. Fixture preparation downloads SHA256-locked wheels; launches are offline. Common fixture input files can be hardlinked to reduce test disk usage. This is not artifact deduplication:5 initial EROFS builds really execute and support6 logical pairs. Selected real Python/pytest runs, concurrent copy-up/deletion, H1/H2 version pinning and A-cleanup/B-liveness are exercised. One later harness update adds one build. The script does not claim all logical pairs were tested.

Raw CLI commands, build journals, digests and results are preserved in the demo directory. Fixture setup and observer compilation are outside the timed presentation. --pause-seconds adds disclosed presentation pauses, not benchmark time. The first video is CORE DEMO only; comparative measurements are separately reported.

## CLI

```sh
python3 -m composer --state-dir .state build --source SOURCE --manifest MANIFEST.json
python3 -m composer --state-dir .state verify DIGEST
python3 -m composer --state-dir .state publish --alias harness/main --digest DIGEST --expected-revision 0
sudo python3 -m composer --state-dir .state launch --task TASK_DIGEST --harness harness/main --request-id unique
sudo python3 -m composer --state-dir .state inspect RUNTIME_ID
sudo python3 -m composer --state-dir .state wait RUNTIME_ID
sudo python3 -m composer --state-dir .state stop RUNTIME_ID
sudo python3 -m composer --state-dir .state cleanup RUNTIME_ID
```

run is foreground launch/execute/cleanup convenience. Independent wait/stop/cleanup apply to detached launch. wait/run return actual workload status; control-command success returns0 with outcome JSON. Duplicate requests never start another runtime. Alias changes use expected revisions; running instances remain pinned.

UID/GID65534, zero capabilities, noNewPrivileges, maintained default-deny seccomp,256MiB memory/64PIDs/1CPU and64MiB private tmpfs are applied. Harnesses may only add /opt/harness content under a versioned inventory policy. Python fixture optional SSL/native extensions are incomplete; this is one pinned offline dependency experiment.

Uncertain submission, observation or cleanup retains UNKNOWN references. A normal read-only wait deadline with independently observable identity is retryable. No automatic UNKNOWN recovery or artifact GC exists. CAS bytes, logs and empty administrative namespaces remain after successful cleanup. Fresh state is required; old prototype schemas are not automatically migrated. See docs/D2_CONTRACT.md.

## Verification and deliverables

```sh
python3 -m unittest discover -s tests -v
sudo env COMPOSER_LIVE=1 COMPOSER_FIXTURES="$PWD/.work/fixtures" python3 -m unittest discover -s tests -v
```

Skipped privileged checks are NOT RUN. Source-bound evidence and independent acceptance are recorded under evidence/. The minimal comparison is dynamic loading versus the proposal, with identical payload/limits, local-cache disclosure and startup/build/storage/both-update measurements. The first demo does not imply this benchmark is complete.

See docs/DEMO_WALKTHROUGH.md for recording and docs/EXTENSIONS.md for deferred20×3/four-method/production features. Final submission requires the actual video≤5minutes and memo≤2pages from the original assignment (evidence/requirements/). No push or external publication is performed. Credentials, VM disks and generated filesystem images are excluded.

## Minimal comparative benchmark

After the core demo, keep its store and run:

```sh
sudo python3 benchmarks/light.py prepare --fixtures .work/fixtures --output .work/dynamic-input
sudo python3 benchmarks/light.py run --prepared .work/dynamic-input --demo-result .work/fresh-demo/result.json --output .work/bench-run --samples 3
sudo python3 benchmarks/light.py build-update --fixtures .work/fixtures --output .work/bench-build --samples 3 --discard-built-fixtures
```

Only dynamic loading and the proposal are measured. One warmup per method is excluded, then three serial samples use seeded randomized order and identical direct-init payload/security/resource limits. Startup is request-to-ready, including each path's management/validation/install work; process-start-to-ready and cleanup are separate. Inputs are already local; true page-cache cold is NOT RUN. Build/storage measure published immutable inputs, excluding runtime catalog/private-state overhead, with actual task/harness update branches. Both apparent and allocated bytes are recorded. The explicit discard flag preserves manifests/raw journals, then removes only unlaunched, unreferenced per-sample benchmark fixtures; it is not product artifact GC. Never compare a partial failed run as completed results.

## Measured result (one small VM experiment)

Three effective samples/method after an excluded warmup; local inputs ready, uncontrolled host page cache. No production latency/SLA claim. The dynamic model installs pinned local wheels; it is not evidence of Runta's actual current implementation.

| Method | Request to ready, median (range) | Immutable build/prep | Initial immutable inputs | Task change | Harness change |
|---|---|---|---|---|---|
| Dynamic model |0.482s (0.476-0.484)|0.057s|44.9MiB|0.035s /+37.3MiB|0.11ms /+16B|
| EROFS + OverlayFS |0.456s (0.456-0.472)|0.254s|39.4MiB|0.231s /+37.9MiB|24.18ms /+1.508MiB|

The roughly25ms startup median difference is not compelling evidence of a general advantage. The proposal moves installation earlier but adds hashing, inventory checks and mounts. Conversion and updates cost more; a plugin-only update rewrites an entire EROFS harness artifact. The dynamic storage includes its installer and wheels, so this is not proof of general EROFS deduplication. Both paths already store inputs independently. Build/prep measures immutable-input construction, excluding CLI/catalog and runtime-private overhead.

Raw measurements, warmups, failures, actual OCI/cgroup profiles, cache protocol and construction journals are under evidence/Benchmark/ace62ac. Recompute the descriptive summary with benchmarks/summarize.py. True page-cache cold, production workloads and larger matrices are NOT RUN.

Submission artifacts: output/pdf/technical-memo.pdf (2pages), its editable inputs/render script under docs/, and the immutable first19.7s core video output/demo/v1-63db7b2/live.mp4. A later video may show the completed precomputed measurement table; v1 honestly says benchmark PENDING at its recording time. Independent reports and exact source identities are under evidence/independent.

## Offline Simulator CLI

The reviewed scale and filesystem models are now included in main. They are
analytical tools, not additional runtime benchmarks. Python 3.12's standard
library is sufficient; no root, Linux VM, containerd or state database is used.

```sh
python3 -m composer simulate scale --tasks 1000 --harnesses 10 --repeats 1 10 \
  --profile reference-cost-proxies --output .work/scale.json
python3 -m composer simulate filesystem --base-only --set harness_MB=1000 \
  --set concurrency=100 --output .work/filesystem.json
python3 -m composer simulate scale --list-parameters
python3 -m composer simulate filesystem --list-parameters
python3 -m unittest discover -s simulation -p 'test_*.py' -v
```

Use `--set KEY=JSON`, scale `--cost METHOD.KEY=JSON`, `--config`,
`--measurements`, `--profile`/`--case`, `--json` and `--output` to explore/reproduce
assumptions. Replacing an existing output requires `--force`. Defaults leave
historical model results and real measurement evidence untouched. Reports embed
the effective config and input/model hashes. Scale uses small-VM measured medians
as proxies; all filesystem phase inputs are assumptions. A preverified path is
only a hypothesis, not an implemented relaxation of runtime verification.

See [simulation/README.md](simulation/README.md) for complete examples, formulas,
parameter discovery and improvement workflow. The original runtime/video/memo
acceptance remains bound to its recorded version; it does not certify this later
CLI integration or turn projections into measured performance.

## Latest combined Demo (V3)

[Watch V3: real execution followed by both Simulator CLIs](output/demo/v3-fbde61e/live.mp4)
is69.1seconds, a real live-terminal rendering with English labels and no audio.
It first repeats the real3x2 core, then runs the1000-task/10-harness scale model
and the1000-MB/100-slot filesystem model. Historical3-sample benchmark values
are labeled previously measured; scale extrapolations and every filesystem
phase rate are labeled assumptions. The model stages launch no large workload.
Reused verification remains hypothetical and is not enabled in the runtime.

The script is [demo/combined.py](demo/combined.py); reproduction and recording
instructions are in [docs/DEMO_WALKTHROUGH.md](docs/DEMO_WALKTHROUGH.md).
Source-bound command/resource/model records are under
evidence/CombinedDemo/fbde61e; timestamped video events, hash and frame inspection
are alongside the video. V1/V2 remain unchanged. The earlier V3 attempt88a8417
failed due to a missing default measurement path; its failure and cleaned core
resources are retained, and the successful run explicitly passes --measurements.
V3 was executed and visually checked by the implementation task; no new
independent Reviewer acceptance is claimed for this recording.

## Reproduction Quick Reference

### 1. Real Prototype

Requirements: ARM64 Linux, Python 3.12, EROFS, OverlayFS, containerd and root privileges. See the earlier sections for the complete dependencies. Use new output directories.

    sudo python3 tools/prepare_fixtures.py \
      --output .work/fixtures --tasks 3 --harnesses 2 \
      --shared-input-files

    sh runtime_adapter/build.sh

    sudo python3 demo/final.py \
      --work-dir .work/fresh-demo \
      --fixtures .work/fixtures --pause-seconds 3

### 2. Scale Simulation

No VM, containers or root privileges are required. Only the Python 3.12 standard library is needed.

    python3 -m composer simulate scale \
      --tasks 1000 --harnesses 10 --repeats 1 \
      --profile reference-cost-proxies \
      --output .work/simulation/scale.json

### 3. Filesystem Cost Simulation

    python3 -m composer simulate filesystem \
      --base-only --set harness_MB=1000 \
      --set concurrency=100 \
      --output .work/simulation/filesystem.json

Reusing an output filename requires explicit --force. Historical measurements and model results are not overwritten by default.

## Demos and Deliverables

- Videos: [V2: real prototype and measured results](output/demo/v2-a7828b0/live.mp4); [V3: real prototype and both simulators](output/demo/v3-fbde61e/live.mp4).
- Technical report: [Two-page Technical Memo](output/pdf/technical-memo.pdf).
- Benchmark results: [Measured summary and evidence directory](evidence/Benchmark/ace62ac/summary.json).
- Independent acceptance: [Original minimal delivery acceptance report](evidence/independent/FINAL_ACCEPTANCE.md). This historical PASS does not automatically cover later CLI changes or new videos; their execution evidence is recorded separately.

The real prototype performed 5 initial independent EROFS component builds, supporting 6 logical combinations. A subsequent harness update added 1 build. Representative combinations were executed to verify concurrent isolation, independent updates, version pinning and safe cleanup. This does not mean all 6 combinations were executed.

## Experimental Results

### Real Measurements

Each method has 3 effective samples and 1 excluded warmup. Inputs were prepared locally; the host page cache was uncontrolled, and true cold-cache behavior was not tested. Dynamic is this project's offline installation model, not Runta's production system or a measured standard OCI baseline.

| Metric | Dynamic Loading Model | EROFS |
|---|---:|---:|
| Startup: request to ready | 0.482s | 0.456s |
| Initial build/preparation | 0.057s | 0.254s |
| Initial immutable input storage | 44.9MiB | 39.4MiB |
| Task update | 34.93ms | 231.13ms |
| Harness update (plugin-only) | 0.107ms | 24.18ms |

EROFS reduces runtime dependency preparation but adds build, verification and mount costs. These results do not establish a significant overall performance advantage. Storage accounting excludes the catalog and private runtime state. Dynamic includes the installer and wheels, so the figures do not demonstrate a general deduplication advantage.

### Simulation Results

| Scenario | Main Finding |
|---|---|
| 1,000 Tasks × 10 Harnesses | 1,010 independent components support 10,000 logical combinations; this is not measured runtime capacity |
| 10,000 simulated starts | Under the reference cost assumptions, EROFS reduces aggregate modeled cost by approximately 1.1% relative to the dynamic model |
| 1GB harness, 1,000 simulated starts | Repeated full verification can offset the benefit of avoiding materialization |
| Hypothetical verification reuse | EROFS costs can approach shared pre-unpacked and lazy pathways |

Simulation results are conditional cost projections, not large-scale measurements. Verification reuse is not implemented. All filesystem phase parameters are assumptions; some baseline preparation and update CPU costs are unmodeled. Serial budgets are not observed wall times or throughput.

## Main Trade-offs

| Benefit | Cost |
|---|---|
| M+N independent component builds | Component compatibility constraints |
| Direct EROFS mounting without full unpacking | Image build and mount costs |
| Shared immutable filesystems | Reference and lifecycle management |
| Independent version updates and pinning | Multi-version storage costs |
| Integrity verification | Repeated hashing and inventory scans |

Standard OCI also supports shared layers and reusable snapshots. EROFS may not be preferable for small components, frequent updates or efficient existing caches. A real comparison with standard OCI has not been completed.

## Open Questions

- **Safe verification reuse:** How should integrity goals be defined, and how can reuse evidence be bound to trusted immutable content, the current policy and the actual mounted object?
- **Standard OCI comparison:** Under equal workloads, cache conditions and integrity goals, does the approach still offer an advantage over the standard OverlayFS snapshotter?
- **Scaling bottlenecks:** Which limit is reached first: verification bandwidth, mount count, storage, memory or metadata coordination?
- **Choosing an approach:** At what component sizes, launch frequencies and update rates is EROFS worth adopting?

The prototype establishes technical feasibility. Measurements and simulations identify trade-offs and optimization opportunities; they do not prove that EROFS is faster in every scenario.


## Terminal Demo with English Subtitles (V4)

[Watch V4 (2 min 27 sec)](output/demo/v4-terminal-en/live.mp4) · [English SRT](output/demo/v4-terminal-en/captions.en.srt) · [Replay provenance](output/demo/v4-terminal-en/provenance.json)

V4 presents the recorded V3 commands and original outputs with animated terminal input, staged output and burned-in English subtitles. It is visibly labeled **recorded command replay**. The root prompt reflects the original privileged execution context. Typing and reading pauses are presentation edits; it performs no new runtime execution or benchmark. V1–V3 remain available.

To render the presentation again (presentation dependencies listed in `docs/presentation-requirements.txt`):

```bash
python3 demo/terminal_replay.py --output .work/terminal-replay
```
