# take-home

Single-node EROFS runtime composition prototype. **D1 independently accepted; D2 shared-mount/lifecycle candidate under validation.** Existing repository history is preserved.

## Run the D1 demonstration

Use a dedicated Linux ARM64 machine, Python3.12, root access, cgroup v2, EROFS/OverlayFS kernel support, and guest-local ext4 storage. Required packages: `python3 erofs-utils containerd runc busybox-static util-linux tar`. Tested versions and the generated maintained seccomp profile are in `evidence/D0` and `composer/profiles`.

```sh
sudo python3 demo/demo.py --work-dir .work/demo
```

Use a **new empty work directory** for a fresh run. Fixture preparation downloads exact SHA256-locked wheels from official package URLs. The task supplies Python; the independent harness supplies pytest and transitive dependencies. Runtime launch requires no downloads, dependency installation or pair-specific build.

D1 builds **2 task + 3 harness artifacts**, shows six logical pairs and runs a selected real dependency-bearing workload through containerd, then cleans its owned mounts/task and releases refs. `.work/demo/demo-result.json` contains actual counts/results. This is the working subset, not the completed 20×3 final demonstration.

## CLI

```sh
python3 -m composer --state-dir .state build --source SOURCE --manifest MANIFEST.json
python3 -m composer --state-dir .state verify DIGEST
sudo python3 -m composer --state-dir .state run --task TASK_DIGEST --harness HARNESS_DIGEST --request-id unique-request
sudo python3 -m composer --state-dir .state inspect
```

Use the same operator/state ownership for build and run. `run` executes synchronously with exact containerd exec-event confirmation and then cleans owned resources. Distinct runtimes share one read-only lower mount per artifact digest, with private64MiB tmpfs upper/work paths. SQLite separately protects artifact references and active mount consumers. Published CAS bytes, logs and empty administrative namespaces are retained; no automatic artifact GC.

Detached commands require the small non-destructive containerd observer (Go build dependency):

```sh
sh runtime_adapter/build.sh
sudo python3 -m composer --state-dir .state launch --task TASK_DIGEST --harness HARNESS_DIGEST --request-id unique-launch
sudo python3 -m composer --state-dir .state inspect RUNTIME_ID
sudo python3 -m composer --state-dir .state wait RUNTIME_ID
sudo python3 -m composer --state-dir .state stop RUNTIME_ID
sudo python3 -m composer --state-dir .state cleanup RUNTIME_ID
```

`launch` returns while containerd continues running; `wait` preserves task metadata. Cleanup requires a confirmed exit and releases refs only after owned process/private mount cleanup and safe shared-lower release. Missing exec confirmation, timeout or failed cleanup means UNKNOWN: refs/resources stay protected. Explicit `reconcile` quarantines ambiguity; it never retries a new ID or automatically reclaims UNKNOWN. See [D2 contract](docs/D2_CONTRACT.md) for process/locking details and migration limits.

Runtime profile: nonroot uid/gid65534, no capabilities, noNewPrivileges, maintained containerd default-deny seccomp, separate namespaces, memory256MiB/PID64/CPU1 limits, and a private64MiB tmpfs writable layer. This is a trusted development prototype; user namespaces/LSM/hostile tenant security and persistent-disk quotas are not established. The supplied Python task is offline; it does not include every optional Python SSL/native extension dependency.

## Tests and early baselines

```sh
python3 -m unittest discover -s tests -v
sudo env COMPOSER_LIVE=1 COMPOSER_FIXTURES="$PWD/.work/demo/fixtures" python3 -m unittest discover -s tests -v
sudo python3 benchmarks/prepare.py --fixtures .work/demo/fixtures --output .work/baselines
sudo python3 benchmarks/smoke.py --prepared .work/baselines --security-profile composer/profiles/containerd-2.2.1-default-seccomp.json --output .work/baseline-smoke.json
```

Host unit tests mock EROFS tools; skipped live tests mean **NOT RUN**, not PASS. Privileged Linux acceptance actually builds/mounts/launches, checks pass and intentional failure, all six dependency combinations, missing/corrupt/incompatible rejection, request deduplication, and retained UNKNOWN refs after an injected pre-effect interruption. Test-created CAS/log directories are retained deliberately; no live resource should remain after successful cases.

Baseline smokes establish that full pre-build, offline dynamic installation and standard OCI layering run. They are **not comparative performance results**: the early OCI CLI smoke lacks the explicit PID bound used by other profiles. D5 must close that equivalence gap before measurement. See `benchmarks/README.md`.

## Demo and review scope

The final five-minute walkthrough is planned in `docs/DEMO_WALKTHROUGH.md`: 20+3 builds/60 pairs, selected launches, concurrent isolation, H1/H2 update coexistence, A cleanup while B runs, and precomputed four-method measurements. D3–D6 remain pending; earlier exploratory work is not accepted as completion. See `docs/IMPLEMENTATION_PLAN.md`, `docs/D0_CONTRACT.md` and `evidence/D1/MILESTONE.md` for current acceptance status.

All source, tests, demo/baseline scripts, logs and documentation are self-contained here. No runtime dependency on the earlier investigation directory, no credentials/VM disks/generated filesystem artifacts in Git, and no services or cloud resources provisioned by the prototype. Optional `tools/remote.py` accepts caller-supplied SSH details; do not store keys in this repository.

## Focused review corrections

Workload exit now requires a matching containerd exec-start/exit receipt; generic ctr errors become UNKNOWN. Harness inventory is restricted to additive `/opt/harness` content and checked before publication and after mounting. D1 repairs passed independent review for source1c1c676; D2 changes require a new source-bound independent review. Historical logs do not validate later edits. See `evidence/D1/MILESTONE.md`.
