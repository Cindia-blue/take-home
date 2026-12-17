# Filesystem mechanism sensitivity model

This complements the original scale model; it does not replace its results.
Every filesystem phase parameter is an assumption. The real benchmark did not
isolate fetch, unpack, install, hash, mount, overlay, read or write times. This
model is not calibrated to, or additional evidence for, the observed 25-ms gap.

    python3 -m composer simulate filesystem
    python3 -m unittest discover -s simulation -p 'test_*.py' -v

CLI default output: .work/simulation/filesystem.json (existing output needs
--force). The checked-in filesystem-results.json is historical model output.
Use --base-only and repeatable --set KEY=JSON for a single controlled case;
--list-parameters prints all valid keys/defaults. See README.md in this directory
for examples. Filesystem scenario sizes use decimal
MB/GB. One-factor sweeps explore task/harness sizes, file counts, concurrency,
reuse, page-cache hits, updates and application working-set fractions; four
explicit interactions supplement them. This is not an exhaustive Cartesian
experiment. Edit filesystem-scenarios.json to explore other combinations.

## Five pathways

- dynamic_eager: each runtime materializes and installs the harness.
- dynamic_shared_preunpacked: a prepared shared harness can be reused; a miss
  repeats materialization. Its first preparation is charged within the window.
- dynamic_lazy_shared: an already prepared local indexed/lazy lower; no complete
  unpack/install inside the window. Prior preparation is not free in reality.
- erofs_current_checks: no unpack, but full encoded-image hashing and inventory
  hashing/metadata work per launch, as in the current prototype.
- erofs_reused_validation_hypothesis: verify once, or use a trusted preverified
  component if explicitly selected. This policy is NOT implemented/accepted by
  the runtime. Integrity, immutable storage and invalidation need separate design.

Avoided unpack alone is not a guaranteed total win. For the 1-GB harness/50-MB
application example, the current verification pathway still examines the whole
component. Cached verification can change that tradeoff, while a lazy/shared
baseline can have the same working-set advantage. No approach is designated a
measured winner here.

## Accounting and equations

There is one fixed pair. C concurrent slots each launch K times; R=C*K starts.
There are K overlap waves. Lower mounts can be shared within a wave but are not
retained after the last consumer. All modes coalesce an artifact fetch per wave;
an artifact miss fetches the entire encoded pair. This does not model remote
chunk streaming or claim that direct mount avoids downloading its backing image.

For each pathway the serial proxy sums runtime, fetch, unpack, install,
verification, mount, overlay and read/write I/O budgets. Bytes/assumed bandwidth
give phase costs; file counts add assumed per-file CPU costs. These are serial
budget proxies, not latency, p95, throughput or CPU measurements. No contention,
queueing, read-ahead, writeback or actual scheduler is simulated.
The field named serialized_cost_upper_proxy_seconds is NOT a mathematical upper
bound on real wall time. It is a partial serial budget under the chosen rates and
I/O overlap convention; unknown costs are omitted.

Eager materialization events=R. Shared-preunpacked events=1+(K-1)*(1-hit):
cache misses coalesce across the C overlapping consumers of one wave, giving
the baseline the same within-wave sharing opportunity as EROFS mount acquisition.
Application logical reads=R*working-set bytes. EROFS full-check launches hash both
the encoded image and all inventory data; an inventory scan already contains the
application subset. Hash-image and file-data cache-miss footprints may overlap:
the model reports max(footprints) and sum(footprints) as lower/upper read proxies,
and explicitly uses the upper proxy for its conservative serial budget.
These are not actual device reads.
Page-cache hit rates describe repeated touches after the first cold touch, even
at a rate of 100%; they do not mean the entire window starts with warm pages.

Private unpack output is assumed write-primed according to its explicit
write_priming_hit_rate, rather than forcing another disk read of freshly written
pages. Every fresh materialization primes its first consumer; remaining consumers
use the page-cache assumption. If task data is also materialized, task accesses
are split uniformly between that prepared fraction and the shared base, and the
prepared task bytes count toward the extra readonly/private storage.
Logical writes and disk-backed fractions are separate. The actual Demo
uses tmpfs private uppers; logical writes there cannot be claimed as disk-write
savings. Cache-touch sets are topology estimates, not RSS/resident page counts.
Ordinary shared OverlayFS lower files can also share page cache.

Read-only image storage, active private logical/disk-backed/tmpfs storage,
publication updates and runtime
writes are separate fields. Updates retain all published versions and are a
separate budget; this model does not schedule update arrivals or cache invalidation.
EROFS publication rewrites the harness image; baseline cross-version payload
reuse is configurable. There is no actual GC or runtime resource interaction.
The legacy retained_readonly_storage_proxy_bytes field is logical payload
capacity. Explicit logical, disk-backed and tmpfs fields now partition it.
Encoded CAS/published inputs are assumed disk-backed; prepared readonly data
uses materialization_disk_fraction, just like its writes.

Update accounting is deliberately incomplete. The EROFS image data-build proxy
is charged, but baseline packaging, index generation and dependency-preparation
CPU are UNMODELED, represented by null and an explicit status, not measured zero.
Image metadata/publication CPU is also unmodeled. Do not interpret these serial
budgets as a complete end-to-end update comparison; do not invent costs merely
to make one approach win.
Materialized payload bytes exclude directory, inode and journal allocations.
File counts influence the explicit encoded-metadata and per-file CPU assumptions;
they do not turn this estimate into a complete filesystem space/I/O measurement.

## Why this is useful, and what to measure next

Use sensitivity results to select a real experiment, not to assert an advantage:
vary full validation, working set, repeated unpack, pre-unpacked sharing, file
counts and tmpfs/disk placement. Then measure phase timers, logical filesystem
operations, actual device writes/reads, residency and controlled cache conditions.
Prepared source/image/fetch bytes, dependency correctness, security limits and
integrity policies must match. Shared page cache is not unique to EROFS.

Mechanism references (not performance measurements of this prototype):

- Linux OverlayFS: https://docs.kernel.org/6.8/filesystems/overlayfs.html
- EROFS documentation: https://www.kernel.org/doc/html/latest/filesystems/erofs.html
  (latest features need version checks; this model does not assume new cross-mount
  inode-sharing features exist on the Demo's 6.8 kernel).
- Docker OverlayFS page-cache/copy-up discussion:
  https://docs.docker.com/engine/storage/drivers/overlayfs-driver/

The independent main delivery and the original scale simulator remain unchanged.
