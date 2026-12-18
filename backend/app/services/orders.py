from datetime import timezone
from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import CartItem, ConsentLog, Order, OrderItem, Product, User
from app.schemas.orders import OrderCreate, OrderItemOut, OrderOut
from app.services.cart import applied_price

CENT = Decimal("0.01")


def calculate_delivery_cost(delivery_type: str, subtotal: Decimal) -> Decimal:
    """Тарифы доставки заказчик пока не утвердил, поэтому 0."""
    return Decimal("0")


def create_order(db: Session, user: User, data: OrderCreate) -> Order:
    rows = db.execute(
        select(CartItem, Product)
        .join(Product, Product.id == CartItem.product_id)
        .where(CartItem.user_id == user.id)
        .order_by(CartItem.id)
    ).all()
    # Скрытые товары в корзине не показываются, поэтому в заказ не попадают
    rows = [(item, product) for item, product in rows if product.is_active]
    if not rows:
        raise HTTPException(400, "Корзина пуста")
    for _, product in rows:
        if not product.in_stock:
            raise HTTPException(409, f"Товара «{product.name}» нет в наличии, уберите его из корзины")

    order = Order(
        user_id=user.id,
        order_type=data.order_type,
        delivery_type=data.delivery_type,
        delivery_address=data.delivery_address,
        customer_name=data.customer_name,
        customer_phone=data.customer_phone,
        company_name=data.company_name,
        inn=data.inn,
        comment=data.comment,
        payment_method=data.payment_method,
    )
    subtotal = Decimal("0")
    for cart_item, product in rows:
        price = applied_price(product, cart_item.quantity)
        subtotal += price * cart_item.quantity
        order.items.append(
            OrderItem(
                product_id=product.id,
                product_name=product.name,
                unit_price=price,
                quantity=cart_item.quantity,
            )
        )
    order.delivery_cost = calculate_delivery_cost(data.delivery_type, subtotal).quantize(CENT)
    order.total_amount = (subtotal + order.delivery_cost).quantize(CENT)

    db.add(order)
    db.flush()
    db.add(ConsentLog(user_id=user.id, order_id=order.id))
    db.execute(delete(CartItem).where(CartItem.user_id == user.id))
    db.commit()
    return order


def order_to_out(order: Order) -> OrderOut:
    fields = {name: getattr(order, name) for name in OrderOut.model_fields if name != "items"}
    items = [
        OrderItemOut(
            product_id=i.product_id,
            product_name=i.product_name,
            unit_price=float(i.unit_price),
            quantity=i.quantity,
            line_total=float((Decimal(str(i.unit_price)) * i.quantity).quantize(CENT)),
        )
        for i in order.items
    ]
    # в БД время хранится в UTC без пояса; с поясом JSON получит суффикс Z
    fields["created_at"] = order.created_at.replace(tzinfo=timezone.utc)
    return OrderOut(**fields, items=items)
