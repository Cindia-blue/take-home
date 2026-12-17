#!/usr/bin/env python3
"""Arithmetic projections, not a container, OCI or production performance test."""
import argparse
import copy
import hashlib
import json
import math
from fractions import Fraction
from pathlib import Path

DEFAULTS = {
    "concurrency": 16,
    "task_updates_per_task": 0,
    "harness_updates_per_harness": 0,
    "retained_update_fraction": 1.0,
    "task_size_multiplier": 1.0,
    "harness_size_multiplier": 1.0,
    "full_prebuild_deduplication": 0.95,
    "full_prebuild_pair_assembly_seconds": 0.01,
    "full_prebuild_pair_metadata_bytes": 4096,
    "full_prebuild_reference_ready_seconds": 0.25,
    "dynamic_cache_hit_rate": 0.0,
    "proposed_cache_hit_rate": 0.0,
    "full_prebuild_cache_hit_rate": 0.0,
    "dynamic_assumed_cache_hit_ready_seconds": 0.20,
    "proposed_assumed_cache_hit_ready_seconds": 0.20,
    "full_prebuild_assumed_cache_hit_ready_seconds": 0.20,
    "writable_limit_bytes_per_runtime": 64 * 1024 * 1024,
}
FRACTIONS = {"retained_update_fraction", "full_prebuild_deduplication",
             "dynamic_cache_hit_rate", "proposed_cache_hit_rate",
             "full_prebuild_cache_hit_rate"}
INTEGERS = {"concurrency", "task_updates_per_task", "harness_updates_per_harness",
            "full_prebuild_pair_metadata_bytes", "writable_limit_bytes_per_runtime"}
COST_KEYS = {"task_build_seconds", "harness_build_seconds", "shared_build_seconds",
             "task_update_seconds", "harness_update_seconds", "task_bytes",
             "harness_bytes", "shared_bytes", "reference_ready_seconds"}


def number(value, name, minimum=0, maximum=None, integer=False):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(name + " must be numeric")
    if not math.isfinite(value) or value < minimum:
        raise ValueError(name + " is outside its finite nonnegative range")
    if maximum is not None and value > maximum:
        raise ValueError(name + " exceeds " + str(maximum))
    if integer and not isinstance(value, int):
        raise ValueError(name + " must be an integer")
    return value


def assumptions(overrides):
    unknown = set(overrides) - set(DEFAULTS)
    if unknown:
        raise ValueError("unknown assumptions: " + ", ".join(sorted(unknown)))
    result = dict(DEFAULTS, **overrides)
    for name, value in result.items():
        number(value, name, minimum=1 if name == "concurrency" else 0,
               maximum=1 if name in FRACTIONS else None, integer=name in INTEGERS)
    return result


def calibrated_costs(measured, overrides):
    """Use update medians as constant component-cost proxies, not scale measurements."""
    result = {}
    for method in ("dynamic", "proposed"):
        m = measured["methods"][method]
        u = m["updates"]
        task = u["task-change"]
        harness = u["harness-change"]
        initial = u["initial"]
        t, h = task["seconds"]["median"], harness["seconds"]["median"]
        tb, hb = task["additional_bytes"]["median"], harness["additional_bytes"]["median"]
        result[method] = {
            "task_build_seconds": t, "harness_build_seconds": h,
            "shared_build_seconds": max(0, initial["seconds"]["median"] - t - h),
            "task_update_seconds": t, "harness_update_seconds": h,
            "task_bytes": tb, "harness_bytes": hb,
            "shared_bytes": max(0, initial["additional_bytes"]["median"] - tb - hb),
            "reference_ready_seconds": m["ready_seconds"]["median"],
        }
    if set(overrides) - {"dynamic", "proposed"}:
        raise ValueError("cost overrides support dynamic and proposed only")
    for method, changes in overrides.items():
        if set(changes) - COST_KEYS:
            raise ValueError("unknown cost override for " + method)
        result[method].update(changes)
    for method, costs in result.items():
        for key, value in costs.items():
            number(value, method + "." + key)
    return result


def break_even(proposed_fixed, dynamic_fixed, proposed_per_start, dynamic_per_start):
    """Integer R >= 0 for which proposed fixed + R*L <= dynamic fixed + R*L."""
    # Treat the supplied decimal values exactly; float subtraction before ceil/floor
    # can turn the exact threshold 7 into 7.000000000000001 and return 8.
    pf, df, pl, dl = (Fraction(str(v)) for v in
                      (proposed_fixed, dynamic_fixed, proposed_per_start, dynamic_per_start))
    difference, saving = pf-df, dl-pl
    if saving == 0:
        interval = {"from": 0, "through": None} if difference <= 0 else None
    elif saving > 0:
        interval = {"from": max(0, math.ceil(difference / saving)), "through": None}
    elif difference <= 0:
        interval = {"from": 0, "through": math.floor(difference / saving)}
    else:
        interval = None
    return {
        "meaning": "non-worse aggregate modeled work, not latency or statistical evidence",
        "extra_fixed_seconds": float(difference),
        "per_start_saving_seconds": float(saving),
        "proposed_nonworse_integer_starts": interval,
    }


def project(tasks, harnesses, repeats, a, costs):
    for name, value in (("tasks", tasks), ("harnesses", harnesses), ("repeats", repeats)):
        number(value, name, minimum=1, integer=True)
    pairs = tasks * harnesses
    starts = pairs * repeats
    task_events = tasks * a["task_updates_per_task"]
    harness_events = harnesses * a["harness_updates_per_harness"]
    rows = {}
    for method in ("dynamic", "proposed", "full_prebuild"):
        # Full pre-build is a hypothetical layered model, not an observed OCI baseline.
        c = copy.copy(costs["proposed" if method == "full_prebuild" else method])
        task_bytes = c["task_bytes"] * a["task_size_multiplier"]
        harness_bytes = c["harness_bytes"] * a["harness_size_multiplier"]
        build = c["shared_build_seconds"] + tasks*c["task_build_seconds"] + harnesses*c["harness_build_seconds"]
        update = task_events*c["task_update_seconds"] + harness_events*c["harness_update_seconds"]
        component_bytes = c["shared_bytes"] + tasks*task_bytes + harnesses*harness_bytes
        update_bytes = task_events*task_bytes + harness_events*harness_bytes
        assemblies = update_assemblies = 0
        ready = c["reference_ready_seconds"]
        logical_payload_bytes = pairs * (task_bytes + harness_bytes)
        if method == "full_prebuild":
            assemblies = pairs
            update_assemblies = task_events*harnesses + harness_events*tasks
            build += assemblies*a["full_prebuild_pair_assembly_seconds"]
            update += update_assemblies*a["full_prebuild_pair_assembly_seconds"]
            d = a["full_prebuild_deduplication"]
            component_bytes = (c["shared_bytes"] + d*(tasks*task_bytes + harnesses*harness_bytes)
                               + (1-d)*logical_payload_bytes
                               + assemblies*a["full_prebuild_pair_metadata_bytes"])
            update_bytes = (d*update_bytes + (1-d)*update_assemblies*(task_bytes+harness_bytes)
                            + update_assemblies*a["full_prebuild_pair_metadata_bytes"])
            ready = a["full_prebuild_reference_ready_seconds"]
        hit_rate = a[method + "_cache_hit_rate"]
        ready = ((1-hit_rate)*ready
                 + hit_rate*a[method + "_assumed_cache_hit_ready_seconds"])
        fixed = build + update
        work = fixed + starts*ready
        rows[method] = {
            "kind": "ANALYTICAL_PROJECTION_NOT_MEASURED",
            "initial_component_preparation_jobs": tasks+harnesses,
            "initial_pair_assembly_jobs": assemblies,
            "component_update_jobs": task_events+harness_events,
            "pair_update_assembly_jobs": update_assemblies,
            "initial_build_work_seconds": build,
            "update_work_seconds": update,
            "effective_ready_seconds_per_start": ready,
            "aggregate_preparation_work_seconds": work,
            "ideal_perfect_parallelism_lower_bound_seconds": work/a["concurrency"],
            "initial_estimated_physical_bytes": component_bytes,
            "added_retained_version_bytes": update_bytes*a["retained_update_fraction"],
            "final_estimated_physical_bytes": component_bytes+update_bytes*a["retained_update_fraction"],
            "pair_logical_payload_bytes_before_dedup": logical_payload_bytes,
        }
    p, d = rows["proposed"], rows["dynamic"]
    return {
        "tasks": tasks, "harnesses": harnesses, "logical_pairs": pairs,
        "repeats_per_pair": repeats, "hypothetical_starts": starts,
        "assumptions": a,
        "maximum_active_distinct_component_mounts": min(tasks, a["concurrency"])+min(harnesses, a["concurrency"]),
        "configured_writable_capacity_upper_bound_bytes": a["concurrency"]*a["writable_limit_bytes_per_runtime"],
        "methods": rows,
        "proposed_vs_dynamic_break_even": break_even(
            p["initial_build_work_seconds"]+p["update_work_seconds"],
            d["initial_build_work_seconds"]+d["update_work_seconds"],
            p["effective_ready_seconds_per_start"], d["effective_ready_seconds_per_start"]),
        "lowest_modeled_work_method": min(rows, key=lambda k: rows[k]["aggregate_preparation_work_seconds"]),
    }


def simulate(config, measured):
    costs = calibrated_costs(measured, config.get("cost_overrides", {}))
    scenarios = []
    for profile in config["profiles"]:
        a = assumptions(dict(config.get("assumptions", {}), **profile.get("assumptions", {})))
        for scale in config["scales"]:
            for repeats in config["repeats_per_pair"]:
                row = project(scale["tasks"], scale["harnesses"], repeats, a, costs)
                row.update(profile=profile["name"], scale=scale["name"])
                scenarios.append(row)
    return {
        "kind": "ANALYTICAL_SCALE_SIMULATION_NOT_A_BENCHMARK",
        "component_cost_proxies": costs,
        "observed_reference_startup": {
            k: measured["methods"][k]["ready_seconds"] for k in ("dynamic", "proposed")},
        "observed_measurement_condition": measured["condition"],
        "limitations": [
            "Only the reference small-VM inputs were measured; every scenario output is an analytical projection.",
            "Update medians seed constant component preparation proxies; separate medians need not reconstruct measured initial pair time exactly.",
            "Cache hit rates/hit times and ALL full-prebuild costs are assumptions. A zero modeled hit rate does not mean measured inputs were cold.",
            "Full pre-build reuses component payload preparation, models pair metadata assembly and configurable physical deduplication; pair count is not physical bytes.",
            "Changing size multipliers changes estimated bytes only; time/size relationships are not calibrated.",
            "Update counts are cycles per component over the entire modeled window; ordering, cache invalidation and garbage-collection timing are not simulated.",
            "Parallel bound assumes perfect scheduling with no I/O, lock, CPU, memory or mount contention; it is not a runtime latency prediction.",
            "Configured writable capacity is a limit budget, not measured allocated RAM/storage.",
            "No container/mount/image/VM is allocated and no standard OCI performance claim is made.",
        ],
        "scenarios": scenarios,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, default=Path(__file__).with_name("scenarios.json"))
    parser.add_argument("--measurements", type=Path)
    parser.add_argument("--output", type=Path, default=Path(__file__).with_name("results.json"))
    args = parser.parse_args()
    try:
        config_bytes = args.config.read_bytes()
        config = json.loads(config_bytes)
        source = args.measurements or args.config.parent/config["source_summary"]
        measured_bytes = source.read_bytes()
        result = simulate(config, json.loads(measured_bytes))
        result["input_provenance"] = {
            "summary_sha256": hashlib.sha256(measured_bytes).hexdigest(),
            "config_sha256": hashlib.sha256(config_bytes).hexdigest(),
            "model_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            "summary_reference": config["source_summary"],
            "runtime_base_commit": "d36670606c9ab4800c1ccafe04cbbb3a5e616503",
        }
        encoded = json.dumps(result, indent=2, sort_keys=True, allow_nan=False)+"\n"
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(encoded)
    except (ValueError, KeyError, OSError) as e:
        parser.error(str(e))
    print("Wrote", len(result["scenarios"]), "analytical projections to", args.output)


if __name__ == "__main__":
    main()
