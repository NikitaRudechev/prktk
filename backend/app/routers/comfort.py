from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_staff
from app.models import ComfortBooking, ComfortClient, ComfortCountry, ComfortTour, User
from app.schemas.comfort import (
    BookingCreate,
    BookingOut,
    BookingStatus,
    BookingUpdate,
    ClientCreate,
    ClientOut,
    ClientUpdate,
    ComfortStatsOut,
    CountryCreate,
    CountryOut,
    CountryUpdate,
    TourCreate,
    TourOut,
    TourUpdate,
)

router = APIRouter(
    prefix="/api/comfort",
    tags=["КомфортОтдых"],
    dependencies=[Depends(require_staff)],
)

ALL_BOOKING_STATUSES = ("new", "confirmed", "paid", "cancelled")


def _tour_to_out(tour: ComfortTour, country_name: str) -> TourOut:
    return TourOut(
        id=tour.id,
        country_id=tour.country_id,
        country_name=country_name,
        title=tour.title,
        city=tour.city,
        start_date=tour.start_date,
        duration_days=tour.duration_days,
        price=float(tour.price),
        seats_total=tour.seats_total,
        seats_available=tour.seats_available,
        is_active=tour.is_active,
        description=tour.description,
        created_at=tour.created_at,
    )


def _booking_to_out(
    booking: ComfortBooking, tour_title: str, client_name: str, client_phone: str
) -> BookingOut:
    return BookingOut(
        id=booking.id,
        tour_id=booking.tour_id,
        tour_title=tour_title,
        client_id=booking.client_id,
        client_name=client_name,
        client_phone=client_phone,
        people_count=booking.people_count,
        total_price=float(booking.total_price),
        status=booking.status,
        comment=booking.comment,
        created_at=booking.created_at,
    )


# ---------- Сводка ----------
@router.get("/stats", response_model=ComfortStatsOut)
def get_stats(db: Session = Depends(get_db), _staff: User = Depends(require_staff)):
    countries_total = db.scalar(select(func.count(ComfortCountry.id))) or 0
    clients_total = db.scalar(select(func.count(ComfortClient.id))) or 0
    tours_total = db.scalar(select(func.count(ComfortTour.id))) or 0
    tours_active = (
        db.scalar(select(func.count(ComfortTour.id)).where(ComfortTour.is_active.is_(True))) or 0
    )
    bookings_total = db.scalar(select(func.count(ComfortBooking.id))) or 0
    revenue = db.scalar(
        select(func.coalesce(func.sum(ComfortBooking.total_price), 0)).where(
            ComfortBooking.status == "paid"
        )
    )
    counts = {s: 0 for s in ALL_BOOKING_STATUSES}
    for st, cnt in db.execute(
        select(ComfortBooking.status, func.count(ComfortBooking.id)).group_by(ComfortBooking.status)
    ):
        counts[st] = cnt
    return ComfortStatsOut(
        countries_total=countries_total,
        clients_total=clients_total,
        tours_active=tours_active,
        tours_total=tours_total,
        bookings_total=bookings_total,
        revenue_paid=float(revenue or 0),
        bookings_by_status=counts,
    )


# ---------- Страны ----------
@router.get("/countries", response_model=list[CountryOut])
def list_countries(db: Session = Depends(get_db)):
    return list(db.scalars(select(ComfortCountry).order_by(ComfortCountry.name)))


@router.post("/countries", response_model=CountryOut, status_code=201)
def create_country(payload: CountryCreate, db: Session = Depends(get_db)):
    exists = db.scalar(
        select(ComfortCountry.id).where(
            (ComfortCountry.name == payload.name) | (ComfortCountry.code == payload.code)
        )
    )
    if exists is not None:
        raise HTTPException(409, "Страна с таким названием или кодом уже существует")
    country = ComfortCountry(**payload.model_dump())
    db.add(country)
    db.commit()
    db.refresh(country)
    return country


@router.patch("/countries/{country_id}", response_model=CountryOut)
def update_country(country_id: int, payload: CountryUpdate, db: Session = Depends(get_db)):
    country = db.get(ComfortCountry, country_id)
    if country is None:
        raise HTTPException(404, "Страна не найдена")
    data = payload.model_dump(exclude_unset=True)
    if "name" in data and data["name"] != country.name:
        if db.scalar(select(ComfortCountry.id).where(ComfortCountry.name == data["name"])):
            raise HTTPException(409, "Страна с таким названием уже существует")
    if "code" in data and data["code"] != country.code:
        if db.scalar(select(ComfortCountry.id).where(ComfortCountry.code == data["code"])):
            raise HTTPException(409, "Страна с таким кодом уже существует")
    for k, v in data.items():
        setattr(country, k, v)
    db.commit()
    db.refresh(country)
    return country


@router.delete("/countries/{country_id}", status_code=204)
def delete_country(country_id: int, db: Session = Depends(get_db)):
    country = db.get(ComfortCountry, country_id)
    if country is None:
        raise HTTPException(404, "Страна не найдена")
    has_tours = db.scalar(select(ComfortTour.id).where(ComfortTour.country_id == country_id).limit(1))
    if has_tours is not None:
        raise HTTPException(409, "Нельзя удалить страну: к ней привязаны туры")
    db.delete(country)
    db.commit()


# ---------- Клиенты ----------
@router.get("/clients", response_model=list[ClientOut])
def list_clients(
    search: str | None = Query(default=None, max_length=100),
    db: Session = Depends(get_db),
):
    rows = list(db.scalars(select(ComfortClient).order_by(ComfortClient.id.desc())))
    if search:
        q = search.strip().lower()
        rows = [
            c
            for c in rows
            if q in c.full_name.lower()
            or q in c.phone.lower()
            or (c.email and q in c.email.lower())
        ]
    return rows


@router.post("/clients", response_model=ClientOut, status_code=201)
def create_client(payload: ClientCreate, db: Session = Depends(get_db)):
    if db.scalar(select(ComfortClient.id).where(ComfortClient.phone == payload.phone)) is not None:
        raise HTTPException(409, "Клиент с таким телефоном уже существует")
    client = ComfortClient(**payload.model_dump())
    db.add(client)
    db.commit()
    db.refresh(client)
    return client


@router.patch("/clients/{client_id}", response_model=ClientOut)
def update_client(client_id: int, payload: ClientUpdate, db: Session = Depends(get_db)):
    client = db.get(ComfortClient, client_id)
    if client is None:
        raise HTTPException(404, "Клиент не найден")
    data = payload.model_dump(exclude_unset=True)
    if "phone" in data and data["phone"] != client.phone:
        if db.scalar(select(ComfortClient.id).where(ComfortClient.phone == data["phone"])):
            raise HTTPException(409, "Клиент с таким телефоном уже существует")
    for k, v in data.items():
        setattr(client, k, v)
    db.commit()
    db.refresh(client)
    return client


@router.delete("/clients/{client_id}", status_code=204)
def delete_client(client_id: int, db: Session = Depends(get_db)):
    client = db.get(ComfortClient, client_id)
    if client is None:
        raise HTTPException(404, "Клиент не найден")
    has_bookings = db.scalar(
        select(ComfortBooking.id).where(ComfortBooking.client_id == client_id).limit(1)
    )
    if has_bookings is not None:
        raise HTTPException(409, "Нельзя удалить клиента: у него есть бронирования")
    db.delete(client)
    db.commit()


# ---------- Туры ----------
@router.get("/tours", response_model=list[TourOut])
def list_tours(
    country_id: int | None = None,
    only_active: bool = False,
    search: str | None = Query(default=None, max_length=100),
    db: Session = Depends(get_db),
):
    stmt = (
        select(ComfortTour, ComfortCountry.name)
        .join(ComfortCountry, ComfortCountry.id == ComfortTour.country_id)
        .order_by(ComfortTour.start_date, ComfortTour.id.desc())
    )
    if country_id is not None:
        stmt = stmt.where(ComfortTour.country_id == country_id)
    if only_active:
        stmt = stmt.where(ComfortTour.is_active.is_(True))
    result = [_tour_to_out(t, cname) for t, cname in db.execute(stmt).all()]
    if search:
        q = search.strip().lower()
        result = [
            t
            for t in result
            if q in t.title.lower()
            or q in t.country_name.lower()
            or (t.city and q in t.city.lower())
        ]
    return result


@router.post("/tours", response_model=TourOut, status_code=201)
def create_tour(payload: TourCreate, db: Session = Depends(get_db)):
    country = db.get(ComfortCountry, payload.country_id)
    if country is None:
        raise HTTPException(404, "Указанная страна не найдена")
    tour = ComfortTour(**payload.model_dump())
    db.add(tour)
    db.commit()
    db.refresh(tour)
    return _tour_to_out(tour, country.name)


@router.patch("/tours/{tour_id}", response_model=TourOut)
def update_tour(tour_id: int, payload: TourUpdate, db: Session = Depends(get_db)):
    tour = db.get(ComfortTour, tour_id)
    if tour is None:
        raise HTTPException(404, "Тур не найден")
    data = payload.model_dump(exclude_unset=True)
    if "country_id" in data:
        if db.get(ComfortCountry, data["country_id"]) is None:
            raise HTTPException(404, "Указанная страна не найдена")
    new_total = data.get("seats_total", tour.seats_total)
    new_avail = data.get("seats_available", tour.seats_available)
    if new_avail > new_total:
        raise HTTPException(422, "Свободных мест не может быть больше общего количества")
    for k, v in data.items():
        setattr(tour, k, v)
    db.commit()
    db.refresh(tour)
    country = db.get(ComfortCountry, tour.country_id)
    return _tour_to_out(tour, country.name if country else "")


@router.delete("/tours/{tour_id}", status_code=204)
def delete_tour(tour_id: int, db: Session = Depends(get_db)):
    tour = db.get(ComfortTour, tour_id)
    if tour is None:
        raise HTTPException(404, "Тур не найден")
    has_bookings = db.scalar(
        select(ComfortBooking.id).where(ComfortBooking.tour_id == tour_id).limit(1)
    )
    if has_bookings is not None:
        raise HTTPException(409, "Нельзя удалить тур: по нему есть бронирования")
    db.delete(tour)
    db.commit()


# ---------- Бронирования ----------
@router.get("/bookings", response_model=list[BookingOut])
def list_bookings(
    status: BookingStatus | None = None,
    db: Session = Depends(get_db),
):
    stmt = (
        select(ComfortBooking, ComfortTour.title, ComfortClient.full_name, ComfortClient.phone)
        .join(ComfortTour, ComfortTour.id == ComfortBooking.tour_id)
        .join(ComfortClient, ComfortClient.id == ComfortBooking.client_id)
        .order_by(ComfortBooking.id.desc())
    )
    if status is not None:
        stmt = stmt.where(ComfortBooking.status == status)
    return [_booking_to_out(b, t, cn, cp) for b, t, cn, cp in db.execute(stmt).all()]


@router.post("/bookings", response_model=BookingOut, status_code=201)
def create_booking(payload: BookingCreate, db: Session = Depends(get_db)):
    tour = db.get(ComfortTour, payload.tour_id)
    if tour is None:
        raise HTTPException(404, "Тур не найден")
    if not tour.is_active:
        raise HTTPException(400, "Тур снят с продажи")
    client = db.get(ComfortClient, payload.client_id)
    if client is None:
        raise HTTPException(404, "Клиент не найден")
    if tour.seats_available < payload.people_count:
        raise HTTPException(400, f"Недостаточно свободных мест (осталось {tour.seats_available})")

    tour.seats_available -= payload.people_count
    total_price = Decimal(tour.price) * payload.people_count
    booking = ComfortBooking(
        tour_id=tour.id,
        client_id=client.id,
        people_count=payload.people_count,
        total_price=total_price,
        status="new",
        comment=payload.comment,
    )
    db.add(booking)
    db.commit()
    db.refresh(booking)
    return _booking_to_out(booking, tour.title, client.full_name, client.phone)


@router.patch("/bookings/{booking_id}", response_model=BookingOut)
def update_booking(booking_id: int, payload: BookingUpdate, db: Session = Depends(get_db)):
    booking = db.get(ComfortBooking, booking_id)
    if booking is None:
        raise HTTPException(404, "Бронирование не найдено")
    if booking.status == "cancelled" and payload.status != "cancelled":
        raise HTTPException(400, "Нельзя вернуть отменённое бронирование в работу")
    tour = db.get(ComfortTour, booking.tour_id)
    client = db.get(ComfortClient, booking.client_id)
    if booking.status != "cancelled" and payload.status == "cancelled" and tour is not None:
        tour.seats_available = min(tour.seats_total, tour.seats_available + booking.people_count)
    booking.status = payload.status
    if payload.comment is not None:
        booking.comment = payload.comment
    db.commit()
    db.refresh(booking)
    return _booking_to_out(
        booking,
        tour.title if tour else "",
        client.full_name if client else "",
        client.phone if client else "",
    )
