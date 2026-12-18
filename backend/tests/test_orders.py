from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ConsentLog, Product

ORDER = {
    "order_type": "retail",
    "delivery_type": "pickup",
    "customer_name": "Иван Петров",
    "customer_phone": "+79001234567",
    "payment_method": "card",
    "consent_pd": True,
}


def test_create_order_clears_cart(client, engine):
    client.post("/api/cart/items", json={"product_id": 1, "quantity": 10})
    client.post("/api/cart/items", json={"product_id": 2, "quantity": 2})
    response = client.post("/api/orders", json=ORDER)
    assert response.status_code == 201
    body = response.json()
    assert body["delivery_cost"] == 0.0
    assert body["total_amount"] == 3450.0 + 2 * 340.0  # опт у первого товара, розница у второго
    assert (body["payment_status"], body["status"]) == ("pending", "new")
    assert client.get("/api/cart").json()["items"] == []
    with Session(engine) as db:
        assert db.scalar(select(ConsentLog.id)) is not None

    order = client.get("/api/orders/my").json()[0]
    assert order["customer_phone"] == "79001234567"
    assert order["created_at"].endswith("Z")
    assert [(i["unit_price"], i["quantity"]) for i in order["items"]] == [(345.0, 10), (340.0, 2)]


def test_wholesale_saves_company(client):
    client.post("/api/cart/items", json={"product_id": 1, "quantity": 10})
    wholesale = {**ORDER, "order_type": "wholesale"}
    assert client.post("/api/orders", json=wholesale).status_code == 422
    full = {**wholesale, "company_name": "ООО Ромашка", "inn": "1001282286"}
    assert client.post("/api/orders", json=full).status_code == 201
    order = client.get("/api/orders/my").json()[0]
    assert (order["company_name"], order["inn"]) == ("ООО Ромашка", "1001282286")


def test_validation(client, engine):
    assert client.post("/api/orders", json=ORDER).status_code == 400  # корзина пуста
    client.post("/api/cart/items", json={"product_id": 1})
    assert client.post("/api/orders", json={**ORDER, "consent_pd": False}).status_code == 422
    assert client.post("/api/orders", json={**ORDER, "delivery_type": "city_courier"}).status_code == 422
    assert client.post("/api/orders", json={**ORDER, "payment_method": "invoice"}).status_code == 422
    with Session(engine) as db:
        db.get(Product, 1).in_stock = False
        db.commit()
    assert client.post("/api/orders", json=ORDER).status_code == 409
    assert client.get("/api/cart").json()["items"]  # неудачный заказ корзину не трогает


def test_only_own_orders(client, other_client):
    client.post("/api/cart/items", json={"product_id": 1})
    client.post("/api/orders", json=ORDER)
    assert len(client.get("/api/orders/my").json()) == 1
    assert other_client.get("/api/orders/my").json() == []
    client.post("/api/auth/logout")
    assert client.post("/api/orders", json=ORDER).status_code == 401
