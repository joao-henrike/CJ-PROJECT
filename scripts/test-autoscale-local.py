import importlib.util
from pathlib import Path
import unittest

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

    def test_compose_json_variants(self):
        self.assertEqual(module.parse_rows('[{"State":"running"}]'), [{"State":"running"}])
        self.assertEqual(module.parse_rows('{"State":"running"}\n{"State":"exited"}'),
                         [{"State":"running"}, {"State":"exited"}])


if __name__ == "__main__":
    unittest.main()
