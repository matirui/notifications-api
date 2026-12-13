from email.message import EmailMessage

import aiosmtplib

from config.settings import settings


async def send_email(
        to_mail: str,
        subject: str,
        plain_text: str,
        html_content: str | None = None,
):
    message = EmailMessage()
    message["From"] = settings.mail_from
    message["To"] = to_mail
    message["Subject"] = subject

    message.set_content(plain_text)

    if html_content:
        message.add_alternative(html_content, type="html")

    await aiosmtplib.send(
        message,
        hostname=settings.mail_server,
        port=settings.mail_port,
        username=settings.mail_username,
        password=settings.mail_password.get_secret_value() or None,
        start_tls=settings.mail_use_tls,
    )


async def send_forgot_password_email(
        to_mail: str,
        username: str,
        token: str,
):
    await send_email(
        to_mail,
        "THC - Forgot password request",
        f"""
        Hello {username}!
        Click in the following link to reset your password:
        
        {settings.frontend_url}/reset-password?token={token}
        
        Have a good day!
        """
    )
