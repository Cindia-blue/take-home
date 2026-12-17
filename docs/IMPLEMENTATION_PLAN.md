# Implementation sequence

| Stage | Demo increment | Required evidence | Current state |
|---|---|---|---|
| D0 | Freeze contracts/environment, demo story, inputs/baselines/profile | environment/manifest/security provenance and acceptance contract | PASS, see evidence/D0 |
| D1 | Small Python/pytest vertical slice; focused F03/F04 correction | source-bound tests and independent Reviewer validation | SELF-TEST / REVIEW PENDING |
| Review boundary | Stop and present D1 | independent Reviewer F01/F03/F04 PASS before D2 | REQUIRED |
| D2 | Full cross-process CLI concurrency and nonblocking locks | duplicate-request/shared-lower/stop-race tests | NOT RUN |
| D3 | 20 tasks + 3 harnesses, independent updates | 23 builds, 60 metadata combinations, selected runs, H1/H2 coexistence | NOT RUN |
| D4 | Concurrent filesystems/lifecycle fault handling | A cleanup while B alive, refs/UNKNOWN failures | NOT RUN |
| D5 | Comparative measured results | four methods, five samples per cache condition, raw failures | NOT RUN |
| D6 | Five-minute final demonstration and two-page memo | fresh reproducible run and final resource inventory | NOT RUN |

Only implement what supports demo, correctness or measurement. Generated artifacts, package wheels, VM images and credentials stay outside tracked files. No publishing/push is authorized. D1 review is mandatory even though the final demo requires later stages.
