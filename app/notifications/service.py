from select import select

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from auth import CurrentUser
from notifications.exceptions import NotificationNotFound
from notifications.models import Notification
from notifications.squemas import NotificationCreate, NotificationUpdate
from users.models import User


async def get_by_id(db: AsyncSession, notif_id: int) -> Notification | None:
    return await db.get(Notification, notif_id)


async def get_notifs(db: AsyncSession, user: CurrentUser):
    # TODO: add pagination
    result = await db.execute(select(Notification).where(Notification.user_id == user.id))
    return result.all()

async def create(db: AsyncSession, user: CurrentUser, data: NotificationCreate) -> Notification:
    notif = Notification(
        title=data.title,
        user_id=user.id,
        content=data.content,
        channel=data.channel,
    )
    db.add(notif)
    await db.commit()
    await db.refresh(notif)
    # TODO: send notification asynchronously
    return notif


async def update_notif(db: AsyncSession,
                       user: CurrentUser,
                       notif_id: int,
                       notif_update: NotificationUpdate):
    notif = await validate_user(db, notif_id, user)
    if notif_update.title and notif.title != notif_update.title:
        notif.title = notif_update.title
    if notif_update.content and notif.content != notif_update.content:
        notif.content = notif_update.content
    if notif_update.channel and notif.channel != notif_update.channel:
        notif.channel = notif_update.channel
    await db.commit()
    await db.refresh(notif)
    return notif


async def delete_notif(db: AsyncSession, user: CurrentUser, notif_id: int):
    notif = await validate_user(db, notif_id, user)
    await db.delete(notif)
    await db.commit()


async def validate_user(db: AsyncSession, notif_id: int, user: User) -> Notification | None:
    notif = await get_by_id(db, notif_id)
    if not notif:
        raise NotificationNotFound()
    if notif.user_id != user.id:
        raise HTTPException(
            status.HTTP_403_FORBIDDEN,
            "You can't delete this notification"
        )
    return notif
