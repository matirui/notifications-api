from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, status
from fastapi.params import Depends
from sqlalchemy.ext.asyncio import AsyncSession

from config.auth import CurrentUser
from config.db import get_db
from config.settings import settings
from notifications import service
from notifications.models import PushSubscription
from notifications.schemas import (
    NotificationCreate,
    NotificationResponse,
    NotificationUpdate,
)

router = APIRouter(prefix="/api/v1/notifications", tags=["notifications"])


@router.get("", response_model=list[NotificationResponse])
async def get_notifs(
    current_user: CurrentUser, db: Annotated[AsyncSession, Depends(get_db)]
):
    return await service.get_notifs(db, current_user)


@router.post(
    "", response_model=NotificationResponse, status_code=status.HTTP_201_CREATED
)
async def create_notif(
    current_user: CurrentUser,
    notif: NotificationCreate,
    db: Annotated[AsyncSession, Depends(get_db)],
    tasks: BackgroundTasks,
):
    return await service.create(db, current_user, notif, tasks)


@router.patch("/{notif_id}", response_model=NotificationResponse)
async def edit_notif(
    notif_id: int,
    notif_update: NotificationUpdate,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    return await service.update_notif(db, current_user, notif_id, notif_update)


@router.delete("/{notif_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_notification(
    notif_id: int,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    await service.delete_notif(db, current_user, notif_id)


@router.post(
    "/{notif_id}/retry",
    status_code=status.HTTP_202_ACCEPTED,
    response_model=NotificationResponse,
)
async def retry_notification(
    notif_id: int,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
    tasks: BackgroundTasks,
):
    return await service.retry_notification(db, current_user, notif_id, tasks)


@router.get("/vapid-public-key")
async def get_vapid_public_key(current_user: CurrentUser):
    return {"key": settings.vapid_public_key}


@router.post("/subscribe-to-push", status_code=status.HTTP_201_CREATED)
async def subscribe_to_push(
    data: dict,
    current_user: CurrentUser,
    db: Annotated[AsyncSession, Depends(get_db)],
):
    sub = PushSubscription(
        user_id=current_user.id,
        data=data,
    )
    db.add(sub)
    await db.commit()
