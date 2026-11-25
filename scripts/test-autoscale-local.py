import importlib.util
from pathlib import Path
import unittest
import tempfile

spec = importlib.util.spec_from_file_location("autoscale", Path(__file__).with_name("autoscale-local.py"))
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class ScaleTests(unittest.TestCase):
    def test_scale_out_requires_data_and_budget(self):
        defaults = dict(running=2, healthy=2, scraped=2, rps=50,
                        saturation=0.3, maximum=4, threshold=20, db_budget_ok=True)
        self.assertTrue(module.choose_scale(**defaults))
        for overrides in (dict(healthy=1), dict(scraped=1), dict(db_budget_ok=False),
                          dict(maximum=2), dict(rps=float("nan")), dict(rps=5)):
            self.assertFalse(module.choose_scale(**(defaults | overrides)))
        self.assertTrue(module.choose_scale(**(defaults | dict(rps=5, saturation=0.85))))

    def test_textfile_snapshot(self):
        metrics = {}
        module.record(metrics, "running_replicas", 2, "frontend")
        module.record(metrics, "cycle_success", True)
        module.record(metrics, "evaluation_valid", 0, "auth-service")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            module.publish_metrics(metrics, path)
            result = (path / "autoscaler.prom").read_text()
            self.assertIn('cjbank_autoscaler_running_replicas{service="frontend"} 2', result)
            self.assertIn('cjbank_autoscaler_cycle_success 1', result)
            self.assertIn('cjbank_autoscaler_evaluation_valid{service="auth-service"} 0', result)
            self.assertNotIn("recommended_replicas", result)
            module.publish_metrics({("cycle_success", None): 0}, path)
            self.assertNotIn("running_replicas", (path / "autoscaler.prom").read_text())
            self.assertEqual([p.name for p in path.iterdir()], ["autoscaler.prom"])
        with self.assertRaises(ValueError):
            module.record(metrics, "rps", float("nan"), "frontend")
        with self.assertRaises(ValueError):
            module.record(metrics, "rps", 1, "unexpected")

    def test_compose_json_variants(self):
        self.assertEqual(module.parse_rows('[{"State":"running"}]'), [{"State":"running"}])
        self.assertEqual(module.parse_rows('{"State":"running"}\n{"State":"exited"}'),
                         [{"State":"running"}, {"State":"exited"}])


if __name__ == "__main__":
    unittest.main()
