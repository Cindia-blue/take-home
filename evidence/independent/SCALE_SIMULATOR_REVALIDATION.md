# Scale Simulator — Independent Fix Revalidation

Decision: **PASS for the declared analytical model**, including S01 correction. This is a separate extension review; it neither changes the previously accepted main delivery nor establishes measured scale or OCI performance.

Reviewed immutable commit: `c92238655b7af346bea0d439f0fde3d84aaa42f2` (`codex/scale-simulator`). The Fraction-based implementation was introduced in parent `e98e56e1078be27d35e9594e890d39d659979cc1`; this candidate also includes both original reviewer counterexamples as regressions. Inspection and execution used a reviewer-owned snapshot. No VM, runtime, benchmark, implementation-file mutation, commit, or push was performed.

## S01: CLOSED / PASS

The previous candidate `b5fdf8cfc5232ce90dffe33e3708fd63238ff299` rounded a floating-point quotient across an inclusive integer boundary. Its independent FAIL report and raw failure evidence remain preserved.

The new implementation converts each input separately using `Fraction(str(value))` before subtraction and division. Inclusive integer ranges therefore follow exact decimal-string input semantics.

| Original independent negative control | Old result | Correct result independently confirmed |
| --- | --- | --- |
| `break_even(.07, 0, .01, .02)` | from 8 | from 7, including the equal-cost boundary |
| `break_even(0, .58, .02, .01)` | through 57 | through 58, including the equal-cost boundary |

## Independent validation

| Gate | Result | Evidence |
| --- | --- | --- |
| Supplied regression suite | PASS: 6 tests, exit 0 | `evidence/simulator/c922386/provided-tests.json` |
| Original two S01 negative controls | PASS | `decimal-revalidation.json` in the same evidence directory |
| Integer branch inequalities | PASS: 13,125 comparisons | `independent-math-audit.json` |
| Decimal boundaries and adjacent integers | PASS: 10,000 cost tuples, 65,678 checks against an independent Decimal inequality oracle | `decimal-revalidation.json` |
| Hand-computed build, update, storage, cache, and deduplication cases | PASS | `independent-math-audit.json`; reviewer script `tests/simulator/independent_math_c922386.py` |
| Default output reproduction | PASS: 45 scenarios; regenerated JSON byte-identical | `regenerated-results.json` |
| Default numerical projections, winner labels, and integer intervals | PASS: unchanged from the prior candidate | `decimal-revalidation.json` |
| Frozen input/model/config identity | PASS: all seven snapshot files match manifest; three generated provenance digests match actual bytes | `manifest.json` |
| Scope isolation | PASS: Git diff against `d36670606c9ab4800c1ccafe04cbbb3a5e616503` contains only five `simulation/` files and `docs/EXTENSIONS.md` | Read-only Git object comparison |
| Runtime scale or standard OCI performance | NOT RUN; outside this mathematical review | No VM execution |

Model SHA256: `75b7190684582180443244da7b62c06991bf7dcbddd9305052a851fa0eb24ea8`.
Generated result SHA256: `3fd5190a04890ebcf05dd359574437921f59df5686482470c94686d0e125f5f8`.
Measured summary input SHA256: `703fc6496f18952001f92f6f3cca6674f2f5603844b707c3d0bb32032cfee111`.

## Interpretation limits

The output remains labeled analytical simulation/projection. All 45 default scenarios retain their method values; 19 include the proposed approach losing to the modeled dynamic method. Full-prebuild timing is hypothetical, not a measured standard OCI baseline. Component/update proxies, cache behavior, deduplication, retained-version fractions, and ideal concurrency remain explicit assumptions. Their arithmetic is validated here; their predictive accuracy at scale is not. Fraction fixes integer interval rounding; displayed totals remain floating-point estimates.

No remaining BLOCKER/HIGH or S01 failure was found within this review scope. The old FAIL remains historical evidence for the old SHA. Any branch publication is a separate coordinator action; this report does not merge the simulator into the accepted main package.
