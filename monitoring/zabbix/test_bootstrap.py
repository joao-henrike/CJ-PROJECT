"""Regression tests for repeatable Zabbix provisioning without a running server."""

import importlib.util
import os
import unittest
from pathlib import Path
from unittest.mock import patch


class FakeZabbixAPI:
    def __init__(self, interfaces):
        self.interfaces = interfaces
        self.calls = []

    def call(self, method, params=None, **kwargs):
        self.calls.append((method, params))
        if method == "host.get":
            return [{"hostid": "10", "interfaces": self.interfaces}]
        return {}


class BootstrapTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        keys = {
            "ZABBIX_API_URL": "http://zabbix.invalid/api_jsonrpc.php",
            "ZABBIX_ADMIN_PASSWORD": "test-admin-secret",
            "ZABBIX_GRAFANA_PASSWORD": "test-grafana-secret",
            "ZABBIX_MARIADB_MONITOR_PASSWORD": "test-monitor-secret",
        }
        with patch.dict(os.environ, keys):
            spec = importlib.util.spec_from_file_location(
                "zabbix_bootstrap_test_target", Path(__file__).with_name("bootstrap.py")
            )
            module = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(module)
        cls.module = module

    def test_existing_interface_keeps_the_same_id(self):
        api = FakeZabbixAPI([{"interfaceid": "99", "type": "1"}])
        self.module.ensure_monitored_host(api, {"templateid": "20"}, "30")
        update = next(params for method, params in api.calls if method == "host.update")
        self.assertNotIn("interfaces", update)
        self.assertNotIn("hostinterface.create", [method for method, _ in api.calls])

    def test_missing_interface_gets_added_once(self):
        api = FakeZabbixAPI([])
        self.module.ensure_monitored_host(api, {"templateid": "20"}, "30")
        creation = next(params for method, params in api.calls if method == "hostinterface.create")
        self.assertEqual(creation["hostid"], "10")
        self.assertEqual(creation["dns"], "zabbix-agent2")


if __name__ == "__main__":
    unittest.main()
