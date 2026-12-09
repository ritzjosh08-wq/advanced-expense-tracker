import pytest

from tests.conftest import registration


def test_register(anon_client):
    response = anon_client.post(
        "/auth/register",
        json=registration(
            "Ritvik@Example.com", title="Dr", first_name=" Ritvik ", occupation="student"
        ),
    )

    assert response.status_code == 201
    data = response.json()
    assert data["email"] == "ritvik@example.com"
    assert data["title"] == "Dr"
    assert data["first_name"] == "Ritvik"
    assert data["occupation"] == "student"
    assert "password" not in data
    assert "hashed_password" not in data


def test_register_duplicate_email(anon_client):
    user = registration("ritvik@example.com")
    anon_client.post("/auth/register", json=user)

    response = anon_client.post("/auth/register", json=user)

    assert response.status_code == 409


@pytest.mark.parametrize(
    "payload",
    [
        registration("not-an-email"),
        registration(password="short"),
        registration(title="King"),
        registration(occupation="pirate"),
        registration(first_name="   "),
        {k: v for k, v in registration().items() if k != "last_name"},
        {"email": "ritvik@example.com", "password": "password123"},
    ],
)
def test_register_rejects_invalid_data(anon_client, payload):
    response = anon_client.post("/auth/register", json=payload)

    assert response.status_code == 422


def test_login_returns_token(anon_client, register_and_login):
    headers = register_and_login()

    assert headers["Authorization"].startswith("Bearer ")


@pytest.mark.parametrize(
    ("email", "password"),
    [("test@example.com", "wrong-password"), ("nobody@example.com", "password123")],
)
def test_login_with_bad_credentials(anon_client, register_and_login, email, password):
    register_and_login()

    response = anon_client.post("/auth/login", data={"username": email, "password": password})

    assert response.status_code == 401


def test_me(client):
    response = client.get("/auth/me")

    assert response.status_code == 200
    assert response.json()["email"] == "test@example.com"


@pytest.mark.parametrize(
    ("method", "url"),
    [
        ("get", "/auth/me"),
        ("get", "/expenses"),
        ("post", "/expenses"),
        ("get", "/expenses/1"),
        ("delete", "/expenses/1"),
        ("get", "/stats/summary"),
    ],
)
def test_protected_endpoints_need_login(anon_client, method, url):
    response = anon_client.request(method, url)

    assert response.status_code == 401


def test_invalid_token_is_rejected(anon_client):
    response = anon_client.get("/expenses", headers={"Authorization": "Bearer fake.token.here"})

    assert response.status_code == 401


def test_users_only_see_their_own_expenses(client, make_expense, register_and_login):
    my_expense = make_expense(note="mine")
    other_user = register_and_login("other@example.com", "password456")

    assert client.get("/expenses", headers=other_user).json() == []
    assert client.get(f"/expenses/{my_expense['id']}", headers=other_user).status_code == 404
    assert client.delete(f"/expenses/{my_expense['id']}", headers=other_user).status_code == 404
    assert client.get("/stats/summary", headers=other_user).json()["count"] == 0

    assert len(client.get("/expenses").json()) == 1


def test_password_may_contain_symbols_numbers_and_spaces(anon_client):
    password = "Ritvik's £ secret #42!"
    response = anon_client.post("/auth/register", json=registration(password=password))

    assert response.status_code == 201
    login = anon_client.post(
        "/auth/login", data={"username": "test@example.com", "password": password}
    )
    assert login.status_code == 200


def test_login_verifies_one_password_hash(anon_client, register_and_login, monkeypatch):
    from app import crud

    register_and_login()
    checks = []
    real_verify = crud.verify_password
    monkeypatch.setattr(crud, "verify_password", lambda *a: checks.append(1) or real_verify(*a))
    for email in ("test@example.com", "nobody@example.com"):
        anon_client.post("/auth/login", data={"username": email, "password": "wrong-password"})
    anon_client.post("/auth/login", data={"username": "test@example.com", "password": "password123"})
    assert len(checks) == 3  # one per attempt, whether or not the account exists
