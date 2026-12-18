from decimal import Decimal

from app.config import settings
from app.main import app
from app.services.payments import (
    PaymentInit,
    ProviderPayment,
    SandboxProvider,
    WebhookRejected,
    get_provider,
)

ORDER = {
    "order_type": "retail",
    "delivery_type": "pickup",
    "customer_name": "Иван",
    "customer_phone": "89001234567",
    "payment_method": "card",
    "consent_pd": True,
}


def make_order(client, **extra) -> int:
    client.post("/api/cart/items", json={"product_id": 1, "quantity": 2})
    return client.post("/api/orders", json={**ORDER, **extra}).json()["order_id"]


def status_of(client, order_id: int) -> str:
    orders = client.get("/api/orders/my").json()
    return next(o for o in orders if o["id"] == order_id)["payment_status"]


def test_sandbox_flow(client):
    order_id = make_order(client)
    init = client.post(f"/api/payments/{order_id}/init").json()
    assert init["mode"] == "sandbox" and init["amount"] == 840.0
    confirm = client.post(init["payment_url"])
    assert confirm.status_code == 200
    assert confirm.json()["payment_status"] == "paid"
    assert status_of(client, order_id) == "paid"
    assert client.post(f"/api/payments/{order_id}/sandbox-confirm").status_code == 200  # повтор безопасен
    assert client.post(f"/api/payments/{order_id}/init").status_code == 409  # уже оплачен


def test_other_users_order_is_hidden(client, other_client):
    order_id = make_order(client)
    assert other_client.post(f"/api/payments/{order_id}/init").status_code == 404
    assert other_client.post(f"/api/payments/{order_id}/sandbox-confirm").status_code == 404
    assert status_of(client, order_id) == "pending"


def test_sandbox_disabled_outside_sandbox(client, monkeypatch):
    order_id = make_order(client)
    monkeypatch.setattr(settings, "app_env", "production")
    assert client.post(f"/api/payments/{order_id}/sandbox-confirm").status_code == 404
    monkeypatch.setattr(settings, "app_env", "development")
    monkeypatch.setattr(settings, "payment_mode", "production")
    assert client.post(f"/api/payments/{order_id}/sandbox-confirm").status_code == 404
    assert client.post(f"/api/payments/{order_id}/init").status_code == 501  # провайдер не подключён
    assert status_of(client, order_id) == "pending"


def test_invoice_has_no_online_payment(client):
    order_id = make_order(
        client, payment_method="invoice", company_name="ООО Ромашка", inn="1001282286"
    )
    assert client.post(f"/api/payments/{order_id}/init").status_code == 400
    assert client.post(f"/api/payments/{order_id}/sandbox-confirm").status_code == 400


class FakeProvider(SandboxProvider):
    def __init__(self):
        self.items = None
        self.remote = ProviderPayment("succeeded", Decimal("840.00"))
        self.reject = False

    def create_payment(self, order, items):
        self.items = items
        return PaymentInit(external_id="pay-1", payment_url="https://pay.example/1")

    def verify_webhook(self, headers, client_ip, body):
        if self.reject:
            raise WebhookRejected
        return "pay-1"

    def fetch_payment(self, external_id):
        return self.remote


def test_receipt_items_and_webhook(client):
    provider = FakeProvider()
    app.dependency_overrides[get_provider] = lambda: provider
    order_id = make_order(client)
    init = client.post(f"/api/payments/{order_id}/init").json()
    assert init["payment_url"] == "https://pay.example/1"
    assert [(i.quantity, i.amount) for i in provider.items] == [(2, Decimal("840.00"))]

    provider.reject = True
    assert client.post("/api/payments/webhook", content=b"{}").status_code == 403
    provider.reject = False

    provider.remote = ProviderPayment("succeeded", Decimal("1.00"))  # сумма не совпала
    assert client.post("/api/payments/webhook", content=b"{}").json() == {"result": "amount_mismatch"}
    assert status_of(client, order_id) == "pending"

    provider.remote = ProviderPayment("succeeded", Decimal("840.00"))
    assert client.post("/api/payments/webhook", content=b"{}").json() == {"result": "ok"}
    assert status_of(client, order_id) == "paid"
    assert client.post("/api/payments/webhook", content=b"{}").json() == {"result": "already_processed"}


def test_webhook_in_sandbox_is_rejected(client):
    assert client.post("/api/payments/webhook", json={"status": "paid"}).status_code == 403
