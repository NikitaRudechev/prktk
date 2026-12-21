from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.services.phone import normalize_phone

BookingStatus = Literal["new", "confirmed", "paid", "cancelled"]


def _strip_required(value: str) -> str:
    value = value.strip()
    if not value:
        raise ValueError("Поле не может быть пустым")
    return value


def _strip_optional(value: str | None) -> str | None:
    if value is None:
        return None
    value = value.strip()
    return value or None


# ---------- Страны ----------
class CountryCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    code: str = Field(min_length=2, max_length=5)
    visa_required: bool = False
    description: str | None = Field(default=None, max_length=2000)

    @field_validator("name")
    @classmethod
    def _name(cls, v: str) -> str:
        return _strip_required(v)

    @field_validator("code")
    @classmethod
    def _code(cls, v: str) -> str:
        v = v.strip().upper()
        if not v.isalpha():
            raise ValueError("Код страны должен состоять только из букв (например, TR)")
        return v

    @field_validator("description")
    @classmethod
    def _desc(cls, v: str | None) -> str | None:
        return _strip_optional(v)


class CountryUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    code: str | None = Field(default=None, min_length=2, max_length=5)
    visa_required: bool | None = None
    description: str | None = Field(default=None, max_length=2000)

    @field_validator("name")
    @classmethod
    def _name(cls, v: str | None) -> str | None:
        return _strip_required(v) if v is not None else None

    @field_validator("code")
    @classmethod
    def _code(cls, v: str | None) -> str | None:
        if v is None:
            return None
        v = v.strip().upper()
        if not v.isalpha():
            raise ValueError("Код страны должен состоять только из букв")
        return v

    @field_validator("description")
    @classmethod
    def _desc(cls, v: str | None) -> str | None:
        return _strip_optional(v)


class CountryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    code: str
    visa_required: bool
    description: str | None
    created_at: datetime


# ---------- Клиенты ----------
class ClientCreate(BaseModel):
    full_name: str = Field(min_length=1, max_length=200)
    phone: str = Field(min_length=6, max_length=32)
    email: str | None = Field(default=None, max_length=200)
    passport_number: str | None = Field(default=None, max_length=64)
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("full_name")
    @classmethod
    def _name(cls, v: str) -> str:
        return _strip_required(v)

    @field_validator("phone")
    @classmethod
    def _phone(cls, v: str) -> str:
        return normalize_phone(v)

    @field_validator("email", "passport_number", "notes")
    @classmethod
    def _opt(cls, v: str | None) -> str | None:
        return _strip_optional(v)


class ClientUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=200)
    phone: str | None = Field(default=None, min_length=6, max_length=32)
    email: str | None = Field(default=None, max_length=200)
    passport_number: str | None = Field(default=None, max_length=64)
    notes: str | None = Field(default=None, max_length=2000)

    @field_validator("full_name")
    @classmethod
    def _name(cls, v: str | None) -> str | None:
        return _strip_required(v) if v is not None else None

    @field_validator("phone")
    @classmethod
    def _phone(cls, v: str | None) -> str | None:
        return normalize_phone(v) if v is not None else None

    @field_validator("email", "passport_number", "notes")
    @classmethod
    def _opt(cls, v: str | None) -> str | None:
        return _strip_optional(v)


class ClientOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    phone: str
    email: str | None
    passport_number: str | None
    notes: str | None
    created_at: datetime


# ---------- Туры ----------
class TourCreate(BaseModel):
    country_id: int
    title: str = Field(min_length=1, max_length=200)
    city: str | None = Field(default=None, max_length=120)
    start_date: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")
    duration_days: int = Field(default=7, ge=1, le=90)
    price: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    seats_total: int = Field(default=20, ge=1, le=500)
    seats_available: int | None = Field(default=None, ge=0, le=500)
    is_active: bool = True
    description: str | None = Field(default=None, max_length=3000)

    @field_validator("title")
    @classmethod
    def _title(cls, v: str) -> str:
        return _strip_required(v)

    @field_validator("city", "description")
    @classmethod
    def _opt(cls, v: str | None) -> str | None:
        return _strip_optional(v)

    @model_validator(mode="after")
    def _seats(self):
        if self.seats_available is None:
            self.seats_available = self.seats_total
        if self.seats_available > self.seats_total:
            raise ValueError("Свободных мест не может быть больше общего количества")
        return self


class TourUpdate(BaseModel):
    country_id: int | None = None
    title: str | None = Field(default=None, min_length=1, max_length=200)
    city: str | None = Field(default=None, max_length=120)
    start_date: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")
    duration_days: int | None = Field(default=None, ge=1, le=90)
    price: Decimal | None = Field(default=None, ge=0, max_digits=10, decimal_places=2)
    seats_total: int | None = Field(default=None, ge=1, le=500)
    seats_available: int | None = Field(default=None, ge=0, le=500)
    is_active: bool | None = None
    description: str | None = Field(default=None, max_length=3000)

    @field_validator("title")
    @classmethod
    def _title(cls, v: str | None) -> str | None:
        return _strip_required(v) if v is not None else None

    @field_validator("city", "description")
    @classmethod
    def _opt(cls, v: str | None) -> str | None:
        return _strip_optional(v)


class TourOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    country_id: int
    country_name: str = ""
    title: str
    city: str | None
    start_date: str
    duration_days: int
    price: float
    seats_total: int
    seats_available: int
    is_active: bool
    description: str | None
    created_at: datetime


# ---------- Бронирования ----------
class BookingCreate(BaseModel):
    tour_id: int
    client_id: int
    people_count: int = Field(default=1, ge=1, le=50)
    comment: str | None = Field(default=None, max_length=1000)

    @field_validator("comment")
    @classmethod
    def _opt(cls, v: str | None) -> str | None:
        return _strip_optional(v)


class BookingUpdate(BaseModel):
    status: BookingStatus
    comment: str | None = Field(default=None, max_length=1000)

    @field_validator("comment")
    @classmethod
    def _opt(cls, v: str | None) -> str | None:
        return _strip_optional(v)


class BookingOut(BaseModel):
    id: int
    tour_id: int
    tour_title: str
    client_id: int
    client_name: str
    client_phone: str
    people_count: int
    total_price: float
    status: BookingStatus
    comment: str | None
    created_at: datetime


class ComfortStatsOut(BaseModel):
    countries_total: int
    clients_total: int
    tours_active: int
    tours_total: int
    bookings_total: int
    revenue_paid: float
    bookings_by_status: dict[str, int]
