import importlib.util
from pathlib import Path
import unittest
import tempfile
from unittest.mock import patch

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

    def test_workload_requires_every_replica(self):
        with patch.object(module, "query", side_effect=[2, 2, 0.0]) as query:
            self.assertEqual(module.workload_rps("frontend", 2), 0.0)
            self.assertIn("bank_http_workload_requests_total", query.call_args_list[0].args[0])
            self.assertIn("and on(job,instance)", query.call_args_list[1].args[0])
        with patch.object(module, "query", side_effect=[2, 1]):
            with self.assertRaises(RuntimeError):
                module.workload_rps("frontend", 2)
        with patch.object(module, "query", side_effect=[1]):
            with self.assertRaises(RuntimeError):
                module.workload_rps("payments-service", 2)

    def test_subprocess_does_not_consume_stdin(self):
        controller = module.Controller("pqc", False, 4, 20, 20)
        with patch.object(module.subprocess, "run") as run:
            run.return_value.stdout = "ok"
            self.assertEqual(controller.run(["docker", "version"]), "ok")
            self.assertEqual(run.call_args.kwargs["stdin"], module.subprocess.DEVNULL)

    def test_compose_json_variants(self):
        self.assertEqual(module.parse_rows('[{"State":"running"}]'), [{"State":"running"}])
        self.assertEqual(module.parse_rows('{"State":"running"}\n{"State":"exited"}'),
                         [{"State":"running"}, {"State":"exited"}])


if __name__ == "__main__":
    unittest.main()
