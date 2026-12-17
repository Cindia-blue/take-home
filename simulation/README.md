# Standalone scale cost model

This is an analytical extension, separate from the accepted runtime and recorded
demo. It launches no containers, reads no live runtime state, and builds no images.
Outputs are projections, including the row with the same dimensions as the real
3-by-2 demo. They are not measured large-scale performance.

Run with the Python standard library:

    python3 simulation/scale_model.py
    python3 -m unittest discover -s simulation -p 'test_*.py' -v

The default generates 45 scenarios in results.json. Changing scales changes a few
scalar calculations; even the 10-million-pair case never allocates a pair list.
Edit scenarios.json, or pass --config, --measurements and --output.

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
