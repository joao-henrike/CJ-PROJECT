"""Focused tests for TOTP validation used by transaction MFA."""

import base64

from accounts_api.banking_extras import matching_totp_step, totp_code, valid_totp


def test_totp_matches_rfc6238_reference_vector():
    # RFC 6238 SHA-1 secret: ASCII "12345678901234567890", at t=59 seconds.
    secret = base64.b32encode(b"12345678901234567890").decode().rstrip("=")
    assert totp_code(secret, 59) == "287082"
    assert valid_totp(secret, "287082", timestamp=59)
    assert not valid_totp(secret, "287083", timestamp=59)


def test_totp_rejects_wrong_length_and_non_digits():
    secret = base64.b32encode(b"12345678901234567890").decode().rstrip("=")
    assert not valid_totp(secret, "12345", timestamp=59)
    assert not valid_totp(secret, "12A456", timestamp=59)


def test_matching_totp_step_identifies_counter_and_prevents_reuse():
    secret = base64.b32encode(b"12345678901234567890").decode().rstrip("=")
    assert matching_totp_step(secret, "287082", timestamp=59) == 1
    assert matching_totp_step(secret, "287083", timestamp=59) is None
