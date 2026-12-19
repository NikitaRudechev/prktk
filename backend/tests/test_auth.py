import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models import AuthSession, User

NEW_USER = {"phone": "+7 (900) 123-45-67", "password": "secret", "name": "Иван"}
LOGIN = {"phone": "89001234567", "password": "secret"}


@pytest.fixture
def ctx():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)

    def override():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = override
    # без `with`: lifespan не запускается и настоящая mdk.db не трогается
    yield TestClient(app), engine
    app.dependency_overrides.clear()


def test_register_login_me_logout(ctx):
    client, engine = ctx
    created = client.post("/api/auth/register", json=NEW_USER)
    assert created.status_code == 201
    assert created.json()["user"]["phone"] == "79001234567"
    assert client.get("/api/auth/me").status_code == 401

    login = client.post("/api/auth/login", json=LOGIN)
    assert login.status_code == 200
    assert "HttpOnly" in login.headers["set-cookie"]
    with Session(engine) as db:
        assert db.scalar(select(AuthSession.token_hash)) != client.cookies["rk_session"]
    assert client.get("/api/auth/me").json()["user"]["name"] == "Иван"

    token = client.cookies["rk_session"]
    assert client.post("/api/auth/logout").status_code == 200
    client.cookies.set("rk_session", token)  # старый токен больше не действует
    assert client.get("/api/auth/me").status_code == 401


def test_errors(ctx):
    client, _ = ctx
    client.post("/api/auth/register", json=NEW_USER)
    again = client.post("/api/auth/register", json={**NEW_USER, "phone": "9001234567"})
    assert again.status_code == 409
    assert client.post("/api/auth/login", json={**LOGIN, "password": "wrong"}).status_code == 401
    assert client.post("/api/auth/register", json={**NEW_USER, "phone": "123"}).status_code == 422


def test_admin_access(ctx):
    client, engine = ctx
    assert client.get("/api/admin/orders").status_code == 401
    client.post("/api/auth/register", json={**NEW_USER, "role": "admin"})
    client.post("/api/auth/login", json=LOGIN)
    assert client.get("/api/admin/orders").status_code == 403

    with Session(engine) as db:
        db.scalar(select(User)).role = "manager"
        db.commit()
    assert client.get("/api/admin/orders").status_code == 200
    assert client.get("/api/admin/nope").status_code == 404  # доступ есть, такого эндпоинта нет
