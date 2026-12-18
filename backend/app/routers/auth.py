from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import settings
from app.database import get_db
from app.dependencies import get_current_user, session_cookie
from app.models import User
from app.schemas.auth import LoginRequest, RegisterRequest, UserResponse
from app.services.passwords import hash_password, verify_password
from app.services.sessions import (
    COOKIE_NAME,
    SESSION_TTL,
    create_session,
    delete_session,
)

router = APIRouter(prefix="/api/auth", tags=["auth"])

# чтобы время ответа не выдавало, зарегистрирован ли телефон
_DUMMY_HASH = hash_password("dummy-password")
PHONE_TAKEN = "Пользователь с таким телефоном уже зарегистрирован"


def _cookie_params() -> dict:
    return {
        "httponly": True,
        "samesite": "lax",
        "secure": settings.app_env == "production",
        "path": "/",
    }


@router.post("/register", status_code=201, response_model=UserResponse)
def register(data: RegisterRequest, db: Session = Depends(get_db)):
    if db.scalar(select(User.id).where(User.phone == data.phone)) is not None:
        raise HTTPException(409, PHONE_TAKEN)
    user = User(
        phone=data.phone,
        password_hash=hash_password(data.password),
        name=data.name,
        role="customer",
        company_name=data.company_name,
        inn=data.inn,
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:  # два одновременных запроса с одним телефоном
        db.rollback()
        raise HTTPException(409, PHONE_TAKEN)
    return {"user": user}


@router.post("/login", response_model=UserResponse)
def login(data: LoginRequest, response: Response, db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.phone == data.phone))
    valid = verify_password(data.password, user.password_hash if user else _DUMMY_HASH)
    if user is None or not valid:
        raise HTTPException(401, "Неверный телефон или пароль")
    token = create_session(db, user)
    response.set_cookie(
        COOKIE_NAME, token, max_age=int(SESSION_TTL.total_seconds()), **_cookie_params()
    )
    return {"user": user}


@router.post("/logout")
def logout(
    response: Response,
    token: str | None = Depends(session_cookie),
    db: Session = Depends(get_db),
) -> dict[str, str]:
    if token:
        delete_session(db, token)
    response.delete_cookie(COOKIE_NAME, **_cookie_params())
    return {"status": "ok"}


@router.get("/me", response_model=UserResponse)
def me(user: User = Depends(get_current_user)):
    return {"user": user}
