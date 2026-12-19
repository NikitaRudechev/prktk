import re
import secrets
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_staff
from app.models import Category, Order, Product, User
from app.schemas.admin import (
    InvoicePaymentUpdate,
    OrderStatusUpdate,
    ProductCreate,
    ProductUpdate,
    StatsOut,
)
from app.schemas.catalog import ProductList, ProductOut
from app.schemas.orders import OrderOut
from app.services.orders import order_to_out

# Все пути /api/admin/* доступны только manager и admin
router = APIRouter(prefix="/api/admin", tags=["admin"], dependencies=[Depends(require_staff)])

UPLOADS_DIR = Path(__file__).resolve().parents[2] / "uploads"
MAX_IMAGE_BYTES = 2 * 1024 * 1024
FINAL_STATUSES = {"completed", "cancelled"}
ORDER_STATUSES = ["new", "confirmed", "delivering", "completed", "cancelled"]

_TRANSLIT = dict(
    zip(
        "абвгдеёжзийклмнопрстуфхцчшщыэюя",
        ["a", "b", "v", "g", "d", "e", "e", "zh", "z", "i", "y", "k", "l", "m", "n", "o", "p",
         "r", "s", "t", "u", "f", "h", "ts", "ch", "sh", "sch", "y", "e", "yu", "ya"],
    )
)


def slugify(name: str) -> str:
    text = "".join(_TRANSLIT.get(ch, "" if ch in "ъь" else ch) for ch in name.lower())
    return re.sub(r"[^a-z0-9]+", "-", text).strip("-") or "product"


def unique_slug(db: Session, base: str) -> str:
    slug, n = base, 2
    while db.scalar(select(Product.id).where(Product.slug == slug)) is not None:
        slug = f"{base}-{n}"
        n += 1
    return slug


def _get_product(db: Session, product_id: int) -> Product:
    product = db.get(Product, product_id)
    if product is None:
        raise HTTPException(404, "Товар не найден")
    return product


def _check_category(db: Session, category_id: int) -> None:
    if db.get(Category, category_id) is None:
        raise HTTPException(422, "Категория не найдена")


def _get_order(db: Session, order_id: int) -> Order:
    order = db.get(Order, order_id)
    if order is None:
        raise HTTPException(404, "Заказ не найден")
    return order


# ---------- Товары ----------


@router.get("/products", response_model=ProductList)
def list_products(
    category_id: int | None = None,
    is_active: bool | None = None,
    search: str | None = None,
    db: Session = Depends(get_db),
):
    """Все товары, включая скрытые (в публичном каталоге скрытых нет)."""
    query = select(Product).order_by(Product.id)
    if category_id is not None:
        query = query.where(Product.category_id == category_id)
    if is_active is not None:
        query = query.where(Product.is_active == is_active)
    items = db.scalars(query).all()
    if search and search.strip():
        needle = search.strip().casefold()
        items = [p for p in items if needle in f"{p.name}\n{p.description or ''}".casefold()]
    return {"items": items, "total": len(items)}


@router.post("/products", status_code=201, response_model=ProductOut)
def create_product(data: ProductCreate, db: Session = Depends(get_db)):
    _check_category(db, data.category_id)
    if data.slug:
        if db.scalar(select(Product.id).where(Product.slug == data.slug)) is not None:
            raise HTTPException(409, "Товар с таким slug уже есть")
        slug = data.slug
    else:
        slug = unique_slug(db, slugify(data.name))
    product = Product(**data.model_dump(exclude={"slug"}), slug=slug)
    db.add(product)
    db.commit()
    db.refresh(product)
    return product


@router.get("/products/{product_id}", response_model=ProductOut)
def get_product(product_id: int, db: Session = Depends(get_db)):
    return _get_product(db, product_id)


@router.patch("/products/{product_id}", response_model=ProductOut)
def update_product(product_id: int, data: ProductUpdate, db: Session = Depends(get_db)):
    product = _get_product(db, product_id)
    changes = data.model_dump(exclude_unset=True)
    if "category_id" in changes:
        _check_category(db, changes["category_id"])
    for field, value in changes.items():
        setattr(product, field, value)
    db.commit()
    db.refresh(product)
    return product


@router.delete("/products/{product_id}", response_model=ProductOut)
def hide_product(product_id: int, db: Session = Depends(get_db)):
    """Товар не удаляется (на него ссылаются заказы), а скрывается из каталога.
    Вернуть его можно через PATCH с is_active=true."""
    product = _get_product(db, product_id)
    product.is_active = False
    db.commit()
    db.refresh(product)
    return product


def _image_extension(data: bytes) -> str | None:
    """Тип определяем по содержимому, а не по имени файла или заголовку запроса."""
    if data.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if data.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "webp"
    return None


@router.post("/products/{product_id}/image", response_model=ProductOut)
def upload_image(product_id: int, file: UploadFile = File(...), db: Session = Depends(get_db)):
    product = _get_product(db, product_id)
    data = file.file.read(MAX_IMAGE_BYTES + 1)
    if len(data) > MAX_IMAGE_BYTES:
        raise HTTPException(413, "Файл больше 2 МБ")
    extension = _image_extension(data)
    if extension is None:
        raise HTTPException(415, "Нужна картинка JPG, PNG или WEBP")
    UPLOADS_DIR.mkdir(parents=True, exist_ok=True)
    filename = f"product-{product.id}-{secrets.token_hex(4)}.{extension}"
    (UPLOADS_DIR / filename).write_bytes(data)
    product.image_url = f"/uploads/{filename}"
    db.commit()
    db.refresh(product)
    return product


# ---------- Заказы ----------


@router.get("/orders", response_model=list[OrderOut])
def list_orders(
    status: str | None = None,
    payment_status: str | None = None,
    db: Session = Depends(get_db),
):
    query = select(Order).order_by(Order.id.desc())
    if status:
        query = query.where(Order.status == status)
    if payment_status:
        query = query.where(Order.payment_status == payment_status)
    return [order_to_out(order) for order in db.scalars(query).all()]


@router.get("/orders/{order_id}", response_model=OrderOut)
def get_order(order_id: int, db: Session = Depends(get_db)):
    return order_to_out(_get_order(db, order_id))


@router.patch("/orders/{order_id}/status", response_model=OrderOut)
def update_order_status(order_id: int, data: OrderStatusUpdate, db: Session = Depends(get_db)):
    order = _get_order(db, order_id)
    if order.status in FINAL_STATUSES and data.status != order.status:
        raise HTTPException(409, "Завершённый или отменённый заказ менять нельзя")
    order.status = data.status
    db.commit()
    db.refresh(order)
    return order_to_out(order)


@router.patch("/orders/{order_id}/payment", response_model=OrderOut)
def update_invoice_payment(
    order_id: int, data: InvoicePaymentUpdate, db: Session = Depends(get_db)
):
    """Оплата по счёту подтверждается вручную. Онлайн-оплату помечает только платёжный сервис."""
    order = _get_order(db, order_id)
    if order.payment_method != "invoice":
        raise HTTPException(409, "Вручную можно менять только оплату по счёту")
    order.payment_status = data.payment_status
    db.commit()
    db.refresh(order)
    return order_to_out(order)


# ---------- Сводка для кабинета ----------


@router.get("/stats", response_model=StatsOut)
def stats(db: Session = Depends(get_db)):
    orders = db.scalars(select(Order)).all()
    by_status = {status: 0 for status in ORDER_STATUSES}
    for order in orders:
        by_status[order.status] = by_status.get(order.status, 0) + 1
    revenue = sum(float(o.total_amount) for o in orders if o.payment_status == "paid")
    products = db.scalars(select(Product)).all()
    return {
        "orders_total": len(orders),
        "orders_by_status": by_status,
        "revenue_paid": round(revenue, 2),
        "products_active": sum(1 for p in products if p.is_active),
        "products_hidden": sum(1 for p in products if not p.is_active),
        "customers": len(db.scalars(select(User).where(User.role == "customer")).all()),
    }


# Должен оставаться последним: админские эндпоинты добавляются выше
@router.api_route(
    "/{path:path}",
    methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    include_in_schema=False,
)
def not_found(path: str):
    raise HTTPException(404, "Not Found")
