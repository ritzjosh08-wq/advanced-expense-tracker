from tests.conftest import registration

DEMO_EMAIL = "demo.recruiter@example.com"


def test_health_check_accepts_head(anon_client):
    assert anon_client.head("/").status_code == 200
    assert anon_client.get("/").json() == {"status": "ok"}


def test_demo_disabled_without_demo_email(anon_client, monkeypatch):
    monkeypatch.delenv("DEMO_EMAIL", raising=False)

    assert anon_client.get("/auth/demo").json() == {"enabled": False}
    assert anon_client.post("/auth/demo").status_code == 404


def test_demo_disabled_when_account_missing(anon_client, monkeypatch):
    monkeypatch.setenv("DEMO_EMAIL", DEMO_EMAIL)

    assert anon_client.get("/auth/demo").json() == {"enabled": False}
    assert anon_client.post("/auth/demo").status_code == 404


def test_demo_login_returns_token_for_demo_account(anon_client, monkeypatch):
    monkeypatch.setenv("DEMO_EMAIL", DEMO_EMAIL.upper())  # matched case-insensitively
    anon_client.post("/auth/register", json=registration(DEMO_EMAIL))
    anon_client.post("/auth/register", json=registration("someone.else@example.com"))

    assert anon_client.get("/auth/demo").json() == {"enabled": True}
    response = anon_client.post("/auth/demo")

    assert response.status_code == 200
    token = response.json()["access_token"]
    me = anon_client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.json()["email"] == DEMO_EMAIL
