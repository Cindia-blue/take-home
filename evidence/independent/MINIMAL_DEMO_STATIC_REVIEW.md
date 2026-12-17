# Minimal Demo static review —63db7b2

Stable source **63db7b274b6841f4c41287daf2d1c10c48bd2967**, reviewer source-only archive SHA256 **ac950ec010162274309a07bae542331682f3ba435c075f009bc51e50209b7d88**;45 non-evidence tracked files captured in `evidence/demo/63db7b2/source/` with reviewer SHA manifest. Product repository remains read only. No source execution,fixture generation,build,VM command,cleanup or benchmark by reviewer during producer recording slot.

**No P0/HIGH blocker established by this static review. Recording may proceed within the user-authorized minimum scope. Runtime/video acceptance remains NOT RUN.** Previous D2 PASS is bound to696c117; new alias/demo behavior does not automatically inherit PASS.

## Reviewed implementation

- Existing D2 state/claim/stop/deadline/UNKNOWN protections and Go typed observer are retained. runtime.run adds only alias resolution/selection handoff; catalog adds immutable component version key and revisioned aliases. resolve_pair transaction selects digests; reserve rechecks alias revision/digest and persists selection plus refs before effects. Stale selection conflicts before mounts. Publish validates kind and expected revision; CLI also verifies bytes/registered metadata.
- demo/final.py requires fresh work directory and exactly3 task/2 harness fixture inputs, counts actual mkfs journals5 before launches and6 including the separate same-name/version2 harness build. Six combinations are explicitly logical, not six tested workloads. Launch path contains no installer/pair-specific builder. Common fixture hardlinks are explicitly input-setup savings, not artifact storage savings.
- Selected run is actual pinned Python/pytest dependency execution with real exit. A/B share same digests and private roots; both read lower `/work/shared.txt`, copy up different values, and delete in their own upper. A exits and cleans while B remains active. H2 publication changes alias only; new runtime selects H2, B keeps H1 ref and reportsv1 after release. Original artifact digests reverify.
- Benchmark absent is explicitly PENDING. Optional precomputed JSON display is not independent measurement validation. No expanded20x3/four-method/production requirement is reintroduced as a first-recording gate.
- demo/record.py launches actual command and feeds timestamped stdout/stderr to a clearly labeled live-terminal render; it probes encoder, records process/encoder exits and marks failures. This is an actual command-output video, not a prerecorded fabricated transcript, provided its supplied command is the real source-bound demonstration.

## Evidence checks for next short independent slot

1. Match recorded source/guest45-file manifest,fixtures,observer and actual commands/logs/video hash. Independently inspect actual video playback/duration<=300s; encoder success alone does not prove readable demonstration.
2. Recount actual5+1 mkfs invocations and5 initial immutable component digests; distinguish logical pairs from selected tests. Record launch-time absence of installs/builds.
3. Inspect actual shared lower mount IDs/backing digests,private upper/work and refs before/during/after A cleanup. The script compares lower path dictionaries; `REFS A=0 B=2` is printed without direct count assertion at that point. D2 independently verified behavior is useful context, but the new Demo needs its own observed values before corresponding PASS.
4. Prove B's actual root still exposes H1 artifact file contents/source after publishing H2, in addition to cached Python module VERSION. Source correctly pins digest refs, but imported module cache alone is not an oracle for unchanged mounted filesystem view.
5. Verify final actual owned task/container/mount/loop inventory and catalog refs/consumers after success, plus original artifact hashes. Do not clean producer resources as reviewer.
6. Keep PDFminimum dynamic-vs-proposed benchmark and both task/harness change costs separately PENDING until source-bound fair raw measurements exist; first core video can precede this completion.

These evidence requirements prepare independent reproduction; they are not claims of a reproduced product defect or new expanded scope.

## Nonblocking presentation/reproducibility notes

- Use direct streaming SSH/command for recording. tools/remote.py captures the entire SSH output before printing; wrapping it in record.py would show most progress only after the remote command ends. Core prints are already flushed, and --pause-seconds explicitly separates presentation from measurement.
- Walkthrough references optional docs/presentation-requirements.txt, absent from this captured commit. Document actual ffmpeg/imageio-ffmpeg/font dependencies in final reproducibility package; installed encoder may still record the first video now. LOW documentation issue, no blocker.
- B checking cached harness_plugin.VERSION does not independently establish unchanged on-disk H1 content; supplement with direct mounted file/source observation during short validation rather than add a broad new controller.

Current statuses: static scope alignment reviewed; source captured; Demo execution NOT RUN by reviewer; producer video NOT YET INSPECTED; minimal comparative benchmark PENDING; expanded features DEFERRED by user. VM remains producer-owned until explicit new handoff.
