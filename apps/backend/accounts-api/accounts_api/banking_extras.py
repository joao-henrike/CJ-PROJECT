"""Security settings, verified phone Pix, session history and scheduled internal transfers.

All transfers use the demonstration ledger stored in MariaDB.
"""

from __future__ import annotations

import asyncio
import base64
import hashlib
import hmac
import os
import re
import secrets
import struct
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

import httpx
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from aurora_common.auth import CurrentUser
from aurora_common.errors import AppError
from aurora_common.web import read_json_object

router = APIRouter()
_PHONE_RE = re.compile(r"^\+[1-9][0-9]{7,14}$")
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_CODE_RE = re.compile(r"^[0-9]{6}$")


def _iso_utc(value: datetime | None) -> str | None:
    """Serialize MariaDB DATETIME values as UTC, independent of server timezone."""
    if value is None:
        return None
    if value.tzinfo is None:
        value = value.replace(tzinfo=timezone.utc)
    return value.isoformat()


def totp_code(secret: str, timestamp: float | None = None) -> str:
    """RFC 6238 six-digit TOTP (SHA-1, 30-second step)."""
    now = time.time() if timestamp is None else timestamp
    key = base64.b32decode(secret.upper() + "=" * ((8 - len(secret) % 8) % 8))
    digest = hmac.new(key, struct.pack(">Q", int(now // 30)), hashlib.sha1).digest()
    offset = digest[-1] & 0x0F
    value = struct.unpack(">I", digest[offset:offset + 4])[0] & 0x7FFFFFFF
    return f"{value % 1_000_000:06d}"


def matching_totp_step(secret: str, code: str, timestamp: float | None = None) -> int | None:
    """Return the matching RFC 6238 counter in a +/- 1-step window, or None."""
    if not _CODE_RE.fullmatch(code or ""):
        return None
    now = time.time() if timestamp is None else timestamp
    current_step = int(now // 30)
    try:
        for step in (0, -1, 1):
            candidate = current_step + step
            if hmac.compare_digest(totp_code(secret, candidate * 30), code):
                return candidate
    except (ValueError, base64.binascii.Error):
        return None
    return None


def valid_totp(secret: str, code: str, timestamp: float | None = None) -> bool:
    return matching_totp_step(secret, code, timestamp) is not None


def _cipher(request: Request):
    cipher = getattr(request.app.state, "mfa_cipher", None)
    if cipher is None:
        raise AppError(503, "MFA nao configurado")
    return cipher


def _challenge_hmac(request: Request, customer_id: int, code: str) -> str:
    secret = request.app.state.jwt_secret
    return hmac.new(secret.encode(), f"{customer_id}:{code}".encode(), hashlib.sha256).hexdigest()


async def require_transaction_mfa(request: Request, user: CurrentUser) -> None:
    code = request.headers.get("x-transaction-totp", "")
    async with request.app.state.pool.connection() as conn:
        async with conn.transaction():
            cur = await conn.execute(
                "SELECT transaction_mfa_enabled, totp_secret_encrypted, last_totp_step "
                "FROM account_security_settings WHERE customer_id = %s FOR UPDATE", (user.customer_id,)
            )
            settings = await cur.fetchone()
            if not settings or not settings["transaction_mfa_enabled"]:
                return
            if not code:
                raise AppError(428, "MFA_REQUIRED")
            try:
                secret = _cipher(request).decrypt(settings["totp_secret_encrypted"].encode()).decode()
            except Exception as exc:
                raise AppError(503, "MFA indisponivel; reconfigure a autenticacao") from exc
            matched_step = matching_totp_step(secret, code)
            if matched_step is None:
                raise AppError(403, "codigo MFA invalido")
            if matched_step <= settings["last_totp_step"]:
                raise AppError(403, "codigo MFA ja utilizado")
            await conn.execute(
                "UPDATE account_security_settings SET last_totp_step = %s, updated_at = CURRENT_TIMESTAMP(6) WHERE customer_id = %s",
                (matched_step, user.customer_id),
            )


@router.get("/security/settings")
async def get_security_settings(request: Request, user: CurrentUser) -> JSONResponse:
    async with request.app.state.pool.connection() as conn:
        cur = await conn.execute(
            """
            SELECT c.contact_email, c.phone_e164, c.phone_verified,
                   COALESCE(p.email_notifications, TRUE) AS email_notifications,
                   COALESCE(p.sms_notifications, FALSE) AS sms_notifications,
                   COALESCE(p.login_alerts, TRUE) AS login_alerts,
                   COALESCE(p.transfer_alerts, TRUE) AS transfer_alerts,
                   COALESCE(s.transaction_mfa_enabled, FALSE) AS transaction_mfa_enabled,
                   a.balance_cents, a.blocked_balance_cents
              FROM customers c
              LEFT JOIN account_preferences p ON p.customer_id = c.id
              LEFT JOIN account_security_settings s ON s.customer_id = c.id
              LEFT JOIN accounts a ON a.customer_id = c.id
             WHERE c.id = %s ORDER BY a.id LIMIT 1
            """, (user.customer_id,)
        )
        row = await cur.fetchone()
    if row is None:
        raise AppError(404, "titular nao encontrado")
    return JSONResponse({
        "contactEmail": row["contact_email"], "phoneE164": row["phone_e164"],
        "phoneVerified": row["phone_verified"], "emailNotifications": row["email_notifications"],
        "smsNotifications": row["sms_notifications"], "loginAlerts": row["login_alerts"],
        "transferAlerts": row["transfer_alerts"], "transactionMfaEnabled": row["transaction_mfa_enabled"],
        "balanceCents": row["balance_cents"], "blockedBalanceCents": row["blocked_balance_cents"],
        "availableBalanceCents": (row["balance_cents"] or 0) - (row["blocked_balance_cents"] or 0),
    })


@router.put("/security/settings")
async def update_security_settings(request: Request, user: CurrentUser) -> JSONResponse:
    body = await read_json_object(request)
    email_present, phone_present = "contactEmail" in body, "phoneE164" in body
    email, phone = body.get("contactEmail"), body.get("phoneE164")
    if email_present:
        if not isinstance(email, str) or len(email) > 160 or (email and not _EMAIL_RE.fullmatch(email.strip())):
            raise AppError(400, "e-mail de contato invalido")
        email = email.strip().lower() or None
    if phone_present:
        if not isinstance(phone, str) or (phone and not _PHONE_RE.fullmatch(phone)):
            raise AppError(400, "telefone deve estar no formato internacional E.164, por exemplo +5511999999999")
        phone = phone or None
    flags = {}
    names = {
        "emailNotifications": "email_notifications", "smsNotifications": "sms_notifications",
        "loginAlerts": "login_alerts", "transferAlerts": "transfer_alerts",
    }
    for key in names:
        value = body.get(key)
        if value is not None:
            if not isinstance(value, bool):
                raise AppError(400, f"{key} deve ser booleano")
            flags[key] = value
    async with request.app.state.pool.connection() as conn:
        async with conn.transaction():
            if email_present:
                await conn.execute("UPDATE customers SET contact_email = %s WHERE id = %s", (email, user.customer_id))
            if phone_present:
                cur = await conn.execute("SELECT phone_e164 FROM customers WHERE id = %s FOR UPDATE", (user.customer_id,))
                current = await cur.fetchone()
                if current is None:
                    raise AppError(404, "titular nao encontrado")
                if current["phone_e164"] != phone:
                    await conn.execute(
                        "UPDATE customers SET phone_e164 = %s, phone_verified = FALSE WHERE id = %s",
                        (phone, user.customer_id)
                    )
                    await conn.execute(
                        "DELETE FROM pix_keys WHERE key_type = 'phone' AND account_id IN "
                        "(SELECT id FROM accounts WHERE customer_id = %s)", (user.customer_id,)
                    )
            if flags:
                cur = await conn.execute(
                    "SELECT email_notifications, sms_notifications, login_alerts, transfer_alerts "
                    "FROM account_preferences WHERE customer_id = %s", (user.customer_id,)
                )
                current = await cur.fetchone()
                merged = {
                    "email_notifications": current["email_notifications"] if current else True,
                    "sms_notifications": current["sms_notifications"] if current else False,
                    "login_alerts": current["login_alerts"] if current else True,
                    "transfer_alerts": current["transfer_alerts"] if current else True,
                }
                for client_key, db_key in names.items():
                    if client_key in flags:
                        merged[db_key] = flags[client_key]
                await conn.execute(
                    """
                    INSERT INTO account_preferences
                        (customer_id, email_notifications, sms_notifications, login_alerts, transfer_alerts, updated_at)
                    VALUES (%s, %s, %s, %s, %s, now())
                    ON DUPLICATE KEY UPDATE
                        email_notifications=VALUES(email_notifications),
                        sms_notifications=VALUES(sms_notifications),
                        login_alerts=VALUES(login_alerts),
                        transfer_alerts=VALUES(transfer_alerts), updated_at=CURRENT_TIMESTAMP(6)
                    """,
                    (user.customer_id, merged["email_notifications"], merged["sms_notifications"],
                     merged["login_alerts"], merged["transfer_alerts"])
                )
    return await get_security_settings(request, user)


@router.post("/security/phone/send-code")
async def send_phone_verification_code(request: Request, user: CurrentUser) -> JSONResponse:
    provider_url = os.getenv("SMS_PROVIDER_URL", "").strip()
    provider_token = os.getenv("SMS_PROVIDER_TOKEN", "").strip()
    if not provider_url or not provider_token:
        raise AppError(503, "verificacao por SMS exige SMS_PROVIDER_URL e SMS_PROVIDER_TOKEN")
    async with request.app.state.pool.connection() as conn:
        async with conn.transaction():
            # Serialize challenge creation per customer to prevent parallel sends bypassing rate limits.
            cur = await conn.execute(
                "SELECT phone_e164 FROM customers WHERE id = %s FOR UPDATE", (user.customer_id,)
            )
            row = await cur.fetchone()
            if not row or not row["phone_e164"] or not _PHONE_RE.fullmatch(row["phone_e164"]):
                raise AppError(400, "cadastre primeiro um telefone E.164")
            cur = await conn.execute(
                "SELECT COUNT(*) AS n FROM phone_verification_challenges "
                "WHERE customer_id = %s AND created_at > CURRENT_TIMESTAMP(6) - INTERVAL 1 HOUR", (user.customer_id,)
            )
            count = (await cur.fetchone())["n"]
            if count >= 5:
                raise AppError(429, "limite de codigos SMS atingido; tente mais tarde")
            code = f"{secrets.randbelow(1_000_000):06d}"
            code_hmac = _challenge_hmac(request, user.customer_id, code)
            await conn.execute(
                "INSERT INTO phone_verification_challenges (customer_id, phone_e164, code_hmac, expires_at) "
                "VALUES (%s, %s, %s, CURRENT_TIMESTAMP(6) + INTERVAL 5 MINUTE)",
                (user.customer_id, row["phone_e164"], code_hmac)
            )
            phone = row["phone_e164"]
    try:
        async with httpx.AsyncClient(timeout=8.0) as client:
            response = await client.post(
                provider_url, headers={"Authorization": f"Bearer {provider_token}"},
                json={"to": phone, "message": f"Seu codigo de verificacao Banco Aurora e {code}. Valido por 5 minutos."}
            )
            response.raise_for_status()
    except Exception as exc:
        async with request.app.state.pool.connection() as conn:
            await conn.execute(
                "UPDATE phone_verification_challenges SET consumed_at=now() "
                "WHERE customer_id=%s AND code_hmac=%s AND consumed_at IS NULL",
                (user.customer_id, code_hmac)
            )
        raise AppError(502, "nao foi possivel enviar o SMS pelo provedor configurado") from exc
    return JSONResponse({"status": "sent", "expiresInSeconds": 300}, status_code=202)


@router.post("/security/phone/verify")
async def verify_phone(request: Request, user: CurrentUser) -> JSONResponse:
    body = await read_json_object(request)
    code = body.get("code")
    if not isinstance(code, str) or not _CODE_RE.fullmatch(code):
        raise AppError(400, "codigo de verificacao invalido")
    expected = _challenge_hmac(request, user.customer_id, code)
    failure: tuple[int, str] | None = None
    verified = False
    async with request.app.state.pool.connection() as conn:
        async with conn.transaction():
            cur = await conn.execute(
                """
                SELECT id, phone_e164, code_hmac, failed_attempts FROM phone_verification_challenges
                 WHERE customer_id=%s AND expires_at>now() AND consumed_at IS NULL
                 ORDER BY created_at DESC, id DESC LIMIT 1 FOR UPDATE
                """, (user.customer_id,)
            )
            challenge = await cur.fetchone()
            if not challenge:
                failure = (400, "codigo invalido ou expirado")
            elif not hmac.compare_digest(challenge["code_hmac"], expected):
                attempts = int(challenge["failed_attempts"]) + 1
                await conn.execute(
                    "UPDATE phone_verification_challenges SET failed_attempts=%s, "
                    "consumed_at=CASE WHEN %s >= 5 THEN now() ELSE consumed_at END WHERE id=%s",
                    (attempts, attempts, challenge["id"]),
                )
                failure = (429 if attempts >= 5 else 400,
                           "limite de tentativas atingido; solicite novo código" if attempts >= 5 else "codigo invalido ou expirado")
            else:
                cur = await conn.execute("SELECT phone_e164 FROM customers WHERE id=%s FOR UPDATE", (user.customer_id,))
                customer = await cur.fetchone()
                if not customer or customer["phone_e164"] != challenge["phone_e164"]:
                    await conn.execute("UPDATE phone_verification_challenges SET consumed_at=now() WHERE id=%s", (challenge["id"],))
                    failure = (409, "telefone alterado; solicite novo codigo")
                else:
                    await conn.execute("UPDATE phone_verification_challenges SET consumed_at=now() WHERE id=%s", (challenge["id"],))
                    await conn.execute("UPDATE customers SET phone_verified=TRUE WHERE id=%s", (user.customer_id,))
                    verified = True
    if failure:
        raise AppError(*failure)
    return JSONResponse({"phoneVerified": verified})


@router.get("/security/mfa")
async def get_mfa_status(request: Request, user: CurrentUser) -> JSONResponse:
    async with request.app.state.pool.connection() as conn:
        cur = await conn.execute(
            "SELECT transaction_mfa_enabled FROM account_security_settings WHERE customer_id=%s",
            (user.customer_id,)
        )
        row = await cur.fetchone()
    return JSONResponse({"enabled": bool(row and row["transaction_mfa_enabled"])})


@router.post("/security/mfa/setup")
async def setup_mfa(request: Request, user: CurrentUser) -> JSONResponse:
    secret = base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")
    account_name = quote(user.username or f"cliente-{user.customer_id}")
    issuer = quote("Banco Aurora")
    uri = f"otpauth://totp/{issuer}:{account_name}?secret={secret}&issuer={issuer}&algorithm=SHA1&digits=6&period=30"
    return JSONResponse({"secret": secret, "otpauthUri": uri,
                         "instructions": "Adicione no aplicativo autenticador e confirme com o codigo de 6 digitos."})


@router.post("/security/mfa/enable")
async def enable_mfa(request: Request, user: CurrentUser) -> JSONResponse:
    body = await read_json_object(request)
    secret, code = body.get("secret"), body.get("code")
    matched_step = matching_totp_step(secret, code) if isinstance(secret, str) and isinstance(code, str) else None
    if not isinstance(secret, str) or len(secret) < 20 or matched_step is None:
        raise AppError(400, "segredo ou codigo TOTP invalido")
    encrypted = _cipher(request).encrypt(secret.encode()).decode()
    async with request.app.state.pool.connection() as conn:
        await conn.execute(
            """
            INSERT INTO account_security_settings
                (customer_id, transaction_mfa_enabled, totp_secret_encrypted, last_totp_step)
            VALUES (%s, TRUE, %s, %s) ON DUPLICATE KEY UPDATE
                transaction_mfa_enabled=VALUES(transaction_mfa_enabled),
                totp_secret_encrypted=VALUES(totp_secret_encrypted),
                last_totp_step=VALUES(last_totp_step), updated_at=CURRENT_TIMESTAMP(6)
            """, (user.customer_id, encrypted, matched_step)
        )
    return JSONResponse({"enabled": True})


@router.delete("/security/mfa")
async def disable_mfa(request: Request, user: CurrentUser) -> JSONResponse:
    body = await read_json_object(request)
    code = body.get("code")
    async with request.app.state.pool.connection() as conn:
        async with conn.transaction():
            cur = await conn.execute(
                "SELECT transaction_mfa_enabled, totp_secret_encrypted, last_totp_step "
                "FROM account_security_settings WHERE customer_id=%s FOR UPDATE",
                (user.customer_id,)
            )
            row = await cur.fetchone()
            if not row or not row["transaction_mfa_enabled"]:
                return JSONResponse({"enabled": False})
            try:
                secret = _cipher(request).decrypt(row["totp_secret_encrypted"].encode()).decode()
            except Exception as exc:
                raise AppError(503, "MFA indisponivel; reconfigure a autenticacao") from exc
            matched_step = matching_totp_step(secret, code) if isinstance(code, str) else None
            if matched_step is None:
                raise AppError(403, "codigo MFA invalido")
            if matched_step <= row["last_totp_step"]:
                raise AppError(403, "codigo MFA ja utilizado")
            await conn.execute(
                "UPDATE account_security_settings SET transaction_mfa_enabled=FALSE, "
                "totp_secret_encrypted=NULL, last_totp_step=-1, updated_at=CURRENT_TIMESTAMP(6) WHERE customer_id=%s",
                (user.customer_id,)
            )
    return JSONResponse({"enabled": False})


@router.get("/security/sessions")
async def list_sessions(request: Request, user: CurrentUser) -> JSONResponse:
    async with request.app.state.pool.connection() as conn:
        cur = await conn.execute(
            "SELECT session_id, username, device_label, user_agent, ip_address, created_at, last_seen_at, revoked_at "
            "FROM auth_sessions WHERE customer_id=%s ORDER BY created_at DESC LIMIT 50", (user.customer_id,)
        )
        rows = await cur.fetchall()
    return JSONResponse({"items": [{
        "sessionId": row["session_id"], "username": row["username"], "deviceLabel": row["device_label"],
        "userAgent": row["user_agent"], "ipAddress": row["ip_address"],
        "createdAt": _iso_utc(row["created_at"]), "lastSeenAt": _iso_utc(row["last_seen_at"]),
        "revoked": row["revoked_at"] is not None, "current": row["session_id"] == getattr(user, "session_id", None)
    } for row in rows]})


@router.delete("/security/sessions/{session_id}")
async def revoke_session(request: Request, user: CurrentUser) -> JSONResponse:
    session_id = request.path_params["session_id"]
    async with request.app.state.pool.connection() as conn:
        cur = await conn.execute(
            "UPDATE auth_sessions SET revoked_at=CURRENT_TIMESTAMP(6) WHERE session_id=%s AND customer_id=%s "
            "AND revoked_at IS NULL", (session_id, user.customer_id)
        )
        row = {"session_id": session_id} if cur.rowcount > 0 else None
    if row is None:
        raise AppError(404, "sessao nao encontrada ou ja revogada")
    return JSONResponse({"revoked": True, "sessionId": session_id})


@router.get("/security/access-history")
async def access_history(request: Request, user: CurrentUser) -> JSONResponse:
    async with request.app.state.pool.connection() as conn:
        cur = await conn.execute(
            "SELECT event_type, success, username, ip_address, user_agent, created_at "
            "FROM auth_access_events WHERE customer_id=%s ORDER BY created_at DESC, id DESC LIMIT 100",
            (user.customer_id,)
        )
        rows = await cur.fetchall()
    return JSONResponse({"items": [{
        "eventType": row["event_type"], "success": row["success"], "username": row["username"],
        "ipAddress": row["ip_address"], "userAgent": row["user_agent"], "createdAt": _iso_utc(row["created_at"])
    } for row in rows]})


@router.post("/scheduled-transfers")
async def schedule_transfer(request: Request, user: CurrentUser) -> JSONResponse:
    await require_transaction_mfa(request, user)
    body = await read_json_object(request)
    identifier, amount, raw_date = body.get("destIdentifier"), body.get("amountCents"), body.get("scheduledFor")
    idem = request.headers.get("idempotency-key")
    if not isinstance(identifier, str) or not identifier.strip():
        raise AppError(400, "destIdentifier obrigatorio")
    if isinstance(amount, bool) or not isinstance(amount, int) or amount <= 0:
        raise AppError(400, "amountCents deve ser inteiro positivo em centavos")
    if idem and (len(idem) > 128 or not re.fullmatch(r"[A-Za-z0-9._~-]+", idem)):
        raise AppError(400, "Idempotency-Key invalida")
    try:
        if not isinstance(raw_date, str):
            raise ValueError
        when = datetime.fromisoformat(raw_date.replace("Z", "+00:00"))
        if when.tzinfo is None:
            raise ValueError
        when = when.astimezone(timezone.utc)
    except ValueError:
        raise AppError(400, "scheduledFor deve ser data ISO-8601 com fuso") from None
    when_db = when.replace(tzinfo=None)  # MariaDB DATETIME armazena UTC sem offset
    now = datetime.now(timezone.utc)
    if when < now + timedelta(seconds=30) or when > now + timedelta(days=365):
        raise AppError(400, "agendamento deve ocorrer entre 30 segundos e 365 dias no futuro")

    async with request.app.state.pool.connection() as conn:
        async with conn.transaction():
            # Resolve IDs first, then lock BOTH rows in globally stable order to avoid deadlocks.
            cur = await conn.execute(
                "SELECT id FROM accounts WHERE customer_id=%s ORDER BY id LIMIT 1", (user.customer_id,)
            )
            source_row = await cur.fetchone()
            cur = await conn.execute(
                """
                SELECT a.id FROM accounts a WHERE a.account_number=%s
                UNION ALL SELECT a.id FROM pix_keys k JOIN accounts a ON a.id=k.account_id WHERE k.key_value=%s
                LIMIT 1
                """, (identifier.strip(), identifier.strip())
            )
            dest_row = await cur.fetchone()
            if not source_row or not dest_row:
                raise AppError(404, "conta de origem ou destino nao encontrada")
            source_id, dest_id = source_row["id"], dest_row["id"]
            if source_id == dest_id:
                raise AppError(400, "conta de origem e destino nao podem ser iguais")
            locked = {}
            for account_id in sorted((source_id, dest_id)):
                cur = await conn.execute(
                    "SELECT id, account_number, balance_cents, blocked_balance_cents, status "
                    "FROM accounts WHERE id=%s FOR UPDATE", (account_id,)
                )
                row = await cur.fetchone()
                if row:
                    locked[account_id] = row
            source, dest = locked.get(source_id), locked.get(dest_id)
            if not source or not dest:
                raise AppError(404, "conta de origem ou destino nao encontrada")
            if idem:
                cur = await conn.execute(
                    "SELECT id, dest_account_id, amount_cents, scheduled_for, status "
                    "FROM scheduled_transfers WHERE source_account_id=%s AND idempotency_key=%s",
                    (source_id, idem)
                )
                existing = await cur.fetchone()
                if existing:
                    same = (existing["dest_account_id"] == dest_id and existing["amount_cents"] == amount
                            and abs((existing["scheduled_for"] - when_db).total_seconds()) <= 1)
                    if not same:
                        raise AppError(409, "Idempotency-Key reutilizada com dados diferentes")
                    return JSONResponse({"id": existing["id"], "status": existing["status"],
                        "amountCents": existing["amount_cents"], "scheduledFor": _iso_utc(existing["scheduled_for"])})
            if source["status"] != "active":
                raise AppError(403, "conta de origem bloqueada")
            if dest["status"] != "active":
                raise AppError(409, "conta destinataria indisponivel")
            if source["balance_cents"] - source["blocked_balance_cents"] < amount:
                raise AppError(422, "saldo disponivel insuficiente")
            await conn.execute(
                "UPDATE accounts SET blocked_balance_cents=blocked_balance_cents+%s WHERE id=%s", (amount, source_id)
            )
            await conn.execute(
                "INSERT INTO scheduled_transfers (customer_id, source_account_id, dest_account_id, amount_cents, scheduled_for, idempotency_key) "
                "VALUES (%s,%s,%s,%s,%s,%s)",
                (user.customer_id, source_id, dest_id, amount, when_db, idem)
            )
            cur = await conn.execute(
                "SELECT id, created_at FROM scheduled_transfers WHERE id=LAST_INSERT_ID()"
            )
            saved = await cur.fetchone()
    return JSONResponse({"id": saved["id"], "status": "scheduled", "amountCents": amount,
        "scheduledFor": when.isoformat(), "createdAt": _iso_utc(saved["created_at"])}, status_code=201)


@router.get("/scheduled-transfers")
async def list_scheduled_transfers(request: Request, user: CurrentUser) -> JSONResponse:
    async with request.app.state.pool.connection() as conn:
        cur = await conn.execute(
            "SELECT id, amount_cents, scheduled_for, status, failure_reason, created_at, executed_at "
            "FROM scheduled_transfers WHERE customer_id=%s ORDER BY scheduled_for DESC, id DESC LIMIT 100",
            (user.customer_id,)
        )
        rows = await cur.fetchall()
    return JSONResponse({"items": [{
        "id": row["id"], "amountCents": row["amount_cents"], "scheduledFor": _iso_utc(row["scheduled_for"]),
        "status": row["status"], "failureReason": row["failure_reason"], "createdAt": _iso_utc(row["created_at"]),
        "executedAt": _iso_utc(row["executed_at"])
    } for row in rows]})


@router.delete("/scheduled-transfers/{transfer_id}")
async def cancel_scheduled_transfer(request: Request, user: CurrentUser) -> JSONResponse:
    raw_id = request.path_params["transfer_id"]
    if not raw_id.isascii() or not raw_id.isdigit() or int(raw_id) <= 0:
        raise AppError(400, "identificador invalido")
    async with request.app.state.pool.connection() as conn:
        async with conn.transaction():
            cur = await conn.execute(
                "SELECT id, source_account_id, amount_cents FROM scheduled_transfers "
                "WHERE id=%s AND customer_id=%s AND status='scheduled' FOR UPDATE",
                (int(raw_id), user.customer_id)
            )
            row = await cur.fetchone()
            if not row:
                raise AppError(404, "agendamento nao encontrado ou ja processado")
            cur = await conn.execute(
                "UPDATE accounts SET blocked_balance_cents=blocked_balance_cents-%s "
                "WHERE id=%s AND blocked_balance_cents >= %s",
                (row["amount_cents"], row["source_account_id"], row["amount_cents"])
            )
            if cur.rowcount == 0:
                raise AppError(409, "reserva de saldo inconsistente")
            await conn.execute("UPDATE scheduled_transfers SET status='cancelled', cancelled_at=CURRENT_TIMESTAMP(6) WHERE id=%s", (row["id"],))
    return JSONResponse({"cancelled": True, "id": int(raw_id)})


async def process_one_due_scheduled_transfer(pool) -> bool:
    """Claim and finish one durable job in one atomic transaction.

    Each worker releases account and queue locks after one item. A crash before
    commit rolls back the debit, credit, receipt and queue status together.
    """
    async with pool.connection() as conn:
        async with conn.transaction():
            cur = await conn.execute(
                "SELECT id, source_account_id, dest_account_id, amount_cents FROM scheduled_transfers "
                "WHERE status='scheduled' AND scheduled_for<=CURRENT_TIMESTAMP(6) ORDER BY scheduled_for, id "
                "LIMIT 1 FOR UPDATE SKIP LOCKED"
            )
            item = await cur.fetchone()
            if item is None:
                return False
            locked = {}
            for account_id in sorted({item["source_account_id"], item["dest_account_id"]}):
                cur = await conn.execute(
                    "SELECT id, balance_cents, blocked_balance_cents, status FROM accounts WHERE id=%s FOR UPDATE",
                    (account_id,)
                )
                row = await cur.fetchone()
                if row:
                    locked[account_id] = row
            source, dest = locked.get(item["source_account_id"]), locked.get(item["dest_account_id"])
            amount = item["amount_cents"]
            if (source and dest and source["status"] == "active" and dest["status"] == "active"
                and source["balance_cents"] >= amount and source["blocked_balance_cents"] >= amount):
                await conn.execute(
                    "UPDATE accounts SET balance_cents=balance_cents-%s, blocked_balance_cents=blocked_balance_cents-%s WHERE id=%s",
                    (amount, amount, item["source_account_id"])
                )
                await conn.execute("UPDATE accounts SET balance_cents=balance_cents+%s WHERE id=%s",
                    (amount, item["dest_account_id"]))
                await conn.execute(
                    "INSERT INTO transactions (source_account_id,dest_account_id,amount_cents,kind,status,idempotency_key) "
                    "VALUES (%s,%s,%s,'transfer','success',%s)",
                    (item["source_account_id"], item["dest_account_id"], amount, f"scheduled-{item['id']}")
                )
                await conn.execute(
                    "UPDATE scheduled_transfers SET status='executed',executed_at=CURRENT_TIMESTAMP(6) WHERE id=%s", (item["id"],)
                )
            else:
                if source and source["blocked_balance_cents"] >= amount:
                    await conn.execute(
                        "UPDATE accounts SET blocked_balance_cents=blocked_balance_cents-%s WHERE id=%s",
                        (amount, item["source_account_id"])
                    )
                await conn.execute(
                    "UPDATE scheduled_transfers SET status='failed',failure_reason=%s,executed_at=now() WHERE id=%s",
                    ("conta indisponivel ou reserva inconsistente", item["id"])
                )
                if source and dest:
                    await conn.execute(
                        "INSERT INTO transactions (source_account_id,dest_account_id,amount_cents,kind,status,failure_reason,idempotency_key) "
                        "VALUES (%s,%s,%s,'transfer','failed',%s,%s)",
                        (item["source_account_id"], item["dest_account_id"], amount,
                         "agendamento_falhou", f"scheduled-{item['id']}")
                    )
    return True


async def process_due_scheduled_transfers(pool, *, batch_size: int = 20) -> int:
    processed = 0
    for _ in range(batch_size):
        if not await process_one_due_scheduled_transfer(pool):
            break
        processed += 1
        await asyncio.sleep(0)
    return processed


async def scheduled_transfer_worker(app) -> None:
    while True:
        try:
            count = await process_due_scheduled_transfers(app.state.pool, batch_size=app.state.schedule_batch_size)
            app.state.scheduled_jobs.inc(count)
        except asyncio.CancelledError:
            raise
        except Exception:
            from aurora_common.jsonlog import log_event
            app.state.scheduled_errors.inc()
            log_event("scheduled_transfer_worker_error", level="error")
        await asyncio.sleep(app.state.schedule_poll_seconds)
