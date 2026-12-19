from datetime import datetime, timezone

from pydantic import BaseModel, ConfigDict, field_validator


class CategoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    slug: str
    name: str
    sort_order: int


class ProductOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    category_id: int
    name: str
    slug: str
    description: str | None
    composition: str | None
    weight_grams: int | None
    unit: str
    tags: list[str]
    retail_price: float  # в БД Numeric, в JSON число, как в контракте
    wholesale_price: float
    wholesale_min_qty: int
    stock_quantity: int
    in_stock: bool
    is_active: bool
    image_url: str | None
    created_at: datetime

    @field_validator("created_at")
    @classmethod
    def _utc(cls, value: datetime) -> datetime:
        # в БД время хранится в UTC без пояса; с поясом JSON получит суффикс Z
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


class ProductList(BaseModel):
    items: list[ProductOut]
    total: int
