import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import User
from app.routers import admin as admin_module
from app.services.phone import normalize_phone

ORDER = {
    "order_type": "retail",
    "delivery_type": "pickup",
    "customer_name": "Пётр",
    "customer_phone": "89007654321",
    "payment_method": "card",
    "consent_pd": True,
}
PRODUCT = {
    "category_id": 1,
    "name": "Копыта козьи",
    "retail_price": 150.5,
    "wholesale_price": 120,
    "wholesale_min_qty": 5,
    "stock_quantity": 12,
    "tags": ["Коза"],
}
PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 32


@pytest.fixture
def staff(client, engine):
    """Тот же клиент, но с ролью manager (роль берётся из БД при каждом запросе)."""
    with Session(engine) as db:
        db.scalar(select(User).where(User.phone == normalize_phone("89001234567"))).role = "manager"
        db.commit()
    return client


def make_order(customer, **extra):
    customer.post("/api/cart/items", json={"product_id": 1, "quantity": 1})
    response = customer.post("/api/orders", json={**ORDER, **extra})
    assert response.status_code == 201
    return response.json()["order_id"]


def test_customer_has_no_access(other_client):
    assert other_client.get("/api/admin/products").status_code == 403
    assert other_client.post("/api/admin/products", json=PRODUCT).status_code == 403
    assert other_client.get("/api/admin/stats").status_code == 403


def test_product_crud(staff):
    created = staff.post("/api/admin/products", json=PRODUCT)
    assert created.status_code == 201
    product = created.json()
    assert product["slug"] == "kopyta-kozi"
    assert (product["retail_price"], product["tags"]) == (150.5, ["Коза"])
    assert product["stock_quantity"] == 12
    assert staff.get(f"/api/products/{product['id']}").status_code == 200

    updated = staff.patch(
        f"/api/admin/products/{product['id']}", json={"retail_price": 199, "in_stock": False, "stock_quantity": 0}
    )
    assert updated.status_code == 200
    assert (updated.json()["retail_price"], updated.json()["in_stock"]) == (199.0, False)
    assert updated.json()["stock_quantity"] == 0
    assert updated.json()["name"] == "Копыта козьи"  # непрошенные поля не тронуты

    hidden = staff.delete(f"/api/admin/products/{product['id']}")
    assert hidden.json()["is_active"] is False
    assert staff.get(f"/api/products/{product['id']}").status_code == 404
    admin_ids = [p["id"] for p in staff.get("/api/admin/products?is_active=false").json()["items"]]
    assert admin_ids == [product["id"]]

    restored = staff.patch(f"/api/admin/products/{product['id']}", json={"is_active": True})
    assert restored.json()["is_active"] is True
    assert staff.get(f"/api/products/{product['id']}").status_code == 200


def test_product_validation(staff):
    assert staff.post("/api/admin/products", json={**PRODUCT, "category_id": 999}).status_code == 422
    assert staff.post("/api/admin/products", json={**PRODUCT, "retail_price": -1}).status_code == 422
    first = staff.post("/api/admin/products", json={**PRODUCT, "slug": "my-slug"})
    assert first.status_code == 201
    assert staff.post("/api/admin/products", json={**PRODUCT, "slug": "my-slug"}).status_code == 409
    same_name = staff.post("/api/admin/products", json=PRODUCT).json()
    again = staff.post("/api/admin/products", json=PRODUCT).json()
    assert same_name["slug"] != again["slug"]  # автослаг не даёт дублей
    assert staff.patch("/api/admin/products/1", json={"name": None}).status_code == 422
    assert staff.patch("/api/admin/products/9999", json={"in_stock": True}).status_code == 404


def test_image_upload(staff, tmp_path, monkeypatch):
    monkeypatch.setattr(admin_module, "UPLOADS_DIR", tmp_path)
    ok = staff.post("/api/admin/products/1/image", files={"file": ("a.png", PNG, "image/png")})
    assert ok.status_code == 200
    url = ok.json()["image_url"]
    assert url.startswith("/uploads/product-1-") and url.endswith(".png")
    assert (tmp_path / url.rsplit("/", 1)[1]).read_bytes() == PNG

    fake = staff.post("/api/admin/products/1/image", files={"file": ("a.png", b"not image", "image/png")})
    assert fake.status_code == 415  # расширение и заголовок не доверяем, смотрим содержимое
    monkeypatch.setattr(admin_module, "MAX_IMAGE_BYTES", 10)
    big = staff.post("/api/admin/products/1/image", files={"file": ("a.png", PNG, "image/png")})
    assert big.status_code == 413


def test_orders_flow(staff, other_client):
    order_id = make_order(other_client)
    listed = staff.get("/api/admin/orders").json()
    assert [o["id"] for o in listed] == [order_id]
    assert staff.get("/api/admin/orders?status=completed").json() == []
    assert staff.get(f"/api/admin/orders/{order_id}").json()["items"][0]["product_id"] == 1

    url = f"/api/admin/orders/{order_id}/status"
    assert staff.patch(url, json={"status": "confirmed"}).json()["status"] == "confirmed"
    assert staff.patch(url, json={"status": "bogus"}).status_code == 422
    assert staff.patch(url, json={"status": "completed"}).status_code == 200
    assert staff.patch(url, json={"status": "new"}).status_code == 409  # из завершённого назад нельзя
    assert staff.patch("/api/admin/orders/9999/status", json={"status": "new"}).status_code == 404
    assert other_client.get("/api/orders/my").json()[0]["status"] == "completed"


def test_invoice_payment_is_manual_only(staff, other_client):
    card = make_order(other_client)
    assert (
        staff.patch(f"/api/admin/orders/{card}/payment", json={"payment_status": "paid"}).status_code
        == 409
    )
    invoice = make_order(
        other_client, payment_method="invoice", company_name="ООО Ромашка", inn="1001282286"
    )
    done = staff.patch(f"/api/admin/orders/{invoice}/payment", json={"payment_status": "paid"})
    assert done.status_code == 200
    assert done.json()["payment_status"] == "paid"


def test_stats(staff, other_client):
    invoice = make_order(
        other_client, payment_method="invoice", company_name="ООО Ромашка", inn="1001282286"
    )
    make_order(other_client)
    staff.patch(f"/api/admin/orders/{invoice}/payment", json={"payment_status": "paid"})
    stats = staff.get("/api/admin/stats").json()
    assert stats["orders_total"] == 2
    assert stats["orders_by_status"]["new"] == 2
    assert stats["revenue_paid"] == 420.0  # товар 1 в рознице
    assert stats["customers"] == 1
    assert stats["products_hidden"] == 0
