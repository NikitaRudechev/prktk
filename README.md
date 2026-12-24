
### Рога и копыта — учебный интернет-магазин

```markdown
Учебный интернет-магазин побочных продуктов животного происхождения (за исключением мяса).

Все товары и цены вымышленные. Проект предназначен для демонстрации работы интернет-магазина и его административной части.

## Технологии

- **Бэкенд:** Python 3.12, FastAPI.
- **База данных:** SQLite.
- **Фронтенд:** HTML, CSS, JavaScript.
- **Интерфейс:** одна статическая страница `backend/static/index.html`.

## Установка и запуск

Требуется Python 3.12 и Windows с PowerShell.

### 1. Клонирование проекта

```powershell
git clone [https://github.com/NikitaRudechev/prktk.git](https://github.com/NikitaRudechev/prktk.git)
cd prktk\backend

```

### 2. Создание виртуального окружения

```powershell
python -m venv .venv

```

### 3. Установка зависимостей

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

```

### 4. Настройка окружения

```powershell
Copy-Item ..\.env.example .env

```

### 5. Запуск сервера

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000

```

## Доступ к приложению

После запуска сервера доступны следующие адреса:

* **Магазин:** http://127.0.0.1:8000
* **Документация API:** http://127.0.0.1:8000/docs

## Тестирование

Запуск тестов:

```powershell
.\.venv\Scripts\python.exe -m pytest

```

## Дополнительная информация

* Оплата работает в тестовом режиме (`PAYMENT_MODE=sandbox`). Реального списания денег не происходит.
* При первом запуске пароль менеджера выводится в консоль. Телефон менеджера: `79000000000`.
* База данных SQLite хранится в `backend/rk.db`.
* Для полного сброса базы данных необходимо остановить сервер и удалить файлы `backend\rk.db*`.

```

```
