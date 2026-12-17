# Filesystem Cost Model — Independent Acceptance

Decision: **PASS for declared analytical accounting and projection labeling** at immutable commit `386698163b2c950001f87157c5499babe796f75c` (`codex/filesystem-cost-model`). FS01 and FS02 are CLOSED; LOW FS03 is CLOSED. No remaining BLOCKER/HIGH/MEDIUM finding was found within this mathematical review scope.

This extension is separate from the already accepted main package and ScaleSimulator. It is not a filesystem performance measurement, calibrated forecast, standard OCI comparison, or acceptance of a reused-verification runtime policy.

## Version and corrections

The initial FAIL at `7fc110f4770ef8c1d3396d9ef0cfbe86891e7fcb`, its report, and raw counterexamples remain preserved. Numerical corrections were independently checked at `98a0f871af965958be39139b12643aeb3e2a6f7f`. The final child changes the misleading preparation-window limitation and generated provenance; all 23 numerical scenario objects are identical to 98a0f87.

| Finding | Final result and original negative control |
| --- | --- |
| FS01: prepared task omitted from storage/read topology | PASS: 2 MB task + 3 MB harness, full task preparation, zero metadata, C=K=1 now yields 10 MB shared retained storage (5 MB encoded + 5 MB prepared). Full eager application access with write priming reads only the 5 MB archive, rather than 7 MB. Prepared/base task accesses and touch sets use the explicitly documented uniform-overlap assumption. |
| FS02: repeated fresh preparation lost write priming | PASS: C=1, K=2, zero materialized/page-cache hits, full write priming, harness-only access now yields equal 200 MB eager/shared read proxies for a 100 MB harness. A separate 3 MB harness control also passes at 6 MB. |
| FS03: preparation-window contradiction | PASS: generated limitations now distinguish lazy preparation outside the window from the first shared preparation and misses charged inside it. |

Shared preparation misses coalesce per concurrent wave, rather than per consumer. This assumption is explicit and independently exercised. Private logical capacity is separately partitioned into disk-backed and tmpfs proxies.

## Evidence and gates

All commands ran in `/Users/xinhuili/take-home-validation`, importing reviewer-owned immutable snapshots. The implementation repository and its existing tests were not modified. No VM, runtime, build, mount, cleanup, or real benchmark was invoked.

| Gate | Result | Evidence under `evidence/filesystem/3866981/` |
| --- | --- | --- |
| Supplied new and old suites | PASS: 17 tests, exit 0, including six unchanged ScaleSimulator tests | `provided-tests.json` |
| Original independent failures and hand arithmetic | PASS: 26 checks, including full-validation volume, empty working set, lazy/trusted equivalence, fetch, private write separation, and both publication strategies | `independent-math.json` |
| Discrete wave/cache endpoint oracle | PASS: 288 path cases and 1,792 assertions, exit 0; includes partial/full/zero task preparation, cold/warm caches, fresh output priming, fractional preparation expectations, and disk/tmpfs capacity partitions | `boundary-controls.json` |
| Generated artifact reproduction | PASS: 23 cases × five pathways, byte-identical regeneration | `regenerated-results.json` |
| Projection labels/accounting identities | PASS: all 115 method rows; 2,760 numeric fields finite/nonnegative; phase sums and read lower/upper ordering valid | `independent-math.json` |
| Snapshot/provenance integrity | PASS: all 11 snapshot file hashes unchanged; model/config hashes match generated provenance | `manifest.json` |
| Scope isolation | PASS: only the five new filesystem model/document/test/result/config files differ from the published ScaleSimulator branch; old scale code/config/results/tests/docs remain unchanged | `scope-and-provenance.json` |
| Actual device I/O, bandwidth/phase calibration, concurrency throughput, or standard OCI performance | NOT RUN | No live resources used |

Reproduction scripts: `tests/filesystem/independent_math.py` and `tests/filesystem/boundary_controls.py`. Both accept `--snapshot <frozen source>` and `--output <evidence file>`. The independent-math script writes its explicit PASS/FAIL decision into JSON; the boundary runner additionally exits nonzero on an assertion failure.

Model SHA256: `447aa84434f78a9d16a816ff84dd094ed25aa6a39c8fe58d8aa9f10ffb3af175`.
Generated result SHA256: `65ba6f36b4af4d3e715f8542529c86d060febb366822a0226584f05ab646ce8c`.

## Meaning and limits

All bandwidths, phase rates, cache assumptions, and filesystem volumes are uncalibrated inputs. The model does not fit the earlier measured 25 ms difference. It describes a fixed task/harness pair reused in concurrency-sized waves; cold-first shared touches, full encoded fetches, and retained update publication have explicit assumptions. Logical materialization, private writes, disk-backed fractions, and active logical/disk/tmpfs capacity are distinguished. EROFS validation scans both the full encoded image and inventory; overlap of backing footprints is presented as read-volume proxies rather than measured device I/O.

Lazy/shared lower baselines may share page-cache and working-set benefits; those mechanisms are not attributed uniquely to EROFS. The reused/trusted-verification path is a hypothesis, not an implemented or approved integrity policy. Serialization sums are budget proxies, not latency, throughput, p95, or guarantees of bounds on a real system. Metadata, queueing, scheduler contention, real cache invalidation, update arrival timing and GC remain outside the model.

This PASS validates the declared arithmetic, boundary accounting, reproducibility, and limits. Predictive accuracy and real performance remain unvalidated. No publication or merge was performed by the reviewer; any release of this extension requires a separate coordinator action.
