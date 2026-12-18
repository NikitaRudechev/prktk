from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models import Order, User
from app.schemas.orders import OrderCreate, OrderCreated, OrderOut
from app.services.orders import create_order, order_to_out

router = APIRouter(prefix="/api/orders", tags=["orders"])


@router.post("", status_code=201, response_model=OrderCreated)
def create(
    data: OrderCreate, user: User = Depends(get_current_user), db: Session = Depends(get_db)
):
    order = create_order(db, user, data)
    return {
        "order_id": order.id,
        "delivery_cost": order.delivery_cost,
        "total_amount": order.total_amount,
        "payment_status": order.payment_status,
        "status": order.status,
    }


@router.get("/my", response_model=list[OrderOut])
def my_orders(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    orders = db.scalars(
        select(Order).where(Order.user_id == user.id).order_by(Order.id.desc())
    ).all()
    return [order_to_out(order) for order in orders]
