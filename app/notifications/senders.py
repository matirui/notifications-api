import json
from abc import ABC, abstractmethod
from dataclasses import dataclass

import anyio
from pywebpush import webpush_async
from twilio.rest import Client

from config.settings import settings
from mail_utils import send_email
from notifications.models import Channel, Notification
from notifications.squemas import EmailPayload, PushPayload, SMSPayload


@dataclass
class SendResult:
    ok: bool
    error: str | None


class NotificationSender(ABC):

    @abstractmethod
    async def send(self, notif: Notification) -> SendResult:
        """Sends a notification"""


class EmailSender(NotificationSender):
    async def send(self, notif: Notification) -> SendResult:
        try:
            payload = EmailPayload.model_validate(notif.payload)
            await send_email(notif.recipient, payload.subject, payload.plain_text)
            return SendResult(True, None)
        except Exception as e:
            return SendResult(False, str(e))


class SMSSender(NotificationSender):
    def __init__(self, account_sid: str, auth_token: str, from_number: str):
        self.client = Client(account_sid, auth_token)
        self.from_number = from_number

    async def send(self, notif: Notification) -> SendResult:
        try:
            payload = SMSPayload.model_validate(notif.payload)
            # The Twilio SDK is synchronous; run it in a thread to avoid blocking the event loop
            await anyio.to_thread.run_sync(
                lambda: self.client.messages.create(
                    to=notif.recipient,
                    from_=self.from_number,
                    body=payload.text,
                ))
            return SendResult(True, None)
        except Exception as e:
            return SendResult(False, str(e))


class PushNotificationSender(NotificationSender):

    def __init__(self, private_key: str, subject: str):
        self.private_key = private_key
        self.subject = subject

    async def send(self, notif: Notification) -> SendResult:
        errors = []
        try:
            payload = PushPayload.model_validate(notif.payload)
        except Exception as e:
            return SendResult(False, str(e))
        for sub in notif.user.push_subscriptions:
            try:
                await webpush_async(
                    subscription_info=sub.data,
                    data=json.dumps({
                        "title": payload.title,
                        "body": payload.body,
                        "url": payload.url,
                    }),
                    vapid_private_key=self.private_key,
                    vapid_claims={"sub": self.subject},
                )
            except Exception as e:
                errors.append(str(e))
        return SendResult(len(errors) == 0, ";".join(errors))


SENDERS: dict[Channel, NotificationSender] = {
    Channel.EMAIL: EmailSender(),
    Channel.SMS: SMSSender(
        account_sid=settings.twilio_account_sid,
        auth_token=settings.twilio_auth_token.get_secret_value(),
        from_number=settings.twilio_from_number,
    ),
    Channel.PUSH_NOTIF: PushNotificationSender(
        private_key=settings.vapid_private_key.get_secret_value(),
        subject=settings.push_notif_subject,
    ),
}


async def send_notification(notif: Notification) -> SendResult:
    return await SENDERS[notif.channel].send(notif)
