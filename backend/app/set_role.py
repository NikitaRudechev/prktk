"""Назначение роли пользователю и список сотрудников.

Запуск из папки backend:
    python -m app.set_role 79001234567 manager     # сделать менеджером
    python -m app.set_role 79001234567 admin       # сделать администратором
    python -m app.set_role 79001234567 customer    # вернуть обычного покупателя
    python -m app.set_role --list                  # показать всех менеджеров и админов
Пользователь должен уже быть зарегистрирован на сайте.
"""

import sys

from sqlalchemy import select

from app.database import SessionLocal
from app.models import User
from app.services.phone import normalize_phone

ROLES = ("customer", "manager", "admin")


def main(argv: list[str]) -> int:
    with SessionLocal() as db:
        if argv == ["--list"]:
            staff = db.scalars(select(User).where(User.role != "customer").order_by(User.id)).all()
            if not staff:
                print("Менеджеров и администраторов нет.")
            for u in staff:
                print(f"{u.phone}  {u.role:<8}  {u.name}")
            return 0
        if len(argv) != 2 or argv[1] not in ROLES:
            print(__doc__)
            return 2
        try:
            phone = normalize_phone(argv[0])
        except Exception:
            print("Не похоже на номер телефона:", argv[0])
            return 2
        user = db.scalar(select(User).where(User.phone == phone))
        if user is None:
            print(f"Пользователь {phone} не найден. Сначала он должен зарегистрироваться на сайте.")
            return 1
        user.role = argv[1]
        db.commit()
        print(f"Готово: {user.phone} ({user.name}) теперь {user.role}.")
        return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
