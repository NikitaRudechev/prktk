import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.main import app
from app.models import User
from app.services.phone import normalize_phone


@pytest.fixture
def staff(client, engine):
    with Session(engine) as db:
        db.scalar(select(User).where(User.phone == normalize_phone("89001234567"))).role = "manager"
        db.commit()
    return client


def test_studiokiss_page_featured_and_pagination(engine):
    guest = TestClient(app)
    page = guest.get("/studiokiss")
    assert page.status_code == 200
    assert "StudioKiss" in page.text

    # На главной не более 3 услуг
    feat = guest.get("/api/studiokiss/services?featured=true&page_size=10")
    assert feat.status_code == 200
    assert len(feat.json()["items"]) <= 3

    # Пагинация и фильтрация по категориям
    p1 = guest.get("/api/studiokiss/services?page=1&page_size=3").json()
    assert p1["total"] >= 9
    assert p1["pages"] >= 3
    assert len(p1["items"]) == 3
    assert len(p1["categories"]) >= 4

    cat = p1["categories"][0]
    filtered = guest.get("/api/studiokiss/services", params={"category": cat, "page": 1, "page_size": 3}).json()
    assert filtered["total"] >= 1
    assert all(item["category"] == cat for item in filtered["items"])

    # Интерьерные студии
    ints = guest.get("/api/studiokiss/interiors")
    assert ints.status_code == 200
    assert len(ints.json()) >= 4


def test_studiokiss_event_request_and_admin_moderation(staff, other_client):
    guest = TestClient(app)
    created = guest.post(
        "/api/studiokiss/requests",
        json={
            "event_type": "Свадебная фотосессия",
            "full_name": "Смирнова Ольга",
            "phone": "+7 (900) 222-33-44",
            "email": "olga@example.com",
            "event_date": "2027-07-15",
        },
    )
    assert created.status_code == 201
    rid = created.json()["id"]
    assert created.json()["phone"] == "79002223344"
    assert created.json()["status"] == "new"

    # Обычный пользователь не видит заявки
    assert other_client.get("/api/studiokiss/admin/requests").status_code == 403

    # Сотрудник видит заявки и меняет статус
    reqs = staff.get("/api/studiokiss/admin/requests")
    assert reqs.status_code == 200
    assert any(r["id"] == rid for r in reqs.json())

    upd = staff.patch(f"/api/studiokiss/admin/requests/{rid}", json={"status": "confirmed"})
    assert upd.status_code == 200
    assert upd.json()["status"] == "confirmed"
