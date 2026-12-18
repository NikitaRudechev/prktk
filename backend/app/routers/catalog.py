from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BeforeValidator
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import Category, Product
from app.schemas.catalog import CategoryOut, ProductList, ProductOut

router = APIRouter(prefix="/api", tags=["catalog"])

# ?category_id=&in_stock= означает «фильтр не задан»
_empty_to_none = BeforeValidator(lambda value: None if value == "" else value)


@router.get("/categories", response_model=list[CategoryOut])
def list_categories(db: Session = Depends(get_db)):
    return db.scalars(select(Category).order_by(Category.sort_order, Category.id)).all()


@router.get("/products", response_model=ProductList)
def list_products(
    category_id: Annotated[int | None, _empty_to_none] = None,
    tag: str | None = None,
    search: str | None = None,
    in_stock: Annotated[bool | None, _empty_to_none] = None,
    db: Session = Depends(get_db),
):
    query = select(Product).where(Product.is_active).order_by(Product.id)
    if category_id is not None:
        query = query.where(Product.category_id == category_id)
    if in_stock is not None:
        query = query.where(Product.in_stock == in_stock)
    items = db.scalars(query).all()

    # Тег и поиск фильтруем в Python: SQLite не умеет сравнивать кириллицу
    # без учёта регистра. Для каталога такого размера этого достаточно.
    if tag and tag.strip():
        wanted = tag.strip().casefold()
        items = [p for p in items if wanted in (t.casefold() for t in p.tags or [])]
    if search and search.strip():
        needle = search.strip().casefold()
        items = [
            p for p in items if needle in f"{p.name}\n{p.description or ''}".casefold()
        ]
    return {"items": items, "total": len(items)}


@router.get("/products/{product_id}", response_model=ProductOut)
def get_product(product_id: int, db: Session = Depends(get_db)):
    product = db.get(Product, product_id)
    if product is None or not product.is_active:
        raise HTTPException(404, "Товар не найден")
    return product
