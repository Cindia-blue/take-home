# D0 — frozen implementation contract (2026-12-17)

Scope: authorized single-node prototype, Python stdlib CLI, SQLite, local EROFS CAS, OverlayFS and containerd external rootfs. Repository began clean at 34ed3c2 on main; existing README/history preserved. No scheduler, daemon, custom snapshotter, distributed control plane or automatic artifact GC. Work pauses for review after D1.

## Demo-driven sequence

D0 freezes this contract and environment. D1 delivers a small real Python/pytest end-to-end build→verify→compose→run→safe cleanup slice, a demo entry point, executable tests, and early OCI/dynamic benchmark baseline readiness. D2 adds full cross-process launch/inspect/wait/stop and locking tests. D3 expands version updates and the reproducible 20 task + 3 harness / 60 logical-pair demo. D4 completes concurrent lifecycle/ref/UNKNOWN fault gates. D5 performs four-method measurements; D6 produces fresh reproduction, two-page memo and five-minute walkthrough. D2–D6 remain NOT RUN until separately authorized after D1 review.

Final demo: demonstrate 23 component builds, 60 logical combinations without pair-specific builds, selected containerd runs, simultaneous private writes, H1/H2 coexistence, A cleanup while B runs, and actual four-method results. Do not pretend the D1 subset satisfies the entire final demo.

## D1 interface contracts

`python3 -m composer --state-dir PATH build --source DIR --manifest FILE` accepts trusted local prepared directories and a manifest. Artifact builder `build(source, manifest, state_dir)` returns canonical manifest metadata with `digest`, `size_bytes`, `kind`, `name`, `version`, `compatibility`, and `entrypoint`. `verify(digest, state_dir)` checks on-disk bytes, no mount side effects. Source manifests contain kind(task|harness), name, version, compatibility profile (`linux-aarch64-python3.12-ubuntu24.04-v1` initially), entrypoint argv; metadata is immutable and bound to the EROFS digest. Forbidden source path escapes and malformed identifiers are rejected. Pure directory inputs are trusted, not arbitrary remote image ingestion.

`python3 -m composer --state-dir PATH run --task DIGEST --harness DIGEST --request-id ID [-- argv...]` resolves exact digests, requires task/harness kinds and matching compatibility, verifies bytes, records refs/intent before mounts and executes via containerd with actual exit status. Success can clean owned runtime resources and release runtime refs. Timeout/ambiguous external effect or failed cleanup records UNKNOWN and retains refs; never automatically launch a new runtime ID or reclaim artifacts. Request ID retry must not launch twice. D1 is synchronous vertical slice, not the full D2 detached CLI API.

Per-runtime unique upper/work/merged paths and cgroup; reused immutable CAS blobs, no runtime installs or pair builds. Filesystem operations and blocking containerd calls occur outside flock/DB transactions. D1 may conservatively reserve each entire run durably; no unsafe recovery or global lifetime file lock. Logs record exact subprocess argv, exits and errors. Generated OCI root readonly is explicit.

## Dependencies and security freeze

Linux only for build/mount/runtime tests; host-independent Python unit tests use stdlib unittest. Target existing dedicated Ubuntu24.04 ARM64 VM, kernel6.8, erofs-utils1.7.1, runc1.3.4, containerd2.2.1 and Python3.12.3. Capture exact observed versions in evidence/D0. Required packages: python3, erofs-utils, util-linux, containerd, runc, busybox-static, tar. No product Python pip dependencies.

Dependency fixture: pytest8.3.5, pluggy1.5.0, packaging24.2, iniconfig2.0.0; benchmark installer pip24.3.1. Lock exact official wheel SHA256 before use. Pure-wheel extraction supplies the harness; task supplies its Python3.12 interpreter/stdlib/loader. No launch-time dependency network access for proposed path. Harness namespace `/opt/harness`, task `/opt/task` and `/work` writable.

Run as uid/gid65534, drop every capability, noNewPrivileges, separate PID/mount/IPC/UTS/network/cgroup namespaces; no host sockets/devices or host networking. Use a maintained containerd-generated default seccomp profile pinned/captured during D0, not the prior spike's default-ALLOW denylist. Initial bounded fixture profile: memory256MiB, pids64, CPU1, private tmpfs upper64MiB; these are prototype limits, not guarantees for arbitrary real agents. No userns/LSM/hostile tenant certification claimed. Mounting/CAS remain privileged node responsibilities.

## Benchmark freeze

Four methods are P0: dynamic install/load from locked local wheels; full pair materialization/pre-build; standard OCI layered composition with cached snapshot reuse disclosed; EROFS proposal. Same task/harness versions, commands, output checks, CPU/memory/pids/security profile. Prepare commands/inputs early in D1; D1 readiness smokes are not the D5 comparative benchmark.

D5 minimum five measured samples per method/cache condition after separate warmup. Distinguish artifact-cold, materialization-/mount-cold and warm; true page-cache cold NOT RUN unless controlled. Record exact input/version/caches, failures, build/update wall time/count/bytes, start/readiness/completion/cleanup and allocated versus apparent disk. Report raw samples/median/range. No required speed improvement, no p95/SLA claims from tiny samples. OCI layer sharing already supports independent artifacts; do not use naive duplicated storage as the only baseline.

## Acceptance freeze

D0: environment/dependency/security/baseline contracts and source hashes captured; clean prior resources; no evidence changed. D1: real passing and intentionally failing Python/pytest runs with correct exits, independent task/harness artifact builds and digest checks, missing/corrupt/incompatible rejection before runtime, matching package paths/versions, no pair builds/installs, persistent refs and safe cleanup, retained UNKNOWN on injected uncertainty, executable demo and correctness tests, baseline readiness logs (or explicit blockers). D1 cannot claim D2 concurrent CLI guarantees or completed final 23-build demo.

Protect D5's two-hour and D6's 75-minute allocation within the reference eight-hour estimate. Estimates are not permission to skip a P0 gate. D1 result must report files/tests/risks/actual elapsed/recommended next action and then pause.
