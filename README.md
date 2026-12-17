# Runta Runtime Composition

## Problem

Runta 提供 AI Agent Runtime Infrastructure，目标是让任意兼容的 Harness 在指定 Task 的环境中运行。

如果有 1,000 个 Task 和 10 个 Harness，就需要支持 10,000 种逻辑组合。问题不是减少业务组合，而是避免为每种组合重复准备运行环境。

### Existing Approaches

**Dynamic Loading**

不需要提前构建所有组合，但每次启动都可能重复执行 Harness 加载、文件准备和初始化工作。Build 成本较容易控制，Launch 成本取决于实际加载方式及缓存策略。

**Full Pre-build**

提前构建每种 Task 和 Harness 的组合镜像，构建和管理数量为 O(MN)。更新一个 Harness 时，所有相关组合都需要更新。实际重新构建的数据量取决于镜像分层和缓存能力。

## Goals

- 减少重复构建和启动时的重复准备工作。
- 共享相同的不可变内容。
- 支持 Task 和 Harness 独立更新。
- 保证不同 Runtime 的运行状态相互独立。
- 支持大量逻辑组合，无须提前物化全部运行环境。

## Design Alternatives

### 1. Standard OCI Image Layer Composition

将 Task 和 Harness 构建为独立 Layer，启动时生成引用对应 Layer 的 OCI Manifest。

独立 Layer 的构建数量为 O(M+N)，containerd Content Store 可以通过 Digest 共享相同的 Layer Blob。

但是，传统 Snapshotter 使用有顺序的父子 Snapshot Chain。相同的 Harness Layer 在不同父 Snapshot 下会形成不同的 Snapshot Chain。如果所有组合都被解包并长期保留，仍然可能产生大量组合 Snapshot。

这种方案减少了重复镜像构建，但不一定能消除 Snapshot Materialization 的成本。

### 2. Independent Filesystems with OverlayFS

分别准备 Task 和 Harness 的文件系统，启动时通过 OverlayFS 提供统一的文件系统视图，无须将所有文件复制到新的目录。

这种方案可以避免重复构建和提前物化组合文件系统，但仍需要考虑独立文件系统的准备及解包成本。

### 3. EROFS with OverlayFS

将 Task 和 Harness 分别构建为独立的 EROFS Artifact，启动时直接挂载，并通过 OverlayFS 组合。

EROFS 无须执行传统 tar Layer 的完整文件解包过程，可以进一步减少文件系统准备工作。

这是本项目选择的方案，核心技术路径已通过初步可行性验证。

### 4. VM Snapshot

VM Snapshot 可以保存已经初始化的操作系统及部分运行状态，减少重复 Boot 和初始化成本。MicroVM 也可以提供更强的安全隔离边界。

但 VM Snapshot 涉及内存、磁盘、设备和操作系统状态，不能像文件系统 Layer 一样任意组合，因此不作为本项目的主要实现方案。

## Proposed Design

| Problem | Solution |
| --- | --- |
| 重复组合构建 | Independent Artifact Build |
| 启动时重复准备 Harness | Pre-built EROFS Artifacts |
| 重复解包文件系统 | EROFS Direct Mount |
| 大量组合 Snapshot | On-demand OverlayFS Composition |
| 共享内容产生写入冲突 | Private Writable Layers |
| 更新影响大量组合 | Immutable Versioned Artifacts |
| 共享资源难以安全清理 | Persistent References |
| 自行实现 Runtime 成本高 | containerd |

## Key Design Areas

### Efficiency

将 M×N 种逻辑组合的环境准备工作拆分为 M+N 个独立 Artifact 的构建。启动时直接挂载 EROFS Artifact，通过 OverlayFS 按需组合文件系统，最终由 containerd 启动 Runtime。

OCI Layer Deduplication 可以减少重复内容存储，但不一定能消除重复解包和组合 Snapshot 的物化成本。

本方案通过 EROFS 和 OverlayFS 进一步减少构建及启动阶段的重复工作，并通过 Benchmark 验证实际收益和适用条件。

### Correctness

不同 Runtime 共享不可变 Artifact，但拥有独立的可写文件系统。每个 Runtime 固定使用启动时选定的 Artifact 版本，并通过持久化引用管理共享资源的生命周期。

组件更新不会影响正在运行的实例。Runtime 退出后，只有在确认相关资源不再被使用时才能进行清理。

通过并发隔离、版本更新和生命周期测试验证正确性，同时明确容器隔离的安全边界。


---

## Implemented prototype and measured delivery

The original design notes above are preserved verbatim. The results below describe the reduced synthetic demonstration, not a proven production speedup.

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

## 复现指南（中文摘要）

### 1. 真实原型

环境要求：ARM64 Linux、Python 3.12、EROFS、OverlayFS、containerd 及 root 权限；完整依赖见前文。请使用新的输出目录。

    sudo python3 tools/prepare_fixtures.py \
      --output .work/fixtures --tasks 3 --harnesses 2 \
      --shared-input-files

    sh runtime_adapter/build.sh

    sudo python3 demo/final.py \
      --work-dir .work/fresh-demo \
      --fixtures .work/fixtures --pause-seconds 3

### 2. 规模模拟

无需 VM、容器或 root 权限；使用 Python 3.12 标准库。

    python3 -m composer simulate scale \
      --tasks 1000 --harnesses 10 --repeats 1 \
      --profile reference-cost-proxies \
      --output .work/simulation/scale.json

### 3. 文件系统成本模拟

    python3 -m composer simulate filesystem \
      --base-only --set harness_MB=1000 \
      --set concurrency=100 \
      --output .work/simulation/filesystem.json

再次使用同一输出文件时需要显式 --force；历史测量和模型结果不会默认被覆盖。

## Demo 与交付物

- 演示视频：[V2 真实原型与测量结果](output/demo/v2-a7828b0/live.mp4)；[V3 真实原型与两个模拟器](output/demo/v3-fbde61e/live.mp4)。
- 技术报告：[两页 Technical Memo](output/pdf/technical-memo.pdf)。
- Benchmark 结果：[实测汇总与证据目录](evidence/Benchmark/ace62ac/summary.json)。
- 独立验收：[原最小版本验收报告](evidence/independent/FINAL_ACCEPTANCE.md)。该历史 PASS 不自动涵盖后续 CLI 和新视频，后续执行证据见各自目录。

真实原型完成了 5 次初始独立 EROFS 组件构建，支持 6 种逻辑组合；后续 Harness 更新另增加 1 次构建。已验证代表性组合的真实运行、并发隔离、独立更新、版本固定和安全清理，不表示全部 6 种组合均实际执行。

## 实验结果

### 真实测量

每种方法 3 个有效样本，另有 1 次排除的预热；本地输入已准备，未控制 Host Page Cache，未测真正冷缓存。Dynamic 是本项目的离线安装模型，不是 Runta 生产系统或标准 OCI 实测。

| 指标 | Dynamic Loading 模型 | EROFS |
|---|---:|---:|
| 启动：请求至就绪 | 0.482s | 0.456s |
| 初始构建／准备 | 0.057s | 0.254s |
| 初始不可变输入空间 | 44.9MiB | 39.4MiB |
| Task 更新 | 34.93ms | 231.13ms |
| Harness 更新（plugin-only） | 0.107ms | 24.18ms |

EROFS 减少了运行时依赖准备，但增加了构建、校验及挂载成本。目前没有证据表明其具有显著的整体性能优势。空间统计不含 catalog 和运行时私有状态；Dynamic 包含 installer/wheels，不能据此宣称通用去重优势。

### 模拟结果

| 场景 | 主要发现 |
|---|---|
| 1,000 Tasks × 10 Harnesses | 1,010 个独立组件支持 10,000 种逻辑组合，不是实际运行容量 |
| 10,000 次模拟启动 | 在参考成本假设下，EROFS 相比 Dynamic 模型的累计成本降低约 1.1% |
| 1GB Harness，1,000 次模拟启动 | 重复完整校验可能抵消避免物化的收益 |
| 假设复用校验结果 | EROFS 成本可接近共享预解包及 Lazy 方案 |

模拟结果是条件性成本推算，不是真实大规模性能测量；校验复用尚未实现。文件系统阶段参数均是假设，部分 Baseline 前期准备及更新 CPU 未建模；串行预算不是实际耗时或吞吐量。

## 主要 Trade-offs

| 收益 | 代价 |
|---|---|
| M+N 独立组件构建 | 组件兼容性约束 |
| EROFS 直接挂载，避免完整解包 | 镜像构建及挂载成本 |
| 共享不可变文件系统 | 引用及生命周期管理 |
| 独立版本更新与固定 | 多版本存储成本 |
| 完整性校验 | 重复 Hash 和 Inventory 扫描 |

标准 OCI 同样可以共享 Layer 并复用 Snapshot。对于小组件、频繁更新或缓存效率较高的场景，EROFS 不一定更有优势；标准 OCI 的实际对照尚未完成。

## 开放讨论

- **安全校验复用：** 如何明确完整性目标，并将复用证据绑定到可信不可变内容、当前策略和实际挂载对象？
- **标准 OCI 对照：** 在相同负载、缓存及完整性目标下，相比标准 OverlayFS Snapshotter 是否仍有优势？
- **规模瓶颈：** 校验带宽、挂载数量、存储、内存及元数据协调，哪个会首先成为瓶颈？
- **方案选择：** 在什么组件大小、启动频率和更新频率下，EROFS 更值得采用？

当前原型验证了技术可行性；真实实验和模拟分析揭示了适用条件与优化方向，尚未证明 EROFS 在所有场景下更快。


## Terminal Demo with English Subtitles (V4)

[Watch V4 (2 min 27 sec)](output/demo/v4-terminal-en/live.mp4) · [English SRT](output/demo/v4-terminal-en/captions.en.srt) · [Replay provenance](output/demo/v4-terminal-en/provenance.json)

V4 presents the recorded V3 commands and original outputs with animated terminal input, staged output and burned-in English subtitles. It is visibly labeled **recorded command replay**. The root prompt reflects the original privileged execution context. Typing and reading pauses are presentation edits; it performs no new runtime execution or benchmark. V1–V3 remain available.

To render the presentation again (presentation dependencies listed in `docs/presentation-requirements.txt`):

```bash
python3 demo/terminal_replay.py --output .work/terminal-replay
```
