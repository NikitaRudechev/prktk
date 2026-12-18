from pydantic import BaseModel


class PaymentInitOut(BaseModel):
    order_id: int
    mode: str  # sandbox | production
    payment_url: str
    amount: float


class PaymentStateOut(BaseModel):
    order_id: int
    payment_status: str
    status: str


class WebhookOut(BaseModel):
    result: str
