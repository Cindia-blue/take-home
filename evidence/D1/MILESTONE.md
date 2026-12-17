# D1 focused review candidate

Status: **AWAITING SOURCE-BOUND SELF-TEST AND INDEPENDENT REVIEW**. Earlier 17-test logs refer to historical WIP and are not proof of this corrected candidate.

Scope: independent EROFS/CAS build, dependency-bearing containerd execution, durable SQLite refs and conservative cleanup. This revision addresses Reviewer F03/F04 only. D2–D6 preliminary work is preserved locally outside the candidate source and is not accepted.

F03: persist an exact exec identity before execution. Observe matching containerd exec-start and exit events, including namespace, container ID, exec ID and PID; accept workload exit only when the receipt matches the client result. Missing executable, client/RPC failure, missing subscription events, timeout or mismatched result produce UNKNOWN without releasing resources/refs. Event subscription is best effort: lost events reduce availability, never imply success. Test exits 0/1/7/42 plus missing executable and unavailable RPC endpoint. This adapter is pinned to the observed containerd 2.2.1 event JSON format.

F04: `additive-harness-v1` inventory permits only real root-owned 0755 ancestors and content under `/opt/harness`; rejects harness symlinks, extended attributes and special permission bits. Task reserves that prefix and must not use a symlink `/opt`. Bind the complete inventory and policy digest to immutable artifact metadata/embedded marker; revalidate mounted inventory before overlay composition. Existing artifacts must be rebuilt with this policy. Same-ABI interpreter/test replacement controls must reject before build publication or runtime reservation.

Remaining gates: independent Reviewer PASS pending. Shared lower mount registry, detached CLI, version aliases, crash reconciliation and fair benchmarks remain later milestones, not silently waived. Full hostile tenant security is not established. UNKNOWN negative controls deliberately retain references and exact resource ledgers; operator quiescence is separate from automatic reclamation. No automatic GC.
