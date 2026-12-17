# Filesystem Cost Model: Initial Independent Review

Decision: **FAIL — two MEDIUM arithmetic/accounting findings** at stable commit `7fc110f4770ef8c1d3396d9ef0cfbe86891e7fcb`. No BLOCKER/HIGH was found. This extension decision does not change the accepted main delivery or ScaleSimulator PASS.

Review scope: immutable reviewer-owned snapshot; local algebraic controls only. No VM, runtime benchmark, product mutation, or remote publication.

## Findings

**FS01 — MEDIUM: task preparation is charged but omitted from storage/read topology.** `simulation/filesystem_model.py:model`, lines 75–77, 96, 117, 147–148. The task materialization fraction increases logical prepared bytes, install and archive work. However, shared-preunpacked retained storage only adds the harness, and eager task application reads still use the original shared lower despite complete task preparation and write priming.

Original storage control: task 2 MB, harness 3 MB, zero metadata/files, full task materialization, C=K=1. Logical materialized output is 5 MB; encoded pair is 5 MB. Observed retained read-only storage is 8 MB; expected encoded plus retained prepared task+harness is 10 MB. A second control with complete task/harness application access and write priming observes 7 MB eager read proxy instead of the 5 MB archive-only read: the prepared 2 MB task is charged as cold-read again.

Minimal correction: consistently account for the prepared task share in retained storage, original shared reads, prepared-file reads, and private/shared touch topology. State the assumed overlap between task materialized fraction and task working set. Cover zero, partial and complete task preparation.

**FS02 — MEDIUM: shared-preunpacked misses ignore write priming after the first preparation.** `model`, lines 97–99. The harness read formula applies write priming only once, then page-cache misses to every subsequent start, even when every start prepares fresh write-primed output.

Control: C=1, K=2, materialized cache hit=0, page-cache hit=0, write-priming hit=1, task access=0, harness access=1. Both eager and shared prepare each start. With a 100 MB harness, eager read proxy is 200 MB (two archive reads); shared is 300 MB. The extra 100 MB has no application cold-read event under these assumptions. The 3 MB harness control independently reproduces 6 MB versus 9 MB. C=1 also isolates this defect from concurrent preparation coalescing.

Minimal correction: apply write priming to every materialization event; apply repeated page-cache misses to accesses that reuse previously prepared output. Preserve cold/warm and zero/full cache endpoints.

**FS03 — LOW: output limitation contradicts the shared preparation budget.** `main`, line 194 says lazy/shared-preunpacked upfront preparation is outside the window. The implementation charges at least one shared-preunpacked preparation and the Markdown correctly says its first preparation is inside the window. Restrict the outside-window statement to the already prepared lazy baseline.

## Validation

- PASS: 14 supplied tests after complete frozen input capture; exit 0. All eight new tests passed even in the initial incomplete snapshot.
- PASS: 23 cases × five paths regenerate byte-identical; model/config hashes and labels are present.
- PASS: independent fixed-pair hand arithmetic for six starts/three waves, full validation, fetch, private logical/disk writes, empty working set, lazy/trusted equivalence, and immutable-vs-incremental update publication.
- FAIL: the three accounting controls above (two findings) in `evidence/filesystem/7fc110f/independent-math.json`; 26 checks total.
- PASS: all 115 method rows carry projection labels and finite nonnegative numeric fields; phase-sum identities and read-proxy ordering hold.
- NOT RUN: actual filesystem scale, bandwidth/phase calibration, real high concurrency, standard OCI performance. These remain explicitly assumed, as documented.

Raw evidence: `evidence/filesystem/7fc110f/`; reproduction script: `tests/filesystem/independent_math.py`. The first all-suite attempt failed because the reviewer initially omitted the old ScaleSimulator summary input from the snapshot; this reviewer setup error is preserved separately in `reviewer-incomplete-snapshot-tests.json` and is not a product finding.

A later source revision requires its own short fix revalidation. This report remains bound to 7fc110f; it does not assign a verdict to subsequently changed code.
