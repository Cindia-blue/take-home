#!/usr/bin/env python3
"""Uncalibrated filesystem cost/volume sensitivity model. No live system access."""
import argparse
import hashlib
import json
import math
from pathlib import Path

MB = 1_000_000
MODES = ("dynamic_eager", "dynamic_shared_preunpacked", "dynamic_lazy_shared",
         "erofs_current_checks", "erofs_reused_validation_hypothesis")
DEFAULTS = {
    "task_MB": 100, "harness_MB": 100, "task_files": 3000, "harness_files": 10000,
    "task_access_fraction": 0.01, "harness_access_fraction": 0.05,
    "concurrency": 10, "reuses_per_slot": 10,
    "artifact_cache_hit_rate": 1.0, "page_cache_hit_rate": 0.95,
    "materialized_cache_hit_rate": 1.0, "write_priming_hit_rate": 1.0,
    "task_materialization_fraction": 0.0,
    "materialization_disk_fraction": 1.0, "private_upper_disk_fraction": 0.0,
    "private_copyup_fraction": 0.001, "trusted_preverified_hypothesis": 0,
    "erofs_image_ratio": 1.0, "baseline_archive_ratio": 1.0,
    "encoded_metadata_bytes_per_file": 256,
    "read_MBps": 500, "write_MBps": 200, "network_MBps": 100,
    "unpack_MBps": 300, "hash_MBps": 500, "image_build_MBps": 200,
    "install_us_per_file": 50, "inventory_us_per_file": 10,
    "mount_ms": 2, "overlay_ms": 1, "runtime_ms": 100,
    "harness_updates": 0, "changed_harness_fraction": 0.01,
    "baseline_cross_version_reuse_fraction": 1.0,
}
FRACTIONS = {k for k in DEFAULTS if k.endswith(("_fraction", "_hit_rate"))}
INTEGER_KEYS = {"task_files", "harness_files", "concurrency", "reuses_per_slot",
                "trusted_preverified_hypothesis", "harness_updates",
                "encoded_metadata_bytes_per_file"}


def parameters(changes):
    if set(changes)-set(DEFAULTS):
        raise ValueError("unknown parameter: "+str(set(changes)-set(DEFAULTS)))
    p = dict(DEFAULTS, **changes)
    for k, v in p.items():
        if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v) or v < 0:
            raise ValueError("invalid finite nonnegative parameter "+k)
        if k in FRACTIONS and v > 1:
            raise ValueError("fraction exceeds one: "+k)
        if k in INTEGER_KEYS and not isinstance(v, int):
            raise ValueError("integer required: "+k)
        if (k.endswith("MBps") or k.endswith("_ratio") or
                k in ("task_MB", "harness_MB", "concurrency", "reuses_per_slot")) and v <= 0:
            raise ValueError("positive parameter required: "+k)
    if p["trusted_preverified_hypothesis"] not in (0, 1):
        raise ValueError("trusted_preverified_hypothesis must be 0 or 1")
    return p


def model(p, mode):
    if mode not in MODES:
        raise ValueError("unknown mode")
    erofs = mode.startswith("erofs_")
    eager = mode == "dynamic_eager"
    preunpacked = mode == "dynamic_shared_preunpacked"
    lazy = mode == "dynamic_lazy_shared"
    t, h = p["task_MB"]*MB, p["harness_MB"]*MB
    raw = t+h
    files = p["task_files"]+p["harness_files"]
    c, waves = p["concurrency"], p["reuses_per_slot"]
    starts = c*waves
    wt, wh = t*p["task_access_fraction"], h*p["harness_access_fraction"]
    working = wt+wh
    ratio = p["erofs_image_ratio"] if erofs else p["baseline_archive_ratio"]
    encoded = raw*ratio+files*p["encoded_metadata_bytes_per_file"]
    # One shared artifact-cache lookup/fetch group per wave. No remote lazy fetching.
    fetch = waves*(1-p["artifact_cache_hit_rate"])*encoded
    materializations = (starts if eager else
                        1+(waves-1)*(1-p["materialized_cache_hit_rate"]) if preunpacked else 0)
    materialized_unit = h+t*p["task_materialization_fraction"]
    materialized_files = p["harness_files"]+p["task_files"]*p["task_materialization_fraction"]
    materialized = materializations*materialized_unit
    unpack_seconds = materialized/(p["unpack_MBps"]*MB)
    install_seconds = materializations*materialized_files*p["install_us_per_file"]/1_000_000
    validations = (starts if mode == "erofs_current_checks" else
                   1-p["trusted_preverified_hypothesis"] if erofs else 0)
    validation_logical = validations*(encoded+raw)
    verification_seconds = (validation_logical/(p["hash_MBps"]*MB)
                            + validations*files*p["inventory_us_per_file"]/1_000_000)
    miss = 1-p["page_cache_hit_rate"]
    if erofs:
        # A full inventory scan already covers the application's subset.
        first_set = raw if validations else working
        file_reads = first_set+(starts-1)*working*miss+max(0, validations-1)*(raw-working)*miss
        hash_reads = encoded*(1+max(0, validations-1)*miss) if validations else 0
        # Same backing bytes can appear in both phases: expose bounds, not exact I/O.
        read_low = max(file_reads*ratio, hash_reads)
        read_high = file_reads*ratio+hash_reads
    else:
        archive_reads = materialized_unit*ratio*(1+max(0, materializations-1)*miss) if materializations else 0
        if lazy:
            file_reads = working*(1+(starts-1)*miss)
        else:
            # Task access is uniformly split between the prepared and base portions.
            base_working = wt*(1-p["task_materialization_fraction"])
            prepared_working = wh+wt*p["task_materialization_fraction"]
            base_reads = base_working*(1+(starts-1)*miss)
            # Each fresh materialization primes its first consumer; only consumers
            # without a fresh preparation use the ordinary page-cache hit assumption.
            prepared_reads = prepared_working*(
                materializations*(1-p["write_priming_hit_rate"])
                + (starts-materializations)*miss)
            file_reads = base_reads+prepared_reads
        read_low = read_high = archive_reads+file_reads
    upper_per_runtime = raw*p["private_copyup_fraction"]
    private_writes = starts*upper_per_runtime
    disk_materialization = materialized*p["materialization_disk_fraction"]
    disk_private = private_writes*p["private_upper_disk_fraction"]
    u = p["harness_updates"]
    reuse = p["baseline_cross_version_reuse_fraction"]
    baseline_update_unit = h*((1-reuse)+reuse*p["changed_harness_fraction"])
    harness_metadata = p["harness_files"]*p["encoded_metadata_bytes_per_file"]
    update_fraction = (1-reuse)+reuse*p["changed_harness_fraction"]
    update_published = u*(h*p["erofs_image_ratio"]+harness_metadata if erofs else
                         baseline_update_unit*p["baseline_archive_ratio"]+harness_metadata*update_fraction)
    update_installed = u*baseline_update_unit if preunpacked else 0
    update_write = update_published+update_installed*p["materialization_disk_fraction"]
    update_cpu = u*h/(p["image_build_MBps"]*MB) if erofs else 0
    # Shared pre-unpacked cache retains versions; no GC or update scheduling is modeled.
    prepared_readonly = (materialized_unit if preunpacked else 0)+update_installed
    readonly_disk = encoded+update_published+prepared_readonly*p["materialization_disk_fraction"]
    readonly_tmpfs = prepared_readonly*(1-p["materialization_disk_fraction"])
    readonly_storage = readonly_disk+readonly_tmpfs
    active_private = c*upper_per_runtime+(c*materialized_unit if eager else 0)
    active_private_disk = (c*upper_per_runtime*p["private_upper_disk_fraction"]
                           + (c*materialized_unit*p["materialization_disk_fraction"] if eager else 0))
    mount_ops = waves*(1 if eager else 2)
    components = {
        "runtime": starts*p["runtime_ms"]/1000,
        "fetch": fetch/(p["network_MBps"]*MB),
        "unpack": unpack_seconds,
        "install": install_seconds,
        "verification": verification_seconds,
        "mount": mount_ops*p["mount_ms"]/1000,
        "overlay": starts*p["overlay_ms"]/1000,
        "read_io_upper_proxy": read_high/(p["read_MBps"]*MB),
        "write_io_proxy": (fetch+disk_materialization+disk_private+update_write)/(p["write_MBps"]*MB),
        "image_update_build_proxy": update_cpu,
    }
    return {
        "kind": "UNCALIBRATED_ANALYTICAL_PROJECTION_NOT_BENCHMARK",
        "starts": starts, "waves": waves, "materialization_events": materializations,
        "full_validation_events": validations, "readonly_mount_operations": mount_ops,
        "logical_materialized_bytes": materialized,
        "logical_application_read_bytes": starts*working,
        "logical_validation_read_bytes": validation_logical,
        "fetched_encoded_bytes": fetch,
        "read_io_proxy_lower_bytes": read_low, "read_io_proxy_upper_bytes": read_high,
        "disk_backed_materialization_write_proxy_bytes": disk_materialization,
        "logical_private_upper_write_bytes": private_writes,
        "disk_backed_private_upper_write_proxy_bytes": disk_private,
        "published_update_bytes": update_published,
        "update_cpu_accounting": {
            "included_image_data_build_proxy_seconds": update_cpu,
            "baseline_pack_index_dependency_preparation_seconds": None,
            "scope": ("image-data build proxy only; metadata/publication CPU unmodeled" if erofs else
                      "baseline preparation CPU unmodeled, not zero; no complete update-cost comparison"),
        },
        "retained_readonly_storage_scope": "legacy field is logical capacity, NOT physical disk usage",
        "retained_readonly_storage_proxy_bytes": readonly_storage,
        "retained_readonly_logical_storage_proxy_bytes": readonly_storage,
        "retained_readonly_disk_backed_storage_proxy_bytes": readonly_disk,
        "retained_readonly_tmpfs_storage_proxy_bytes": readonly_tmpfs,
        "active_private_logical_storage_proxy_bytes": active_private,
        "active_private_disk_backed_storage_proxy_bytes": active_private_disk,
        "active_private_tmpfs_storage_proxy_bytes": active_private-active_private_disk,
        "shared_filedata_touch_set_proxy_bytes": raw if validations else wt*(1-p["task_materialization_fraction"]) if eager else working,
        "private_filedata_touch_set_proxy_bytes": c*(wh+wt*p["task_materialization_fraction"]) if eager else 0,
        "encoded_verification_touch_set_proxy_bytes": encoded if validations else 0,
        "phase_seconds_all_assumed": components,
        "serialized_cost_upper_proxy_seconds": sum(components.values()),
        "amortized_serialized_cost_upper_proxy_seconds": sum(components.values())/starts,
        "serialized_cost_scope": "partial assumed serial budget; NOT an upper bound on real wall time",
    }


def generate(config):
    base = config.get("base", {})
    cases = [("base", parameters(base))]
    for name, values in config.get("one_factor_sweeps", {}).items():
        for v in values:
            if v != parameters(base)[name]:
                cases.append((name+"="+str(v), parameters(dict(base, **{name: v}))))
    for row in config.get("interaction_cases", []):
        cases.append((row["name"], parameters(dict(base, **row["parameters"]))))
    return [{
        "name": name, "parameters_all_assumed": p,
        "methods": {m: model(p, m) for m in MODES},
    } for name, p in cases]


def simulate(config):
    """Return the sensitivity report without file or runtime side effects."""
    rows = generate(config)
    return {
        "kind": "UNCALIBRATED_FILESYSTEM_SENSITIVITY_MODEL",
        "measured_phase_inputs": "NONE: bandwidths, cache and phase rates were NOT separately measured",
        "model_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "config_sha256": hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest(),
        "limitations": [
            "MB means 1000000 bytes. All parameters, phase times and I/O volumes are assumptions/projections.",
            "Each case reuses one fixed pair in concurrency-sized waves; mount sharing is within a wave, not a persistent warm mount.",
            "Artifact fetches are coalesced once per wave; a miss fetches the full encoded pair, including for the local-lazy baseline.",
            "Shared pre-unpacked materialization misses coalesce within a wave, just as shared mount acquisition does.",
            "Baseline task environment is ready by default; only harness is materialized unless task_materialization_fraction is changed.",
            "Read bounds are cache-miss volume proxies; hash/file backing footprints can overlap. They are not block-device measurements.",
            "Page-cache hit rates apply after the first cold shared-data touch. Even a rate of one includes that initial touch.",
            "Phase sums assume serialization; no queueing, contention, writeback, inode-cache, readahead or real concurrent throughput model.",
            "Filedata touch sets and active private bytes are topology proxies, not measured RSS, page-cache residency or peak capacity.",
            "Current EROFS full validation behavior is represented; reused/trusted verification is hypothetical and not implemented.",
            "Lazy prior dependency preparation is outside this window; shared-preunpacked first preparation and later materialization misses are charged inside.",
            "Updates are a separate retained-publication budget; startup samples do not simulate version arrival/cache invalidation timing.",
            "Update CPU proxy omits unmeasured metadata/publish work; do not combine this with real benchmark totals as an actual ROI estimate.",
            "Baseline packaging/index/dependency update CPU is UNMODELED (null), not a claim of free updates; serial totals omit unknown phases.",
            "Readonly logical capacity is separately partitioned into assumed disk-backed CAS/prepared bytes and tmpfs prepared bytes; no actual allocation is measured.",
            "Upper cost proxy is only a chosen serial/I/O-overlap budget, not a guaranteed bound on real runtime.",
            "Tmpfs logical writes are not disk writes. Cross-version baseline reuse is a configurable assumption, not an OCI measurement.",
            "Materialized payload storage/write bytes exclude directory/inode/journal overhead; file counts affect explicit encoded metadata and CPU proxies.",
        ],
        "scenarios": rows,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path(__file__).with_name("filesystem-scenarios.json"))
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("filesystem-results.json"))
    args = parser.parse_args()
    try:
        b = args.config.read_bytes()
        result = simulate(json.loads(b))
        result["config_sha256"] = hashlib.sha256(b).hexdigest()
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False)+"\n")
    except (ValueError, KeyError, OSError) as e:
        parser.error(str(e))
    print("Wrote", len(result["scenarios"]), "filesystem sensitivity cases, no live resources")


if __name__ == "__main__":
    main()
