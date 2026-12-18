import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.config import settings
from app.database import Base, get_db
from app.main import app
from app.seed import seed

USER = {"phone": "89001234567", "password": "secret123", "name": "Иван"}
OTHER = {"phone": "89007654321", "password": "secret123", "name": "Пётр"}


@pytest.fixture
def engine(monkeypatch):
    # тесты не должны зависеть от .env разработчика
    monkeypatch.setattr(settings, "app_env", "development")
    monkeypatch.setattr(settings, "payment_mode", "sandbox")
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        seed(db)

    def override():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = override
    yield engine
    app.dependency_overrides.clear()


def make_client(user: dict) -> TestClient:
    client = TestClient(app)
    client.post("/api/auth/register", json=user)
    client.post("/api/auth/login", json=user)
    return client


@pytest.fixture
def client(engine):
    return make_client(USER)


@pytest.fixture
def other_client(engine):
    return make_client(OTHER)
