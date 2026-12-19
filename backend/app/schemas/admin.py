from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

Unit = Literal["шт", "кг", "уп"]
OrderStatus = Literal["new", "confirmed", "delivering", "completed", "cancelled"]
Price = Field(ge=0, max_digits=10, decimal_places=2)


def _clean_tags(tags: list[str]) -> list[str]:
    result: list[str] = []
    for tag in tags:
        tag = tag.strip()
        if tag and tag not in result:
            result.append(tag)
    return result


class ProductCreate(BaseModel):
    category_id: int
    name: str = Field(min_length=1, max_length=200)
    # Если не указан, создаётся из названия (латиницей)
    slug: str | None = Field(default=None, max_length=100, pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")
    description: str | None = Field(default=None, max_length=5000)
    composition: str | None = Field(default=None, max_length=2000)
    weight_grams: int | None = Field(default=None, ge=1)
    unit: Unit = "шт"
    tags: list[str] = Field(default_factory=list, max_length=20)
    retail_price: Decimal = Price
    wholesale_price: Decimal = Price
    wholesale_min_qty: int = Field(default=10, ge=1)
    stock_quantity: int = Field(default=0, ge=0)
    in_stock: bool = True
    is_active: bool = True
    image_url: str | None = Field(default=None, max_length=500)

    @field_validator("name")
    @classmethod
    def _name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("Название не может быть пустым")
        return value

    @field_validator("tags")
    @classmethod
    def _tags(cls, value: list[str]) -> list[str]:
        return _clean_tags(value)


class ProductUpdate(BaseModel):
    """Все поля необязательны: меняются только присланные. slug не меняется."""

    category_id: int | None = None
    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    composition: str | None = Field(default=None, max_length=2000)
    weight_grams: int | None = Field(default=None, ge=1)
    unit: Unit | None = None
    tags: list[str] | None = Field(default=None, max_length=20)
    retail_price: Decimal | None = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    wholesale_price: Decimal | None = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    wholesale_min_qty: int | None = Field(default=None, ge=1)
    stock_quantity: int | None = Field(default=None, ge=0)
    in_stock: bool | None = None
    is_active: bool | None = None
    image_url: str | None = Field(default=None, max_length=500)

    @field_validator("tags")
    @classmethod
    def _tags(cls, value: list[str] | None) -> list[str] | None:
        return None if value is None else _clean_tags(value)

    @model_validator(mode="after")
    def _no_null_for_required(self) -> "ProductUpdate":
        # null допустим только для необязательных полей товара
        required = {
            "category_id", "name", "unit", "tags", "retail_price", "wholesale_price",
            "wholesale_min_qty", "stock_quantity", "in_stock", "is_active",
        }
        for field in self.model_fields_set & required:
            if getattr(self, field) is None:
                raise ValueError(f"Поле {field} нельзя сбросить в null")
        if "name" in self.model_fields_set and not self.name.strip():
            raise ValueError("Название не может быть пустым")
        return self


class OrderStatusUpdate(BaseModel):
    status: OrderStatus


class InvoicePaymentUpdate(BaseModel):
    payment_status: Literal["paid", "failed", "refunded"]


class StatsOut(BaseModel):
    orders_total: int
    orders_by_status: dict[str, int]
    revenue_paid: float
    products_active: int
    products_hidden: int
    customers: int


