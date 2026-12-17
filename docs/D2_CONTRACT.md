# D2: shared lower authority and CLI lifecycle

D1 repair acceptance is bound to source1c1c676 (independent report at reviewer workspace). This is the next candidate, not inherited acceptance. Scope ends at D2; no alias/update workflow, final20×3 demonstration or benchmark acceptance is claimed.

## Ownership and locking

SQLite `lowers` has one target per digest: UNMOUNTED→MOUNTING→READY→EVICTING→UNMOUNTED. Unique operation tokens guard result publication. Failures become UNKNOWN; pending/unknown operations are not stolen or expired. Calls, hashing, waits, mount/unmount and SDK observations are outside flock/SQLite transactions. The catalog records creator PID, /proc start identity and boot ID for explicit conservative reconciliation.

Two edges have different meanings. `refs` protects artifact bytes until CLEANED, including UNKNOWN. `consumers` protects shared mounts while a runtime may mount/use them. Only after confirmed process deletion and normal private-root/writable unmount may CLEANING retire its mount consumers. This avoids two simultaneous final cleanups each retaining a lower because it sees the other's still-active ref. A shared unmount is reserved only when no other mount consumer exists; a new launch pins before effects, waits through EVICTING and remounts after UNMOUNTED. Published artifact bytes are never automatically deleted.

## Process model

`run` retains the D1 exact exec-event receipt contract. `launch` starts the workload as container init under containerd and returns; no persistent composer/daemon is needed. `wait` uses the narrowly scoped runtime-observer helper to obtain typed Task.Wait / ExitStatus.Result without deleting metadata. `stop` atomically records desired STOPPED and reads the current runtime state in one short transaction, queues while preparation/submission is pending, and, after a confirmed submission, reuses bounded TERM/KILL plus STOPPED observation. Queued stop completes a typed wait before launch returns. `cleanup` requires confirmed EXITED, reobserves actual STOPPED/exit, deletes owned task/container, unmounts private paths, retires consumers, releases eligible lowers, then releases refs. `inspect` adds bounded actual task observation. `reconcile` quarantines abandoned foreground/pending operations; an absent task is not proof of safe cleanup. It does not resubmit or reclaim UNKNOWN.

A stop during preparation can deliberately end UNKNOWN with no workload submitted, retaining refs/mounts for inspection. This conservative cancellation is explicit, not a fabricated exit0. wait/run return the application exit code; successful launch/stop/cleanup return0 and include application outcome in JSON where known.

## Narrow observer dependency

ctr2.2.1 `tasks attach` was executed and found to delete the stopped task; generic ctr status also cannot distinguish RPC failure from app exit. A small Go observer therefore supplies only non-destructive typed exit observation, not another runtime backend. All composition/control remains the same Python authority and containerd. Go1.26.7 and containerd modulev2.2.1 are pinned in runtime_adapter/go.mod and go.sum. Build with `sh runtime_adapter/build.sh`; the static ARM64 binary stays in ignored .work, never Git. A target Linux checkout needs this reproducibly built binary before detached launch; Go is a build dependency, not a guest service.

## Acceptance and limits

Run the D1 regression and F03/F04 controls unchanged in meaning. D2 tests use separate CLI processes for simultaneous shared mount creation, duplicate UUID, A cleanup concurrent with C launch while B heartbeat/mount IDs persist, typed0/1/7/42 exits with STOPPED metadata retained until cleanup, and queued stop during a deliberately paused launch. Catalog tests cover pending operations, stale tokens, bounded flock and concurrent consumer retirement. Preserve raw CLI logs, actual shared mount IDs, private paths, refs, helper digest and source/guest identity.

Full power-loss reconciliation, filesystem fencing beyond trusted root ownership, busy-unmount/late-RPC recovery and hostile tenants remain unverified later gates. Fresh state is required for this prototype schema; prior D1 resource records are retained for inspection, not automatically migrated/reclaimed. CAS/logs/empty administrative namespaces intentionally remain. No benchmark or D3–D6 activity in this milestone.

## Lifecycle observation refinement

Action claim atomically re-reads lifecycle state; completed wait/cleanup returns the stored result instead of replaying a stale transition. External stop is restricted to detached launch and rejected before any intent change for foreground run. A read-only wait deadline followed by an independent exact task observation of RUNNING/STOPPED uses at most one second of explicit verification grace and returns NotReady without changing state or refs; an unobservable identity still becomes UNKNOWN. Stop RPCs receive the remaining deadline on every call. These changes do not weaken D1 uncertain exec-submit handling or authorize UNKNOWN reclamation.
