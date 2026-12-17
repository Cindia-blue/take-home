# Focused F01/F03/F04 handoff

Product source commit: `1c1c6761af7df3ebfc2d176f92aff13ba4da5f86` (includes initial D1 commit caf44a8, root-xattr correction, portable negative test).

- PASS producer self-test: Linux 25/25, no skips; host 16 pass / 9 privileged NOT RUN. Exact source manifest matches every guest file declared in source.json. Runtime source was copied into a fresh checkout directory, not the mutable earlier VM tree.
- PASS producer controls: containerd matching exec start/exit observations for codes 0/1/7/42; nonexistent executable and unavailable RPC endpoint leave UNKNOWN, exit_code NULL and two durable refs; same-ABI interpreter/task-test overrides rejected before publication. Ordinary six dependency-bearing combinations still pass.
- PASS reference integrity: 72 feasibility +44 isolation frozen files unchanged.
- AWAITING independent F01/F03/F04 revalidation. Producer PASS is not reviewer PASS. D2 is BLOCKED until explicit independent acceptance.

Evidence: source.json (commit + complete non-evidence tracked file SHA list); host/execution.json; linux-command.json; review-collected/linux-execution/execution.json (cwd/env/UTC/duration/stdout/stderr/exit/source hashes); input-sha256.json; catalogs-before.json (artifact/request/runtime/op/exec/resource/ref ledger); per-runtime actual OCI/config/commands/raw event streams/exec receipts; collection-and-operator-quiescence.json (actual environment/mount/loop observations and exact owned cleanup).

Negative controls deliberately retain durable UNKNOWN refs. After recording the live resource ledger, an explicit producer operator step confirmed STOPPED, deleted only those exact test tasks/containers and normally unmounted their recorded mounts. It did not change catalog state or free refs. This operator quiescence is not automatic recovery/GC. Earlier abandoned exploratory resources were separately quiesced with exact IDs in prior-owned-probe-quiescence.json; those records also retain refs. Empty administrative namespaces and CAS/log bytes remain.

No further producer VM experiments will run during the reviewer slot. Reviewer should use a separate guest checkout/state/resource IDs. Credentials remain outside this repository. No shared service/configuration changes were made.

Limits: event subscription is best effort; missed events or mismatched client status fail closed. The JSON adapter is pinned to containerd2.2.1; event delivery durability is not assumed. Inputs are trusted, metadata is not publisher authentication, hostile multi-tenant security is not claimed. The original recruiter assignment file was not separately found in repository; user-authorized requirements and DESIGN/REVIEW_SUMMARY are the implementation references. Shared lowers, alias updates and benchmark parity remain later gates. Preliminary D2–D6 work and measurements were deferred, not accepted.
