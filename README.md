# take-home
Runta 提供 AI Agent 的 Runtime Infrastructure。Runta 希望能够让任意兼容的 Harness 在指定 Task 的环境中运行。
如果有 1,000 个 Task 和 10 个 Harness，就需要支持：1000\times10=10,000

种逻辑组合。问题不是如何减少这 10,000 种业务组合，而是如何避免为每种组合重复准备运行环境。

 现有的两种做法有什么问题？
A: Dynamic Loading： 优点是不用提前构建所有组合。 缺点是每次启动都可能重复执行 Harness 加载、文件准备或者初始化工作。具体成本取决于实际加载方式及缓存策略。Build 成本较容易控制，但 Launch 成本可能较高。
B: Full Pre-build（朴素预构建）： 缺点是组合镜像的构建和管理数量为：O(MN) 假设更新 Harness A，那么所有使用 Harness A 的组合都需要重新生成或更新对应的组合产物。实际重新构建的数据量取决于镜像分层和缓存能力


所以问题目标是：
减少重复构建
减少启动时重复准备
共享相同的不可变内容
独立更新 Task 或 Harness
共享内容时保持运行实例独立
支持大量组合而不提前物化全部环境

所以我的选择如下:
1 标准 OCI Image Layer Composition: 将 Task 和 Harness 构建为独立的 Layer, 需要启动时，生成引用对应 Layer 的 OCI Manifest。O(M+N) 而且 containerd Content Store 可以通过 Digest 共享相同的 Layer Blob。但是containerd 的传统 Snapshotter 使用有顺序的父子 Snapshot Chain。虽然 Harness 1 的原始 Layer 内容相同，但在不同父 Snapshot 下，完整 Snapshot Chain 不同。如果所有组合都被解包并长期保留，就可能产生大量组合 Snapshot。我们减少了 Image Build Explosion，但可能仍然存在 Snapshot Materialization 的成本。
2 独立文件系统 + OverlayFS: 我们不再提前生成每种组合的文件系统，而是分别准备 Task 和 Harness 的文件系统。启动时通过 OverlayFS 将它们组合。OverlayFS 不需要把两个目录的所有文件复制到一个新目录，而是提供一个统一的文件系统视图。这样可以同时避免重复构建和提前物化全部组合。但是，如何高效地准备这些独立文件系统？如何避免传统镜像的解包成本？这就引出了 EROFS。
3 EROFS + OverlayFS: 它不需要传统 tar Layer 的完整文件解包过程。我们将 Task 和 Harness 分别构建成 EROFS Artifact，再通过 OverlayFS 组合。
4 VM Snapshot: VM Snapshot 可以保存已经初始化的操作系统及部分运行状态。它能够减少重复 Boot 和初始化成本，而且 MicroVM 可以提供更强的安全隔离边界。但 VM Snapshot 涉及内存、磁盘、设备和操作系统状态，不能简单地像文件系统 Layer 一样任意拼接。

可行性验证通过

我的设计：
MN 次组合构建 -> 独立 Artifact Build
启动时重复准备 Harness -> 预构建 EROFS
重复解包文件系统 -> Direct Mount
大量组合 Snapshot -> On-demand OverlayFS Composition
共享内容产生写入冲突 -> Private Writable Layers
更新影响大量组合 -> Immutable Versioned Artifacts
共享资源难以安全清理 -> Persistent References
自行实现 Runtime 成本高 -> 复用 containerd

核心：
1 M × N Logical Combinations -》 M + N Independent Artifacts -》 EROFS Direct Mount-》 On-demand OverlayFS Composition -》 containerd Runtime

OCI Layer Deduplication 可以减少重复内容存储，但不一定能消除重复解包和组合 Snapshot 的物化成本。通过 EROFS 和 OverlayFS 进一步减少构建及启动阶段的重复工作，最终通过 Benchmark 验证实际收益和适用条件。

2 Immutable Shared Artifacts -》 Independent Writable Runtime State -》 ersion-pinned References -》 Verified Cleanup
解决资源共享引入的系统级问题：保证不同 Runtime 的状态互不影响，组件更新不影响现有实例，且一个 Runtime 退出不会错误释放其他实例仍在使用的资源。通过并发隔离、版本更新和生命周期测试验证正确性，同时明确容器隔离的安全边界。



