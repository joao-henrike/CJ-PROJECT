"""Casos de uso do auth-service: login, cadastro e login social com Google."""

import secrets

from aurora_common.errors import INTERNAL_ERROR_MESSAGE, AppError, error_message
from aurora_common.jsonlog import log_event
from aurora_common.netutil import encode_uri_component
from aurora_common.security import InvalidTokenError, TokenService

from auth_service.domain import MIN_PASSWORD_LENGTH, format_account_number, is_valid_cpf, normalize_cpf
from auth_service.errors import DuplicateDocumentError, DuplicateUsernameError, InvalidPasswordError
from auth_service.models import (
    GoogleUser,
    LoginResult,
    NewCustomer,
    ProvisionedCustomer,
    SignupResult,
)
from auth_service.payloads import LoginData, SignupData
from auth_service.ports import AuthDatabase, AuthMetrics, AuthRepository, GoogleIdentityProvider, PasswordHasher

# Limites das colunas (varchar) — antes, valores maiores estouravam como 500.
MAX_FULL_NAME_LENGTH = 120
MAX_USERNAME_LENGTH = 60
MAX_DOCUMENT_LENGTH = 20

GOOGLE_NOT_CONFIGURED = "login com Google nao configurado neste ambiente"
USERNAME_TAKEN = "nome de usuario ja esta em uso"
DOCUMENT_TAKEN = "CPF ja cadastrado"


class AuthService:
    def __init__(
        self,
        *,
        db: AuthDatabase,
        hasher: PasswordHasher,
        tokens: TokenService,
        metrics: AuthMetrics,
        google: GoogleIdentityProvider | None,
        portal_base_url: str,
        email_signup_required: bool = False,
    ) -> None:
        self._db = db
        self._hasher = hasher
        self._tokens = tokens
        self._metrics = metrics
        self._google = google
        self._portal = portal_base_url.rstrip("/")
        self.email_signup_required = email_signup_required

    @property
    def google_enabled(self) -> bool:
        return self._google is not None

    # ------------------------------------------------------------------- login
    async def login(self, data: LoginData, ip: str | None, user_agent: str | None = None) -> LoginResult:
        if not data.username or not data.password:
            await self._record_access_event(user_id=None, customer_id=None, username=data.username,
                event_type="login", success=False, ip_address=ip, user_agent=user_agent)
            log_event("login_attempt", result="failure", reason="campos_ausentes")
            self._metrics.login_attempt("failure")
            raise AppError(400, "username e password sao obrigatorios")

        username, password = data.username, data.password
        try:
            async with self._db.repository() as repo:
                user = await repo.find_local_user(username)
            # Sempre executa um bcrypt (mesmo sem usuário): o tempo de resposta
            # não revela se o username existe.
            password_ok = await self._hasher.verify(password, user.password_hash if user else None)

            if user is None or not password_ok:
                await self._record_access_event(user_id=user.id if user else None,
                    customer_id=user.customer_id if user else None, username=username,
                    event_type="login", success=False, ip_address=ip, user_agent=user_agent)
                log_event("login_attempt", level="warn", result="failure", reason="credenciais_invalidas")
                self._metrics.login_attempt("failure")
                raise AppError(401, "credenciais invalidas")

            token = await self._issue_session_token(
                user_id=user.id, customer_id=user.customer_id, username=username,
                ip_address=ip, user_agent=user_agent, event_type="login",
            )
            log_event("login_attempt", result="success")
            self._metrics.login_attempt("success")
            return LoginResult(token=token, customer_id=user.customer_id, full_name=user.full_name)
        except AppError:
            raise
        except Exception as exc:
            log_event("login_error", level="error", error=error_message(exc))
            raise AppError(500, INTERNAL_ERROR_MESSAGE) from exc

    # ------------------------------------------------------------------ cadastro
    async def signup(self, data: SignupData, *, ip: str | None = None, user_agent: str | None = None) -> SignupResult:
        """Cadastro legado, permitido apenas nos testes com verification off."""
        if self.email_signup_required:
            raise AppError(409, "cadastro requer verificacao por email; use /signup/start")
        if not data.full_name or not data.username or not data.password:
            # Sem métrica: o Node também não contava este caso.
            raise AppError(400, "fullName, username e password sao obrigatorios")
        full_name, username, password = data.full_name, data.username, data.password
        self._validate_signup(data, full_name=full_name, username=username, password=password)

        try:
            async with self._db.repository() as repo:
                if await repo.username_exists(username):
                    raise self._signup_rejected(409, USERNAME_TAKEN)
                document_id = normalize_cpf(data.document_id)
                if document_id and await repo.document_exists(document_id):
                    raise self._signup_rejected(409, DOCUMENT_TAKEN)

            # Fora do bloco acima: não segura uma conexão do pool durante o bcrypt.
            password_hash = await self._hasher.hash(password)
            created = await self._provision(
                NewCustomer(
                    full_name=full_name,
                    auth_provider="local",
                    document_id=normalize_cpf(data.document_id),
                    username=username,
                    password_hash=password_hash,
                )
            )
            token = await self._issue_session_token(
                user_id=created.user_id, customer_id=created.customer_id, username=username,
                ip_address=ip, user_agent=user_agent, event_type="signup",
            )
            self._metrics.signup("local", "success")
            log_event(
                "signup", customerId=created.customer_id, provider="local", result="success"
            )
            return SignupResult(
                token=token,
                customer_id=created.customer_id,
                full_name=full_name,
                account_number=created.account_number,
            )
        except AppError:
            raise
        # Corrida entre a checagem acima e o INSERT: o banco é a palavra final (antes: 500).
        except DuplicateUsernameError:
            raise self._signup_rejected(409, USERNAME_TAKEN) from None
        except DuplicateDocumentError:
            raise self._signup_rejected(409, DOCUMENT_TAKEN) from None
        except InvalidPasswordError:
            raise self._signup_rejected(400, "senha invalida") from None
        except Exception as exc:
            self._metrics.signup("local", "failure")
            log_event("signup_error", level="error", error=error_message(exc))
            raise AppError(500, INTERNAL_ERROR_MESSAGE) from exc

    async def change_password(
        self, *, username: str | None, current_password: str | None, new_password: str | None
    ) -> None:
        """Altera senha local com verificação da senha atual e atualização condicional do hash."""
        if not username:
            raise AppError(400, "alteracao de senha indisponivel para esta conta")
        if not current_password or not new_password:
            raise AppError(400, "senha atual e nova senha sao obrigatorias")
        if len(new_password) < MIN_PASSWORD_LENGTH:
            raise AppError(400, "a senha deve ter no minimo 8 caracteres")

        try:
            async with self._db.repository() as repo:
                user = await repo.find_local_user(username)

            # Login social não tem hash de senha local; não revele o provedor.
            if user is None or not await self._hasher.verify(current_password, user.password_hash):
                raise AppError(400, "senha atual invalida")
            if await self._hasher.verify(new_password, user.password_hash):
                raise AppError(400, "a nova senha deve ser diferente da atual")

            new_hash = await self._hasher.hash(new_password)
            async with self._db.repository() as repo:
                changed = await repo.update_local_password(username, user.password_hash, new_hash)
            if not changed:
                raise AppError(409, "a senha foi alterada em outra requisicao; tente novamente")

            log_event("password_change", result="success")
        except AppError:
            raise
        except InvalidPasswordError:
            raise AppError(400, "senha invalida") from None
        except Exception as exc:
            log_event("password_change_error", level="error", error=error_message(exc))
            raise AppError(500, INTERNAL_ERROR_MESSAGE) from exc

    def _validate_signup(self, data: SignupData, *, full_name: str, username: str, password: str) -> None:
        if len(password) < MIN_PASSWORD_LENGTH:
            raise self._signup_rejected(400, "a senha deve ter no minimo 8 caracteres")
        document = data.document_id
        if data.document_malformed or (
            document and (len(document) > MAX_DOCUMENT_LENGTH or not is_valid_cpf(document))
        ):
            raise self._signup_rejected(400, "CPF invalido")
        if len(full_name) > MAX_FULL_NAME_LENGTH:
            raise self._signup_rejected(400, f"fullName deve ter no maximo {MAX_FULL_NAME_LENGTH} caracteres")
        if len(username) > MAX_USERNAME_LENGTH:
            raise self._signup_rejected(400, f"username deve ter no maximo {MAX_USERNAME_LENGTH} caracteres")

    def _signup_rejected(self, status_code: int, message: str) -> AppError:
        self._metrics.signup("local", "failure")
        return AppError(status_code, message)

    async def _provision(self, customer: NewCustomer) -> ProvisionedCustomer:
        """Cria customer + user + account atomicamente para cadastro e Google."""
        async with self._db.repository() as repo, repo.transaction():
            return await self._provision_in_transaction(repo, customer)

    async def _provision_in_transaction(
        self, repo: AuthRepository, customer: NewCustomer,
    ) -> ProvisionedCustomer:
        """O chamador controla a transacao; nao adquire outra conexao."""
        customer_id = await repo.insert_customer(
            customer.full_name, customer.document_id, customer.email, customer.phone_e164,
        )
        user_id = await repo.insert_user(
            customer_id=customer_id,
            username=customer.username,
            password_hash=customer.password_hash,
            auth_provider=customer.auth_provider,
            google_sub=customer.google_sub,
            email=customer.email,
            email_verified=customer.email_verified,
        )
        account_number = format_account_number(await repo.next_account_sequence())
        account_id = await repo.insert_account(customer_id, account_number)
        if customer.document_id:
            await repo.insert_pix_key(account_id, "cpf", customer.document_id)
        return ProvisionedCustomer(
            user_id=user_id, customer_id=customer_id, full_name=customer.full_name, account_number=account_number
        )

    # -------------------------------------------------------------------- Google
    def new_google_state(self) -> str:
        """Cria o state curto que também será vinculado ao navegador por cookie."""
        return self._tokens.issue_state_token()

    def google_authorization_url(self, state: str | None = None) -> str:
        """URL de autorização Google com state verificável no callback."""
        google = self._require_google(f"{GOOGLE_NOT_CONFIGURED} (faltam credenciais OAuth)")
        return google.authorization_url(state or self.new_google_state())

    async def google_callback(
        self, *, code: str | None, state: str | None, error: str | None,
        ip_address: str | None = None, user_agent: str | None = None,
    ) -> str:
        """Conclui o login e devolve a URL do portal para onde redirecionar (nunca levanta 5xx)."""
        google = self._require_google(GOOGLE_NOT_CONFIGURED)

        if error:
            log_event("google_login", level="warn", result="failure", reason=error)
            return self._portal_url(f"/app.html?oauth_error={encode_uri_component(error)}")

        try:
            self._tokens.verify_state_token(state)
        except InvalidTokenError:
            log_event("google_login", level="warn", result="failure", reason="state_invalido_ou_expirado")
            return self._portal_url("/app.html?oauth_error=state_invalido")

        try:
            return await self._complete_google_login(google, code, ip_address=ip_address, user_agent=user_agent)
        except Exception as exc:
            log_event("google_login_error", level="error", error=error_message(exc))
            return self._portal_url("/app.html?oauth_error=falha_ao_autenticar")

    async def _complete_google_login(
        self, google: GoogleIdentityProvider, code: str | None, *,
        ip_address: str | None = None, user_agent: str | None = None,
    ) -> str:
        if not code:
            raise ValueError("parametro 'code' ausente no callback")
        profile = await google.fetch_profile(code)
        verified_email = profile.email if profile.email and profile.email_verified else None
        full_name = (profile.name or verified_email or "")[:MAX_FULL_NAME_LENGTH]
        if not full_name:
            raise ValueError("perfil do Google sem nome nem e-mail")

        async with self._db.repository() as repo:
            user = await repo.find_google_user(profile.sub)

        is_new_account = user is None
        if user is None:
            created = await self._provision(
                NewCustomer(
                    full_name=full_name,
                    auth_provider="google",
                    google_sub=profile.sub,
                    email=verified_email,
                    email_verified=verified_email is not None,
                )
            )
            user = GoogleUser(id=created.user_id, customer_id=created.customer_id, full_name=created.full_name)
        else:
            async with self._db.repository() as repo, repo.transaction():
                await repo.update_google_email(profile.sub, verified_email, verified_email is not None)

        token = await self._issue_session_token(
            user_id=user.id, customer_id=user.customer_id, username=verified_email,
            ip_address=ip_address, user_agent=user_agent, event_type="google_login",
        )
        if is_new_account:
            self._metrics.signup("google", "success")
        log_event("google_login", result="success", newAccount=is_new_account)

        # Token no *fragmento* da URL: não chega a logs de servidor nem a proxies.
        return self._portal_url(
            f"/app.html#token={encode_uri_component(token)}&name={encode_uri_component(user.full_name)}"
        )

    async def _issue_session_token(
        self, *, user_id: int, customer_id: int, username: str | None,
        ip_address: str | None, user_agent: str | None, event_type: str,
    ) -> str:
        session_id = secrets.token_urlsafe(32)
        token = self._tokens.issue_access_token(
            user_id=user_id, customer_id=customer_id, username=username, session_id=session_id
        )
        device_label = (user_agent or "Navegador desconhecido").strip()[:200] or "Navegador desconhecido"
        async with self._db.repository() as repo, repo.transaction():
            await repo.create_session(session_id=session_id, user_id=user_id, customer_id=customer_id,
                username=username, device_label=device_label, user_agent=user_agent, ip_address=ip_address)
            await repo.record_access_event(user_id=user_id, customer_id=customer_id, username=username,
                event_type=event_type, success=True, ip_address=ip_address, user_agent=user_agent,
                session_id=session_id)
        return token

    async def _record_access_event(
        self, *, user_id: int | None, customer_id: int | None, username: str | None,
        event_type: str, success: bool, ip_address: str | None, user_agent: str | None,
    ) -> None:
        try:
            async with self._db.repository() as repo:
                await repo.record_access_event(user_id=user_id, customer_id=customer_id, username=username,
                    event_type=event_type, success=success, ip_address=ip_address, user_agent=user_agent)
        except Exception as exc:
            log_event("access_event_write_failed", level="warn", error=error_message(exc))

    def _require_google(self, not_configured_message: str) -> GoogleIdentityProvider:
        if self._google is None:
            raise AppError(501, not_configured_message)
        return self._google

    def _portal_url(self, path_and_query: str) -> str:
        return f"{self._portal}{path_and_query}"
