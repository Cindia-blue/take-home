#!/usr/bin/env python3
"""Live core demo followed by explicitly labeled offline CLI projections."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--work-dir", required=True, type=Path, help="New directory; never replaces an existing run")
    p.add_argument("--fixtures", required=True, type=Path, help="Prepared 3-task/2-harness fixtures")
    p.add_argument("--benchmark-results", required=True, type=Path, help="Historical measured summary, not a new benchmark")
    p.add_argument("--pause-seconds", type=float, default=8, help="Disclosed reading pauses, 0..12 seconds")
    a = p.parse_args()
    if not 0 <= a.pause_seconds <= 12:
        p.error("--pause-seconds must be between 0 and 12")
    for path in (a.fixtures / "fixture-index.json", a.benchmark_results):
        if not path.is_file():
            p.error("missing prepared input: " + str(path))
    work = a.work_dir.resolve()
    work.mkdir(parents=True, exist_ok=False)
    start = time.monotonic()
    events = []
    identity_file = ROOT / "SOURCE.json"
    source = (json.loads(identity_file.read_text())["commit"] if identity_file.exists()
              else subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip())

    def say(*lines):
        print("\n".join(lines), flush=True)
        time.sleep(a.pause_seconds)

    def execute(argv):
        began = time.monotonic()
        # Forward real output as it arrives; do not replay a saved transcript.
        process = subprocess.Popen([str(x) for x in argv], cwd=ROOT,
                                   stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                   text=True, bufsize=1)
        output = []
        for line in process.stdout:
            print(line, end="", flush=True)
            output.append(line)
        code = process.wait()
        events.append({"argv": [str(x) for x in argv], "exit_code": code,
                       "seconds": time.monotonic() - began, "merged_output": "".join(output)})
        (work / "commands.json").write_text(json.dumps(events, indent=2) + "\n")
        if code:
            raise RuntimeError("demo command failed; inspect exact owned resources; exit=" + str(code))

    say("RUNTIME COMPOSITION + OFFLINE MODELS | source " + source[:12],
        "First: execute the small real system. Then: run two analytical models.",
        "Models never launch 1,000 tasks or a 1-GB harness. No model result is a measurement.",
        "Reading pauses are presentation time, not benchmark samples. No audio track.")
    say("PART 1 | REAL EXECUTION NOW: 3 tasks + 2 harnesses",
        "Build 5 EROFS artifacts; represent 6 logical pairs, selected real runs only.",
        "Show private writes, A cleanup / B alive, H1 pinning / H2 update.",
        "The final comparison table is PREVIOUSLY MEASURED: 3 samples per method, not rerun here.")
    execute([sys.executable, "-u", ROOT / "demo/final.py", "--work-dir", work / "core",
             "--fixtures", a.fixtures.resolve(), "--benchmark-results", a.benchmark_results.resolve(),
             "--pause-seconds", "2"])
    say("PART 2 | OFFLINE SCALE PROJECTION - NOT A LIVE SCALE TEST",
        "CLI: python3 -m composer simulate scale --tasks 1000 --harnesses 10",
        "     --repeats 1 --profile reference-cost-proxies --output <run>/scale.json",
        "     --measurements <historical-summary.json>",
        "Measured input: old small-VM medians, dynamic 0.482s / EROFS 0.456s.",
        "ASSUMED: constant costs at scale; no updates or extra cache hits.",
        "Full-prebuild costs are hypothetical. Totals are not concurrent wall time.")
    execute([sys.executable, "-m", "composer", "simulate", "scale", "--tasks", "1000",
             "--harnesses", "10", "--repeats", "1", "--profile", "reference-cost-proxies",
             "--measurements", a.benchmark_results.resolve(),
             "--output", work / "scale.json"])
    say("SCALE INTERPRETATION | 1,010 component preparations / 10,000 logical pairs",
        "The ~7,805-start break-even depends on an unproven stable 25-ms saving.",
        "The old tiny benchmark does NOT establish a general performance win.")
    say("PART 3 | FILESYSTEM MODEL - ALL PHASE INPUTS ARE ASSUMPTIONS",
        "CLI: python3 -m composer simulate filesystem --base-only",
        "     --set harness_MB=1000 --set concurrency=100 --set reuses_per_slot=10",
        "     --output <run>/filesystem.json",
        "1 GB is decimal; 100 slots x 10 starts = 1,000 modeled starts; only 5% read.",
        "ASSUMED: 95% page-cache hits, 500 MB/s read/hash; no contention model.")
    execute([sys.executable, "-m", "composer", "simulate", "filesystem", "--base-only",
             "--set", "harness_MB=1000", "--set", "concurrency=100",
             "--set", "reuses_per_slot=10", "--output", work / "filesystem.json"])
    say("MODEL INTERPRETATION | Shared/lazy baselines can be competitive.",
        "Current EROFS still hashes/scans the whole artifact on each launch.",
        "Reused verification is a HYPOTHESIS, not implemented in the runtime.",
        "Filesystem seconds are incomplete serial budgets, NOT observed latency or throughput.",
        "Reproduce: python3 -m composer simulate <scale|filesystem> --help")
    core = json.loads((work / "core/result.json").read_text())
    scale = json.loads((work / "scale.json").read_text())
    fs = json.loads((work / "filesystem.json").read_text())
    assert core["initial_builds"] == 5 and core["logical_combinations"] == 6
    assert len(scale["scenarios"]) == len(fs["scenarios"]) == 1
    assert scale["scenarios"][0]["hypothetical_starts"] == 10000
    assert fs["scenarios"][0]["methods"]["erofs_current_checks"]["starts"] == 1000
    result = {"source": source, "elapsed_including_reading_pauses": time.monotonic() - start,
              "real_core": "PASS", "scale_cli": "PASS: projection only",
              "filesystem_cli": "PASS: uncalibrated assumptions only",
              "historical_measurements": "displayed, not rerun",
              "sha256": {str(path.relative_to(work)): hashlib.sha256(path.read_bytes()).hexdigest()
                         for path in (work / "core/result.json", work / "scale.json", work / "filesystem.json")}}
    (work / "result.json").write_text(json.dumps(result, indent=2) + "\n")
    if result["elapsed_including_reading_pauses"] >= 280:
        raise RuntimeError("combined demo exceeded its presentation budget")
    print("COMBINED DEMO PASS | real core + labeled offline models | "
          + str(round(result["elapsed_including_reading_pauses"], 1)) + " seconds including reading pauses", flush=True)
    time.sleep(3)


if __name__ == "__main__":
    main()
