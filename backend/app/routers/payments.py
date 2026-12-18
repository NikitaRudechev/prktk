from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.dependencies import get_current_user
from app.models import User
from app.schemas.payments import PaymentInitOut, PaymentStateOut, WebhookOut
from app.services.payments import (
    PaymentProvider,
    ProviderNotConfigured,
    WebhookRejected,
    apply_webhook,
    build_receipt_items,
    get_own_order,
    get_provider,
    sandbox_enabled,
)

router = APIRouter(prefix="/api/payments", tags=["payments"])

NOT_CONFIGURED = "Платёжный провайдер не подключён"


def require_sandbox() -> None:
    # В боевом окружении тестовое подтверждение оплаты не существует
    if not sandbox_enabled():
        raise HTTPException(404, "Not Found")


@router.post("/webhook", response_model=WebhookOut)
async def webhook(
    request: Request,
    db: Session = Depends(get_db),
    provider: PaymentProvider = Depends(get_provider),
):
    body = await request.body()
    client_ip = request.client.host if request.client else None
    try:
        external_id = provider.verify_webhook(request.headers, client_ip, body)
        result = apply_webhook(db, provider, external_id)
    except WebhookRejected:
        raise HTTPException(403, "Уведомление не прошло проверку")
    except ProviderNotConfigured:
        raise HTTPException(501, NOT_CONFIGURED)
    return {"result": result}


@router.post("/{order_id}/init", response_model=PaymentInitOut)
def init_payment(
    order_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    provider: PaymentProvider = Depends(get_provider),
):
    order = get_own_order(db, order_id, user.id)
    if order.payment_method == "invoice":
        raise HTTPException(400, "Оплата по счёту: онлайн-платёж не создаётся")
    if order.payment_status != "pending" or order.status == "cancelled":
        raise HTTPException(409, "Заказ нельзя оплатить")
    try:
        payment = provider.create_payment(order, build_receipt_items(order))
    except ProviderNotConfigured:
        raise HTTPException(501, NOT_CONFIGURED)
    order.payment_external_id = payment.external_id
    db.commit()
    return {
        "order_id": order.id,
        "mode": provider.mode,
        "payment_url": payment.payment_url,
        "amount": order.total_amount,
    }


@router.post(
    "/{order_id}/sandbox-confirm",
    response_model=PaymentStateOut,
    dependencies=[Depends(require_sandbox)],  # проверяется раньше входа
)
def sandbox_confirm(
    order_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    order = get_own_order(db, order_id, user.id)
    if order.payment_method == "invoice":
        raise HTTPException(400, "Оплата по счёту: онлайн-платёж не создаётся")
    if order.status == "cancelled" or order.payment_status not in ("pending", "paid"):
        raise HTTPException(409, "Заказ нельзя оплатить")
    order.payment_status = "paid"
    db.commit()
    return {"order_id": order.id, "payment_status": order.payment_status, "status": order.status}
