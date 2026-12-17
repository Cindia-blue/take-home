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
