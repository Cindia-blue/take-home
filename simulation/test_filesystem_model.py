import unittest
from filesystem_model import MB, model, parameters


class FilesystemModelTests(unittest.TestCase):
    def test_eager_materialization_repeats_but_shared_cache_can_avoid_it(self):
        p = parameters({"concurrency": 10, "reuses_per_slot": 10})
        eager, shared = (model(p, m) for m in ("dynamic_eager", "dynamic_shared_preunpacked"))
        self.assertEqual(eager["logical_materialized_bytes"], 100*p["harness_MB"]*MB)
        self.assertEqual(shared["materialization_events"], 1)
        self.assertEqual(model(p, "erofs_current_checks")["logical_materialized_bytes"], 0)

    def test_tmpfs_does_not_claim_disk_writes(self):
        p = parameters({"materialization_disk_fraction": 0, "private_upper_disk_fraction": 0})
        r = model(p, "dynamic_eager")
        self.assertGreater(r["logical_materialized_bytes"], 0)
        self.assertEqual(r["disk_backed_materialization_write_proxy_bytes"], 0)
        self.assertEqual(r["disk_backed_private_upper_write_proxy_bytes"], 0)
        self.assertEqual(r["active_private_disk_backed_storage_proxy_bytes"], 0)
        self.assertEqual(r["active_private_tmpfs_storage_proxy_bytes"], r["active_private_logical_storage_proxy_bytes"])

    def test_shared_materialization_misses_coalesce_within_concurrent_wave(self):
        p = parameters({"materialized_cache_hit_rate": 0, "concurrency": 10, "reuses_per_slot": 10})
        shared = model(p, "dynamic_shared_preunpacked")
        eager = model(p, "dynamic_eager")
        self.assertEqual(shared["materialization_events"], 10)
        self.assertEqual(eager["materialization_events"], 100)

    def test_full_checks_touch_all_data_even_for_small_application_working_set(self):
        p = parameters({"harness_MB": 1000, "harness_access_fraction": 0.05})
        current = model(p, "erofs_current_checks")
        self.assertEqual(current["full_validation_events"], 100)
        self.assertEqual(current["shared_filedata_touch_set_proxy_bytes"], 1100*MB)
        self.assertGreater(current["logical_validation_read_bytes"], current["logical_application_read_bytes"])

    def test_lazy_baseline_can_match_preverified_erofs_in_this_model(self):
        p = parameters({"trusted_preverified_hypothesis": 1, "page_cache_hit_rate": 0})
        lazy, e = (model(p, m) for m in ("dynamic_lazy_shared", "erofs_reused_validation_hypothesis"))
        self.assertEqual(lazy["serialized_cost_upper_proxy_seconds"], e["serialized_cost_upper_proxy_seconds"])
        self.assertEqual(lazy["retained_readonly_storage_proxy_bytes"], e["retained_readonly_storage_proxy_bytes"])

    def test_full_image_fetch_is_not_working_set_fetch(self):
        p = parameters({"artifact_cache_hit_rate": 0, "harness_access_fraction": 0.001})
        e = model(p, "erofs_reused_validation_hypothesis")
        encoded = 200*MB+13000*p["encoded_metadata_bytes_per_file"]
        self.assertEqual(e["fetched_encoded_bytes"], p["reuses_per_slot"]*encoded)

    def test_cache_reduces_io_proxy_not_repeated_validation_cpu(self):
        a = model(parameters({"page_cache_hit_rate": 0}), "erofs_current_checks")
        b = model(parameters({"page_cache_hit_rate": 1}), "erofs_current_checks")
        self.assertLess(b["read_io_proxy_upper_bytes"], a["read_io_proxy_upper_bytes"])
        self.assertEqual(a["phase_seconds_all_assumed"]["verification"], b["phase_seconds_all_assumed"]["verification"])

    def test_invalid_parameters_rejected(self):
        for values in [{"concurrency": 0}, {"read_MBps": 0}, {"page_cache_hit_rate": 2},
                       {"harness_files": True}, {"trusted_preverified_hypothesis": 2}]:
            with self.subTest(values=values), self.assertRaises(ValueError):
                parameters(values)

    def test_immutable_harness_update_includes_full_image_metadata(self):
        p = parameters({"harness_updates": 2, "changed_harness_fraction": 0.001})
        e = model(p, "erofs_current_checks")
        self.assertEqual(e["published_update_bytes"],
                         2*(p["harness_MB"]*MB*p["erofs_image_ratio"]
                            + p["harness_files"]*p["encoded_metadata_bytes_per_file"]))

    def test_shared_prepared_storage_includes_materialized_task_fraction(self):
        p = parameters({"task_MB": 2, "harness_MB": 3, "task_files": 0, "harness_files": 0,
                        "encoded_metadata_bytes_per_file": 0, "task_materialization_fraction": 1,
                        "task_access_fraction": 1, "harness_access_fraction": 1,
                        "concurrency": 1, "reuses_per_slot": 1, "page_cache_hit_rate": 0})
        shared = model(p, "dynamic_shared_preunpacked")
        eager = model(p, "dynamic_eager")
        self.assertEqual(shared["retained_readonly_storage_proxy_bytes"], 10*MB)
        self.assertEqual(shared["read_io_proxy_upper_bytes"], 5*MB)
        self.assertEqual(eager["shared_filedata_touch_set_proxy_bytes"], 0)
        self.assertEqual(eager["private_filedata_touch_set_proxy_bytes"], 5*MB)

    def test_each_shared_rematerialization_reprimes_first_reader(self):
        p = parameters({"task_access_fraction": 0, "harness_access_fraction": 1,
                        "concurrency": 1, "reuses_per_slot": 2,
                        "materialized_cache_hit_rate": 0, "page_cache_hit_rate": 0,
                        "write_priming_hit_rate": 1})
        shared = model(p, "dynamic_shared_preunpacked")
        eager = model(p, "dynamic_eager")
        self.assertEqual(shared["materialization_events"], 2)
        self.assertEqual(shared["read_io_proxy_upper_bytes"], 200*MB)
        self.assertEqual(shared["read_io_proxy_upper_bytes"], eager["read_io_proxy_upper_bytes"])

    def test_shared_readonly_tmpfs_is_not_disk_capacity(self):
        p = parameters({"materialization_disk_fraction": 0, "harness_updates": 2})
        shared = model(p, "dynamic_shared_preunpacked")
        self.assertEqual(shared["retained_readonly_storage_proxy_bytes"],
                         shared["retained_readonly_logical_storage_proxy_bytes"])
        self.assertEqual(shared["retained_readonly_logical_storage_proxy_bytes"],
                         shared["retained_readonly_disk_backed_storage_proxy_bytes"]
                         + shared["retained_readonly_tmpfs_storage_proxy_bytes"])
        self.assertGreater(shared["retained_readonly_tmpfs_storage_proxy_bytes"], 0)

    def test_baseline_update_preparation_is_unknown_not_measured_zero(self):
        r = model(parameters({"harness_updates": 1}), "dynamic_lazy_shared")
        self.assertIsNone(r["update_cpu_accounting"]["baseline_pack_index_dependency_preparation_seconds"])
        self.assertIn("unmodeled, not zero", r["update_cpu_accounting"]["scope"])


if __name__ == "__main__":
    unittest.main()
