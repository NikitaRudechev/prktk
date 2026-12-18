from collections.abc import Callable

from fastapi import Depends, HTTPException
from fastapi.security import APIKeyCookie
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User
from app.services.sessions import COOKIE_NAME, get_session_user

session_cookie = APIKeyCookie(name=COOKIE_NAME, auto_error=False)


def get_current_user(
    token: str | None = Depends(session_cookie), db: Session = Depends(get_db)
) -> User:
    user = get_session_user(db, token) if token else None
    if user is None:
        raise HTTPException(401, "Требуется вход")
    return user


def require_roles(*roles: str) -> Callable[..., User]:
    def check(user: User = Depends(get_current_user)) -> User:
        if user.role not in roles:
            raise HTTPException(403, "Недостаточно прав")
        return user

    return check


require_staff = require_roles("manager", "admin")
