# Technical memo data contract

Use `docs/write_memo.py --data <JSON> --output output/pdf/technical-memo.pdf` with `.work/presentation-env/bin/python`.

The renderer has two explicit pages and rejects any overflow. Missing evidence fields render **NOT RUN**; never substitute estimates as measured results.

JSON fields:

- `date`
- `implementation_evidence`: actual matrix builds and actual executed combinations; distinguish logical count.
- `methodology`: sample count, cache condition, timer boundaries, storage accounting and units.
- `measurements`: objects keyed `proposed`, `dynamic`; each has `startup`, `build`, `storage`, `task_update`, `harness_update`. Include units and summary statistic, keep each cell short.
- `result_interpretation`: actual conclusion, including regressions and failed gates.
- `correctness_evidence`: only executed acceptance tests, explicit limitations.
- `evidence_paths`: repository-relative raw result and acceptance paths.

Keep inserted prose concise (roughly 50 words per field maximum). Final rendering must be visually checked and page count rechecked after actual numbers are filled. This draft is not final evidence.

Only dynamic and proposed are measured in the reduced scope. Normalize actual benchmark JSON into the two method objects; startup is request-to-ready including validation, not p95 or ML performance. Full-pair and OCI comparisons are conceptual and explicitly deferred. Demo scope is 3 tasks + 2 harnesses; report 6 logical combinations from 5 component builds only when evidence confirms.
