from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field, ConfigDict

from users.schemas import UserPublic


class NotificationBase(BaseModel):
    title: str = Field(max_length=120)
    content: str
    channel: Channel

class NotificationCreate(NotificationBase):
    pass

class NotificationUpdate(NotificationBase):
    pass

class NotificationResponse(NotificationBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    user: UserPublic
    date_created: datetime
    date_sent: datetime | None
    error: str | None


class Channel(StrEnum):
    EMAIL = "email"
    SMS = "sms"
    PUSH_NOTIF = "push"