from fastapi import FastAPI, HTTPException, Depends, Request
from fastapi.responses import JSONResponse, HTMLResponse
from datetime import datetime, timedelta
from pathlib import Path
from app.db import get_db
from app.models import User, Product, Subscription, SubscriptionItem
from app.schemas import (
    ProductCreate, ProductOut, UserCreate, UserOut,
    SubscriptionCreate, SubscriptionOut, SubscriptionItemOut
)
from app.email_utils import send_confirmation_email
from app.stripe_utils import create_checkout_session, verify_webhook
from app.config import STRIPE_WEBHOOK_SECRET, BASE_URL

app = FastAPI(title="Subscription Billing API")

@app.get("/")
def root():
    return {
        "message": "Subscription Billing API",
        "docs": "/docs",
        "subscribe": "/subscribe",
        "endpoints": {
            "products": "/products",
            "users": "/users",
            "subscriptions": "/subscriptions",
            "stripe_webhook": "/stripe/webhook"
        }
    }

@app.get("/subscribe", response_class=HTMLResponse)
def subscribe_page():
    html_file = Path(__file__).parent / "static" / "subscribe.html"
    return html_file.read_text()


@app.get("/products")
def list_products(db=Depends(get_db)):
    products = db.query(Product).filter(Product.is_active == True).all()
    return {"products": [ProductOut.model_validate(p).model_dump() for p in products]}

@app.post("/products")
def create_product(payload: ProductCreate, db=Depends(get_db)):
    p = Product(**payload.model_dump())
    db.add(p)
    db.commit()
    db.refresh(p)
    return ProductOut.model_validate(p).model_dump()

@app.post("/products/sample")
def create_sample_products(db=Depends(get_db)):
    """Create sample products for testing"""
    sample_products = [
        {"name": "Basic Plan", "description": "Basic subscription plan", "price": 999.00, "is_active": True},
        {"name": "Pro Plan", "description": "Professional subscription plan", "price": 1999.00, "is_active": True},
        {"name": "Enterprise Plan", "description": "Enterprise subscription plan", "price": 4999.00, "is_active": True},
    ]
    
    created = []
    for prod_data in sample_products:
        # Check if product already exists
        existing = db.query(Product).filter(Product.name == prod_data["name"]).first()
        if not existing:
            p = Product(**prod_data)
            db.add(p)
            created.append(prod_data["name"])
    
    db.commit()
    return {
        "message": f"Created {len(created)} sample products",
        "products": created,
        "total_products": db.query(Product).filter(Product.is_active == True).count()
    }

@app.get("/users")
def list_users(db=Depends(get_db)):
    users = db.query(User).all()
    return {
        "count": len(users),
        "users": [UserOut.model_validate(u).model_dump() for u in users]
    }

@app.post("/users")
def create_user(payload: UserCreate, db=Depends(get_db)):
    exists = db.query(User).filter(User.email == payload.email).first()
    if exists:
        raise HTTPException(status_code=409, detail="Email already exists")
    u = User(full_name=payload.full_name, email=payload.email)
    db.add(u)
    db.commit()
    db.refresh(u)
    return UserOut.model_validate(u).model_dump()


@app.post("/subscriptions")
def create_subscription(payload: SubscriptionCreate, request: Request, db=Depends(get_db)):
    user = db.query(User).get(payload.user_id)
    if not user:
        raise HTTPException(status_code=404, detail="User not found")

    products = db.query(Product).filter(
        Product.id.in_(payload.product_ids),
        Product.is_active == True
    ).all()
    if len(products) != len(payload.product_ids):
        raise HTTPException(status_code=400, detail="One or more products invalid or inactive")

    total_amount = sum(float(p.price) for p in products)

    sub = Subscription(user_id=user.id, total_amount=total_amount, status="pending")
    db.add(sub)
    db.flush()

    items = []
    line_items = []
    for p in products:
        db.add(SubscriptionItem(subscription_id=sub.id, product_id=p.id, unit_price=p.price))
        items.append({"product_id": p.id, "name": p.name, "unit_price": float(p.price)})
        line_items.append({
            "price_data": {
                "currency": "inr",
                "product_data": {"name": p.name, "description": p.description or ""},
                "unit_amount": int(float(p.price) * 100),
                "recurring": {"interval": "month"}
            },
            "quantity": 1
        })
    db.commit()
    db.refresh(sub)

    success_url = f"{BASE_URL}/subscriptions/{sub.id}?status=success"
    cancel_url = f"{BASE_URL}/subscriptions/{sub.id}?status=cancel"

    session = create_checkout_session(line_items, success_url, cancel_url, user.email)

    sub.stripe_checkout_session_id = session["id"]
    db.commit()

    return {
        "subscription": SubscriptionOut(
            id=sub.id,
            user_id=user.id,
            items=[SubscriptionItemOut(**i) for i in items],
            total_amount=total_amount,
            status=sub.status,
            stripe_checkout_session_id=sub.stripe_checkout_session_id,
            stripe_payment_intent_id=sub.stripe_payment_intent_id,
            created_at=sub.created_at,
            paid_at=sub.paid_at,
            start_date=sub.start_date,
            end_date=sub.end_date
        ).model_dump(),
        "checkout_url": session["url"]
    }

@app.get("/subscriptions/{id}", name="get_subscription")
def get_subscription(id: int, db=Depends(get_db)):
    sub = db.query(Subscription).get(id)
    if not sub:
        raise HTTPException(status_code=404, detail="Subscription not found")
    items = [{
        "product_id": si.product_id,
        "name": si.product.name,
        "unit_price": float(si.unit_price)
    } for si in sub.items]
    return SubscriptionOut(
        id=sub.id,
        user_id=sub.user_id,
        items=[SubscriptionItemOut(**i) for i in items],
        total_amount=float(sub.total_amount),
        status=sub.status,
        stripe_checkout_session_id=sub.stripe_checkout_session_id,
        stripe_payment_intent_id=sub.stripe_payment_intent_id,
        created_at=sub.created_at,
        paid_at=sub.paid_at,
        start_date=sub.start_date,
        end_date=sub.end_date
    ).model_dump()

@app.post("/stripe/webhook")
async def stripe_webhook(request: Request, db=Depends(get_db)):
    payload = await request.body()
    sig_header = request.headers.get("Stripe-Signature")
    try:
        event = verify_webhook(payload, sig_header, STRIPE_WEBHOOK_SECRET)
    except Exception:
        return JSONResponse(status_code=400, content={"error": "Invalid signature"})

    if event["type"] == "checkout.session.completed":
        session = event["data"]["object"]
        session_id = session["id"]
        payment_intent = session.get("payment_intent")

        sub = db.query(Subscription).filter(
            Subscription.stripe_checkout_session_id == session_id
        ).first()

        if sub and sub.status != "paid":
            sub.status = "paid"
            sub.paid_at = datetime.utcnow()
            sub.start_date = datetime.utcnow().date()
            sub.end_date = (datetime.utcnow() + timedelta(days=30)).date()
            sub.stripe_payment_intent_id = payment_intent
            db.commit()

            items = [{"name": si.product.name, "unit_price": float(si.unit_price)} for si in sub.items]
            user = db.query(User).get(sub.user_id)
            try:
                send_confirmation_email(
                    to_email=user.email,
                    user_name=user.full_name,
                    items=items,
                    total_amount=float(sub.total_amount),
                    start_date=sub.start_date,
                    end_date=sub.end_date
                )
            except Exception:
                pass

    return {"received": True}
