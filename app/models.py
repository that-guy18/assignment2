from sqlalchemy import Column, Integer, String, Boolean, Numeric, DateTime, Date, ForeignKey
from sqlalchemy.orm import relationship
from datetime import datetime
from app.db import Base

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    full_name = Column(String(255), nullable=False)
    email = Column(String(255), nullable=False, unique=True)
    created_at = Column(DateTime, default=datetime.utcnow)

class Product(Base):
    __tablename__ = "products"
    id = Column(Integer, primary_key=True)
    name = Column(String(255), nullable=False)
    description = Column(String)
    price = Column(Numeric(10, 2), nullable=False)
    is_active = Column(Boolean, nullable=False, default=True)

class Subscription(Base):
    __tablename__ = "subscriptions"
    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    total_amount = Column(Numeric(10, 2), nullable=False)
    status = Column(String(20), nullable=False, default="pending")  # pending, paid, cancelled
    stripe_checkout_session_id = Column(String(255))
    stripe_payment_intent_id = Column(String(255))
    created_at = Column(DateTime, default=datetime.utcnow)
    paid_at = Column(DateTime)
    start_date = Column(Date)
    end_date = Column(Date)

    items = relationship("SubscriptionItem", back_populates="subscription", cascade="all,delete-orphan")
    user = relationship("User")

class SubscriptionItem(Base):
    __tablename__ = "subscription_items"
    id = Column(Integer, primary_key=True)
    subscription_id = Column(Integer, ForeignKey("subscriptions.id"), nullable=False)
    product_id = Column(Integer, ForeignKey("products.id"), nullable=False)
    unit_price = Column(Numeric(10, 2), nullable=False)

    subscription = relationship("Subscription", back_populates="items")
    product = relationship("Product")
