# D2 independent acceptance — PASS at696c117

**D2 PASS**, bound only to product commit **696c117705df57e2f3bfc93b7fa87174e7709a51**. Independent replays close F09,F10,F11,F12 and the scoped F13/F14 corrections. F02 shared-lower behavior is independently demonstrated. Earlier rejected candidates remain rejected; their raw failures are preserved. This is **not final six-scenario,version-update,benchmark or video/memo acceptance**.

No implementation files/tests were changed by reviewer. Only immutable source and reviewer-owned host/guest paths executed. No shared service/configuration/global-cache change or formal benchmark. The new version was not accepted from producer narrative or green suite alone.

## Source and evidence binding

- Source manifest `evidence/d2/696c117/source.json`, SHA256 **cad428e3830e65f4b66ef7091fe3e0e7fd486a4220edb44e6a0ef9692e7d0bec**. Independently matched all41 non-evidence tracked files at candidate commit; no omitted tracked product files.
- Source-only Git archive SHA256 **7567322d75aec9fc4ab97255813558f29012710e53751eda76509960488b97b2**. All41 source hashes equal before/after host and guest execution. Producer working-tree changes outside candidate are not included or approved.
- Guest checkout `/home/investigator/reviewer-d2-696c117-20261217-r1/source`, separate run root and IDs. Full original fixture inventories unchanged before/after, including regular-file hashes,modes,owners and symlinks; prior verified2803-file fixture reused read only.
- Independent Go1.26.7 cross-build with readonly pinned module graph, transferred binary SHA256 **dc913b5a7ca0d1e4c81b240d473852e98f8c7f5d92ee5cc6fe13ce6c0bdec54b**; guest final checksum matches. Observer remains a narrow typed,non-destructive containerd reader. Different producer binary hash is not claimed as reproduced; actual independently compiled/used binary is bound here.
- Canonical evidence `/Users/xinhuili/take-home-validation/evidence/d2/696c117/`. Full raw run tar SHA256 **ee8202d1517f8ef33753df9b5781d2af2dac63fe6d39cf8b653f5715cca5fc59**.1586 regular evidence entries independently verified against manifest. One copied Python fixture absolute symlink is retained in raw archive but deliberately not followed/materialized on host; the exception is explicit in `independent-final-audit.json`, not counted as locally rehashed target contents. All core source/commands/results/catalog/config observations are verified.
- Exact scripts used in reviewer-tests/ with SHA manifest; command,cwd,env,UTC,timing,stdout,stderr and exits in guest/run case JSON. Detailed raw lifecycle observations are now in a distinct file and are preserved, eliminating the prior reviewer filename collision.

## Independent gates

| Gate | Result | Actual evidence |
|---|---|---|
| Host applicable regression | PASS; privileged/build skips NOT RUN |43 discovered,26pass/17skip,exit0;host-regression.json |
| Linux D1+D2/F03/F04 regression | PASS; host-build skip NOT RUN |43 discovered,42pass/one host-Go-build skip,20.891s unittest,exit0; independent host build supplies build proof separately |
| F09 queued stop after actual submit,TERM ignored | PASS | Original unchanged barrier driver; actualSTOPPED, typed137,stop_completed; exact signal/SDK identities,normal cleanup and repeated cleanup |
| F10 stale LAUNCHING stop after launch owner exits | PASS | Original stale-snapshot driver; fresh atomic state causes active bounded stop; actualSTOPPED, typed137 and normal/repeated cleanup |
| F11 stale second wait after first confirms7 | PASS | Original controlled claim window; first typedEXITED7 remainsEXITED7 after stale waiter, cached outcome, no UNKNOWN or exit-code loss; product cleanup succeeds |
| F12 ordinary read-only deadline then stop | PASS | Original wait0.1s control returns explicit NotReady, retainsRUNNING/refs; stop succeeds, actualSTOPPED, typed exit then normal cleanup; no fabricated workload exit |
| F13 per-command stop deadline | PASS for scoped correction | Independent local timeout-respecting callback receives decreasing remaining budgets;60ms budget completes~65ms including scheduling overhead,UNKNOWN retained on controlled command timeout. Actual shared RPC outage NOT RUN |
| F14 unsupported foreground stop | PASS for scoped correction | Independent local PREPARING foreground control rejected before intent mutation;desiredRUNNING and refs unchanged. Full foreground controller intentionally not added |
| Shared lower/private writable isolation | PASS | Separate OS CLI processes share exact lower IDs479/487; distinct upper/work device/inode identity; real overlapping writes, private copy-up/whiteout and same-path values; immutable artifact verification succeeds |
| Lifecycle/cross-process progress | PASS | launch returns while task alive; blockedwait allows peerinspect/progress; A cleanup while B heartbeat advances and C launch succeeds preserves shared lower IDs/refs |
| Duplicate/idempotent control | PASS | Simultaneous same-key launches create one runtime and one actual ctr start; changed argv rejected; repeated stop/cleanup safe; final consumers/refs gone for successful independent cases |
| Genuine uncertainty | PASS for exercised D1/D2 controls | Missing executable,unavailable RPC and pre-effect interruption remain UNKNOWN with refs retained; does not conflate real failures with normal wait deadline |
| Owned quiescence | PASS | All reviewer tasks/containers/private+shared mounts/loops/event observers gone;catalog/ref/consumer/control rows unchanged during explicit operator teardown |
| D3/D4 broader faults,version updates,D5 fair benchmark,D6 deliverables | NOT RUN/BLOCKED as applicable | No inherited PASS from this milestone |

F13/F14 evidence types are deliberately limited: local guard/deadline tests plus actual normal stop regressions do not certify arbitrary transport outages or a foreground-control implementation. No reliable hard real-time SLA is asserted from a short callback test.

## Concrete runtime observations

F09 runtime `r-7660e04addda439abbf8a64a52caff11`; F10 `r-0bbc694fc17644a3870aacaa40b75262`. Both independently wait137,cleanup and repeat cleanup without losing identity; all their shared lowers reachUNMOUNTED.

F11 stale wait record `stale-wait-result.json` preserves confirmed7. F12 `wait-timeout-result.json` records NotReady/RUNNING/refs followed by successfulstop; `wait-control-cli.json` includes final typed wait and cleanup. The independent assertions require empty refs after success, not merely a green wrapper return.

`independent-lifecycle-observations.json` contains actual mountinfo,initial/final catalog tables,readiness/write intervals,A-cleaned/B-alive heartbeat values and duplicate-start count1. Private writable upper/work identities differ; both actors read original lower common/deletion content before private changes; A's whiteout never hides B's file. Lower artifact bytes remain verified. The explicit barriers/timestamps discriminate these checks from sequential marker-only tests.

## Safety, handback and limitations

Reviewer states `/var/tmp/composer-d1-kkszw780`, `/var/tmp/composer-d2-fekc759w`, `/var/tmp/composer-review-pwihszz7`, plus own guest run race-state and independent-state. Four intentionally UNKNOWN baseline-control records retain eight artifact refs. Operator first saved complete ownership/catalog/mount/loop/runtime evidence, then quiesced exact owned task/container IDs and normally unmounted private/shared paths. It did not edit or free UNKNOWN refs/consumers/catalog rows. Successful independent cases clean through product API; their refs/consumers/operations empty and lowersUNMOUNTED before operator teardown. Retained CAS/logs/empty administrative namespaces are disclosed and states are evidence-only, not reusable clean catalogs.

Final observations: no reviewer live resource or collector remains after collection; only OS daemon and collection process itself appeared during inspection. Final available guest disk2.0GiB is a planning constraint, not authorization to delete protected artifacts. No producer or unknown resources touched. Source/input hashes unchanged;14 owned artifact blobs independently SHA256-verified.

**Reviewer VM exclusive slot is released with this PASS handoff.** Implementation may continue only within the user's already authorized next milestone; future shared VM experiments/benchmarks require coordinated ownership and serialized measurement. This PASS closes normal D2 scope, not all possible interleavings,crash/power-loss recovery or hostile-tenant security. UNKNOWN recovery remains conservative; automatic GC is not accepted or required here. Build metadata determinism/VCS stamping is a low-priority reproducibility limitation, not an untested claim of identical producer binary.

Remaining final gates: independent harness update/version pinning and both task/harness update costs;broader lifecycle negative controls;four-method equivalent/cache-disclosed raw benchmark;fresh final reproduction;original assignment<=5min actual video and<=2-page memo;README/tests/no credentials;scale analysis at1000x10 and first limits. These remain separate from D2 PASS. Deadline22:57UTC does not convert them to PASS.
