import math

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import require_staff
from app.models import StudioEventRequest, StudioInterior, StudioService, User
from app.schemas.studiokiss import (
    EventRequestCreate,
    EventRequestOut,
    EventRequestStatusUpdate,
    RequestStatus,
    StudioInteriorOut,
    StudioServiceOut,
    StudioServicesPageOut,
)

router = APIRouter(prefix="/api/studiokiss", tags=["StudioKiss"])


@router.get("/services", response_model=StudioServicesPageOut)
def list_services(
    category: str | None = Query(default=None, max_length=80),
    featured: bool = False,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=3, ge=1, le=20),
    db: Session = Depends(get_db),
):
    cats = list(
        db.scalars(
            select(StudioService.category)
            .where(StudioService.is_active.is_(True))
            .distinct()
            .order_by(StudioService.category)
        )
    )

    base_stmt = select(StudioService).where(StudioService.is_active.is_(True))
    if category:
        base_stmt = base_stmt.where(StudioService.category == category)
    if featured:
        base_stmt = base_stmt.where(StudioService.is_featured.is_(True))

    total = db.scalar(select(func.count()).select_from(base_stmt.subquery())) or 0
    if featured:
        # На главной странице по ТЗ выводится не более 3 услуг
        limit = min(page_size, 3)
        rows = list(db.scalars(base_stmt.order_by(StudioService.id).limit(limit)))
        return StudioServicesPageOut(
            items=[
                StudioServiceOut(
                    id=s.id,
                    category=s.category,
                    title=s.title,
                    short_description=s.short_description,
                    description=s.description,
                    price=float(s.price),
                    image_key=s.image_key,
                    is_featured=s.is_featured,
                )
                for s in rows
            ],
            categories=cats,
            total=len(rows),
            page=1,
            page_size=limit,
            pages=1,
        )

    pages = max(1, math.ceil(total / page_size))
    safe_page = min(page, pages)
    offset = (safe_page - 1) * page_size
    rows = list(
        db.scalars(base_stmt.order_by(StudioService.id).offset(offset).limit(page_size))
    )
    return StudioServicesPageOut(
        items=[
            StudioServiceOut(
                id=s.id,
                category=s.category,
                title=s.title,
                short_description=s.short_description,
                description=s.description,
                price=float(s.price),
                image_key=s.image_key,
                is_featured=s.is_featured,
            )
            for s in rows
        ],
        categories=cats,
        total=total,
        page=safe_page,
        page_size=page_size,
        pages=pages,
    )


@router.get("/interiors", response_model=list[StudioInteriorOut])
def list_interiors(db: Session = Depends(get_db)):
    rows = list(
        db.scalars(select(StudioInterior).order_by(StudioInterior.sort_order, StudioInterior.id))
    )
    return [
        StudioInteriorOut(
            id=i.id,
            name=i.name,
            short_description=i.short_description,
            price_per_hour=float(i.price_per_hour),
            area_sqm=i.area_sqm,
            image_key=i.image_key,
        )
        for i in rows
    ]


@router.post("/requests", response_model=EventRequestOut, status_code=201)
def create_event_request(payload: EventRequestCreate, db: Session = Depends(get_db)):
    req = StudioEventRequest(**payload.model_dump())
    db.add(req)
    db.commit()
    db.refresh(req)
    return req


@router.get("/admin/requests", response_model=list[EventRequestOut])
def admin_list_requests(
    status: RequestStatus | None = None,
    db: Session = Depends(get_db),
    _staff: User = Depends(require_staff),
):
    stmt = select(StudioEventRequest).order_by(StudioEventRequest.id.desc())
    if status is not None:
        stmt = stmt.where(StudioEventRequest.status == status)
    return list(db.scalars(stmt))


@router.patch("/admin/requests/{request_id}", response_model=EventRequestOut)
def admin_update_request(
    request_id: int,
    payload: EventRequestStatusUpdate,
    db: Session = Depends(get_db),
    _staff: User = Depends(require_staff),
):
    req = db.get(StudioEventRequest, request_id)
    if req is None:
        raise HTTPException(404, "Заявка не найдена")
    req.status = payload.status
    db.commit()
    db.refresh(req)
    return req
