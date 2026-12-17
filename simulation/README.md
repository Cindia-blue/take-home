# Offline scale and filesystem models

This is an analytical extension, separate from the accepted runtime and recorded
demo. It launches no containers, reads no live runtime state, and builds no images.
Outputs are projections, including the row with the same dimensions as the real
3-by-2 demo. They are not measured large-scale performance.

Available in main as offline CLI commands, separately from runtime execution.
Python 3.12 and its standard library are sufficient; no sudo, Linux VM, Go,
containerd or pip install is needed. Run from the repository root:

    python3 -m composer simulate --help
    python3 -m composer simulate scale
    python3 -m composer simulate filesystem
    python3 -m unittest discover -s simulation -p 'test_*.py' -v

`python3 -m simulation ...` is an equivalent dedicated entry point. The composer
`--state-dir` option is not used by simulation; no catalog is opened or created.
The CLI defaults write to `.work/simulation/scale.json` and
`.work/simulation/filesystem.json`. Existing outputs require explicit `--force`;
historical checked-in `results.json` and `filesystem-results.json` are left alone.
Output paths are relative to the calling directory; built-in configs and measured
inputs resolve relative to the installed source files, not the calling directory.

## Reproduce and change scenarios

```sh
# One scale, two reuse levels, one named profile:
python3 -m composer simulate scale --tasks 1000 --harnesses 10 \
  --repeats 1 10 --profile reference-cost-proxies --output .work/scale-custom.json

# Change assumptions across every selected profile, without editing source:
python3 -m composer simulate scale --tasks 1000 --harnesses 10 \
  --repeats 10 --set dynamic_cache_hit_rate=0.95 \
  --set task_updates_per_task=1 --set harness_updates_per_harness=5 \
  --output .work/scale-cached.json

# Explore an explicit assumed cost instead of the measured reference proxy:
python3 -m composer simulate scale --profile reference-cost-proxies \
  --cost dynamic.reference_ready_seconds=0.2 --output .work/scale-cost.json

# One filesystem case: MB is decimal, not MiB. All phase rates are assumptions.
python3 -m composer simulate filesystem --base-only \
  --set harness_MB=1000 --set harness_access_fraction=0.05 \
  --set concurrency=100 --set reuses_per_slot=10 --output .work/fs-custom.json

# Enumerate all valid numeric keys and defaults:
python3 -m composer simulate scale --list-parameters
python3 -m composer simulate filesystem --list-parameters
```

`--set KEY=JSON` is repeatable, validates types/ranges and wins over profile,
sweep and interaction values. A filesystem override removes that key's one-factor
sweep; use `--base-only` when you want exactly one controlled experiment. Boolean
switch parameters such as `trusted_preverified_hypothesis` use integer 0/1.
That hypothesis does **not** turn off any runtime integrity check.

Scale config profiles are `reference-cost-proxies`,
`cached-dynamic-with-frequent-updates` and
`highly-deduplicated-cheap-pair-assembly`; repeat `--profile` to select several.
Filesystem `--case base` or another generated case name selects outputs;
case selection happens after overrides/sweep generation. `--json` prints the full
report to stdout instead of a short preview. Every output includes effective
configuration, explicit cost overrides, source/input hashes and limitations.
Cache, cost and full-prebuild overrides are assumptions, never new measurements.

For a reusable scenario file, copy/edit `scenarios.json` or
`filesystem-scenarios.json` and pass `--config PATH`. Relative `source_summary`
is resolved from that config's directory. When moving the scale config, pass
`--measurements evidence/Benchmark/ace62ac/summary.json` (or your new compatible
summary) explicitly. Full parameter schemas/defaults live in each model's
`DEFAULTS`; cost proxy keys are enumerated by `scale --list-parameters`.

Legacy scripts also work with explicit output paths:

    python3 simulation/scale_model.py --output .work/legacy-scale.json
    python3 simulation/filesystem_model.py --output .work/legacy-filesystem.json

The default scale configuration generates 45 scenarios. Changing scales changes a few
scalar calculations; even the 10-million-pair case never allocates a pair list.
The default filesystem configuration generates 23 cases across five pathways.
See [FILESYSTEM_MODEL.md](FILESYSTEM_MODEL.md) for its independent accounting.

To improve a model, add a counterexample/regression test, run the test command
above, then generate a new output path. Compare scenarios and effective input
hashes; do not replace the original benchmark evidence with model output. New
CLI integration is covered by local subprocess tests; the historical independent
acceptance reports apply to their exact recorded commits, not all future edits.

## Evidence and assumptions

Measured inputs come from evidence/Benchmark/ace62ac/summary.json: three reference
samples each for the offline dynamic-loading model and EROFS composition, on one
small ARM64 VM, with local inputs ready and uncontrolled host page cache. This is
not a measurement of Runta's production loader or a standard OCI snapshotter.
Input file SHA256 values are embedded in generated results for reproducibility.

Task and harness update medians are used as constant component preparation-cost
proxies at larger scales. Shared one-time time/bytes are the nonnegative residual
of the measured initial pair minus those two component proxies. Independent
medians can give a small reconstruction mismatch; the code does not claim this
is a measured component breakdown. Optional cost_overrides can replace each
dynamic/proposed cost field listed in scale_model.py.

Every full-prebuild time is hypothetical. Its shared component payload costs
initially use the proposed proxies, plus a configurable cost for each published
pair assembly. A pair assembly may be a cheap manifest operation, not a complete
copy, dependency installation, or byte-for-byte image rebuild. This model does
not prove the proposed method has an asymptotic payload-build advantage over a
layered OCI implementation that already builds independent components.

## Three calculations

1. Scale: independent component preparations are M+N. Full pre-build also
   publishes M*N pair descriptors. Component preparation and pair-assembly
   operations are reported separately.
2. Reuse: modeled work is B + U + R*L, where U includes all task/harness updates
   in the configured window. Effective L mixes a measured reference time with
   an assumed cache-hit time. Zero extra modeled cache hits does not mean cold
   cache. Break-even reports the integer interval where proposed work is no
   greater than dynamic work, including never and loses-after cases.
   Decimal input values are compared as exact rationals at integer thresholds,
   so a tie at seven starts is included rather than rounded up to eight.
3. Updates: task update events are M*task_updates_per_task; harness update events
   are N*harness_updates_per_harness. Full-prebuild pair assembly updates are
   task_events*N + harness_events*M. Layer reuse reduces payload duplication;
   it does not remove pair metadata operations.

Estimated full-prebuild initial data bytes are:

    shared + d*(M*T + N*H) + (1-d)*M*N*(T+H) + M*N*metadata

Here d is an assumed global payload deduplication fraction; T and H are component
bytes. Updates use the same split between unique changed components and affected
pair payloads. Old version bytes are retained according to the explicit
retained_update_fraction. This does not model actual filesystem block sharing,
compression, deletion safety, or a garbage collector.

Concurrency only produces an ideal perfect-parallelism lower bound on total work
and an upper-bound configured writable-capacity budget. It models no queueing,
bandwidth, locks, CPU contention, mount limits or real concurrency throughput.
Size multipliers affect bytes only; users must separately adjust time proxies.

## Counterexamples and interpretation

The default profiles deliberately include a cached dynamic model with frequent
updates and a highly deduplicated, cheap full-prebuild assembly. Proposed does
not win all scenarios. Cache-hit times, deduplication, prebuild times and any
large-scale advantage are assumptions to explore, not measurements to report
as facts. Sensitivity analysis cannot establish a statistically significant
25-ms advantage from the three original small samples.

Use the real demo for feasibility, the real benchmark for observed small-scale
costs, and these projections for questions to test next. Keep their conclusions
separate.
