from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any

import anyio
from pydantic import BaseModel
from twilio.rest import Client

from mail_utils import send_email
from notifications.models import Channel, Notification
from notifications.squemas import SMSPayload, EmailPayload, PushPayload
from settings import settings


@dataclass
class SendResult:
    ok: bool
    error: str | None


class NotificationSender(ABC):
    payload_model: type[BaseModel]

    async def deliver(self, recipient: str, payload: dict) -> SendResult:
        try:
            await self._send(recipient, self.payload_model.model_validate(payload))
            return SendResult(True, None)
        except Exception as e:
            return SendResult(False, str(e))

    @abstractmethod
    async def _send(self, recipient: str, payload: Any) -> None:
        """Sends a notification"""


class EmailSender(NotificationSender):
    payload_model = EmailPayload

    async def _send(self, recipient: str, payload: EmailPayload) -> None:
        await send_email(recipient, payload.subject, payload.plain_text)


class SMSSender(NotificationSender):
    payload_model = SMSPayload

    def __init__(self, account_sid: str, auth_token: str, from_number: str):
        self.client = Client(account_sid, auth_token)
        self.from_number = from_number

    async def _send(self, recipient: str, payload: SMSPayload) -> None:
        # The Twilio SDK is synchronous; run it in a thread to avoid blocking the event loop
        await anyio.to_thread.run_sync(
            lambda: self.client.messages.create(
                to=recipient,
                from_=self.from_number,
                body=payload.text,
            ))


class PushNotificationSender(NotificationSender):
    payload_model = PushPayload

    async def _send(self, recipient: str, payload: PushPayload) -> None:
        # TODO: do something
        pass


SENDERS: dict[Channel, NotificationSender] = {
    Channel.EMAIL: EmailSender(),
    Channel.SMS: SMSSender(
        account_sid=settings.twilio_account_sid,
        auth_token=settings.twilio_auth_token.get_secret_value(),
        from_number=settings.twilio_from_number,
    ),
    Channel.PUSH_NOTIF: PushNotificationSender(),
}


async def deliver_notification(notif: Notification) -> SendResult:
    return await SENDERS[notif.channel].deliver(notif.recipient, notif.payload)
