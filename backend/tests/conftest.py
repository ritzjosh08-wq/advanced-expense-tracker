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
def client():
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

