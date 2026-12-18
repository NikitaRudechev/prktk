import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models import Product
from app.seed import seed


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
    yield TestClient(app), engine
    app.dependency_overrides.clear()


def test_categories_sorted(ctx):
    client, _ = ctx
    orders = [c["sort_order"] for c in client.get("/api/categories").json()]
    assert orders == [1, 2, 3, 4, 5, 6]


def test_filters_combine(ctx):
    client, _ = ctx
    assert client.get("/api/products").json()["total"] == 21
    assert client.get("/api/products?category_id=&tag=&search=&in_stock=").json()["total"] == 21

    data = client.get(
        "/api/products", params={"tag": "олень", "search": "РОГА", "in_stock": True}
    ).json()
    assert data["total"] == 1
    assert data["items"][0]["slug"] == "roga-olenye"
    assert data["items"][0]["retail_price"] == 340.0

    category = data["items"][0]["category_id"]
    params = {"category_id": category, "tag": "Птица"}
    assert client.get("/api/products", params=params).json() == {"items": [], "total": 0}


def test_missing_and_inactive(ctx):
    client, engine = ctx
    assert client.get("/api/products/1").status_code == 200
    assert client.get("/api/products/999").status_code == 404
    with Session(engine) as db:
        db.get(Product, 1).is_active = False
        db.commit()
    assert client.get("/api/products/1").status_code == 404
    assert client.get("/api/products").json()["total"] == 20
