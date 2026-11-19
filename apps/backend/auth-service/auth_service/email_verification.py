"""Cadastro local em duas fases: confirmação do endereço de email antes da conta/JWT.

O código nunca é persistido ou logado em texto claro. A prova de posse do email
é vinculada a um challenge com expiração/tentativas limitadas no MariaDB.
"""
import asyncio
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
import hashlib
import hmac
import re
import secrets
import smtplib
import ssl

from aurora_common.errors import AppError
from aurora_common.jsonlog import log_event
from auth_service.domain import normalize_cpf
from auth_service.errors import DuplicateDocumentError, DuplicateUsernameError, DuplicateEmailError
from auth_service.models import NewCustomer, SignupResult
from auth_service.payloads import SignupData

_EMAIL_RE = re.compile(
    r"[A-Za-z0-9.!#$%&'*+/=?^_`{|}~-]+@"
    r"(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+"
    r"[A-Za-z]{2,63}\Z"
)
_PHONE_RE = re.compile(r"\+[1-9][0-9]{7,14}\Z")
_CODE_RE = re.compile(r"[0-9]{6}\Z")
CHALLENGE_TTL = timedelta(minutes=10)
RESEND_COOLDOWN = timedelta(seconds=60)
MAX_ATTEMPTS = 5


def normalize_email(raw: object) -> str | None:
    """Checagem sintática conservadora: não prova entrega nem posse do endereço."""
    if not isinstance(raw, str):
        return None
    email = raw.strip().lower()
    if len(email) > 160 or len(email) < 6 or ".." in email or not _EMAIL_RE.fullmatch(email):
        return None
    return email


def normalize_phone(raw: object) -> str | None:
    """Normaliza telefones brasileiros locais para +55; internacionais exigem E.164."""
    if not isinstance(raw, str):
        return None
    value = raw.strip()
    digits = re.sub(r"[^0-9]", "", value)
    if value.startswith("+"):
        normalized = "+" + digits if re.fullmatch(r"\+[0-9 ()-]+", value) else ""
    elif re.fullmatch(r"[0-9 ()-]+", value) and len(digits) in (10, 11):
        normalized = "+55" + digits
    else:
        return None
    if not _PHONE_RE.fullmatch(normalized):
        return None
    if normalized.startswith("+55"):
        national = normalized[3:]
        if len(national) not in (10, 11) or int(national[:2]) < 11:
            return None
        if (len(national) == 11 and national[2] != "9") or (len(national) == 10 and national[2] == "9"):
            return None
    return normalized


class SMTPEmailSender:
    """SMTP com TLS validado pelo SO; nunca escreve o OTP em logs."""

    def __init__(
        self, *, host: str | None, port: int, username: str | None,
        password: str | None, from_email: str | None, security: str = "starttls",
    ) -> None:
        self.host = (host or "").strip()
        self.port = port
        self.username = username or None
        self.password = password or None
        self.from_email = normalize_email(from_email)
        self.security = security

    @property
    def configured(self) -> bool:
        return bool(self.host and self.from_email and self.security in {"ssl", "starttls"}
                    and bool(self.username) == bool(self.password))

    async def send_code(self, to: str, code: str) -> None:
        if not self.configured:
            raise AppError(503, "envio de email nao configurado; contate o administrador")
        await asyncio.to_thread(self._send, to, code)

    def _send(self, to: str, code: str) -> None:
        message = EmailMessage()
        message["From"] = self.from_email
        message["To"] = to
        message["Subject"] = "CJ Bank: codigo de verificacao do cadastro"
        message.set_content(
            f"Seu codigo de verificacao do CJ Bank e: {code}\n"
            "Validade: 10 minutos. Se voce nao solicitou este cadastro, ignore.\n"
            "Nao compartilhe este codigo com ninguem.\n"
        )
        self.send_message(message)

    @contextmanager
    def connection(self):
        if not self.configured:
            raise AppError(503, "envio de email nao configurado; contate o administrador")
        context = ssl.create_default_context()
        client = (smtplib.SMTP_SSL(self.host, self.port, timeout=10, context=context)
                  if self.security == "ssl" else smtplib.SMTP(self.host, self.port, timeout=10))
        try:
            if self.security == "starttls":
                client.ehlo()
                client.starttls(context=context)
                client.ehlo()
            if self.username:
                if self.host.lower().rstrip(".") == "smtp.gmail.com":
                    # Gmail: reproduce the verified SSL/STARTTLS AUTH LOGIN exchange.
                    # Avoid smtplib.login() trying AUTH PLAIN with an initial response.
                    client.ehlo_or_helo_if_needed()
                    if not client.has_extn("auth") or "LOGIN" not in client.esmtp_features.get("auth", "").upper().split():
                        raise smtplib.SMTPNotSupportedError("Gmail AUTH LOGIN unavailable")
                    client.user = self.username
                    client.password = self.password or ""
                    client.auth("LOGIN", client.auth_login, initial_response_ok=False)
                else:
                    client.login(self.username, self.password or "")
            yield client
        finally:
            # A falha de QUIT nao deve mascarar a resposta de DATA/NOOP.
            try:
                client.quit()
            except (OSError, smtplib.SMTPException):
                pass
            finally:
                client.close()

    def send_message(self, message: EmailMessage) -> None:
        with self.connection() as smtp:
            refused = smtp.send_message(message)
            if refused:
                raise smtplib.SMTPRecipientsRefused(refused)


class EmailSignupService:
    def __init__(self, *, auth, db, hasher, sender, code_secret: str) -> None:
        self.auth = auth
        self.db = db
        self.hasher = hasher
        self.sender = sender
        self.code_secret = code_secret.encode("utf-8")

    def _digest(self, challenge_id: str, code: str) -> str:
        value = f"cjbank.signup.v1:{challenge_id}:{code}".encode("ascii")
        return hmac.new(self.code_secret, value, hashlib.sha256).hexdigest()

    @staticmethod
    def _new_code() -> str:
        return f"{secrets.randbelow(1_000_000):06d}"

    async def start(self, data: SignupData) -> dict:
        if not self.sender.configured:
            raise AppError(503, "envio de email nao configurado; contate o administrador")
        if not data.full_name or not data.username or not data.password:
            raise AppError(400, "fullName, username e password sao obrigatorios")
        self.auth._validate_signup(
            data, full_name=data.full_name, username=data.username, password=data.password
        )
        email = normalize_email(data.email)
        if not email:
            raise AppError(400, "email invalido ou ausente")
        if data.phone_malformed or (data.phone is not None and not normalize_phone(data.phone)):
            raise AppError(400, "numero de telefone invalido")
        phone = normalize_phone(data.phone) if data.phone else None

        async with self.db.repository() as repo:
            if (await repo.username_exists(data.username)
                or (data.document_id and await repo.document_exists(normalize_cpf(data.document_id)))
                or await repo.email_exists(email)):
                raise AppError(409, "nao foi possivel iniciar o cadastro com estes dados")

        password_hash = await self.hasher.hash(data.password)
        challenge_id, code = secrets.token_urlsafe(24), self._new_code()
        expires = datetime.now(timezone.utc).replace(tzinfo=None) + CHALLENGE_TTL
        try:
            async with self.db.repository() as repo:
                await repo.delete_expired_signup_challenges()
                await repo.insert_signup_challenge(
                    challenge_id=challenge_id, full_name=data.full_name,
                    username=data.username, document_id=normalize_cpf(data.document_id),
                    password_hash=password_hash, email=email, phone_e164=phone,
                    code_hmac=self._digest(challenge_id, code), expires_at=expires,
                )
        except Exception as exc:
            log_event("signup_challenge_error", level="warn", reason=type(exc).__name__)
            raise AppError(409, "cadastro em andamento ou dados ja utilizados") from None

        try:
            await self.sender.send_code(email, code)
        except Exception as exc:
            async with self.db.repository() as repo:
                await repo.delete_signup_challenge(challenge_id)
            log_event("email_delivery_failed", level="warn", reason=type(exc).__name__)
            raise AppError(503, "nao foi possivel enviar o email; tente novamente") from None
        log_event("email_challenge_sent", result="success")
        return {"challengeId": challenge_id, "expiresInSeconds": 600, "resendAfterSeconds": 60}

    async def resend(self, challenge_id: object) -> dict:
        if not isinstance(challenge_id, str) or len(challenge_id) > 64 or not challenge_id:
            raise AppError(400, "challengeId invalido")
        if not self.sender.configured:
            raise AppError(503, "envio de email indisponivel")
        code = self._new_code()
        async with self.db.repository() as repo, repo.transaction():
            row = await repo.find_signup_challenge(challenge_id, for_update=True)
            now = datetime.now(timezone.utc).replace(tzinfo=None)
            if not row or row["expires_at"] <= now or row["failed_attempts"] >= MAX_ATTEMPTS:
                raise AppError(400, "solicitacao de cadastro expirada ou invalida")
            if row["sent_at"] > now - RESEND_COOLDOWN:
                raise AppError(429, "aguarde antes de reenviar outro codigo")
            # Serializa reenvio/verify: rollback preserva o codigo anterior se SMTP falhar.
            await repo.reset_signup_code(challenge_id, self._digest(challenge_id, code), now + CHALLENGE_TTL)
            try:
                await self.sender.send_code(row["email"], code)
            except Exception as exc:
                log_event("email_delivery_failed", level="warn", reason=type(exc).__name__)
                raise AppError(503, "nao foi possivel reenviar o email") from None
        return {"status": "sent", "expiresInSeconds": 600, "resendAfterSeconds": 60}

    async def verify(
        self, challenge_id: object, code: object, *,
        ip: str | None, user_agent: str | None,
    ) -> SignupResult:
        if not isinstance(challenge_id, str) or not (1 <= len(challenge_id) <= 64):
            raise AppError(400, "challengeId invalido")
        if not isinstance(code, str) or not _CODE_RE.fullmatch(code):
            raise AppError(400, "codigo de verificacao invalido")
        result = "invalid"
        created = None
        try:
            async with self.db.repository() as repo, repo.transaction():
                row = await repo.find_signup_challenge(challenge_id, for_update=True)
                now = datetime.now(timezone.utc).replace(tzinfo=None)
                if row and row["expires_at"] > now and row["failed_attempts"] < MAX_ATTEMPTS:
                    if not hmac.compare_digest(row["code_hmac"], self._digest(challenge_id, code)):
                        await repo.increment_signup_failures(challenge_id)
                    else:
                        created = await self.auth._provision_in_transaction(
                            repo, NewCustomer(
                                full_name=row["full_name"], auth_provider="local",
                                document_id=row["document_id"], username=row["username"],
                                password_hash=row["password_hash"], email=row["email"],
                                email_verified=True, phone_e164=row["phone_e164"],
                            )
                        )
                        await repo.delete_signup_challenge(challenge_id)
                        result = "verified"
        except (DuplicateDocumentError, DuplicateUsernameError, DuplicateEmailError):
            # O rollback tambem desfaz qualquer customer inserido antes da colisao.
            raise AppError(409, "dados do cadastro ja utilizados") from None
        if result != "verified" or created is None:
            raise AppError(400, "codigo expirado, incorreto ou sem tentativas restantes")
        token = await self.auth._issue_session_token(
            user_id=created.user_id, customer_id=created.customer_id,
            username=row["username"], ip_address=ip, user_agent=user_agent, event_type="signup",
        )
        self.auth._metrics.signup("local", "success")
        log_event("signup_verified", result="success")
        return SignupResult(
            token=token, customer_id=created.customer_id,
            full_name=row["full_name"], account_number=created.account_number,
        )
