from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Numeric,
    Text,
    func,
    true,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Category(Base):
    __tablename__ = "categories"

    id: Mapped[int] = mapped_column(primary_key=True)
    slug: Mapped[str] = mapped_column(Text, unique=True)
    name: Mapped[str] = mapped_column(Text)
    sort_order: Mapped[int] = mapped_column(default=0, server_default="0")


class Product(Base):
    __tablename__ = "products"
    __table_args__ = (
        CheckConstraint("unit IN ('шт', 'кг', 'уп')"),
        CheckConstraint("retail_price >= 0 AND wholesale_price >= 0"),
        CheckConstraint("wholesale_min_qty > 0"),
        CheckConstraint("stock_quantity >= 0"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    category_id: Mapped[int] = mapped_column(ForeignKey("categories.id"), index=True)
    name: Mapped[str] = mapped_column(Text)
    slug: Mapped[str] = mapped_column(Text, unique=True)
    description: Mapped[str | None] = mapped_column(Text)
    composition: Mapped[str | None] = mapped_column(Text)
    weight_grams: Mapped[int | None]
    unit: Mapped[str] = mapped_column(Text, default="шт", server_default="шт")
    tags: Mapped[list[str]] = mapped_column(JSON, default=list)
    retail_price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    wholesale_price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    wholesale_min_qty: Mapped[int] = mapped_column(default=10, server_default="10")
    stock_quantity: Mapped[int] = mapped_column(default=0, server_default="0")
    in_stock: Mapped[bool] = mapped_column(default=True, server_default=true())
    is_active: Mapped[bool] = mapped_column(default=True, server_default=true())
    image_url: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
