from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.services.phone import normalize_phone


class OrderCreate(BaseModel):
    order_type: Literal["retail", "wholesale"]
    delivery_type: Literal["pickup", "city_courier", "region_tk"]
    delivery_address: str | None = Field(default=None, max_length=500)
    customer_name: str = Field(min_length=1, max_length=100)
    customer_phone: str
    company_name: str | None = Field(default=None, max_length=200)
    inn: str | None = Field(default=None, pattern=r"^(\d{10}|\d{12})$")
    comment: str | None = Field(default=None, max_length=1000)
    payment_method: Literal["card", "sbp", "yandex_split", "invoice"]
    # Согласие на обработку ПДн (чекбокс при оформлении), без него заказ не создаётся
    consent_pd: bool

    @field_validator("delivery_address", "company_name", "inn", "comment", "customer_name", mode="before")
    @classmethod
    def _blank_to_none(cls, value: object) -> object:
        if isinstance(value, str):
            value = value.strip()
        return value or None

    @field_validator("customer_phone")
    @classmethod
    def _phone(cls, value: str) -> str:
        return normalize_phone(value)

    @model_validator(mode="after")
    def _rules(self) -> "OrderCreate":
        if not self.consent_pd:
            raise ValueError("Нужно согласие на обработку персональных данных")
        if self.delivery_type != "pickup" and not self.delivery_address:
            raise ValueError("Укажите адрес доставки")
        if (self.order_type == "wholesale" or self.payment_method == "invoice") and not (
            self.company_name and self.inn
        ):
            raise ValueError("Для оптового заказа и оплаты по счёту укажите компанию и ИНН")
        return self


class OrderCreated(BaseModel):
    order_id: int
    delivery_cost: float
    total_amount: float
    payment_status: str
    status: str


class OrderItemOut(BaseModel):
    product_id: int
    product_name: str
    unit_price: float
    quantity: int
    line_total: float


class OrderOut(BaseModel):
    id: int
    order_type: str
    delivery_type: str
    delivery_address: str | None
    customer_name: str
    customer_phone: str
    company_name: str | None
    inn: str | None
    comment: str | None
    payment_method: str
    payment_status: str
    status: str
    delivery_cost: float
    total_amount: float
    created_at: datetime
    items: list[OrderItemOut]
