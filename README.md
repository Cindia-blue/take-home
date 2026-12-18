# Runta Runtime Composition

## 1. Problem Background

Runta provides AI agent runtime infrastructure. The goal is to run any compatible harness in a specified task environment.

With M tasks and N harnesses, the system must support M×N logical combinations. For example, 1,000 tasks and 10 harnesses correspond to 10,000 runtime environments.

There are two main existing approaches:

- **Dynamic Loading:** Load the harness, install dependencies and prepare the environment at startup, potentially repeating work.
- **Full Pre-build:** Build an image for every combination in advance, reducing startup preparation but increasing build, storage and version maintenance costs.

The core problem is not to reduce logical combinations, but to avoid repeatedly building, storing and preparing an environment for each pair.

## 2. Design Goals and Cost Model

### Design Goals

- Reduce build scale from O(MN) naive pair-specific pre-builds to O(M+N) independent components.
- Reduce repeated installation, unpacking and filesystem materialization at launch.
- Support independent task and harness updates.
- Share immutable content while isolating runtime writable state.
- Preserve version pinning and safe shared-resource cleanup.

### Cost Model

Evaluate the approaches along four dimensions:

| Cost Dimension | Main Considerations |
| --- | --- |
| Startup | Loading, unpacking, dependency installation, verification, mounting and time to readiness |
| Build | Number of builds, image generation time, CPU and I/O consumption |
| Operations | Component updates, version management, resource references, cleanup and failure handling |
| Storage | Image artifacts, repeated materialization, retained versions and private runtime state |

Aggregate time cost can be simplified as:

$$
C_{total} = C_{build} + R \times C_{startup}
+ U_t \times C_{task-update}
+ U_h \times C_{harness-update}
$$

Where:

- R: total number of starts.
- U_t: number of task updates.
- U_h: number of harness updates.

This model examines the relationship between build, startup and update costs. Storage capacity, resource consumption and operational complexity are evaluated separately, rather than added directly to time.

The goal is to reduce overall lifecycle cost while preserving correctness, rather than optimizing startup speed alone.

## 3. Alternatives and Main Trade-offs

| Approach | Build Scale | Startup Cost | Storage Characteristics | Update and Operational Costs |
| --- | --- | --- | --- | --- |
| Dynamic loading | O(M+N) | May repeat loading and installation | Independent inputs, prepared on demand | Simple updates |
| Full pre-build | O(MN) combined artifacts | Preparation completed in advance | May retain many combined images | Updates affect related combinations |
| Standard OCI layering | O(M+N) independent layers | Initial unpacking, then snapshot reuse | Content deduplication, but combination snapshots may remain | Reuses mature image management |
| Independent filesystems + OverlayFS | O(M+N) | On-demand composition | Shared independent filesystems | Unpacking, mount and reference management |
| EROFS + OverlayFS | O(M+N) | Direct mounting without full unpacking | Shared immutable filesystems | Image building, verification and mount management |
| VM snapshots | Depends on snapshot granularity | Less boot and initialization work | Retains disk and some memory state | More complex snapshot composition and compatibility |

### Selected Approach

Dynamic loading reduces upfront build costs and makes updates flexible. However, it does not eliminate dependency management costs: dependency installation, environment preparation, compatibility checks and some failure handling may move into the runtime phase.

Standard OCI can share image layers by content digest and reuse prepared snapshots. Different parent snapshots may still produce different combination snapshots and incur additional materialization costs.

This project therefore selects **EROFS + OverlayFS + containerd**, seeking the following benefits:

- Build tasks and harnesses independently, avoiding repeated builds of combined environments.
- Move dependency installation and some environment validation into the build phase.
- Directly mount prepared filesystems, avoiding full unpacking and repeated materialization.
- Share immutable dependencies and improve reproducibility through content digests and version pinning.
- Decouple component builds and version updates from runtime instance lifecycles.

The costs are higher upfront builds, component compatibility constraints, integrity verification and mount management overhead.

Mature dynamic loading and standard OCI implementations can achieve some of these benefits through dependency locking, shared caches and snapshot reuse. The final choice must therefore consider startup, build, operations and storage costs together.

## 4. Final Design and Implementation

### Efficiency

Tasks and harnesses are built as independent immutable EROFS components, identified by content digest and managed as versions. Identical components share read-only mounts. OverlayFS composes the filesystem on demand, and containerd starts the runtime instance.

There is no need to pre-build all M×N combinations or implement a custom container runtime or snapshot manager.

### Correctness

- Each instance has a private writable layer; copy-on-write isolates its changes.
- Component versions are pinned at launch; later updates do not change existing instances.
- SQLite persistently tracks resource references, runtime state and lifecycle operation ownership.
- Independent launch, wait, stop and cleanup operations are supported; duplicate requests do not launch a second instance.
- Resource references are released only after process exit and private mount cleanup are confirmed.
- Uncertain execution or cleanup results enter UNKNOWN, retaining references to avoid unsafe reclamation.

### Implementation Scope

This is a trusted single-node ARM64 Linux prototype using an unprivileged user, zero capabilities, noNewPrivileges, seccomp and resource limits. Harnesses may only add content under `/opt/harness` that complies with the inventory policy.

It does not include production-grade hostile multi-tenant isolation, a persistent composer service, automatic garbage collection, complete crash recovery or distributed scheduling.

## 5. Final Demo

[Watch the final Demo (2 min 27 sec, English subtitles)](output/demo/v4-terminal-en/live.mp4)

### Main Scenarios

| Scenario | Demonstration |
| --- | --- |
| Independent builds | 3 tasks, 2 harnesses and 5 initial EROFS builds supporting 6 logical combinations |
| On-demand launch | Direct EROFS mounts, OverlayFS composition and real Python/pytest execution through containerd |
| Concurrent isolation | Shared read-only filesystems with independent writes and deletions |
| Independent update | One additional harness build; existing instances continue using the old version |
| Safe cleanup | B continues running after A is cleaned; resource references eventually reach zero |
| Scale simulation | 1,000 tasks × 10 harnesses; aggregate cost analysis for 10,000 starts |
| Filesystem cost simulation | A 1GB harness and 100 concurrent slots; materialization, cache and integrity verification cost analysis |

The final video is a terminal replay based on real execution records. The prototype executed representative combinations; the simulators analyze costs and do not represent real large-scale container performance tests.

## 6. Experimental Results and Analysis

There are three levels of evaluation:

| Experiment | Purpose | Evidence Type |
| --- | --- | --- |
| Real benchmark | Compare startup, build, storage and update costs | Small-scale measurements |
| Scale simulation | Analyze aggregate costs across combinations and repeated starts | Conditional projections |
| Filesystem cost simulation | Analyze materialization, caches, working sets and verification | Assumed-parameter model |

### 6.1 Real Experiment: Overall Lifecycle Costs

Compare the dynamic loading model with the EROFS approach. Each method has 3 effective samples and 1 excluded warmup. Inputs are ready locally; the host page cache is uncontrolled.

| Metric | Dynamic Loading | EROFS |
| --- | ---: | ---: |
| Request to ready (median) | 0.482s | 0.456s |
| Startup time range | 0.476–0.484s | 0.456–0.472s |
| Initial build and preparation | 0.057s | 0.254s |
| Initial immutable input storage | 44.9MiB | 39.4MiB |
| Task update time | 34.93ms | 231.13ms |
| Added task update storage | 37.3MiB | 37.9MiB |
| Harness update time | 0.107ms | 24.18ms |
| Added harness update storage | 16B | 1.508MiB |

Startup cost breakdown:

| Startup Phase | Dynamic Loading | EROFS |
| --- | ---: | ---: |
| Management and environment preparation | 47.14ms | 215.38ms |
| Process start to ready | 434.67ms | 241.57ms |
| Request to ready | 481.63ms | 456.46ms |

These are independent phase medians and may not add up exactly.

**Analysis:**

EROFS moves dependency installation into the build phase, reducing preparation after process startup but adding integrity verification, mounting and resource management costs. The final startup median improves by only about 25ms, which does not establish a general performance advantage.

Build and update costs are higher for EROFS. In particular, a small plugin update regenerates the entire harness image. Initial immutable input storage is smaller, but the two approaches store different inputs, so this does not prove a general deduplication advantage.

The dynamic loading baseline is this project's offline dependency installation model, not Runta's production implementation. Standard OCI, true cold-cache behavior and production scale have not been measured.

[Complete experimental results](evidence/Benchmark/ace62ac/summary.json)

### 6.2 Scale Simulation: Does Larger Scale Reveal an Advantage?

Independent component build counts:

| Tasks | Harnesses | Logical Combinations | Independent Components |
| ---: | ---: | ---: | ---: |
| 3 | 2 | 6 | 5 |
| 20 | 3 | 60 | 23 |
| 1,000 | 10 | 10,000 | 1,010 |
| 10,000 | 50 | 500,000 | 10,050 |

For 1,000 tasks and 10 harnesses, simulate one start per combination: 10,000 starts, with no component updates during the window.

| Approach | Aggregate Preparation and Startup Cost |
| --- | ---: |
| Dynamic loading | 4,851.254s |
| Current EROFS | 4,795.984s |
| Full pre-build (assumed) | 2,831.377s |

**Analysis:**

Under the reference cost assumptions, EROFS needs about 7,805 starts to offset its higher upfront build cost. At 10,000 starts, the aggregate saving is about 55 seconds, or 1.1%.

Larger scale creates more opportunities for reuse, but does not automatically produce a significant advantage. Benefits still depend on the saving per start, component update frequency and actual cache efficiency.

Standard OCI can also build O(M+N) independent image layers, so the component count advantage is not unique to EROFS.

The model uses small-scale measured costs as references and assumes costs remain constant at scale. It does not model real resource contention or additional cache benefits. Full pre-build costs are assumptions, and the break-even point is not a measured production threshold.

### 6.3 Filesystem Cost Simulation: Where Could EROFS Help?

Simulate a 1GB harness, 100 concurrent slots and 10 starts per slot: 1,000 starts total. The application accesses only about 50MB of harness content.

| Filesystem Pathway | Aggregate Serial Cost Budget |
| --- | ---: |
| Full unpacking and installation on every start | 9,036.355s |
| Shared pre-unpacked content | 116.970s |
| Shared lazy filesystem | 106.237s |
| Current EROFS with full verification | 4,862.215s |
| EROFS with verification reuse (hypothetical) | 115.078s |

**Analysis:**

EROFS could help by avoiding repeated unpacking, materialization and writes. However, the current implementation still hashes the full image and checks its inventory on every launch. It scans the whole component even when the application accesses only a small subset.

Integrity verification can therefore offset the advantage of a small working set.

Safe verification reuse would substantially reduce EROFS costs in this model. Shared pre-unpacked and lazy filesystems can also eliminate repeated work, potentially achieving similar or lower costs.

Safe verification reuse is not implemented. All filesystem phase parameters are assumptions, not independently calibrated measurements. Some baseline preparation and update CPU costs are unmodeled.

The reported seconds are aggregate serial cost proxies, not observed runtime, concurrent completion time or throughput predictions. Logical read/write volumes are not actual disk I/O.

### 6.4 Overall Conclusions and Main Trade-offs

| Design Benefit | Corresponding Cost |
| --- | --- |
| Independent component builds | Component compatibility constraints |
| Direct EROFS mounts without full unpacking | Image build and mount costs |
| Shared immutable filesystems | Reference and lifecycle management |
| Independent updates and version pinning | Multi-version storage costs |
| Integrity guarantees | Repeated hashing and inventory scans |
| Lightweight CLI without a persistent service | Limited automatic recovery |

The prototype establishes technical feasibility. Measurements and simulations reveal conditions worth investigating:

- Large components, frequent reuse and infrequent updates are promising cases for further EROFS research.
- Dynamic loading and standard OCI may be more suitable for small components, frequent updates or efficient existing shared caches.
- Safe integrity verification reuse is the most useful optimization to validate next.

A significant or general production performance advantage for EROFS has not been established.

## 7. Open Questions

### How Can Integrity Verification Be Safely Reused?

Repeated hashing and inventory checks may be a major bottleneck. Can verification evidence be bound to trusted immutable content, the policy version and the actual mounted object, reducing repeated scans without weakening integrity guarantees?

The threat model, invalidation conditions and conservative failure behavior must be explicit. Simply turning off verification is not sufficient.

### Does the Approach Still Offer an Advantage over Standard OCI?

Standard OCI already supports layer deduplication and snapshot reuse.

The next comparison should use equal workloads, resource limits, cache conditions and integrity goals. Measure initial unpacking and repeated starts from prepared snapshots to determine whether any EROFS benefit justifies its management complexity.

### Which Resource Becomes the First Bottleneck at Larger Scale?

Even with M+N independent components, the system must still support M×N logical combinations.

Potential bottlenecks include verification bandwidth, mount count, storage capacity, memory, page cache, metadata coordination and compatibility checks.

### How Should the Most Suitable Approach Be Chosen?

Evaluate dynamic loading, shared pre-unpacked content, standard OCI and EROFS against component size, working set, launch frequency, update frequency and cache efficiency.

Prioritize small-scale phase measurements and a fair OCI comparison, rather than immediately creating many real containers.

See [EXTENSIONS.md](docs/EXTENSIONS.md) for other extension ideas.

## 8. Reproduction Guide

### 8.1 Environment Setup

The real prototype requires:

- ARM64 Linux, Python 3.12 and root mount privileges.
- EROFS, OverlayFS, ext4 and cgroup v2.
- erofs-utils 1.7.1, containerd 2.2.1 and runc 1.3.4.
- Go 1.26.7, busybox-static and util-linux.

Go builds the small observer that obtains actual task exit status. It can also be cross-compiled on the host and copied into `.work/runtime-observer` in the Linux checkout.

The simulators require only the Python 3.12 standard library: no Linux VM, containers, root privileges or state database.

### 8.2 Run the Real Demo

```bash
sudo python3 tools/prepare_fixtures.py \
  --output .work/fixtures \
  --tasks 3 --harnesses 2 \
  --shared-input-files

sh runtime_adapter/build.sh

sudo python3 demo/final.py \
  --work-dir .work/fresh-demo \
  --fixtures .work/fixtures \
  --pause-seconds 3
```

Use new empty output directories. Preparation downloads SHA256-verified dependency packages; runtime launches are offline.

Demonstration pauses are for presentation only, not benchmark samples.

### 8.3 Run the Real Benchmark

After the real demo, retain its component store and run:

```bash
sudo python3 benchmarks/light.py prepare \
  --fixtures .work/fixtures \
  --output .work/dynamic-input

sudo python3 benchmarks/light.py run \
  --prepared .work/dynamic-input \
  --demo-result .work/fresh-demo/result.json \
  --output .work/bench-run --samples 3

sudo python3 benchmarks/light.py build-update \
  --fixtures .work/fixtures \
  --output .work/bench-build \
  --samples 3 --discard-built-fixtures
```

Both methods use identical workloads, security configurations and resource limits. After one excluded warmup per method, collect 3 serial measurements in randomized order.

Build and storage accounting includes only immutable inputs, excluding private runtime state and catalog overhead.

`--discard-built-fixtures` cleans only unlaunched, unreferenced experimental outputs while preserving raw evidence. It is not product garbage collection.

### 8.4 Run the Scale Simulation

```bash
python3 -m composer simulate scale \
  --tasks 1000 --harnesses 10 \
  --repeats 1 \
  --profile reference-cost-proxies \
  --output .work/simulation/scale.json
```

### 8.5 Run the Filesystem Cost Simulation

```bash
python3 -m composer simulate filesystem \
  --base-only \
  --set harness_MB=1000 \
  --set concurrency=100 \
  --output .work/simulation/filesystem.json
```

List configurable parameters:

```bash
python3 -m composer simulate scale --list-parameters
python3 -m composer simulate filesystem --list-parameters
```

Use `--set`, `--cost`, `--config` and `--measurements` to adjust simulation assumptions.

Replacing an existing output requires explicit `--force`. Results include the effective configuration and input/model file digests. Historical experiment results are not overwritten by default.

See [simulation/README.md](simulation/README.md) for detailed parameters and formulas.

### 8.6 Basic Runtime Commands

```bash
python3 -m composer --state-dir .state build \
  --source SOURCE --manifest MANIFEST.json

python3 -m composer --state-dir .state verify DIGEST

python3 -m composer --state-dir .state publish \
  --alias harness/main --digest DIGEST --expected-revision 0

sudo python3 -m composer --state-dir .state launch \
  --task TASK_DIGEST --harness harness/main --request-id unique

sudo python3 -m composer --state-dir .state inspect RUNTIME_ID
sudo python3 -m composer --state-dir .state wait RUNTIME_ID
sudo python3 -m composer --state-dir .state stop RUNTIME_ID
sudo python3 -m composer --state-dir .state cleanup RUNTIME_ID
```

`run` is a convenience command for foreground launch, execution and cleanup. Independent `wait`, `stop` and `cleanup` operations apply to detached instances.

`wait` and `run` return the actual workload exit status. Successful control commands return 0 and JSON results. Alias updates use an expected revision; existing instances remain pinned to their original versions.

See [D2_CONTRACT.md](docs/D2_CONTRACT.md) for the lifecycle contract.

### 8.7 Run Tests

```bash
python3 -m unittest discover -s tests -v

sudo env COMPOSER_LIVE=1 \
  COMPOSER_FIXTURES="$PWD/.work/fixtures" \
  python3 -m unittest discover -s tests -v

python3 -m unittest discover \
  -s simulation -p 'test_*.py' -v
```

Skipped privileged tests do not count as passes.

### 8.8 Regenerate the Demonstration Replay

```bash
python3 demo/terminal_replay.py \
  --output .work/terminal-replay
```

Presentation dependencies are listed in [presentation-requirements.txt](docs/presentation-requirements.txt). See [DEMO_WALKTHROUGH.md](docs/DEMO_WALKTHROUGH.md) for the full recording workflow.

### 8.9 Deliverables and Evidence

| File | Contents |
| --- | --- |
| [Technical report](output/pdf/technical-memo.pdf) | Two-page design and experiment summary |
| [Independent acceptance report](evidence/independent/FINAL_ACCEPTANCE.md) | Acceptance of the original minimal delivery scope |
| [Real experiment results](evidence/Benchmark/ace62ac/summary.json) | Actual measurement statistics |
| [V3 execution evidence](evidence/CombinedDemo/fbde61e) | Real runtime and simulator execution records |
| [V4 English subtitles](output/demo/v4-terminal-en/captions.en.srt) | Demonstration captions |
| [V4 replay provenance](output/demo/v4-terminal-en/provenance.json) | Sources of commands and outputs |
| [Simulator documentation](simulation/README.md) | Parameters, formulas and full reproduction examples |

Original acceptance, real measurements and simulation results remain separate. Later simulations and demonstration replays are not treated as new runtime performance measurements.
