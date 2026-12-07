import os


import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.main import app 

TEST_DATABASE_URL = os.getenv("TEST_DATABASE_URL")
if TEST_DATABASE_URL is None or "test" not in TEST_DATABASE_URL:
    raise RuntimeError("Set TEST_DATABASE_URL in backend/.env to a seperate *test* database")

engine = create_engine(TEST_DATABASE_URL)
TestingSessionLocal = sessionmaker(bind=engine)


@pytest.fixture
def anon_client():
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


PROFILE = {"title": "Mr", "first_name": "Test", "last_name": "User", "occupation": "employee"}


def registration(email="test@example.com", password="password123", **overrides):
    """A complete, valid registration payload."""
    return {**PROFILE, "email": email, "password": password, **overrides}


@pytest.fixture
def register_and_login(anon_client):
    def _register_and_login(email="test@example.com", password="password123"):
        anon_client.post("/auth/register", json=registration(email, password))
        response = anon_client.post(
            "/auth/login", data={"username": email, "password": password}
        )
        assert response.status_code == 200, response.text
        return {"Authorization": f"Bearer {response.json()['access_token']}"}

    return _register_and_login


@pytest.fixture
def client(anon_client, register_and_login):
    anon_client.headers.update(register_and_login())
    return anon_client

@pytest.fixture
def make_expense(client):
    def _make_expense(**overrides):
        payload = {
            "amount": 12.50,
            "category": "food",
            "note": "Tesco",
            "expense_date": "2026-12-01",
        }
        payload.update(overrides)
        response = client.post("/expenses",json=payload)
        assert response.status_code == 201,response.text
        return response.json()
    return _make_expense

