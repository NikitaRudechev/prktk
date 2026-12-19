from pydantic import BaseModel, Field

MAX_QTY = 9999


class CartItemAdd(BaseModel):
    product_id: int
    quantity: int = Field(default=1, ge=1, le=MAX_QTY)


class CartItemUpdate(BaseModel):
    quantity: int = Field(ge=0, le=MAX_QTY)  # 0 — удалить позицию


class CartMerge(BaseModel):
    items: list[CartItemAdd] = Field(max_length=200)


class CartItemOut(BaseModel):
    product_id: int
    name: str
    weight_grams: int | None
    unit: str
    quantity: int
    retail_price: float
    wholesale_price: float
    wholesale_min_qty: int
    applied_price: float
    line_total: float
    image_url: str | None


class CartOut(BaseModel):
    items: list[CartItemOut]
    retail_total: float
    effective_total: float
