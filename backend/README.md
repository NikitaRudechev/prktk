# Backend — зона Никиты (`feat/backend`)

FastAPI + SQLAlchemy + SQLite. Все требования к таблицам и эндпоинтам описаны в `../docs/API_CONTRACT.md`.

## Локальный запуск

```powershell
cd backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

- Проверка работоспособности: `http://127.0.0.1:8000/api/health`
- Интерактивная документация Swagger: `http://127.0.0.1:8000/docs`

## Структура
- `app/models/` — ORM-модели (`users`, `categories`, `products`, `cart_items`, `orders`, `order_items`)
- `app/schemas/` — Pydantic-схемы запросов и ответов
- `app/routers/` — роуты (`auth`, `catalog`, `cart`, `orders`, `payments`, `admin`)
- `app/services/` — бизнес-логика (телефонная нормализация, расчёт розница/опт, эквайринг sandbox/ЮKassa/Яндекс Пэй)
- `uploads/` — загруженные фото товаров (раздаются по `/uploads/...`)

## База данных и сид
Таблицы и демо-данные создаются при запуске бэкенда (вручную: `python -m app.seed`).
Менеджер: телефон `MANAGER_PHONE` (по умолчанию `79000000000`), пароль `MANAGER_PASSWORD` из `.env`.
Если пароль не задан, он генерируется и один раз выводится в лог.

SQLite работает в режиме WAL: рядом с `rk.db` появляются `rk.db-wal` и `rk.db-shm`.
Копируя один `rk.db` при работающем сервере, можно потерять свежие записи.

`create_all` не меняет уже созданные таблицы: после изменения моделей локально удалите `rk.db`.

## Новые менеджеры и администраторы
Через сайт регистрируются только покупатели. Роль меняется командой из папки `backend` (пользователь должен быть уже зарегистрирован):

```powershell
.\.venv\Scripts\python.exe -m app.set_role 79001234567 manager
.\.venv\Scripts\python.exe -m app.set_role 79001234567 admin
.\.venv\Scripts\python.exe -m app.set_role 79001234567 customer
.\.venv\Scripts\python.exe -m app.set_role --list
```

Менеджер и администратор сейчас имеют одинаковые права на менеджер-панель (`/#/admin`).
Файл `.env` лежит в корне репозитория (рядом с папкой `backend`), а не внутри неё.

## Менеджер-панель (`/api/admin/*`, роли manager и admin)
- `GET/POST /products`, `GET/PATCH/DELETE /products/{id}`: каталог с управлением (DELETE скрывает товар, `PATCH is_active=true` возвращает)
- `POST /products/{id}/image`: фото JPG/PNG/WEBP до 2 МБ, сохраняется в `uploads/`
- `GET /orders`, `GET /orders/{id}`, `PATCH /orders/{id}/status`: заказы и смена статуса (из `completed` и `cancelled` назад нельзя)
- `PATCH /orders/{id}/payment`: ручное подтверждение оплаты только для способа `invoice`
- `GET /stats`: сводка для кабинета

Тесты: `python -m pytest`
