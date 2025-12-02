from pydantic import BaseModel, EmailStr
from datetime import datetime, date

class ProductCreate(BaseModel):
    name: str
    description: str | None = None
    price: float
    is_active: bool = True

class ProductOut(BaseModel):
    id: int
    name: str
    description: str | None
    price: float
    is_active: bool
    class Config: from_attributes = True

class UserCreate(BaseModel):
    full_name: str
    email: EmailStr

class UserOut(BaseModel):
    id: int
    full_name: str
    email: EmailStr
    created_at: datetime
    class Config: from_attributes = True

class SubscriptionCreate(BaseModel):
    user_id: int
    product_ids: list[int]

class SubscriptionItemOut(BaseModel):
    product_id: int
    name: str
    unit_price: float

class SubscriptionOut(BaseModel):
    id: int
    user_id: int
    items: list[SubscriptionItemOut]
    total_amount: float
    status: str
    stripe_checkout_session_id: str | None
    stripe_payment_intent_id: str | None
    created_at: datetime
    paid_at: datetime | None
    start_date: date | None
    end_date: date | None
    class Config: from_attributes = True
