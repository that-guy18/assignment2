import stripe
from app.config import STRIPE_API_KEY

stripe.api_key = STRIPE_API_KEY

def create_checkout_session(line_items: list[dict], success_url: str, cancel_url: str, customer_email: str):
    session = stripe.checkout.Session.create(
        mode="subscription",
        line_items=line_items,
        success_url=success_url,
        cancel_url=cancel_url,
        customer_email=customer_email
    )
    return session

def verify_webhook(payload: bytes, signature: str, secret: str):
    return stripe.Webhook.construct_event(payload=payload, sig_header=signature, secret=secret)
