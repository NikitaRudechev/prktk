from decimal import Decimal

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import CartItem, Product
from app.schemas.cart import MAX_QTY


def _money(value: Decimal) -> float:
    return float(value.quantize(Decimal("0.01")))


def applied_price(product: Product, quantity: int) -> Decimal:
    """Единственное место, где применяется правило опта (порог — по каждому товару)."""
    if quantity >= product.wholesale_min_qty:
        return Decimal(str(product.wholesale_price))
    return Decimal(str(product.retail_price))


def build_cart(db: Session, user_id: int) -> dict:
    """Корзина пользователя с расчётом цен. Скрытые товары не показываются."""
    rows = db.execute(
        select(CartItem, Product)
        .join(Product, Product.id == CartItem.product_id)
        .where(CartItem.user_id == user_id, Product.is_active)
        .order_by(CartItem.id)
    ).all()

    items = []
    retail_total = effective_total = Decimal("0")
    for cart_item, product in rows:
        qty = cart_item.quantity
        retail = Decimal(str(product.retail_price))
        wholesale = Decimal(str(product.wholesale_price))
        # порог опта считается по каждому товару отдельно
        applied = applied_price(product, qty)
        retail_total += retail * qty
        effective_total += applied * qty
        items.append(
            {
                "product_id": product.id,
                "name": product.name,
                "weight_grams": product.weight_grams,
                "unit": product.unit,
                "quantity": qty,
                "retail_price": _money(retail),
                "wholesale_price": _money(wholesale),
                "wholesale_min_qty": product.wholesale_min_qty,
                "applied_price": _money(applied),
                "line_total": _money(applied * qty),
                "image_url": product.image_url,
            }
        )
    return {
        "items": items,
        "retail_total": _money(retail_total),
        "effective_total": _money(effective_total),
    }


def get_available_product(db: Session, product_id: int) -> Product:
    product = db.get(Product, product_id)
    if product is None or not product.is_active:
        raise HTTPException(404, "Товар не найден")
    if not product.in_stock:
        raise HTTPException(409, "Товара нет в наличии")
    return product


def add_quantity(db: Session, user_id: int, product_id: int, quantity: int) -> None:
    """Добавить товар или увеличить количество. Не делает commit."""
    item = db.scalar(
        select(CartItem).where(CartItem.user_id == user_id, CartItem.product_id == product_id)
    )
    if item is None:
        db.add(CartItem(user_id=user_id, product_id=product_id, quantity=min(quantity, MAX_QTY)))
    else:
        item.quantity = min(item.quantity + quantity, MAX_QTY)
