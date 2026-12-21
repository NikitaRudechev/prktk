from datetime import datetime

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, Text, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class Video(Base):
    """Видеоролик на учебном видеохостинге."""

    __tablename__ = "videos"
    __table_args__ = (
        CheckConstraint("restriction_status IN ('none', 'warning', 'blocked')"),
        CheckConstraint("file_size >= 0"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    author_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    title: Mapped[str] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    video_url: Mapped[str] = mapped_column(Text)
    file_size: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    restriction_status: Mapped[str] = mapped_column(Text, default="none", server_default="none")
    restriction_reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class VideoReaction(Base):
    """Лайк (+1) или дизлайк (-1) пользователя под видео."""

    __tablename__ = "video_reactions"
    __table_args__ = (
        UniqueConstraint("video_id", "user_id", name="uq_video_reaction_user"),
        CheckConstraint("value IN (-1, 1)"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    video_id: Mapped[int] = mapped_column(ForeignKey("videos.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    value: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())


class VideoComment(Base):
    """Комментарий к видеоролику."""

    __tablename__ = "video_comments"

    id: Mapped[int] = mapped_column(primary_key=True)
    video_id: Mapped[int] = mapped_column(ForeignKey("videos.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    text: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
