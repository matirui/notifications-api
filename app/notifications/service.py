import logging
from datetime import UTC, datetime

from fastapi import BackgroundTasks, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from config.auth import CurrentUser
from config.db import AsyncSessionLocal
from notifications.exceptions import NotificationNotFound
from notifications.models import Channel, Notification, Status
from notifications.schemas import NotificationCreate, NotificationUpdate
from notifications.senders import SendResult, send_notification
from users.models import User

log = logging.getLogger(__name__)


async def get_by_id(db: AsyncSession, notif_id: int) -> Notification | None:
    return await db.get(Notification, notif_id)


async def get_notifs(db: AsyncSession, user: CurrentUser):
    # TODO: add pagination
    result = await db.scalars(
        select(Notification).where(Notification.user_id == user.id)
    )
    return result.all()


async def create(
    db: AsyncSession,
    user: CurrentUser,
    data: NotificationCreate,
    tasks: BackgroundTasks,
) -> Notification:
    notif = Notification(
        user_id=user.id,
        recipient=data.recipient,
        channel=Channel(data.channel),
        payload=data.payload.model_dump(mode="json"),
    )
    db.add(notif)
    await db.commit()
    await db.refresh(notif)
    tasks.add_task(send_notification_task, notif.id)
    return notif


async def update_notif(
    db: AsyncSession, user: CurrentUser, notif_id: int, notif_update: NotificationUpdate
):
    notif = await validate_user(db, notif_id, user)
    if notif.status not in (Status.PENDING, Status.FAILED):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only pending or failed notifications can be updated",
        )
    if notif.channel != notif_update.channel:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Notification channel can't be updated",
        )

    if notif_update.recipient and notif.recipient != notif_update.recipient:
        notif.recipient = notif_update.recipient

    if notif_update.payload:
        notif.payload = notif.payload | notif_update.payload.model_dump(
            mode="json", exclude_unset=True
        )
    await db.commit()
    await db.refresh(notif)
    return notif


async def delete_notif(db: AsyncSession, user: CurrentUser, notif_id: int):
    notif = await validate_user(db, notif_id, user)
    await db.delete(notif)
    await db.commit()


async def validate_user(db: AsyncSession, notif_id: int, user: User) -> Notification:
    notif = await get_by_id(db, notif_id)
    # Someone else's notification answers the same as a missing one: don't leak which ids exist
    if not notif or notif.user_id != user.id:
        raise NotificationNotFound()
    return notif


async def send_notification_task(notif_id: int):
    async with AsyncSessionLocal() as db:
        # TODO: get with lock...
        notif = await db.scalar(
            select(Notification)
            .where(Notification.id == notif_id)
            .options(
                selectinload(Notification.user).selectinload(User.push_subscriptions)
            )
        )
        if not notif:
            return
        log.info("Sending notification %s via %s", notif.id, notif.channel)
        try:
            result = await send_notification(notif)
        # Task boundary: any failure marks the notification as failed
        except Exception as e:
            log.exception("Failed to send notification %s", notif.id)
            result = SendResult(False, str(e))
        if result.ok:
            notif.status = Status.DELIVERED
            notif.date_sent = datetime.now(UTC)
        else:
            # TODO: add retry logic
            notif.status = Status.FAILED
            notif.last_error = result.error
            log.error("Failed to send notification %s: %s", notif.id, result.error)
        await db.commit()


async def retry_notification(
    db: AsyncSession, current_user: CurrentUser, notif_id: int, tasks: BackgroundTasks
):
    notif = await validate_user(db, notif_id, current_user)
    if notif.status != Status.FAILED:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Only failed notifications can be retried",
        )
    notif.status = Status.PENDING
    notif.last_error = None
    await db.commit()
    await db.refresh(notif)
    tasks.add_task(send_notification_task, notif_id)
    return notif
