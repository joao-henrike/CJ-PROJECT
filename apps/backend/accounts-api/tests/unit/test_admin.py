"""Guardrails for manager/supervisor policies, independent of a live MariaDB."""
import unittest
from contextlib import asynccontextmanager
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

from aurora_common.errors import AppError
from aurora_common.security import AuthenticatedUser
from accounts_api import admin


class FakeConn:
    def __init__(self, row=None):
        self.row = row
        self.queries = []

    async def execute(self, sql, params=None):
        self.queries.append((sql, params))
        return SimpleNamespace(fetchone=AsyncMock(return_value=self.row))


class FakePool:
    def __init__(self, row=None):
        self.conn = FakeConn(row)

    @asynccontextmanager
    async def connection(self):
        yield self.conn


def request(row=None):
    return SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(pool=FakePool(row))))


class PolicyTests(unittest.TestCase):
    def test_holder_masking(self):
        self.assertEqual(admin.masked_name("Maria da Silva"), "M••• d••• S•••")
        self.assertNotIn("Maria", admin.masked_name("Maria da Silva"))
        self.assertEqual(admin.masked_name(None), "Titular não divulgado")

    def test_case_reference_requires_strict_protocol(self):
        self.assertEqual(admin.validate_case({"caseRef":"SUP-2026-01",
                        "reasonCode":"customer_request"}), ("SUP-2026-01","customer_request"))
        for bad in ("short", "AB", "CASO' OR 1=1", "x" * 33, "CASE 2026", None):
            with self.subTest(value=bad), self.assertRaises(AppError):
                admin.validate_case({"caseRef":bad, "reasonCode":"customer_request"})

    def test_cannot_choose_arbitrary_reason(self):
        with self.assertRaises(AppError):
            admin.validate_case({"caseRef":"CASO-2026", "reasonCode":"access_all"})

    def test_boolean_is_not_valid_id(self):
        for bad in (0, -2, True, None, 2**32, 1.5):
            with self.subTest(value=bad), self.assertRaises(AppError):
                admin._id(bad)

    def test_no_privileged_money_or_personal_data_routes(self):
        routes = {route.path for route in admin.router.routes}
        for route in ("/admin/balances", "/admin/transactions", "/admin/customers",
                      "/admin/password-reset", "/admin/accounts"):
            self.assertNotIn(route, routes)
        self.assertIn("/admin/lookup", routes)
        self.assertIn("/admin/unfreeze-requests/{case_id}/decision", routes)


class StaffAccessTests(unittest.IsolatedAsyncioTestCase):
    async def test_reject_legacy_token_without_server_session(self):
        with self.assertRaises(AppError) as caught:
            await admin.require_staff(request(), AuthenticatedUser(customer_id=1))
        self.assertEqual(caught.exception.status_code, 403)

    async def test_customer_without_role_is_forbidden(self):
        req = request(row=None)
        user = AuthenticatedUser(customer_id=1, user_id=9, session_id="valid-sid")
        with self.assertRaises(AppError) as caught:
            await admin.require_staff(req,user)
        self.assertEqual(caught.exception.status_code,403)
        self.assertIn("r.enabled=1", req.app.state.pool.conn.queries[0][0])

    async def test_active_staff_role_from_database(self):
        req = request(row={"role":"manager"})
        user = AuthenticatedUser(customer_id=1, user_id=9, session_id="valid-sid")
        self.assertEqual(await admin.require_staff(req,user),"manager")

    async def test_stepup_missing_is_denied(self):
        user = AuthenticatedUser(customer_id=1, user_id=9, session_id="valid-sid")
        with self.assertRaises(AppError) as caught:
            await admin.require_stepup(request(row=None), user)
        self.assertEqual(caught.exception.status_code, 428)

    async def test_supervisor_operation_denied_to_manager(self):
        user = AuthenticatedUser(customer_id=1, user_id=9, session_id="valid-sid")
        with patch.object(admin,"require_staff", new_callable=AsyncMock, return_value="manager"):
            with self.assertRaises(AppError) as caught:
                await admin.authorize(request(),user,supervisor=True)
        self.assertEqual(caught.exception.status_code,403)

    async def test_action_requires_recent_same_session_case(self):
        user = AuthenticatedUser(customer_id=1, user_id=9, session_id="valid-sid")
        conn = FakeConn(row=None)
        with self.assertRaises(AppError) as caught:
            await admin._recent_lookup(conn,user,3,"CASO-01","customer_request")
        self.assertEqual(caught.exception.status_code,403)
        self.assertIn("session_id=%s", conn.queries[0][0])
        self.assertIn("INTERVAL 15 MINUTE", conn.queries[0][0])
        self.assertEqual(conn.queries[0][1],(9,"valid-sid",3,"CASO-01","customer_request"))


if __name__=="__main__":
    unittest.main()
