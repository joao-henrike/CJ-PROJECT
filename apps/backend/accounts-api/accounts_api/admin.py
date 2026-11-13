"""Manager console: role-based, just-in-time, audited bank demo operations.

No balance/statement/document/credentials/ledger modifications are exposed.
This router is intentionally separate from customer-owned accounts endpoints.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from aurora_common.auth import CurrentUser
from aurora_common.errors import AppError
from aurora_common.jsonlog import log_event
from aurora_common.security import AuthenticatedUser
from aurora_common.web import read_json_object
from accounts_api.banking_extras import matching_totp_step

router = APIRouter(prefix="/admin")
ACCOUNT = re.compile(r"^[A-Za-z0-9-]{3,20}$", re.ASCII)
CASE = re.compile(r"^[A-Z0-9][A-Z0-9-]{4,31}$", re.ASCII)
TOTP = re.compile(r"^[0-9]{6}$", re.ASCII)
REASONS = frozenset({"suspected_fraud", "customer_request", "security_incident",
                     "compliance_review", "review_completed", "error_correction"})
RELEASE_DECISIONS = frozenset({"verified", "insufficient_evidence",
                               "compliance_hold", "request_invalid"})
SYSTEM_ACCOUNT = "BILLERS-0"


def masked_name(name: str | None) -> str:
    """Minimize disclosure; even managers never get the full holder name."""
    return " ".join(part[0] + "•••" for part in (name or "").split()[:4]) or "Titular não divulgado"


def validate_case(payload: dict) -> tuple[str, str]:
    ref, reason = payload.get("caseRef"), payload.get("reasonCode")
    if not isinstance(ref, str) or not CASE.fullmatch(ref):
        raise AppError(400, "protocolo obrigatorio (5-32 caracteres A-Z, 0-9 e -)")
    if not isinstance(reason, str) or reason not in REASONS:
        raise AppError(400, "motivo administrativo invalido")
    return ref, reason


def _id(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int) or value < 1 or value > 2**32 - 1:
        raise AppError(400, "identificador invalido")
    return value


def _iso(value: datetime) -> str:
    return (value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value).isoformat()


async def require_staff(request: Request, user: AuthenticatedUser) -> str:
    # Reject legacy JWTs without server-backed session, even if otherwise signed.
    if not user.session_id or user.user_id is None or user.customer_id <= 0:
        raise AppError(403, "sessao corporativa obrigatoria")
    async with request.app.state.pool.connection() as conn:
        cur = await conn.execute(
            "SELECT r.role FROM staff_roles r JOIN users u ON u.id=r.user_id "
            "WHERE r.user_id=%s AND u.customer_id=%s AND r.enabled=1 "
            "AND r.role IN ('manager','supervisor')",
            (user.user_id, user.customer_id))
        result = await cur.fetchone()
    if not result:
        log_event("admin_permission_denied", level="warn", userId=user.user_id)
        raise AppError(403, "usuario sem permissao administrativa")
    return str(result["role"])


async def require_stepup(request: Request, user: AuthenticatedUser) -> None:
    # Turning MFA off immediately disables *existing* admin step-ups.
    async with request.app.state.pool.connection() as conn:
        cur = await conn.execute(
            "SELECT 1 AS ok FROM admin_stepups s JOIN account_security_settings m "
            "ON m.customer_id=%s WHERE s.session_id=%s AND s.user_id=%s "
            "AND s.expires_at>CURRENT_TIMESTAMP(6) AND m.transaction_mfa_enabled=1 "
            "AND m.totp_secret_encrypted IS NOT NULL",
            (user.customer_id, user.session_id, user.user_id))
        authorized = await cur.fetchone()
    if not authorized:
        raise AppError(428, "MFA_ADMIN_REQUIRED")


async def authorize(request: Request, user: AuthenticatedUser, supervisor: bool = False) -> str:
    role = await require_staff(request, user)
    if supervisor and role != "supervisor":
        raise AppError(403, "operacao reservada ao supervisor")
    await require_stepup(request, user)
    return role


async def _audit(conn, user: AuthenticatedUser, action: str, *,
                 account: int | None = None, ref: str | None = None,
                 reason: str | None = None, outcome: str = "ok") -> None:
    await conn.execute(
        "INSERT INTO admin_audit_events "
        "(actor_user_id,session_id,action,target_account_id,case_ref,reason_code,outcome) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s)",
        (user.user_id, user.session_id, action, account, ref, reason, outcome))


async def _recent_lookup(conn, user: AuthenticatedUser, account: int,
                         ref: str, reason: str) -> None:
    cur = await conn.execute(
        "SELECT id FROM admin_audit_events "
        "WHERE actor_user_id=%s AND session_id=%s AND target_account_id=%s "
        "AND case_ref=%s AND reason_code=%s AND action='account_lookup' "
        "AND outcome='ok' AND created_at>CURRENT_TIMESTAMP(6)-INTERVAL 15 MINUTE "
        "ORDER BY id DESC LIMIT 1",
        (user.user_id, user.session_id, account, ref, reason))
    if await cur.fetchone() is None:
        raise AppError(403, "consulte a conta com o mesmo protocolo e motivo antes de agir")


@router.get("/me")
async def me(request: Request, user: CurrentUser) -> JSONResponse:
    role = await require_staff(request, user)
    async with request.app.state.pool.connection() as conn:
        cur = await conn.execute(
            "SELECT s.expires_at FROM admin_stepups s "
            "JOIN account_security_settings m ON m.customer_id=%s "
            "WHERE s.session_id=%s AND s.user_id=%s "
            "AND s.expires_at>CURRENT_TIMESTAMP(6) AND m.transaction_mfa_enabled=1",
            (user.customer_id, user.session_id, user.user_id))
        stepup = await cur.fetchone()
    return JSONResponse({"role": role, "stepUpActive": bool(stepup),
                         "expiresAt": _iso(stepup["expires_at"]) if stepup else None})


@router.post("/step-up")
async def step_up(request: Request, user: CurrentUser) -> JSONResponse:
    await require_staff(request, user)
    code = (await read_json_object(request)).get("code")
    if not isinstance(code, str) or not TOTP.fullmatch(code):
        raise AppError(400, "codigo TOTP de seis digitos obrigatorio")
    async with request.app.state.pool.connection() as conn:
        async with conn.transaction():
            cur = await conn.execute(
                "SELECT transaction_mfa_enabled,totp_secret_encrypted,last_totp_step "
                "FROM account_security_settings WHERE customer_id=%s FOR UPDATE",
                (user.customer_id,))
            state = await cur.fetchone()
            if not state or not state["transaction_mfa_enabled"] or not state["totp_secret_encrypted"]:
                raise AppError(428, "ative MFA TOTP na pagina Perfil antes de usar a gerencia")
            try:
                secret = request.app.state.mfa_cipher.decrypt(
                    state["totp_secret_encrypted"].encode()).decode()
            except Exception as exc:
                raise AppError(503, "MFA indisponivel") from exc
            step = matching_totp_step(secret, code)
            if step is None or step <= int(state["last_totp_step"]):
                raise AppError(403, "codigo TOTP invalido ou reutilizado")
            await conn.execute(
                "UPDATE account_security_settings SET last_totp_step=%s WHERE customer_id=%s",
                (step, user.customer_id))
            await conn.execute(
                "INSERT INTO admin_stepups (session_id,user_id,expires_at) "
                "VALUES (%s,%s,CURRENT_TIMESTAMP(6)+INTERVAL 10 MINUTE) "
                "ON DUPLICATE KEY UPDATE user_id=VALUES(user_id),expires_at=VALUES(expires_at)",
                (user.session_id, user.user_id))
            await _audit(conn, user, "step_up")
    return JSONResponse({"stepUpActive": True, "expiresInSeconds": 600})


@router.delete("/step-up")
async def leave(request: Request, user: CurrentUser) -> JSONResponse:
    await require_staff(request, user)
    async with request.app.state.pool.connection() as conn:
        async with conn.transaction():
            await conn.execute("DELETE FROM admin_stepups WHERE session_id=%s AND user_id=%s",
                               (user.session_id, user.user_id))
            await _audit(conn, user, "step_up_closed")
    return JSONResponse({"stepUpActive": False})


@router.post("/lookup")
async def lookup(request: Request, user: CurrentUser) -> JSONResponse:
    await authorize(request, user)
    data = await read_json_object(request)
    ref, reason = validate_case(data)
    number = data.get("accountNumber")
    if not isinstance(number, str) or not ACCOUNT.fullmatch(number) or number == SYSTEM_ACCOUNT:
        raise AppError(400, "numero de conta invalido")
    async with request.app.state.pool.connection() as conn:
        async with conn.transaction():
            cur = await conn.execute(
                "SELECT a.id,a.account_number,a.status,a.created_at,c.full_name "
                "FROM accounts a JOIN customers c ON c.id=a.customer_id "
                "WHERE a.account_number=%s AND a.account_number<>%s",
                (number, SYSTEM_ACCOUNT))
            row = await cur.fetchone()
            await _audit(conn, user, "account_lookup", account=int(row["id"]) if row else None,
                         ref=ref, reason=reason, outcome="ok" if row else "not_found")
    if not row:
        raise AppError(404, "conta nao encontrada")
    return JSONResponse({"id": int(row["id"]), "accountNumber": row["account_number"],
                         "holderMasked": masked_name(row["full_name"]), "status": row["status"],
                         "createdAt": _iso(row["created_at"]), "caseRef": ref, "reasonCode": reason})


@router.post("/accounts/{account_id}/freeze")
async def freeze(account_id: int, request: Request, user: CurrentUser) -> JSONResponse:
    await authorize(request, user)
    account_id = _id(account_id)
    ref, reason = validate_case(await read_json_object(request))
    if reason not in {"suspected_fraud", "customer_request", "security_incident", "compliance_review"}:
        raise AppError(400, "motivo nao permitido para bloqueio")
    async with request.app.state.pool.connection() as conn:
        async with conn.transaction():
            await _recent_lookup(conn, user, account_id, ref, reason)
            cur = await conn.execute(
                "SELECT status FROM accounts WHERE id=%s AND account_number<>%s FOR UPDATE",
                (account_id, SYSTEM_ACCOUNT))
            row = await cur.fetchone()
            if not row:
                raise AppError(404, "conta nao encontrada")
            if row["status"] != "active":
                raise AppError(409, "somente contas ativas podem ser bloqueadas")
            await conn.execute("UPDATE accounts SET status='frozen' WHERE id=%s AND status='active'",
                               (account_id,))
            cur = await conn.execute(
                "INSERT INTO admin_cases (account_id,requested_by,case_ref,reason_code,action,status) "
                "VALUES (%s,%s,%s,%s,'freeze','completed') RETURNING id",
                (account_id, user.user_id, ref, reason))
            case = await cur.fetchone()
            await _audit(conn, user, "account_frozen", account=account_id, ref=ref, reason=reason)
    return JSONResponse({"id": account_id, "status": "frozen", "caseId": int(case["id"])})


@router.post("/accounts/{account_id}/unfreeze-requests")
async def request_release(account_id: int, request: Request, user: CurrentUser) -> JSONResponse:
    await authorize(request, user)
    account_id = _id(account_id)
    ref, reason = validate_case(await read_json_object(request))
    if reason not in {"customer_request", "review_completed", "error_correction"}:
        raise AppError(400, "motivo nao permitido para desbloqueio")
    async with request.app.state.pool.connection() as conn:
        async with conn.transaction():
            await _recent_lookup(conn, user, account_id, ref, reason)
            cur = await conn.execute(
                "SELECT status FROM accounts WHERE id=%s AND account_number<>%s FOR UPDATE",
                (account_id, SYSTEM_ACCOUNT))
            row = await cur.fetchone()
            if not row:
                raise AppError(404, "conta nao encontrada")
            if row["status"] != "frozen":
                raise AppError(409, "a conta precisa estar bloqueada")
            cur = await conn.execute(
                "SELECT id FROM admin_cases WHERE account_id=%s AND action='unfreeze' "
                "AND status='pending' LIMIT 1", (account_id,))
            if await cur.fetchone():
                raise AppError(409, "ja existe um pedido pendente para esta conta")
            cur = await conn.execute(
                "INSERT INTO admin_cases (account_id,requested_by,case_ref,reason_code,action,status) "
                "VALUES (%s,%s,%s,%s,'unfreeze','pending') RETURNING id",
                (account_id, user.user_id, ref, reason))
            case = await cur.fetchone()
            await _audit(conn, user, "release_requested", account=account_id, ref=ref, reason=reason)
    return JSONResponse({"caseId": int(case["id"]), "status": "pending"}, status_code=201)


@router.get("/unfreeze-requests")
async def pending(request: Request, user: CurrentUser) -> JSONResponse:
    await authorize(request, user, supervisor=True)
    async with request.app.state.pool.connection() as conn:
        async with conn.transaction():
            cur = await conn.execute(
                "SELECT k.id,k.account_id,k.requested_by,k.case_ref,k.reason_code,k.created_at,"
                "a.account_number,c.full_name FROM admin_cases k "
                "JOIN accounts a ON a.id=k.account_id JOIN customers c ON c.id=a.customer_id "
                "WHERE k.action='unfreeze' AND k.status='pending' "
                "ORDER BY k.created_at ASC,k.id ASC LIMIT 30")
            rows = await cur.fetchall()
            await _audit(conn, user, "pending_viewed")
    return JSONResponse({"items": [
        {"caseId": int(row["id"]), "accountId": int(row["account_id"]),
         "accountNumber": row["account_number"], "holderMasked": masked_name(row["full_name"]),
         "requestedBy": int(row["requested_by"]), "caseRef": row["case_ref"],
         "reasonCode": row["reason_code"], "createdAt": _iso(row["created_at"])} for row in rows
    ]})


@router.post("/unfreeze-requests/{case_id}/decision")
async def decide(case_id: int, request: Request, user: CurrentUser) -> JSONResponse:
    await authorize(request, user, supervisor=True)
    case_id = _id(case_id)
    data = await read_json_object(request)
    decision, reason = data.get("decision"), data.get("decisionReason")
    if decision not in ("approve", "reject") or reason not in RELEASE_DECISIONS:
        raise AppError(400, "decisao ou motivo invalido")
    if (decision == "approve") != (reason == "verified"):
        raise AppError(400, "aprovacao exige verificacao; rejeicao exige pendencia")
    async with request.app.state.pool.connection() as conn:
        async with conn.transaction():
            cur = await conn.execute(
                "SELECT account_id FROM admin_cases WHERE id=%s AND action='unfreeze'",
                (case_id,))
            first = await cur.fetchone()
            if not first:
                raise AppError(404, "solicitacao nao encontrada")
            account_id = int(first["account_id"])
            # Ordem de travas global: account e depois case.
            cur = await conn.execute("SELECT status FROM accounts WHERE id=%s FOR UPDATE",
                                     (account_id,))
            account = await cur.fetchone()
            cur = await conn.execute(
                "SELECT status,requested_by,case_ref FROM admin_cases "
                "WHERE id=%s AND action='unfreeze' FOR UPDATE", (case_id,))
            case = await cur.fetchone()
            if not account or not case or case["status"] != "pending":
                raise AppError(409, "solicitacao ja foi tratada")
            if int(case["requested_by"]) == user.user_id:
                raise AppError(403, "o solicitante nao pode decidir sobre o proprio pedido")
            if decision == "approve":
                if account["status"] != "frozen":
                    raise AppError(409, "estado da conta nao permite desbloqueio")
                await conn.execute(
                    "UPDATE accounts SET status='active' WHERE id=%s AND status='frozen'",
                    (account_id,))
            await conn.execute(
                "UPDATE admin_cases SET status=%s,reviewed_by=%s,decision_reason=%s,"
                "reviewed_at=CURRENT_TIMESTAMP(6) WHERE id=%s",
                ("approved" if decision == "approve" else "rejected", user.user_id, reason, case_id))
            await _audit(conn, user, "release_" + ("approved" if decision == "approve" else "rejected"),
                         account=account_id, ref=case["case_ref"], reason=reason)
    return JSONResponse({"caseId": case_id, "status": "approved" if decision == "approve" else "rejected"})


@router.get("/audit")
async def audit_recent(request: Request, user: CurrentUser) -> JSONResponse:
    await authorize(request, user, supervisor=True)
    async with request.app.state.pool.connection() as conn:
        async with conn.transaction():
            cur = await conn.execute(
                "SELECT id,actor_user_id,action,target_account_id,case_ref,reason_code,"
                "outcome,created_at FROM admin_audit_events ORDER BY id DESC LIMIT 30")
            rows = await cur.fetchall()
            await _audit(conn, user, "audit_viewed")
    return JSONResponse({"items": [
        {"id": int(row["id"]), "actorUserId": int(row["actor_user_id"]),
         "action": row["action"], "targetAccountId": row["target_account_id"],
         "caseRef": row["case_ref"], "reasonCode": row["reason_code"],
         "outcome": row["outcome"], "createdAt": _iso(row["created_at"])}
        for row in rows
    ]})
