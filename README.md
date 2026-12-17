# Runta Runtime Composition

## 1. 问题背景

Runta 提供 AI Agent 运行基础设施，目标是让任意兼容的 Harness 在指定 Task 的环境中运行。

假设系统包含 M 个 Task 和 N 个 Harness，则需要支持 M×N 种逻辑组合。例如，1,000 个 Task 和 10 个 Harness 对应 10,000 种运行环境。

现有方案主要有两种：

- **动态加载（Dynamic Loading）：** 启动时加载 Harness、安装依赖并准备运行环境，可能产生重复工作。
- **完整预构建（Full Pre-build）：** 提前构建每种组合的镜像，减少启动时的准备工作，但增加构建、存储和版本维护成本。

核心问题不是减少逻辑组合，而是避免为每种组合重复构建、存储和准备运行环境。

## 2. 设计目标与成本模型

### 设计目标

- 将构建规模从朴素组合预构建的 O(MN) 降低至 O(M+N) 个独立组件。
- 减少启动时重复安装、解包和文件系统物化。
- 支持 Task 和 Harness 独立更新。
- 共享不可变内容，同时隔离运行时可写状态。
- 保证版本固定及共享资源的安全清理。

### 成本模型

从四个维度评价不同方案：

| 成本维度 | 主要考虑因素 |
| --- | --- |
| 启动成本 | 加载、解包、依赖安装、校验、挂载及启动就绪时间 |
| 构建成本 | 构建次数、镜像生成时间、CPU 和 I/O 消耗 |
| 运维成本 | 组件更新、版本管理、资源引用、清理及故障处理 |
| 存储成本 | 镜像产物、重复物化、保留版本和运行时私有状态 |

累计时间成本可以简化为：

$$
C_{total} = C_{build} + R \times C_{startup}
+ U_t \times C_{task-update}
+ U_h \times C_{harness-update}
$$

其中：

- R：累计启动次数。
- U_t：Task 更新次数。
- U_h：Harness 更新次数。

该模型用于分析构建、启动及更新之间的成本关系。存储容量、资源消耗和运维复杂度单独评价，不直接与时间相加。

设计目标不是单独优化启动速度，而是在正确性约束下，降低整体生命周期成本。

## 3. 方案比较与主要取舍

| 方案 | 构建规模 | 启动成本 | 存储特点 | 更新及运维代价 |
| --- | --- | --- | --- | --- |
| 动态加载 | O(M+N) | 可能重复加载和安装 | 独立输入，按需准备 | 更新简单 |
| 完整预构建 | O(MN) 个组合产物 | 提前完成准备 | 可能保留大量组合镜像 | 更新影响相关组合 |
| 标准 OCI 分层 | O(M+N) 个独立层 | 首次解包，后续复用快照 | 内容去重，但可能存在组合快照 | 复用成熟镜像管理机制 |
| 独立文件系统 + OverlayFS | O(M+N) | 按需组合 | 共享独立文件系统 | 管理解包、挂载及引用 |
| EROFS + OverlayFS | O(M+N) | 直接挂载，无须完整解包 | 共享不可变文件系统 | 镜像构建、校验及挂载管理 |
| VM Snapshot | 取决于快照粒度 | 减少系统启动和初始化 | 保留磁盘及部分内存状态 | 快照组合及兼容性较复杂 |

### 方案选择

标准 OCI 已经能够通过内容摘要共享相同的镜像层，并复用已准备的快照。但相同 Harness 层在不同父快照下可能形成不同的快照链。如果大量组合被解包并长期保留，仍可能产生额外物化成本。

独立文件系统与 OverlayFS 可以避免提前物化组合环境，但仍需要考虑独立文件系统的准备和解包成本。

EROFS 可以直接挂载独立的只读文件系统，避免传统镜像层的完整解包过程。因此，本项目选择 **EROFS + OverlayFS + containerd**，重点研究独立组件构建、按需组合及共享文件系统的收益。

VM Snapshot 可以减少操作系统启动和初始化成本，但涉及内存、磁盘和设备状态，不能像独立文件系统一样任意组合，因此不作为主要实现方案。

EROFS 并不是预设的最优答案。实际收益取决于组件大小、访问工作集、缓存效率、启动频率和更新频率。

## 4. 最终设计与实现

### 核心架构

```text
Task 组件构建          Harness 组件构建
      │                      │
      ▼                      ▼
  EROFS 镜像             EROFS 镜像
      │                      │
      └──────────┬───────────┘
                 ▼
          共享只读挂载
                 │
                 ▼
             OverlayFS
           + 独立可写层
                 │
                 ▼
             containerd
                 │
                 ▼
              运行实例
```

### 效率设计

Task 和 Harness 分别构建为不可变 EROFS 组件，通过内容摘要标识及管理版本。相同组件共享只读挂载，启动时使用 OverlayFS 按需组合文件系统，最终由 containerd 启动运行实例。

不需要提前构建全部 M×N 种组合，也不需要开发自定义容器运行时或快照管理器。

### 正确性设计

- 每个运行实例拥有独立可写层，通过写时复制隔离修改。
- 启动时固定组件版本，后续更新不影响已有实例。
- SQLite 持久化管理资源引用、运行状态及生命周期操作所有权。
- 支持独立启动、等待、停止和清理，重复请求不会启动第二个实例。
- 确认进程退出及私有挂载清理后，才释放资源引用。
- 无法确认执行或清理结果时进入 UNKNOWN 状态，保留引用，避免错误回收。

### 实现范围

当前实现是可信单节点 ARM64 Linux 原型，采用非特权用户、零 capabilities、noNewPrivileges、seccomp 和资源限制。Harness 只能向 `/opt/harness` 添加符合清单策略的内容。

不包含生产级敌对多租户隔离、常驻 Composer 服务、自动垃圾回收、完整故障恢复或分布式调度。

## 5. 演示与实现结果

### 演示视频

| 视频 | 内容 |
| --- | --- |
| [V4：终端演示与英文字幕](output/demo/v4-terminal-en/live.mp4) | 2分27秒，基于真实命令及输出的演示回放 |
| [V3：真实运行与模拟器](output/demo/v3-fbde61e/live.mp4) | 69.1秒，真实原型及两个模拟器 |
| [V2：真实运行与实验结果](output/demo/v2-a7828b0/live.mp4) | 22.7秒，原最小交付版本 |
| [V1：首版原型](output/demo/v1-63db7b2/live.mp4) | 19.7秒，首版真实运行 |

V4 是 V3 的命令回放，不执行新的容器任务或性能测试。V1–V3 保持不变。

### 已实现并验证的功能

| 功能 | 实现结果 |
| --- | --- |
| 独立构建 | 3 个 Task、2 个 Harness，共5次初始 EROFS 构建 |
| 按需组合 | 支持6种逻辑组合，代表性组合实际运行 |
| 真实依赖执行 | Python 3.12、pytest |
| 并发隔离 | 独立写入、写时复制及删除隔离 |
| 独立更新 | Harness 更新仅增加1次构建 |
| 版本固定 | 新旧版本同时运行，已有实例不受更新影响 |
| 安全清理 | 清理实例 A 后，实例 B 继续运行，最终资源引用归零 |

原最小交付范围已通过独立验收，不表示全部6种组合均已实际执行，也不自动涵盖后续模拟器集成及新视频。

## 6. 实验结果与分析

实验分为三个层次：

| 实验 | 目的 | 证据类型 |
| --- | --- | --- |
| 真实 Benchmark | 比较实际启动、构建、存储及更新成本 | 小规模实测 |
| 规模模拟 | 分析组合数量和重复启动的累计成本 | 条件性推算 |
| 文件系统成本模拟 | 分析物化、缓存、工作集及校验成本 | 假设参数模型 |

### 6.1 真实实验：整体生命周期成本

对比动态加载模型与 EROFS 方案。每种方法3个有效样本，另有一次排除的预热，本地输入已准备，未控制宿主页缓存。

| 指标 | 动态加载 | EROFS |
| --- | ---: | ---: |
| 请求至就绪时间（中位数） | 0.482s | 0.456s |
| 启动时间范围 | 0.476–0.484s | 0.456–0.472s |
| 初始构建及准备 | 0.057s | 0.254s |
| 初始不可变输入空间 | 44.9MiB | 39.4MiB |
| Task 更新时间 | 34.93ms | 231.13ms |
| Task 更新新增空间 | 37.3MiB | 37.9MiB |
| Harness 更新时间 | 0.107ms | 24.18ms |
| Harness 更新新增空间 | 16B | 1.508MiB |

进一步分解启动成本：

| 启动阶段 | 动态加载 | EROFS |
| --- | ---: | ---: |
| 管理及环境准备 | 47.14ms | 215.38ms |
| 进程启动至就绪 | 434.67ms | 241.57ms |
| 请求至就绪 | 481.63ms | 456.46ms |

各阶段为独立中位数，不一定严格相加。

**分析：**

EROFS 将依赖安装提前至构建阶段，减少了进程启动后的准备工作，但增加了完整性校验、挂载和资源管理成本。最终启动中位数仅减少约25ms，尚不足以证明普遍性能优势。

EROFS 的构建及更新成本更高，特别是小范围插件更新需要重新生成整个 Harness 镜像。初始不可变输入空间有所减少，但两种方案的存储内容不同，不能据此证明通用去重优势。

动态加载基线是本项目实现的离线依赖安装模型，不代表 Runta 的实际生产实现。标准 OCI、真正冷缓存及生产规模尚未实测。

[完整实验结果](evidence/Benchmark/ace62ac/summary.json)

### 6.2 规模模拟：扩大规模是否能够体现优势？

独立组件构建规模：

| Tasks | Harnesses | 逻辑组合 | 独立组件 |
| ---: | ---: | ---: | ---: |
| 3 | 2 | 6 | 5 |
| 20 | 3 | 60 | 23 |
| 1,000 | 10 | 10,000 | 1,010 |
| 10,000 | 50 | 500,000 | 10,050 |

以1,000个 Task、10个 Harness 为例，每种组合启动一次，共模拟10,000次启动，期间无组件更新。

| 方案 | 累计准备及启动成本 |
| --- | ---: |
| 动态加载 | 4,851.254s |
| 当前 EROFS | 4,795.984s |
| 完整预构建（假设） | 2,831.377s |

**分析：**

在参考成本假设下，EROFS 需要约7,805次启动才能抵消较高的前期构建成本。10,000次启动累计节省约55秒，即1.1%。

这说明扩大规模能够增加重复使用的机会，但不会自动产生显著优势。收益仍取决于每次启动节省的成本、组件更新频率及实际缓存效率。

标准 OCI 同样可以实现 O(M+N) 个独立镜像层构建，因此组件数量优势并非 EROFS 独有。

该模型使用小规模实测成本作为参考，假设成本随规模保持不变，未模拟真实资源竞争及额外缓存收益。完整预构建成本属于假设，盈亏平衡点不是生产环境实测门槛。

### 6.3 文件系统成本模拟：EROFS 的潜在收益来自哪里？

模拟1GB Harness、100个并发槽位、每槽复用10次，共1,000次启动。应用只访问约50MB Harness 内容。

| 文件系统路径 | 累计串行成本预算 |
| --- | ---: |
| 每次完整展开及安装 | 9,036.355s |
| 共享预解包 | 116.970s |
| 共享 Lazy 文件系统 | 106.237s |
| 当前 EROFS 完整校验 | 4,862.215s |
| EROFS 复用校验（假设） | 115.078s |

**分析：**

EROFS 的潜在收益主要来自避免重复解包、物化及写入。但当前实现每次启动仍执行完整镜像 Hash 和 Inventory 检查，即使应用只访问少量文件，也需要扫描整个组件。

因此，完整性校验可能抵消小工作集带来的优势。

如果能够安全复用验证结果，模型中的 EROFS 成本将明显下降。但共享预解包及 Lazy 文件系统同样能够消除大量重复工作，可能达到相近甚至更低的成本。

安全复用校验尚未实现。所有文件系统阶段参数均为假设，未进行独立实测校准，部分基线前期准备及更新 CPU 成本未建模。

上述秒数是累计串行成本代理值，不是实际运行时间、并发完成时间或吞吐量预测。逻辑读写量也不等于实际磁盘 I/O。

### 6.4 综合结论与主要取舍

| 设计收益 | 对应代价 |
| --- | --- |
| 独立组件构建 | 组件兼容性约束 |
| EROFS 直接挂载，避免完整解包 | 镜像构建及挂载成本 |
| 共享不可变文件系统 | 引用及生命周期管理 |
| 独立更新及版本固定 | 多版本存储成本 |
| 完整性保证 | 重复 Hash 和 Inventory 扫描 |
| 轻量 CLI，无常驻服务 | 有限的自动恢复能力 |

当前原型证明了技术可行性。真实实验和模拟进一步揭示了方案的适用条件：

- 大组件、高复用、低更新频率的场景更值得研究 EROFS。
- 小组件、频繁更新或已有高效共享缓存的场景，动态加载及标准 OCI 可能更合适。
- 安全复用完整性校验是当前最值得验证的优化方向。

目前尚未证明 EROFS 具有显著或普遍的生产性能优势。

## 7. 开放讨论

### 如何安全复用完整性校验？

当前重复 Hash 和 Inventory 检查可能成为主要瓶颈。能否将验证证据绑定到可信不可变内容、策略版本及实际挂载对象，在不降低完整性保证的前提下减少重复扫描？

需要明确威胁模型、验证失效条件及异常情况下的保守处理，不能简单关闭校验。

### 与标准 OCI 相比是否仍有优势？

标准 OCI 已支持镜像层去重和快照复用。

下一步需要在相同工作负载、资源限制、缓存条件及完整性目标下，比较首次解包和已准备快照的重复启动成本，判断 EROFS 的额外收益是否值得其管理复杂度。

### 扩大规模后，什么资源会首先成为瓶颈？

即使独立组件数量降低至 M+N，系统仍需要支持 M×N 种逻辑组合。

潜在瓶颈包括校验带宽、挂载数量、存储容量、内存、页缓存、元数据协调及兼容性检查。

### 如何选择最合适的方案？

根据组件大小、访问工作集、启动频率、更新频率及缓存效率，判断动态加载、共享预解包、标准 OCI 和 EROFS 的适用条件。

后续优先进行小规模分阶段测量和公平 OCI 对照，而不是直接创建大量真实容器。

其他扩展方向见 [EXTENSIONS.md](docs/EXTENSIONS.md)。

## 8. 复现指南

### 8.1 环境准备

真实原型需要：

- ARM64 Linux、Python 3.12、root 挂载权限。
- EROFS、OverlayFS、ext4、cgroup v2。
- erofs-utils 1.7.1、containerd 2.2.1、runc 1.3.4。
- Go 1.26.7、busybox-static、util-linux。

Go 用于构建获取真实任务退出状态的轻量观察器，也可以在宿主机交叉编译后复制至 Linux 环境的 `.work/runtime-observer`。

模拟器只需要 Python 3.12 标准库，无须 Linux VM、容器、root 权限或状态数据库。

### 8.2 运行真实 Demo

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

请使用新的空输出目录。准备阶段下载经过 SHA256 校验的依赖包，实际启动过程离线执行。

演示暂停仅用于展示，不计入性能测试。

### 8.3 运行真实 Benchmark

完成真实 Demo 后，保留其组件存储并执行：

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

两种方法使用相同的工作负载、安全配置和资源限制。每种方法排除一次预热后，进行3次随机排序的串行测量。

构建及存储统计仅包含不可变输入，不包含运行时私有状态和 Catalog 开销。

`--discard-built-fixtures` 仅清理未启动、未引用的实验产物，并保留原始证据，不属于产品垃圾回收机制。

### 8.4 运行规模模拟

```bash
python3 -m composer simulate scale \
  --tasks 1000 --harnesses 10 \
  --repeats 1 \
  --profile reference-cost-proxies \
  --output .work/simulation/scale.json
```

### 8.5 运行文件系统成本模拟

```bash
python3 -m composer simulate filesystem \
  --base-only \
  --set harness_MB=1000 \
  --set concurrency=100 \
  --output .work/simulation/filesystem.json
```

查看可调整参数：

```bash
python3 -m composer simulate scale --list-parameters
python3 -m composer simulate filesystem --list-parameters
```

模拟器支持通过 `--set`、`--cost`、`--config`、`--measurements` 等参数调整假设。

重复覆盖输出文件需要显式使用 `--force`。结果包含实际使用的配置及输入、模型文件摘要，不会默认覆盖历史实验结果。

详细参数和公式见 [simulation/README.md](simulation/README.md)。

### 8.6 基本运行命令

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

`run` 提供前台启动、执行及清理的便捷方式。独立的 `wait`、`stop`、`cleanup` 用于后台启动的实例。

`wait` 和 `run` 返回真实任务退出状态。控制命令成功时返回0及 JSON 结果。版本别名更新使用预期修订号，已有实例保持原版本。

详细生命周期契约见 [D2_CONTRACT.md](docs/D2_CONTRACT.md)。

### 8.7 运行测试

```bash
python3 -m unittest discover -s tests -v

sudo env COMPOSER_LIVE=1 \
  COMPOSER_FIXTURES="$PWD/.work/fixtures" \
  python3 -m unittest discover -s tests -v

python3 -m unittest discover \
  -s simulation -p 'test_*.py' -v
```

跳过的特权测试不计为通过。

### 8.8 重新生成演示回放

```bash
python3 demo/terminal_replay.py \
  --output .work/terminal-replay
```

演示依赖见 [presentation-requirements.txt](docs/presentation-requirements.txt)，完整录制流程见 [DEMO_WALKTHROUGH.md](docs/DEMO_WALKTHROUGH.md)。

### 8.9 交付文档与证据

| 文件 | 内容 |
| --- | --- |
| [技术报告](output/pdf/technical-memo.pdf) | 两页设计及实验总结 |
| [独立验收报告](evidence/independent/FINAL_ACCEPTANCE.md) | 原最小交付范围验收 |
| [真实实验结果](evidence/Benchmark/ace62ac/summary.json) | 实际测量统计 |
| [V3 运行证据](evidence/CombinedDemo/fbde61e) | 真实运行及模拟器执行记录 |
| [V4 英文字幕](output/demo/v4-terminal-en/captions.en.srt) | 演示字幕 |
| [V4 回放来源](output/demo/v4-terminal-en/provenance.json) | 命令及输出来源 |
| [模拟器说明](simulation/README.md) | 参数、公式及完整复现示例 |

原始验收、真实测量和模拟结果保持独立，不将后续模拟或演示回放作为新的真实性能测量。
