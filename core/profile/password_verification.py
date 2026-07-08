import os
import random
import smtplib
from email.message import EmailMessage
from dotenv import load_dotenv

load_dotenv()


def generate_password(length: int = 6) -> str:
    return "".join(str(random.randint(0, 9)) for _ in range(length))


def send_password_email(to_email: str, password: str) -> bool:
    smtp_host = "smtp.gmail.com"
    smtp_port = "465"
    smtp_user = os.getenv("SMTP_USER")
    smtp_password = os.getenv("SMTP_PASSWORD")

    if not smtp_user or not smtp_password:
        print(f"[password] Email not configured. password for {to_email}: {password}")
        return False

    msg = EmailMessage()
    msg["Subject"] = "Your new password for MCQ Learning"
    msg["From"] = smtp_user
    msg["To"] = to_email
    msg.set_content(f"Your password has been reset, It is now: {password}")

    try:
        with smtplib.SMTP_SSL(smtp_host, smtp_port) as smtp:
            smtp.login(smtp_user, smtp_password)
            smtp.send_message(msg)
        return True
    except Exception as exc:
        print(f"[password] Failed to send email: {exc}")
        return False