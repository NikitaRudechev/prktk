# Рога и копыта — учебный интернет-магазин

Побочные продукты животного происхождения (кроме мяса). Товары и цены вымышленные.
Бэкенд FastAPI + SQLite, фронтенд — одна статическая страница (`backend/static/index.html`).

## Запуск (Windows, PowerShell)
```powershell
git clone https://github.com/NikitaRudechev/prktk.git
cd prktk\backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item ..\.env.example .env
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```
- Сайт: http://127.0.0.1:8000
- Документация API: http://127.0.0.1:8000/docs
- Тесты: `.\.venv\Scripts\python.exe -m pytest`

Нужен Python 3.12. Оплата тестовая (`PAYMENT_MODE=sandbox`), деньги не списываются.
Пароль менеджера (телефон 79000000000) пишется в консоль при первом запуске. Базу сбрасывает удаление `backend\rk.db*`.
