"""Платёжный модуль. Провайдеры скрыты за интерфейсом PaymentProvider.

Сейчас работает только SandboxProvider. Для ЮKassa и Яндекс Пэй нужны ключи заказчика:
класс провайдера дописывается отдельно (create_payment / verify_webhook / fetch_payment),
остальной код менять не придётся.
"""

import logging
import secrets
from dataclasses import dataclass
from decimal import Decimal
from typing import Mapping, Protocol

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import Order

logger = logging.getLogger("uvicorn.error")
CENT = Decimal("0.01")


@dataclass
class ReceiptItem:
    """Позиция для чека по 54-ФЗ."""

    name: str
    quantity: int
    unit_price: Decimal
    amount: Decimal


@dataclass
class PaymentInit:
    external_id: str
    payment_url: str


@dataclass
class ProviderPayment:
    status: str  # succeeded | canceled | pending
    amount: Decimal


class WebhookRejected(Exception):
    """Подпись, IP или формат уведомления не прошли проверку."""


class ProviderNotConfigured(Exception):
    pass


class PaymentProvider(Protocol):
    mode: str

    def create_payment(self, order: Order, items: list[ReceiptItem]) -> PaymentInit: ...

    def verify_webhook(
        self, headers: Mapping[str, str], client_ip: str | None, body: bytes
    ) -> str:
        """Проверить подлинность уведомления и вернуть id платежа у провайдера."""
        ...

    def fetch_payment(self, external_id: str) -> ProviderPayment:
        """Запросить статус и сумму платежа у провайдера (телу уведомления не верим)."""
        ...


def build_receipt_items(order: Order) -> list[ReceiptItem]:
    items = [
        ReceiptItem(
            name=i.product_name,
            quantity=i.quantity,
            unit_price=Decimal(str(i.unit_price)),
            amount=(Decimal(str(i.unit_price)) * i.quantity).quantize(CENT),
        )
        for i in order.items
    ]
    delivery = Decimal(str(order.delivery_cost))
    if delivery > 0:
        items.append(ReceiptItem("Доставка", 1, delivery, delivery))
    return items


class SandboxProvider:
    mode = "sandbox"

    def create_payment(self, order: Order, items: list[ReceiptItem]) -> PaymentInit:
        return PaymentInit(
            external_id=f"sandbox-{order.id}-{secrets.token_hex(4)}",
            payment_url=f"/api/payments/{order.id}/sandbox-confirm",
        )

    def verify_webhook(self, headers, client_ip, body) -> str:
        raise WebhookRejected("В режиме sandbox внешних уведомлений нет")

    def fetch_payment(self, external_id: str) -> ProviderPayment:
        raise ProviderNotConfigured


class UnconfiguredProvider:
    """Боевой режим без подключённого провайдера: ничего не делает и не подтверждает."""

    mode = "production"

    def create_payment(self, order, items):
        raise ProviderNotConfigured

    def verify_webhook(self, headers, client_ip, body):
        raise ProviderNotConfigured

    def fetch_payment(self, external_id):
        raise ProviderNotConfigured


def get_provider() -> PaymentProvider:
    if settings.payment_mode == "sandbox":
        return SandboxProvider()
    return UnconfiguredProvider()


def sandbox_enabled() -> bool:
    return settings.payment_mode == "sandbox" and settings.app_env != "production"


def get_own_order(db: Session, order_id: int, user_id: int) -> Order:
    """Чужой заказ неотличим от несуществующего."""
    order = db.get(Order, order_id)
    if order is None or order.user_id != user_id:
        raise HTTPException(404, "Заказ не найден")
    return order


def apply_webhook(db: Session, provider: PaymentProvider, external_id: str) -> str:
    order = db.scalar(select(Order).where(Order.payment_external_id == external_id))
    if order is None:
        return "ignored"
    payment = provider.fetch_payment(external_id)
    if order.payment_status != "pending":
        return "already_processed"
    if payment.status == "succeeded":
        if payment.amount.quantize(CENT) != Decimal(str(order.total_amount)).quantize(CENT):
            logger.error(
                "Сумма платежа %s не совпала с заказом %s: %s != %s",
                external_id, order.id, payment.amount, order.total_amount,
            )
            return "amount_mismatch"
        order.payment_status = "paid"
    elif payment.status == "canceled":
        order.payment_status = "failed"
    else:
        return "pending"
    db.commit()
    return "ok"
