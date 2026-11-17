"""Regression tests for safe idempotent Zabbix host provisioning.

Does not access Zabbix, the network, or a database. Run:
    python3 -m unittest discover -s monitoring/zabbix/tests -v
"""
import os
from pathlib import Path
import runpy
import unittest
from unittest.mock import patch


SOURCE = Path(__file__).resolve().parents[1] / "bootstrap.py"


class APIStub:
    def __init__(self, exists):
        self.exists = exists
        self.calls = []

    def call(self, method, params=None, **kwargs):
        self.calls.append((method, params))
        if method == "host.get":
            if self.exists:
                return [{
                    "hostid": "301",
                    "host": "bank-db-mariadb",
                    "interfaces": [{"interfaceid": "11", "type": 1}],
                }]
            return []
        if method == "host.create":
            return {"hostids": ["301"]}
        if method == "host.update":
            return {"hostids": ["301"]}
        raise AssertionError(f"Unexpected API method: {method}")


class HostProvisioningTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        env = {
            "ZABBIX_API_URL": "http://zabbix.invalid/api_jsonrpc.php",
            "ZABBIX_ADMIN_PASSWORD": "test-only",
            "ZABBIX_GRAFANA_PASSWORD": "test-only",
            "ZABBIX_MARIADB_MONITOR_PASSWORD": "test-only",
        }
        with patch.dict(os.environ, env):
            cls.bootstrap = runpy.run_path(str(SOURCE), run_name="zabbix_bootstrap_tests")

    def test_existing_host_preserves_interface_bound_to_items(self):
        api = APIStub(exists=True)
        self.bootstrap["ensure_monitored_host"](
            api, {"templateid": "22"}, "33"
        )
        updates = [params for name, params in api.calls if name == "host.update"]
        self.assertEqual(len(updates), 1)
        self.assertNotIn("interfaces", updates[0])
        self.assertEqual(updates[0]["hostid"], "301")
        self.assertEqual(updates[0]["templates"], [{"templateid": "22"}])
        self.assertEqual(updates[0]["groups"], [{"groupid": "33"}])
        self.assertTrue(any(x["macro"] == "{$MYSQL.DSN}" for x in updates[0]["macros"]))

    def test_new_host_receives_agent_interface(self):
        api = APIStub(exists=False)
        self.bootstrap["ensure_monitored_host"](
            api, {"templateid": "22"}, "33"
        )
        creates = [params for name, params in api.calls if name == "host.create"]
        self.assertEqual(len(creates), 1)
        self.assertEqual(
            creates[0]["interfaces"][0]["dns"], "zabbix-agent2"
        )
        self.assertEqual(creates[0]["templates"], [{"templateid": "22"}])

    def test_repeat_provisioning_uses_update_without_interface_mutation(self):
        api = APIStub(exists=True)
        for _ in range(2):
            self.bootstrap["ensure_monitored_host"](
                api, {"templateid": "22"}, "33"
            )
        self.assertEqual(
            [name for name, _ in api.calls if name == "host.update"],
            ["host.update", "host.update"],
        )
        self.assertFalse(any(
            "interfaces" in params
            for name, params in api.calls if name == "host.update"
        ))


if __name__ == "__main__":
    unittest.main()
