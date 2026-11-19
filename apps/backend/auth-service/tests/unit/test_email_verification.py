"""Fluxo de cadastro por email, telefone normalizado e limites de OTP (sem SMTP real)."""
import unittest
import smtplib
from unittest.mock import patch
from datetime import datetime, timedelta, timezone

from aurora_common.errors import AppError
from aurora_common.security import TokenService
from auth_service.email_verification import (
    EmailSignupService, SMTPEmailSender, normalize_email, normalize_phone,
)
from auth_service.payloads import SignupData
from auth_service.services import AuthService
from tests.unit.fakes import FakeDatabase, FakeHasher, RecordingMetrics, Store

SECRET = "email-signup-test-secret-with-more-than-thirtytwo-characters"


class FakeSender:
    configured = True

    def __init__(self):
        self.sent: list[tuple[str, str]] = []
        self.fail = False

    async def send_code(self, to, code):
        if self.fail:
            raise RuntimeError("simulated SMTP unavailable")
        self.sent.append((to, code))


class ValidationTests(unittest.TestCase):
    def test_email_normalization(self):
        self.assertEqual(normalize_email("  JOAO+Teste@Exemplo.com "), "joao+teste@exemplo.com")
        for invalid in ("", "abc", "@dominio.com", "nome@dominio", "a..b@dominio.com", 10,
                        "a" * 162 + "@example.com", "a@dominio..com"):
            with self.subTest(invalid=invalid):
                self.assertIsNone(normalize_email(invalid))

    def test_phone_normalization(self):
        for value, expected in (
            ("(11) 99999-9999", "+5511999999999"),
            ("+55 11 99999-9999", "+5511999999999"),
            ("1133334444", "+551133334444"),
            ("+12025550123", "+12025550123"),
        ):
            self.assertEqual(normalize_phone(value), expected)
        for value in ("11", "001234567890", "00000000000", "1191234567", "+5500000000000", [], None):
            with self.subTest(value=value):
                self.assertIsNone(normalize_phone(value))

    def test_smtp_not_configured_does_not_fall_back_to_plaintext(self):
        sender = SMTPEmailSender(
            host="", port=587, username=None, password=None, from_email="naoresponder@cjbank.test"
        )
        self.assertFalse(sender.configured)

    def test_smtp_rejects_partial_credentials(self):
        sender = SMTPEmailSender(
            host="smtp.example.test", port=587, username="user", password=None,
            from_email="noreply@example.test",
        )
        self.assertFalse(sender.configured)

    @patch("auth_service.email_verification.smtplib.SMTP")
    def test_smtp_starttls_before_auth_and_send(self, smtp_factory):
        sender = SMTPEmailSender(
            host="smtp.example.test", port=587, username="user", password="test-only",
            from_email="noreply@example.test",
        )
        smtp = smtp_factory.return_value
        smtp.send_message.return_value = {}
        sender._send("recipient@example.test", "123456")
        calls = [call[0] for call in smtp.method_calls]
        self.assertLess(calls.index("starttls"), calls.index("login"))
        self.assertLess(calls.index("login"), calls.index("send_message"))
        self.assertIn("123456", smtp.send_message.call_args.args[0].get_content())

    @patch("auth_service.email_verification.smtplib.SMTP_SSL")
    def test_gmail_uses_login_challenge_after_tls(self, smtp_factory):
        sender = SMTPEmailSender(
            host="smtp.gmail.com", port=465, username="user@example.test",
            password="test-only", from_email="user@example.test", security="ssl",
        )
        smtp = smtp_factory.return_value
        smtp.has_extn.return_value = True
        smtp.esmtp_features = {"auth": "LOGIN PLAIN XOAUTH2"}
        smtp.auth.return_value = (235, b"accepted")
        smtp.send_message.return_value = {}
        sender._send("recipient@example.test", "123456")
        smtp.auth.assert_called_once_with("LOGIN", smtp.auth_login, initial_response_ok=False)
        smtp.login.assert_not_called()
        calls = [call[0] for call in smtp.method_calls]
        self.assertLess(calls.index("ehlo_or_helo_if_needed"), calls.index("auth"))
        self.assertLess(calls.index("auth"), calls.index("send_message"))

    @patch("auth_service.email_verification.smtplib.SMTP_SSL")
    def test_gmail_does_not_send_when_login_is_rejected(self, smtp_factory):
        sender = SMTPEmailSender(
            host="smtp.gmail.com", port=465, username="user@example.test",
            password="test-only", from_email="user@example.test", security="ssl",
        )
        smtp = smtp_factory.return_value
        smtp.has_extn.return_value = True
        smtp.esmtp_features = {"auth": "LOGIN PLAIN"}
        smtp.auth.side_effect = smtplib.SMTPAuthenticationError(535, b"rejected")
        with self.assertRaises(smtplib.SMTPAuthenticationError):
            sender._send("recipient@example.test", "123456")
        smtp.send_message.assert_not_called()
        smtp.login.assert_not_called()


class EmailSignupFlowTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.store = Store()
        self.db = FakeDatabase(self.store)
        self.hasher = FakeHasher()
        self.sender = FakeSender()
        self.metrics = RecordingMetrics()
        self.auth = AuthService(
            db=self.db, hasher=self.hasher,
            tokens=TokenService(SECRET, timedelta(hours=1)),
            metrics=self.metrics, google=None, portal_base_url="https://cjbank.com",
            email_signup_required=True,
        )
        self.flow = EmailSignupService(
            auth=self.auth, db=self.db, hasher=self.hasher, sender=self.sender, code_secret=SECRET
        )
        self.data = SignupData(
            full_name="Pessoa de Teste", username="pessoa", password="senha-forte123",
            document_id=None, document_malformed=False, email="PESSOA@example.test",
            phone="(11) 99999-9999",
        )

    async def expect_error(self, awaitable, status):
        with self.assertRaises(AppError) as captured:
            await awaitable
        self.assertEqual(captured.exception.status_code, status)

    async def test_no_account_or_jwt_before_verified_email(self):
        pending = await self.flow.start(self.data)
        self.assertEqual(pending["expiresInSeconds"], 600)
        self.assertTrue(pending["challengeId"])
        self.assertEqual(len(self.store.users), 0)
        self.assertEqual(len(self.store.accounts), 0)
        self.assertEqual(len(self.store.challenges), 1)
        (sent_to, code), = self.sender.sent
        self.assertEqual(sent_to, "pessoa@example.test")
        self.assertEqual(len(code), 6)
        row = next(iter(self.store.challenges.values()))
        self.assertNotEqual(row["code_hmac"], code)
        self.assertNotEqual(row["password_hash"], "senha-forte123")
        self.assertEqual(row["phone_e164"], "+5511999999999")
        await self.expect_error(self.auth.signup(self.data), 409)

    async def test_correct_code_creates_verified_user_and_session_once(self):
        pending = await self.flow.start(self.data)
        code = self.sender.sent[-1][1]
        await self.expect_error(self.flow.verify(pending["challengeId"], "000000" if code != "000000" else "111111",
                                                 ip=None, user_agent="Test Client"), 400)
        self.assertEqual(self.store.challenges[pending["challengeId"]]["failed_attempts"], 1)
        created = await self.flow.verify(
            pending["challengeId"], code, ip="127.0.0.1", user_agent="Test Client"
        )
        self.assertTrue(created.token)
        (user,) = self.store.users.values()
        self.assertEqual(user["email"], "pessoa@example.test")
        self.assertTrue(user["email_verified"])
        (customer,) = self.store.customers.values()
        self.assertEqual(customer["phone_e164"], "+5511999999999")
        self.assertEqual(customer["contact_email"], "pessoa@example.test")
        self.assertEqual(len(self.store.accounts), 1)
        self.assertEqual(len(self.store.sessions), 1)
        self.assertEqual(self.metrics.signups, [("local", "success")])
        await self.expect_error(self.flow.verify(pending["challengeId"], code, ip=None, user_agent=None), 400)

    async def test_invalid_code_locked_after_five_attempts(self):
        pending = await self.flow.start(self.data)
        code = self.sender.sent[-1][1]
        bad = "123456" if code != "123456" else "654321"
        for _ in range(5):
            await self.expect_error(self.flow.verify(pending["challengeId"], bad, ip=None, user_agent=None), 400)
        self.assertEqual(self.store.challenges[pending["challengeId"]]["failed_attempts"], 5)
        await self.expect_error(self.flow.verify(pending["challengeId"], code, ip=None, user_agent=None), 400)
        self.assertFalse(self.store.users)

    async def test_expired_code_does_not_activate_account(self):
        pending = await self.flow.start(self.data)
        self.store.challenges[pending["challengeId"]]["expires_at"] = (
            datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(seconds=1)
        )
        await self.expect_error(self.flow.verify(
            pending["challengeId"], self.sender.sent[-1][1], ip=None, user_agent=None), 400)
        self.assertFalse(self.store.users)

    async def test_resend_respects_cooldown_and_invalidates_old_code(self):
        pending = await self.flow.start(self.data)
        old = self.sender.sent[-1][1]
        await self.expect_error(self.flow.resend(pending["challengeId"]), 429)
        self.store.challenges[pending["challengeId"]]["sent_at"] -= timedelta(seconds=61)
        await self.flow.resend(pending["challengeId"])
        new = self.sender.sent[-1][1]
        self.assertEqual(len(self.sender.sent), 2)
        if new != old:
            await self.expect_error(self.flow.verify(
                pending["challengeId"], old, ip=None, user_agent=None), 400)
        result = await self.flow.verify(pending["challengeId"], new, ip=None, user_agent=None)
        self.assertTrue(result.token)

    async def test_invalid_email_and_phone_rejected(self):
        invalid = SignupData(full_name="A", username="a", password="abcdefgh",
                             document_id=None, document_malformed=False,
                             email="invalid", phone=None)
        await self.expect_error(self.flow.start(invalid), 400)
        invalid_phone = SignupData(full_name="A", username="a", password="abcdefgh",
                                   document_id=None, document_malformed=False,
                                   email="a@example.com", phone="000")
        await self.expect_error(self.flow.start(invalid_phone), 400)

    async def test_smtp_failure_never_creates_account(self):
        self.sender.fail = True
        await self.expect_error(self.flow.start(self.data), 503)
        self.assertFalse(self.store.users)
        self.assertFalse(self.store.challenges)

    async def test_failed_resend_preserves_original_code(self):
        pending = await self.flow.start(self.data)
        challenge = pending["challengeId"]
        old_code = self.sender.sent[-1][1]
        self.store.challenges[challenge]["sent_at"] -= timedelta(seconds=61)
        original = dict(self.store.challenges[challenge])
        self.sender.fail = True
        await self.expect_error(self.flow.resend(challenge), 503)
        self.assertEqual(self.store.challenges[challenge], original)
        result = await self.flow.verify(challenge, old_code, ip=None, user_agent=None)
        self.assertTrue(result.token)

    async def test_duplicate_during_verification_rolls_back_customer(self):
        pending = await self.flow.start(self.data)
        self.store.force_duplicate = "username"
        await self.expect_error(self.flow.verify(
            pending["challengeId"], self.sender.sent[-1][1], ip=None, user_agent=None), 409)
        self.assertFalse(self.store.customers)
        self.assertFalse(self.store.users)
        self.assertFalse(self.store.accounts)
        self.assertIn(pending["challengeId"], self.store.challenges)

    async def test_cannot_start_without_smtp(self):
        self.sender.configured = False
        await self.expect_error(self.flow.start(self.data), 503)
        self.assertFalse(self.store.users)


if __name__ == "__main__":
    unittest.main()
