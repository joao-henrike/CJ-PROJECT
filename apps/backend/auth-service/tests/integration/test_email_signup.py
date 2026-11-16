"""Contrato HTTP + MariaDB real com SMTP fake: nenhum email externo e enviado."""
import pytest
from aurora_testing import unique_username
from tests.integration.conftest import _client, GOOGLE_DISABLED


class CaptureSMTP:
    configured = True

    def __init__(self):
        self.messages = []

    async def send_code(self, email: str, code: str) -> None:
        self.messages.append((email, code))


@pytest.fixture
def verified_client():
    with _client(
        **GOOGLE_DISABLED, email_signup_required=True,
        smtp_host="smtp.example.test", smtp_from_email="noreply@example.test",
    ) as client:
        sender = CaptureSMTP()
        client.app.state.email_signups.sender = sender
        yield client, sender


def test_email_signup_requires_code_before_account_creation(verified_client):
    client, smtp = verified_client
    username = unique_username()
    email = f"{username}@example.test"
    before = client.post("/login", json={"username": username, "password": "senhaSegura123"})
    assert before.status_code == 401

    legacy = client.post("/signup", json={
        "fullName": "Pessoa De Teste", "username": username, "password": "senhaSegura123",
    })
    assert legacy.status_code == 409

    started = client.post("/signup/start", json={
        "fullName": "Pessoa De Teste", "username": username,
        "password": "senhaSegura123", "email": email, "phone": "(11) 99999-8888",
    })
    assert started.status_code == 202, started.json()
    challenge_id = started.json()["challengeId"]
    assert len(challenge_id) >= 20
    assert smtp.messages[-1][0] == email
    code = smtp.messages[-1][1]
    assert len(code) == 6

    unverified = client.post("/login", json={"username": username, "password": "senhaSegura123"})
    assert unverified.status_code == 401, "nenhuma conta deveria existir antes da prova do email"

    rejected = client.post("/signup/verify", json={
        "challengeId": challenge_id,
        "code": "987654" if code != "987654" else "123456",
    })
    assert rejected.status_code == 400
    verified = client.post("/signup/verify", json={"challengeId": challenge_id, "code": code})
    assert verified.status_code == 201, verified.json()
    assert verified.json()["token"]
    assert verified.json()["account"]["accountNumber"]
    assert verified.json()["customer"]["fullName"] == "Pessoa De Teste"

    replay = client.post("/signup/verify", json={"challengeId": challenge_id, "code": code})
    assert replay.status_code == 400
    login = client.post("/login", json={"username": username, "password": "senhaSegura123"})
    assert login.status_code == 200
    duplicate = client.post("/signup/start", json={
        "fullName": "Outra Pessoa", "username": unique_username(),
        "password": "senhaSegura123", "email": email,
    })
    assert duplicate.status_code == 409


def test_email_signup_rejects_invalid_email_and_phone(verified_client):
    client, smtp = verified_client
    for changes in ({"email": "invalido"}, {"phone": "123"}):
        payload = {
            "fullName": "Pessoa De Teste", "username": unique_username(),
            "password": "senhaSegura123", "email": "pessoa@example.test",
        }
        payload.update(changes)
        response = client.post("/signup/start", json=payload)
        assert response.status_code == 400, response.json()
    assert not smtp.messages
