import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models import Product
from app.seed import seed

USER = {"phone": "89001234567", "password": "secret123", "name": "Иван"}


@pytest.fixture
def ctx():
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
    client = TestClient(app)
    client.post("/api/auth/register", json=USER)
    client.post("/api/auth/login", json=USER)
    yield client, engine
    app.dependency_overrides.clear()


def test_requires_login(ctx):
    client, _ = ctx
    client.post("/api/auth/logout")
    assert client.get("/api/cart").status_code == 401
    assert client.post("/api/cart/items", json={"product_id": 1}).status_code == 401


def test_prices_and_wholesale_threshold(ctx):
    client, _ = ctx
    cart = client.post("/api/cart/items", json={"product_id": 1, "quantity": 2}).json()
    item = cart["items"][0]
    assert (item["applied_price"], item["line_total"]) == (420.0, 840.0)
    assert cart["retail_total"] == cart["effective_total"] == 840.0

    cart = client.post("/api/cart/items", json={"product_id": 1, "quantity": 8}).json()
    item = cart["items"][0]
    assert item["quantity"] == 10
    assert (item["applied_price"], item["line_total"]) == (345.0, 3450.0)
    assert cart["retail_total"] == 4200.0
    assert cart["effective_total"] == 3450.0


def test_patch_and_delete(ctx):
    client, _ = ctx
    client.post("/api/cart/items", json={"product_id": 1})
    assert client.patch("/api/cart/items/1", json={"quantity": 5}).json()["items"][0]["quantity"] == 5
    assert client.patch("/api/cart/items/2", json={"quantity": 1}).status_code == 404
    assert client.patch("/api/cart/items/1", json={"quantity": -1}).status_code == 422
    assert client.patch("/api/cart/items/1", json={"quantity": 0}).json()["items"] == []
    client.post("/api/cart/items", json={"product_id": 1})
    assert client.delete("/api/cart/items/1").json()["items"] == []
    assert client.delete("/api/cart/items/1").status_code == 200


def test_add_validation(ctx):
    client, engine = ctx
    assert client.post("/api/cart/items", json={"product_id": 999}).status_code == 404
    assert client.post("/api/cart/items", json={"product_id": 1, "quantity": 0}).status_code == 422
    with Session(engine) as db:
        db.get(Product, 2).in_stock = False
        db.commit()
    assert client.post("/api/cart/items", json={"product_id": 2}).status_code == 409


def test_cart_survives_relogin(ctx):
    client, _ = ctx
    client.post("/api/cart/items", json={"product_id": 3, "quantity": 4})
    client.post("/api/auth/logout")
    client.post("/api/auth/login", json=USER)
    items = client.get("/api/cart").json()["items"]
    assert [(i["product_id"], i["quantity"]) for i in items] == [(3, 4)]


def test_merge(ctx):
    client, _ = ctx
    client.post("/api/cart/items", json={"product_id": 1, "quantity": 2})
    guest = {
        "items": [
            {"product_id": 1, "quantity": 3},
            {"product_id": 2, "quantity": 1},
            {"product_id": 2, "quantity": 1},
            {"product_id": 999, "quantity": 1},
        ]
    }
    items = client.post("/api/cart/merge", json=guest).json()["items"]
    assert [(i["product_id"], i["quantity"]) for i in items] == [(1, 5), (2, 2)]
