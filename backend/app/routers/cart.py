from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models import CartItem, Product, User
from app.schemas.cart import CartItemAdd, CartItemUpdate, CartMerge, CartOut
from app.services.cart import add_quantity, build_cart, get_available_product

router = APIRouter(
    prefix="/api/cart", tags=["cart"], dependencies=[Depends(get_current_user)]
)


def _commit(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError:  # два одновременных запроса на один и тот же товар
        db.rollback()
        raise HTTPException(409, "Корзина изменилась, повторите запрос")


@router.get("", response_model=CartOut)
def get_cart(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return build_cart(db, user.id)


@router.post("/items", response_model=CartOut)
def add_item(
    data: CartItemAdd, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    get_available_product(db, data.product_id)
    add_quantity(db, user.id, data.product_id, data.quantity)
    _commit(db)
    return build_cart(db, user.id)


@router.patch("/items/{product_id}", response_model=CartOut)
def update_item(
    product_id: int,
    data: CartItemUpdate,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = db.scalar(
        select(CartItem).where(CartItem.user_id == user.id, CartItem.product_id == product_id)
    )
    if item is None:
        raise HTTPException(404, "Товара нет в корзине")
    if data.quantity == 0:
        db.delete(item)
    else:
        item.quantity = data.quantity
    _commit(db)
    return build_cart(db, user.id)


@router.delete("/items/{product_id}", response_model=CartOut)
def delete_item(
    product_id: int, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    db.execute(
        delete(CartItem).where(CartItem.user_id == user.id, CartItem.product_id == product_id)
    )
    _commit(db)
    return build_cart(db, user.id)


@router.post("/merge", response_model=CartOut)
def merge_cart(
    data: CartMerge, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    """Гостевые позиции добавляются к сохранённым: количества суммируются.

    Товары, которых нет, скрытые или не в наличии, пропускаются без ошибки."""
    wanted: dict[int, int] = {}
    for item in data.items:
        wanted[item.product_id] = wanted.get(item.product_id, 0) + item.quantity
    products = {
        p.id: p
        for p in db.scalars(select(Product).where(Product.id.in_(wanted), Product.is_active))
    }
    for product_id, quantity in wanted.items():
        product = products.get(product_id)
        if product is not None and product.in_stock:
            add_quantity(db, user.id, product_id, quantity)
    _commit(db)
    return build_cart(db, user.id)
