import re

import pytest

from app.routers import auth as auth_router


@pytest.fixture
def outbox(monkeypatch):
    """Capture reset emails instead of sending them."""
    sent = []
    monkeypatch.setattr(
        auth_router,
        "send_email",
        lambda to, subject, text, html=None: sent.append({"to": to, "text": text, "html": html}),
    )
    return sent


def token_from(email):
    return re.search(r"token=([\w-]+)", email["text"]).group(1)


def test_forgot_password_emails_the_registered_address(anon_client, register_and_login, outbox):
    register_and_login("Person@Example.com", "password123")

    response = anon_client.post("/auth/forgot-password", json={"email": "PERSON@example.com"})

    assert response.status_code == 202
    assert [email["to"] for email in outbox] == ["person@example.com"]
    assert "http://localhost:5173/reset-password?token=" in outbox[0]["text"]
    assert "Hello Mr User" in outbox[0]["text"]


def test_forgot_password_does_not_reveal_unknown_emails(anon_client, register_and_login, outbox):
    register_and_login()

    known = anon_client.post("/auth/forgot-password", json={"email": "test@example.com"})
    unknown = anon_client.post("/auth/forgot-password", json={"email": "nobody@example.com"})

    assert unknown.status_code == known.status_code == 202
    assert unknown.json() == known.json()
    assert len(outbox) == 1


def test_forgot_password_is_rate_limited(anon_client, register_and_login, outbox):
    register_and_login()

    for _ in range(3):
        anon_client.post("/auth/forgot-password", json={"email": "test@example.com"})

    assert len(outbox) == 1


def test_reset_password_changes_it_and_logs_out_old_sessions(
    anon_client, register_and_login, outbox
):
    old_session = register_and_login()
    anon_client.post("/auth/forgot-password", json={"email": "test@example.com"})

    response = anon_client.post(
        "/auth/reset-password",
        json={"token": token_from(outbox[0]), "password": "new-p@ssword 99"},
    )

    assert response.status_code == 200
    old_login = anon_client.post(
        "/auth/login", data={"username": "test@example.com", "password": "password123"}
    )
    new_login = anon_client.post(
        "/auth/login", data={"username": "test@example.com", "password": "new-p@ssword 99"}
    )
    assert old_login.status_code == 401
    assert new_login.status_code == 200
    assert anon_client.get("/auth/me", headers=old_session).status_code == 401
    new_session = {"Authorization": f"Bearer {new_login.json()['access_token']}"}
    assert anon_client.get("/auth/me", headers=new_session).status_code == 200


def test_reset_link_works_only_once(anon_client, register_and_login, outbox):
    register_and_login()
    anon_client.post("/auth/forgot-password", json={"email": "test@example.com"})
    token = token_from(outbox[0])

    first = anon_client.post("/auth/reset-password", json={"token": token, "password": "first-new-1"})
    second = anon_client.post("/auth/reset-password", json={"token": token, "password": "second-new-2"})

    assert first.status_code == 200
    assert second.status_code == 400


@pytest.mark.parametrize(
    "payload",
    [
        {"token": "not-a-real-token-at-all", "password": "password123"},
    ],
)
def test_reset_password_rejects_bad_tokens(anon_client, payload):
    response = anon_client.post("/auth/reset-password", json=payload)

    assert response.status_code == 400
    assert "expired" in response.json()["detail"]


def test_reset_password_rejects_short_password(anon_client):
    response = anon_client.post(
        "/auth/reset-password", json={"token": "x" * 20, "password": "short"}
    )

    assert response.status_code == 422


def test_expired_reset_link_is_rejected(anon_client, register_and_login, outbox, monkeypatch):
    from datetime import timedelta

    from app import crud

    monkeypatch.setattr(crud, "RESET_TOKEN_LIFETIME", timedelta(seconds=-1))
    register_and_login()
    anon_client.post("/auth/forgot-password", json={"email": "test@example.com"})

    response = anon_client.post(
        "/auth/reset-password", json={"token": token_from(outbox[0]), "password": "password456"}
    )

    assert response.status_code == 400
