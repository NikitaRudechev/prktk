from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Text, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class ConsentLog(Base):
    """Факт согласия на обработку персональных данных при оформлении заказа (152-ФЗ)."""

    __tablename__ = "consent_logs"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    order_id: Mapped[int] = mapped_column(ForeignKey("orders.id"), index=True)
    consent_type: Mapped[str] = mapped_column(Text, default="personal_data")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
