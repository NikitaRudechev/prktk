from sqlalchemy import create_engine, text

from app.seed import ensure_columns


def test_catalog_has_stock_and_date(client):
    items = client.get("/api/products").json()["items"]
    assert all(p["stock_quantity"] > 0 for p in items)
    assert all(p["created_at"].endswith("Z") for p in items)
    dates = [p["created_at"] for p in items]
    assert len(set(dates)) == len(dates)  # у демо-товаров разные даты, сортировка заметна


def test_old_db_gets_stock_column():
    engine = create_engine("sqlite://")
    with engine.begin() as conn:
        conn.execute(text("CREATE TABLE products (id INTEGER PRIMARY KEY, in_stock BOOLEAN)"))
        conn.execute(text("INSERT INTO products VALUES (1, 1), (2, 0)"))
    ensure_columns(engine)
    ensure_columns(engine)  # повторный вызов ничего не ломает
    with engine.connect() as conn:
        rows = conn.execute(text("SELECT stock_quantity FROM products ORDER BY id")).scalars().all()
    assert rows == [100, 0]
