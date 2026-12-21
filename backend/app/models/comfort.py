from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Numeric, Text, false, func, true
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class ComfortCountry(Base):
    """Страна направления в системе «КомфортОтдых»."""

    __tablename__ = "comfort_countries"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(Text, unique=True)
    code: Mapped[str] = mapped_column(Text, unique=True)
    visa_required: Mapped[bool] = mapped_column(default=False, server_default=false())
    description: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class ComfortClient(Base):
    """Клиент туристической компании «КомфортОтдых»."""

    __tablename__ = "comfort_clients"

    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(Text)
    phone: Mapped[str] = mapped_column(Text, unique=True)
    email: Mapped[str | None] = mapped_column(Text)
    passport_number: Mapped[str | None] = mapped_column(Text)
    notes: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class ComfortTour(Base):
    """Тур с привязкой к стране."""

    __tablename__ = "comfort_tours"
    __table_args__ = (
        CheckConstraint("duration_days >= 1"),
        CheckConstraint("price >= 0"),
        CheckConstraint("seats_total >= 1"),
        CheckConstraint("seats_available >= 0"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    country_id: Mapped[int] = mapped_column(ForeignKey("comfort_countries.id"), index=True)
    title: Mapped[str] = mapped_column(Text)
    city: Mapped[str | None] = mapped_column(Text)
    start_date: Mapped[str] = mapped_column(Text)
    duration_days: Mapped[int] = mapped_column(default=7, server_default="7")
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    seats_total: Mapped[int] = mapped_column(default=20, server_default="20")
    seats_available: Mapped[int] = mapped_column(default=20, server_default="20")
    is_active: Mapped[bool] = mapped_column(default=True, server_default=true())
    description: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class ComfortBooking(Base):
    """Бронирование тура клиентом."""

    __tablename__ = "comfort_bookings"
    __table_args__ = (
        CheckConstraint("people_count >= 1"),
        CheckConstraint("total_price >= 0"),
        CheckConstraint("status IN ('new', 'confirmed', 'paid', 'cancelled')"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    tour_id: Mapped[int] = mapped_column(ForeignKey("comfort_tours.id"), index=True)
    client_id: Mapped[int] = mapped_column(ForeignKey("comfort_clients.id"), index=True)
    people_count: Mapped[int] = mapped_column(default=1, server_default="1")
    total_price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    status: Mapped[str] = mapped_column(Text, default="new", server_default="new")
    comment: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
