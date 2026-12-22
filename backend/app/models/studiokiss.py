from datetime import datetime
from decimal import Decimal

from sqlalchemy import CheckConstraint, DateTime, Numeric, Text, func, true
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class StudioService(Base):
    """Услуга фотостудии «StudioKiss»."""

    __tablename__ = "studiokiss_services"
    __table_args__ = (CheckConstraint("price >= 0"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    category: Mapped[str] = mapped_column(Text, index=True)
    title: Mapped[str] = mapped_column(Text)
    short_description: Mapped[str] = mapped_column(Text)
    description: Mapped[str] = mapped_column(Text)
    price: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    image_key: Mapped[str] = mapped_column(Text)
    is_featured: Mapped[bool] = mapped_column(default=False)
    is_active: Mapped[bool] = mapped_column(default=True, server_default=true())
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class StudioInterior(Base):
    """Интерьерный зал фотостудии «StudioKiss»."""

    __tablename__ = "studiokiss_interiors"
    __table_args__ = (CheckConstraint("price_per_hour >= 0"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(Text, unique=True)
    short_description: Mapped[str] = mapped_column(Text)
    price_per_hour: Mapped[Decimal] = mapped_column(Numeric(10, 2))
    area_sqm: Mapped[int] = mapped_column(default=50, server_default="50")
    image_key: Mapped[str] = mapped_column(Text)
    sort_order: Mapped[int] = mapped_column(default=0, server_default="0")


class StudioEventRequest(Base):
    """Заявка на заказ мероприятия в фотостудии «StudioKiss»."""

    __tablename__ = "studiokiss_requests"
    __table_args__ = (
        CheckConstraint("status IN ('new', 'confirmed', 'completed', 'cancelled')"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    event_type: Mapped[str] = mapped_column(Text)
    full_name: Mapped[str] = mapped_column(Text)
    phone: Mapped[str] = mapped_column(Text)
    email: Mapped[str] = mapped_column(Text)
    event_date: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, default="new", server_default="new")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
