import logging
from datetime import datetime, UTC
from select import select

from fastapi import HTTPException, status, BackgroundTasks
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from config.auth import CurrentUser
from config.db import AsyncSessionLocal
from notifications.exceptions import NotificationNotFound
from notifications.models import Channel, Status
from notifications.models import Notification
from notifications.squemas import NotificationCreate, NotificationUpdate
from senders import send_notification
from squemas import EmailPayloadUpdate, SMSPayloadUpdate, PushPayloadUpdate
from users.models import User

log = logging.getLogger(__name__)


async def get_by_id(db: AsyncSession, notif_id: int) -> Notification | None:
    return await db.get(Notification, notif_id)


async def get_notifs(db: AsyncSession, user: CurrentUser):
    # TODO: add pagination
    result = await db.scalars(select(Notification).where(Notification.user_id == user.id))
    return result.all()


async def create(db: AsyncSession, user: CurrentUser, data: NotificationCreate, tasks: BackgroundTasks) -> Notification:
    notif = Notification(
        user_id=user.id,
        recipient=data.recipient,
        channel=Channel(data.channel),
        payload=data.payload.model_dump(mode="json"),
    )
    db.add(notif)
    await db.commit()
    await db.refresh(notif)
    # TODO: send notification asynchronously
    tasks.add_task(send_notification_task, notif.id)
    return notif


async def update_notif(db: AsyncSession,
                       user: CurrentUser,
                       notif_id: int,
                       notif_update: NotificationUpdate):
    notif = await validate_user(db, notif_id, user)
    if notif.status != Status.PENDING:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Only pending notifications can be updated")
    if notif.channel != notif_update.channel:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Notification channel can't be updated")

    if notif_update.recipient and notif.recipient != notif_update.recipient:
        notif.recipient = notif_update.recipient

    if notif_update.payload:
        if isinstance(notif_update.payload, EmailPayloadUpdate):
            if notif_update.payload.subject and notif.payload["subject"] != notif_update.payload.subject:
                notif.payload["subject"] = notif_update.payload.subject
            if notif_update.payload.plain_text and notif.payload["plain_text"] != notif_update.payload.plain_text:
                notif.payload["plain_text"] = notif_update.payload.plain_text
        if isinstance(notif_update.payload, SMSPayloadUpdate):
            if notif_update.payload.text and notif.payload["text"] != notif_update.payload.text:
                notif.payload["text"] = notif_update.payload.text
        if isinstance(notif_update.payload, PushPayloadUpdate):
            if notif_update.payload.data and notif.payload["data"] != notif_update.payload.data:
                notif.payload["data"] = notif_update.payload.data
            if notif_update.payload.device_id and notif.payload["device_id"] != notif_update.payload.device_id:
                notif.payload["device_id"] = notif_update.payload.device_id
    await db.commit()
    await db.refresh(notif)
    return notif


async def delete_notif(db: AsyncSession, user: CurrentUser, notif_id: int):
    notif = await validate_user(db, notif_id, user)
    await db.delete(notif)
    await db.commit()


async def validate_user(db: AsyncSession, notif_id: int, user: User) -> Notification:
    notif = await get_by_id(db, notif_id)
    if not notif:
        raise NotificationNotFound()
    if notif.user_id != user.id:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "You can't delete this notification"
        )
    return notif


async def send_notification_task(notif_id: int):
    async with AsyncSessionLocal() as db:
        # TODO: get with lock...
        notif = await db.scalar(
            select(Notification)
            .where(Notification.id == notif_id)
            .options(
                selectinload(Notification.user)
                .selectinload(User.push_subscriptions)
            )
        )
        if not notif:
            return
        log.info("Sending notification %s via %s", notif.id, notif.channel)
        result = await send_notification(notif)
        if result.ok:
            notif.status = Status.DELIVERED
            notif.date_sent = datetime.now(UTC)
        else:
            # TODO: add retry logic
            notif.status = Status.FAILED
            notif.last_error = result.error
            log.error("Failed to send notification %s: %s", notif.id, result.error)
        await db.commit()
