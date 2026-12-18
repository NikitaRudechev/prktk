from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session

from app.database import Base
from app.models import Category, Product, User
from app.seed import seed


def test_seed_is_idempotent():
    engine = create_engine("sqlite://")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        seed(db)
        seed(db)
        count = lambda model: db.scalar(select(func.count()).select_from(model))
        assert count(Category) == 6
        assert count(Product) == 21
        assert count(User) == 1
