# Filesystem Cost Model — Targeted Addendum Acceptance

**PASS** for stable commit `fb1d3419b15c99e4275c62568cdb1c196b2c1d7a`. This extends the independent `386698163b2c950001f87157c5499babe796f75c` mathematical acceptance to the new read-only media partitions and explicit unknown update-CPU fields. The earlier FS01/FS02/FS03 closures remain valid. This is a local mathematical review, separate from the accepted main runtime and real benchmark.

## Results

- PASS: both newly added targeted tests independently executed, exit 0. The full 19-test producer claim was not rerun in this addendum; the preceding independent 17-test acceptance remains versioned.
- PASS: 270 independently constructed pathway rows and 1,890 checks. Inputs sweep prepared task fraction `{0, .5, 1}`, materialization disk fraction `{0, .25, 1}`, update count `{0, 2}`, and cross-version reuse `{0, .5, 1}` across all five pathways. Each uses 2 MB task/3 MB harness and zero metadata, with 25% harness change.
- PASS: encoded/published CAS bytes remain in disk capacity; prepared read-only bytes are split according to materialization placement. Logical capacity equals disk-backed plus tmpfs capacity, including retained prepared updates. Both all-disk and all-tmpfs preparation endpoints preserve CAS placement.
- PASS: unknown baseline pack/index/dependency preparation is `null`, accompanied by explicit unmodeled scope. It is not represented as a measured zero. EROFS image data-build remains a partial CPU proxy, with metadata/publication explicitly unmodeled.
- PASS: code and documentation state serial totals are partial assumed budgets, not mathematical upper bounds on real wall time or complete update-cost comparisons.
- PASS: all 2,990 original output fields in the 23 × five default scenario rows compare unchanged against 3866981, including all original numerical values and phase dictionaries. No floating-point reorder discrepancy was observed.
- PASS: final 23 × five generated results reproduce byte-identically; model/config provenance and all frozen file hashes match.
- NOT RUN: measured phase inputs, filesystem I/O, physical allocation, real scale/concurrency, runtime or OCI experiments. No VM resources were used. These remain unvalidated.

Independent capacity oracle: for raw task T and harness H, published update bytes P and prepared read-only bytes Q, expected logical capacity is `encoded + P + Q`; disk-backed capacity is `encoded + P + Q * materialization_disk_fraction`; tmpfs capacity is `Q * (1 - materialization_disk_fraction)`. Shared-preunpacked Q includes the initial prepared task fraction plus harness and retained installed harness updates. Other pathways have no prepared read-only Q in this model.

Raw evidence: `evidence/filesystem/fb1d341/{manifest.json,targeted-tests.json,addendum-validation.json,regenerated-results.json}` and its immutable source snapshot. The preceding acceptance and original failed-candidate evidence remain unchanged.

No new correctness finding was observed in this limited diff. The model still consists of uncalibrated assumptions and projections; this PASS does not establish performance gains or real-world bounds. No product mutation, VM activity, push, or merge was performed by the reviewer.
