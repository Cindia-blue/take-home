# Final independent acceptance — PASS for reduced take-home delivery

**PASS** for the user's approved minimal delivery, bound to:

- **Delivery package:** `d36670606c9ab4800c1ccafe04cbbb3a5e616503`.
- **Executed/final product source:** `a7828b017f7c8ec71df31e1a7b5dad8efb11dd4e`.
- **52-file source manifest SHA256:** `9e167875f4ce7d7e774e911c12dc50126570eac4ac04f18070f81041f993f43d`.

No unresolved BLOCKER/HIGH finding remains in this accepted scope. This is acceptance of a runnable synthetic prototype and accurately bounded measurements, not production certification or a general performance advantage.20x3,four-method/standard-OCI measurement,extra fault/production features and the separate ScaleSimulator workstream are not included in this PASS.

## Acceptance gates

| Gate | Result | Independent evidence |
|---|---|---|
| Immutable source/package binding | PASS | Package descends from a7828; its changes are only evidence/output. All52 product files match independently captured source. Complete a7828 manifest of1486 tracked files independently SHA256-checked against Git blobs.152 benchmark evidence-file hashes checked |
| Preserve existing README/main ancestry | PASS | Remote main32c9851107a36be1932781bab1f4cf42704c61a2 is ancestor. Its entire4306-byte README, SHA25686ecd8614bebdc7ce052b8f95c950f6b3aac034d571ce8ed8c94e11f9de8947d, is exact byte prefix; measured/run notes appended |
| Minimum core Demo | PASS with explicit version mapping | Live independent6faa21e run previously accepted5 initial builds+1 harness update,6 logical pairs,selected real dependencies/private writes,H1 physical file pinning/shared mount continuity/A cleanup-B alive,4 runtime records cleaned/refs0. Final composer/observer/core behavior unchanged from that accepted code; final display addition and package proof reviewed |
| Model dynamic vs proposal execution | PASS scoped | Independent final-source run:two excluded warmups plus one functional sample per method,actual equal oracle/exit0,4 equal actual OCI/cgroup profiles,normal cleanup. These samples remain separate from producer measurements |
| Published startup/build/storage statistics | PASS for descriptive experiment | Independently recomputed three effective samples/method from8 raw runtime cells incl2 warmups;all medians/ranges match summary/README/memo. Actual original8 OCI/cgroup profiles match,serial UTC ordering verified. No failures in the completed8 cells |
| Both task and harness update costs | PASS scoped | Original18 construction/update rows recomputed. Independent final-source6-row spotcheck covers2 methods×initial/task-change/harness-change,correct component reuse/job counts and apparent/allocated byte fields; explicit unlaunched-fixture teardown retains manifests/journals |
| Actual video<=5min | PASS | V2 SHA25644c79382024760c977beec7d8ae83a9cbc7aea4f8de01e3d34b29112dfea636c; independently22.7s,1600x1000,10fps,no audio. Actual readable progressive core+measured table+CORE DEMO PASS/LOADED frames inspected. Capture-process wall time22.2947s is distinct from file duration. Original19.7s v1 immutable and hash-verified |
| Memo<=2pages/content/render | PASS | Stable PDF SHA2569cc3b33bc8374b811a7383b33835b43375e016e0edc9a3a3768dc9d8ecb2ae3f;pdfinfo confirms2 pages;both pages rendered/visually read,readable body/table/no observed clipping. Design/alternatives/tradeoffs/real-vs-synthetic/data/1000x10 bottlenecks/omissions covered |
| Runnable README/tests/package hygiene | PASS scoped | Stable documented benchmark commands exercised in fresh reviewer checkout;3 targeted benchmark tests pass;observer independently built from pinned source. Targeted source/whole-package private-key/token marker scans return no matches;no key files added. This is not a complete secret-detection guarantee |
| Owned final resource inventory | PASS | Reviewer proposed runtimes CLEANED,refs/consumers/ops0,lowersUNMOUNTED;dynamic namespaces removed,exact owned tasks/containers empty,no owned mounts/loops. Source/fixtures unchanged. No foreign resource or service configuration touched |
| Expanded/production/OCI benchmark/ScaleSimulator | DEFERRED or OUT OF SCOPE / NOT REVIEWED | Not implied by minimal delivery PASS;simulator output must never be labeled real measurement |

## What the measurements establish

Actual producer run used pinned benchmark source `ace62acaf53dc3ee3354c6b022b6ae2687c4ba8c`;all48 declared source hashes match that immutable Git commit and all three bound prepare/run/build-update executions,including post-run actual hash mapping. Executed composer,observer and light-benchmark code matches final product source. Final README/summary/memo additions do not retroactively change measured code.

| Median,3 samples/method | Dynamic offline-install model | EROFS/OverlayFS proposal |
|---|---:|---:|
| Full request-to-ready |0.481630s|0.456461s|
| Immutable construction/preparation |0.057087s|0.253842s|
| Initial apparent immutable inputs |44.9MiB|39.4MiB|
| Task-change construction / added apparent bytes |0.034929s /39148306B|0.231135s /39728831B|
| Plugin-only harness change / added apparent bytes |0.000107s /16B|0.024182s /1581194B|

The~25ms ready-median difference is descriptive,not compelling general speed evidence. EROFS construction and these updates are more expensive. Storage includes different necessary modeled inputs:dynamic installer+wheels and proposal image/manifest costs;it does not prove universal EROFS deduplication. Both methods store independent components. Harness update changes plugin/version,not dependency wheels. Task fixtures differ synthetically,not production OS changes.

This compares the proposal with **the implemented offline pip-loading model**, not Runta's undisclosed production loader or a measured standard OCI snapshotter. Both use containerd;that common backend is not an OCI-baseline experiment. Local inputs are ready;host page cache uncontrolled,true cold NOT RUN. Warmups excluded,seeded serial ordering and matching workload/UID/capabilities/seccomp/CPU/memory/swap/PID/private tmpfs settings verified. Three samples support median/range only,not p95/SLA/significance. Preparation,ready,management-return-to-ready,completion/validation-handshake and cleanup scopes are explicit. Build/storage exclude catalog/private-state overhead and retain old versions within each sample;apparent and allocated sizes both recorded.

## Independent final-source spotcheck

Fresh guest `/home/investigator/reviewer-final-a7828b0-20261217-r1/source`;read-only prepared fixtures reused by explicit authorization;new reviewer-only store,paths,IDs/namespaces. Commands executed the documented light prepare/run/build-update interfaces. Only one selected task/harness built for this check,no new full Demo/D2 fault matrix. Targeted tests3/3,prepare,4 runtime cells and6 construction rows all exit0. Four actual profiles plus actual cgroup limits agree;both methods produce the same oracle and typed exit0. Task/harness update branches reuse the other component. Explicit discard flag removes only never-registered/unlaunched per-sample fixtures after evidence capture;no product GC/UNKNOWN resource deletion.

Source52-file and full fixture inventories match before/after. Final two proposed-runtime rows CLEANED and no refs/consumers/operations;lowersUNMOUNTED. Dynamic control commands delete only their generated tasks/containers/namespaces and normal-unmount their own paths. No operator intervention or new source fix was needed.

Reviewer raw spotcheck archive SHA256 **98d9614e15cf3bb035945ca123de40ee00f5e21e37deb50e04ef1f7a3f5647f0**;1719 regular evidence entries independently verified. One copied Python fixture absolute symlink is preserved in raw tar but deliberately not followed/materialized on host;this disclosed target-content exception does not affect command/source/case/profile/catalog evidence. Original producer data and new reviewer spot samples are never pooled or presented as repeat confirmation of the same median.

## Video, memo and reproducibility evidence

V2 actual video shows sourcea7828,live builds/dependency output/isolation/cleanup/update,then a plainly labeled precomputed3-sample table and “no compelling startup win.” Sampled frames0,4,8,12,16,20,21.5,22.5 seconds are readable;final completion visible. No soundtrack is asserted:there is no audio track. V1 SHA2568d440b3c54087842a1893b732e75ac22aafa3b831d88348f556654a8b8523229 remains unchanged and honestly says measurements were pending when recorded.

Memo editable source/data match recomputed values. Scale discussion distinguishes1010 builds/10000 logical pairs from measured capacity,and identifies repeated task userspace storage,hash/inventory bandwidth,mount/loop pressure,metadata/memory and compatibility checks as limits. Standard OCI/full-pair are alternatives whose comparative measurements are deferred;the document does not dismiss them as measured losers.

Canonical reviewer evidence `/Users/xinhuili/take-home-validation/evidence/final/a7828b0/`: package/source/README audits;full-package-integrity.json;raw-summary/profile/source-binding audits;rendered memo pages;video-v2 metadata/inspection;fresh guest logs/sources/inputs/actual profiles/cgroups/cleanup records. Historical D2/core PASS identities and failed-candidate evidence remain separate and traceable.

## Handoff decision

**Eligible for the user's authorized main integration**, with product/output/readme contents exactly as the accepted package. Reviewer did not commit,merge,revert,push or alter implementation. Coordinator performs the authorized serial non-force fast-forward and verifies remote SHA;this report does not claim it has already been pushed. A later evidence-only commit may attach this report only after coordinator verifies all accepted product,README,PDF,video and benchmark data unchanged;new functional edits are not covered by this PASS.

Reviewer VM exclusive slot is released with the formal PASS handoff. All reviewer live resources are gone;retained CAS/logs/empty namespaces are disclosed. Final free disk~1.3GiB is a planning fact,not authorization to delete protected artifacts. Deadline22:57UTC remains;no extra OCI/large-matrix/production work blocks this delivery.
