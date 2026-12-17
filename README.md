# Runtime image composition prototype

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
