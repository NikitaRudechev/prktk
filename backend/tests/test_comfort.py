import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import User
from app.services.phone import normalize_phone


@pytest.fixture
def staff(client, engine):
    with Session(engine) as db:
        db.scalar(select(User).where(User.phone == normalize_phone("89001234567"))).role = "manager"
        db.commit()
    return client


def test_comfort_requires_staff(other_client):
    assert other_client.get("/api/comfort/countries").status_code == 403
    assert other_client.get("/api/comfort/clients").status_code == 403
    assert other_client.get("/api/comfort/tours").status_code == 403
    assert other_client.get("/api/comfort/stats").status_code == 403


def test_comfort_page_and_seed_stats(staff):
    page = staff.get("/comfort")
    assert page.status_code == 200
    assert "КомфортОтдых" in page.text

    stats = staff.get("/api/comfort/stats")
    assert stats.status_code == 200
    data = stats.json()
    assert data["countries_total"] >= 5
    assert data["tours_total"] >= 4
    assert data["clients_total"] >= 3
    assert data["bookings_total"] >= 2


def test_comfort_countries_crud_and_fk_guard(staff):
    created = staff.post(
        "/api/comfort/countries",
        json={"name": "Греция", "code": "gr", "visa_required": True, "description": "Крит и Родос"},
    )
    assert created.status_code == 201
    cid = created.json()["id"]
    assert created.json()["code"] == "GR"

    # Дубликат кода даёт 409
    assert staff.post("/api/comfort/countries", json={"name": "Греция 2", "code": "GR"}).status_code == 409

    patched = staff.patch(f"/api/comfort/countries/{cid}", json={"visa_required": False})
    assert patched.status_code == 200
    assert patched.json()["visa_required"] is False

    # Удаляем свободную страну
    assert staff.delete(f"/api/comfort/countries/{cid}").status_code == 204

    # Страну с турами удалить нельзя
    countries = staff.get("/api/comfort/countries").json()
    tr = next(c for c in countries if c["code"] == "TR")
    assert staff.delete(f"/api/comfort/countries/{tr['id']}").status_code == 409


def test_comfort_clients_tours_and_bookings_flow(staff):
    countries = staff.get("/api/comfort/countries").json()
    country_id = countries[0]["id"]

    # Создаём клиента
    cl = staff.post(
        "/api/comfort/clients",
        json={"full_name": "Петров Иван", "phone": "+7 (999) 111-22-33", "email": "p@example.com"},
    )
    assert cl.status_code == 201
    client_id = cl.json()["id"]
    assert cl.json()["phone"] == "79991112233"

    # Создаём тур на 5 мест
    tr = staff.post(
        "/api/comfort/tours",
        json={
            "country_id": country_id,
            "title": "Тестовый тур",
            "city": "Кемер",
            "start_date": "2027-08-01",
            "duration_days": 7,
            "price": 50000,
            "seats_total": 5,
        },
    )
    assert tr.status_code == 201
    tour_id = tr.json()["id"]
    assert tr.json()["seats_available"] == 5

    # Бронирование на 6 человек должно упасть с 400
    over = staff.post(
        "/api/comfort/bookings",
        json={"tour_id": tour_id, "client_id": client_id, "people_count": 6},
    )
    assert over.status_code == 400

    # Бронирование на 2 человек
    bk = staff.post(
        "/api/comfort/bookings",
        json={"tour_id": tour_id, "client_id": client_id, "people_count": 2, "comment": "У окна"},
    )
    assert bk.status_code == 201
    booking_id = bk.json()["id"]
    assert bk.json()["total_price"] == 100000.0

    # Проверяем уменьшение свободных мест
    tours = staff.get("/api/comfort/tours").json()
    assert next(t for t in tours if t["id"] == tour_id)["seats_available"] == 3

    # Отменяем бронь — места должны вернуться
    cancelled = staff.patch(f"/api/comfort/bookings/{booking_id}", json={"status": "cancelled"})
    assert cancelled.status_code == 200
    tours_after = staff.get("/api/comfort/tours").json()
    assert next(t for t in tours_after if t["id"] == tour_id)["seats_available"] == 5

    # Вернуть отменённую бронь в работу нельзя
    assert staff.patch(f"/api/comfort/bookings/{booking_id}", json={"status": "confirmed"}).status_code == 400
