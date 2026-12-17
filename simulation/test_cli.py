"""Subprocess checks for reproducibility, override precedence and offline routing."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from simulation import filesystem_model, scale_model

ROOT = Path(__file__).resolve().parents[1]


class SimulationCLITests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.cwd = Path(self.temp.name)

    def cli(self, *args, composer=False, ok=True):
        command = [sys.executable, "-m", "composer" if composer else "simulation"]
        if composer:
            command += ["--state-dir", str(self.cwd / "must-not-exist"), "simulate"]
        result = subprocess.run(command + list(args), cwd=self.cwd, capture_output=True,
                                text=True, env=dict(os.environ, PYTHONPATH=str(ROOT)))
        if ok:
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        else:
            self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse((self.cwd / "must-not-exist").exists())
        return result

    def test_composer_scale_works_outside_repository_and_preserves_provenance(self):
        out = self.cwd / "scale.json"
        self.cli("scale", "--tasks", "1000", "--harnesses", "10", "--repeats", "1", "10",
                 "--profile", "reference-cost-proxies", "--set", "concurrency=4",
                 "--output", str(out), composer=True)
        data = json.loads(out.read_text())
        self.assertEqual(len(data["scenarios"]), 2)
        self.assertEqual([r["hypothetical_starts"] for r in data["scenarios"]], [10000, 100000])
        self.assertTrue(all(r["assumptions"]["concurrency"] == 4 for r in data["scenarios"]))
        effective = json.dumps(data["effective_config"], sort_keys=True, allow_nan=False).encode()
        self.assertEqual(data["input_provenance"]["effective_config_sha256"], hashlib.sha256(effective).hexdigest())
        self.assertIn("not scale measurements", data["input_classification"]["measured_reference"])

    def test_explicit_cache_and_cost_overrides_win_over_profile(self):
        out = self.cwd / "cost.json"
        self.cli("scale", "--profile", "cached-dynamic-with-frequent-updates",
                 "--set", "dynamic_cache_hit_rate=0", "--cost", "dynamic.reference_ready_seconds=9",
                 "--output", str(out))
        data = json.loads(out.read_text())
        self.assertTrue(all(r["methods"]["dynamic"]["effective_ready_seconds_per_start"] == 9
                            for r in data["scenarios"]))
        self.assertEqual(data["input_classification"]["effective_cost_overrides"],
                         {"dynamic": {"reference_ready_seconds": 9}})

    def test_custom_config_and_measurement_file_are_reproducible_and_protected(self):
        config = self.cwd / "custom.json"
        original = json.loads((ROOT / "simulation/scenarios.json").read_text())
        original["source_summary"] = "not-here.json"
        config.write_text(json.dumps(original))
        measurements = self.cwd / "measured.json"
        raw = (ROOT / "evidence/Benchmark/ace62ac/summary.json").read_bytes()
        measurements.write_bytes(raw)
        self.cli("scale", "--config", str(config), "--measurements", str(measurements),
                 "--output", "custom-output.json")
        report = json.loads((self.cwd / "custom-output.json").read_text())
        self.assertEqual(report["input_provenance"]["summary_sha256"], hashlib.sha256(raw).hexdigest())
        self.cli("scale", "--config", str(config), "--measurements", str(measurements),
                 "--output", str(measurements), "--force", ok=False)
        self.assertEqual(measurements.read_bytes(), raw)

    def test_filesystem_override_wins_over_sweeps_and_interactions(self):
        out = self.cwd / "fs.json"
        self.cli("filesystem", "--set", "concurrency=3", "--set", "private_upper_disk_fraction=0",
                 "--output", str(out), composer=True)
        data = json.loads(out.read_text())
        self.assertTrue(all(r["parameters_all_assumed"]["concurrency"] == 3 for r in data["scenarios"]))
        self.assertIn("NOT separately measured", data["measured_phase_inputs"])
        self.assertTrue(all(m["disk_backed_private_upper_write_proxy_bytes"] == 0
                            for r in data["scenarios"] for m in r["methods"].values()))

    def test_base_only_and_case_selection_json_stdout(self):
        result = self.cli("filesystem", "--base-only", "--case", "base", "--json",
                          "--set", "harness_MB=1000", "--output", "one.json")
        data = json.loads(result.stdout)
        self.assertEqual(len(data["scenarios"]), 1)
        self.assertEqual(data["scenarios"][0]["parameters_all_assumed"]["harness_MB"], 1000)
        self.assertEqual(json.loads((self.cwd / "one.json").read_text()), data)

    def test_invalid_inputs_do_not_create_report(self):
        for args in [("scale", "--tasks", "2"),
                     ("scale", "--tasks", "0", "--harnesses", "2"),
                     ("scale", "--profile", "missing"),
                     ("scale", "--cost", "full_prebuild.reference_ready_seconds=1"),
                     ("scale", "--set", "concurrency=true"),
                     ("scale", "--repeats", "0"),
                     ("filesystem", "--set", "page_cache_hit_rate=2"),
                     ("filesystem", "--set", "unknown=1"),
                     ("filesystem", "--case", "missing"),
                     ("filesystem", "--set", "task_MB=1", "--set", "task_MB=2")]:
            with self.subTest(args=args):
                self.cli(*args, "--output", "invalid.json", ok=False)
                self.assertFalse((self.cwd / "invalid.json").exists())

    def test_overwrite_is_explicit_and_inputs_are_protected(self):
        out = self.cwd / "keep.json"
        out.write_text("keep me")
        self.cli("scale", "--output", str(out), ok=False)
        self.assertEqual(out.read_text(), "keep me")
        self.cli("scale", "--output", str(out), "--force")
        self.assertEqual(len(json.loads(out.read_text())["scenarios"]), 45)
        config = self.cwd / "config.json"
        original = (ROOT / "simulation/filesystem-scenarios.json").read_bytes()
        config.write_bytes(original)
        self.cli("filesystem", "--config", str(config), "--output", str(config), "--force", ok=False)
        self.assertEqual(config.read_bytes(), original)

    def test_help_and_parameter_listing_have_no_output_side_effects(self):
        for model in ("scale", "filesystem"):
            result = self.cli(model, "--list-parameters", composer=True)
            self.assertIn("concurrency=", result.stdout)
            self.assertIn("Assumptions", result.stdout)
            self.assertIn("--set", self.cli(model, "--help").stdout)
        self.assertEqual(list(self.cwd.iterdir()), [])

    def test_historical_numeric_results_remain_reproducible(self):
        folder = ROOT / "simulation"
        config = json.loads((folder / "scenarios.json").read_text())
        measured = json.loads((folder / config["source_summary"]).read_text())
        historical = json.loads((folder / "results.json").read_text())
        self.assertEqual(scale_model.simulate(config, measured)["scenarios"], historical["scenarios"])
        fs_config = json.loads((folder / "filesystem-scenarios.json").read_text())
        fs_history = json.loads((folder / "filesystem-results.json").read_text())
        self.assertEqual(filesystem_model.simulate(fs_config)["scenarios"], fs_history["scenarios"])


if __name__ == "__main__":
    unittest.main()
