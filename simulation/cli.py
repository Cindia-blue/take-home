"""Shared offline CLI, available through composer or python -m simulation."""
import argparse
import copy
import hashlib
import json
from pathlib import Path

from . import filesystem_model as fs
from . import scale_model as scale

HERE = Path(__file__).resolve().parent


def add_commands(parser):
    commands = parser.add_subparsers(dest="model", required=True)
    for name, config in (("scale", "scenarios.json"),
                         ("filesystem", "filesystem-scenarios.json")):
        p = commands.add_parser(name, help="Offline " + name + " projections, not a benchmark")
        p.add_argument("--config", type=Path, default=HERE / config, help="Scenario JSON")
        p.add_argument("--output", type=Path, default=Path(".work/simulation") / (name + ".json"),
                       help="Output JSON (relative to current directory)")
        p.add_argument("--force", action="store_true", help="Explicitly replace an existing output")
        p.add_argument("--set", action="append", default=[], metavar="KEY=JSON",
                       help="Override a numeric assumption in EVERY selected scenario; repeatable")
        p.add_argument("--list-parameters", action="store_true", help="List valid keys/defaults and exit")
        p.add_argument("--json", action="store_true", help="Also print the complete report as JSON")
        if name == "scale":
            p.add_argument("--measurements", type=Path, help="Measured summary JSON; default from config")
            p.add_argument("--tasks", type=int, help="Custom task count; requires --harnesses")
            p.add_argument("--harnesses", type=int, help="Custom harness count; requires --tasks")
            p.add_argument("--repeats", type=int, nargs="+", help="Starts per logical pair, e.g. 1 10 100")
            p.add_argument("--profile", action="append", help="Select named config profile; repeatable")
            p.add_argument("--cost", action="append", default=[], metavar="METHOD.KEY=JSON",
                           help="Override dynamic/proposed cost proxies; repeatable; marks input as assumed")
        else:
            p.add_argument("--base-only", action="store_true", help="Run one base case, without configured sweeps")
            p.add_argument("--case", action="append", help="Select generated case name; repeatable")
    return parser


def assignments(items):
    result = {}
    for item in items:
        key, separator, value = item.partition("=")
        if not separator or not key:
            raise ValueError("expected KEY=JSON: " + item)
        if key in result:
            raise ValueError("duplicate override: " + key)
        result[key] = json.loads(value)
    return result


def select(rows, field, names):
    if not names:
        return rows
    unknown = set(names) - {r[field] for r in rows}
    if unknown:
        raise ValueError("unknown " + field + ": " + ", ".join(sorted(unknown)))
    return [r for r in rows if r[field] in names]


def sha(data):
    return hashlib.sha256(data).hexdigest()


def parameter_list(model):
    defaults = scale.DEFAULTS if model == "scale" else fs.DEFAULTS
    print("Assumptions (not measurements); --set KEY=JSON overrides every selected scenario:")
    for key, value in sorted(defaults.items()):
        print(f"  {key}={json.dumps(value)}")
    if model == "scale":
        print("Cost proxy keys (--cost dynamic.KEY=JSON or proposed.KEY=JSON):")
        print("  " + ", ".join(sorted(scale.COST_KEYS)))
    else:
        print("Units: MB=1,000,000 bytes; *_MBps=MB/s; *_ms=milliseconds; *_us_per_file=microseconds/file.")
        print("trusted_preverified_hypothesis=1 is NOT implemented in the runtime.")


def run(args):
    if args.list_parameters:
        parameter_list(args.model)
        return 0
    config_bytes = args.config.read_bytes()
    config = json.loads(config_bytes)
    changes = assignments(args.set)
    protected = [args.config.resolve(), Path(__file__).resolve(),
                 Path(scale.__file__).resolve(), Path(fs.__file__).resolve()]
    provenance = {"config_sha256": sha(config_bytes), "assumption_overrides": changes}
    if args.model == "scale":
        scale.assumptions(changes)
        if (args.tasks is None) != (args.harnesses is None):
            raise ValueError("--tasks and --harnesses must be supplied together")
        if args.tasks is not None:
            config["scales"] = [{"name": "cli", "tasks": args.tasks, "harnesses": args.harnesses}]
        if args.repeats is not None:
            config["repeats_per_pair"] = args.repeats
        config["profiles"] = select(config["profiles"], "name", args.profile)
        for profile in config["profiles"]:
            profile["assumptions"] = dict(profile.get("assumptions", {}), **changes)
        costs = assignments(args.cost)
        overrides = copy.deepcopy(config.get("cost_overrides", {}))
        for key, value in costs.items():
            method, separator, field = key.partition(".")
            if not separator or method not in ("dynamic", "proposed") or field not in scale.COST_KEYS:
                raise ValueError("cost must be dynamic.KEY or proposed.KEY; see --list-parameters")
            overrides.setdefault(method, {})[field] = value
        config["cost_overrides"] = overrides
        source = args.measurements or args.config.parent / config["source_summary"]
        measured_bytes = source.read_bytes()
        protected.append(source.resolve())
        report = scale.simulate(config, json.loads(measured_bytes))
        provenance.update(summary_sha256=sha(measured_bytes), cost_overrides=overrides,
                          model_sha256=sha(Path(scale.__file__).read_bytes()))
        report["input_classification"] = {
            "measured_reference": "Small-VM medians in the hashed summary, not scale measurements",
            "assumed": "All scale extrapolation, cache/prebuild parameters and cost overrides",
            "effective_cost_overrides": overrides,
        }
    else:
        fs.parameters(changes)
        config["base"] = dict(config.get("base", {}), **changes)
        # Explicit overrides win over sweep/interaction values as the help promises.
        for key in changes:
            config.get("one_factor_sweeps", {}).pop(key, None)
        for case in config.get("interaction_cases", []):
            case["parameters"] = dict(case["parameters"], **changes)
        if args.base_only:
            config["one_factor_sweeps"] = {}
            config["interaction_cases"] = []
        report = fs.simulate(config)
        report["scenarios"] = select(report["scenarios"], "name", args.case)
        provenance["model_sha256"] = sha(Path(fs.__file__).read_bytes())
    if not report["scenarios"]:
        raise ValueError("no scenarios selected")
    report["effective_config"] = config
    report["input_provenance"] = dict(provenance,
        effective_config_sha256=sha(json.dumps(config, sort_keys=True, allow_nan=False).encode()),
        cli_sha256=sha(Path(__file__).read_bytes()))
    target = args.output.resolve()
    if target in protected:
        raise ValueError("output must not replace a configuration, measurement or model input")
    encoded = json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n"
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w" if args.force else "x") as f:
        f.write(encoded)
    if args.json:
        print(encoded, end="")
    else:
        print(report["kind"])
        print(f"Wrote {len(report['scenarios'])} scenarios to {args.output}; no live resources used.")
        if args.model == "scale":
            print("Preview (modeled aggregate seconds, NOT latency/throughput):")
            for row in report["scenarios"][:5]:
                totals = ", ".join(f"{k}={v['aggregate_preparation_work_seconds']:.3f}s"
                                   for k, v in row["methods"].items())
                print(f"  {row['tasks']}x{row['harnesses']} repeats={row['repeats_per_pair']} {row['profile']}: {totals}")
                interval = row["proposed_vs_dynamic_break_even"]["proposed_nonworse_integer_starts"]
                print(f"    proposed non-worse than dynamic at integer starts: {interval} (assumption-dependent)")
        else:
            print("ALL phase inputs are assumptions; partial serial budgets are NOT real wall times.")
            for name, row in report["scenarios"][0]["methods"].items():
                print(f"  {name}: {row['serialized_cost_upper_proxy_seconds']:.3f}s assumed partial budget")
        print("Full assumptions, limitations, input hashes and every scenario are in the JSON output.")
    return 0


def main(argv=None):
    parser = add_commands(argparse.ArgumentParser(description=__doc__))
    args = parser.parse_args(argv)
    try:
        return run(args)
    except (ValueError, KeyError, OSError, TypeError) as e:
        parser.error(str(e))


if __name__ == "__main__":
    raise SystemExit(main())
