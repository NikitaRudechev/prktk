from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.services.phone import normalize_phone

RequestStatus = Literal["new", "confirmed", "completed", "cancelled"]


def _req(v: str) -> str:
    v = v.strip()
    if not v:
        raise ValueError("Поле не может быть пустым")
    return v


class StudioServiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    category: str
    title: str
    short_description: str
    description: str
    price: float
    image_key: str
    is_featured: bool


class StudioServicesPageOut(BaseModel):
    items: list[StudioServiceOut]
    categories: list[str]
    total: int
    page: int
    page_size: int
    pages: int


class StudioInteriorOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    short_description: str
    price_per_hour: float
    area_sqm: int
    image_key: str


class EventRequestCreate(BaseModel):
    event_type: str = Field(min_length=2, max_length=160)
    full_name: str = Field(min_length=2, max_length=200)
    phone: str = Field(min_length=6, max_length=32)
    email: str = Field(min_length=5, max_length=200)
    event_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")

    @field_validator("event_type", "full_name")
    @classmethod
    def _clean_text(cls, v: str) -> str:
        return _req(v)

    @field_validator("phone")
    @classmethod
    def _clean_phone(cls, v: str) -> str:
        return normalize_phone(v)

    @field_validator("email")
    @classmethod
    def _clean_email(cls, v: str) -> str:
        v = v.strip()
        if "@" not in v or "." not in v.split("@", 1)[-1]:
            raise ValueError("Некорректный адрес электронной почты")
        return v


class EventRequestOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    event_type: str
    full_name: str
    phone: str
    email: str
    event_date: str
    status: RequestStatus
    created_at: datetime


class EventRequestStatusUpdate(BaseModel):
    status: RequestStatus
