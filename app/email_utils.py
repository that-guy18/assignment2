import smtplib
from email.mime.text import MIMEText
from datetime import date
from app.config import SMTP_HOST, SMTP_PORT, SMTP_USERNAME, SMTP_PASSWORD, EMAIL_FROM

def send_confirmation_email(to_email: str, user_name: str, items: list[dict], total_amount: float,
                            start_date: date, end_date: date | None):
    product_lines = "\n".join([f"- {i['name']}: ₹{i['unit_price']:.2f}/month" for i in items])
    body = (
        f"Hi {user_name},\n\n"
        "Your subscription is confirmed!\n\n"
        "Subscribed products:\n"
        f"{product_lines}\n\n"
        f"Total paid: ₹{total_amount:.2f}\n"
        f"Subscription start date: {start_date.isoformat()}\n"
        f"Subscription end date: {end_date.isoformat() if end_date else 'N/A'}\n\n"
        "Thank you!"
    )
    msg = MIMEText(body)
    msg["Subject"] = "Subscription Confirmation"
    msg["From"] = EMAIL_FROM
    msg["To"] = to_email

    with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
        server.starttls()
        server.login(SMTP_USERNAME, SMTP_PASSWORD)
        server.sendmail(EMAIL_FROM, [to_email], msg.as_string())
