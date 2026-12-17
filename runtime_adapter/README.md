# Typed exit observer

`./runtime_adapter/build.sh` cross-compiles a static Linux ARM64 helper to ignored `.work/runtime-observer`. Requires Go and network access on first dependency fetch; go.mod/go.sum pin containerd v2.2.1 and transitive dependencies. No daemon or replacement runtime backend is introduced.

`runtime-observer --namespace OWNED_NS --id OWNED_ID --timeout 30s wait`

Success emits JSON `status: EXITED`, actual `exit_code`, `exited_at`, `namespace`, `container_id`, and `task_pid`, exiting zero even when workload exit code is nonzero. RPC failure, missing task, or timeout emits `status: UNKNOWN`, `error`, and exits75. Caller must retain references on UNKNOWN. The observer never deletes tasks, containers, mounts, or references.

This exists because the tested ctr tasks attach path deletes the task, making it unsuitable for a non-destructive wait, and a generic CLI exit status cannot distinguish workload failure from observation failure. The SDK separates `ExitStatus.Result()` error from actual workload exit code. It can observe an already-stopped task while preserving its metadata until explicit composer cleanup.

Actual guest acceptance is recorded separately; compilation alone does not prove runtime behavior.

A closed exit channel without a status is an observation error (UNKNOWN), never an implicit zero exit. Identity fields let the caller check it observed the intended owned task.
