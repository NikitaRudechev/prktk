"""Серверные сессии: в cookie — случайный токен, в БД — только его SHA-256."""

import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import AuthSession, User

COOKIE_NAME = "rk_session"
SESSION_TTL = timedelta(days=30)


def _now() -> datetime:
    # в БД время хранится в UTC без часового пояса
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_session(db: Session, user: User) -> str:
    db.execute(delete(AuthSession).where(AuthSession.expires_at <= _now()))
    token = secrets.token_urlsafe(32)
    db.add(AuthSession(token_hash=_hash(token), user_id=user.id, expires_at=_now() + SESSION_TTL))
    db.commit()
    return token


def get_session_user(db: Session, token: str) -> User | None:
    return db.scalar(
        select(User)
        .join(AuthSession, AuthSession.user_id == User.id)
        .where(AuthSession.token_hash == _hash(token), AuthSession.expires_at > _now())
    )


def delete_session(db: Session, token: str) -> None:
    db.execute(delete(AuthSession).where(AuthSession.token_hash == _hash(token)))
    db.commit()
