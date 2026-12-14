from datetime import datetime, UTC
from enum import StrEnum

from sqlalchemy import Enum as SAEnum, JSON
from sqlalchemy import Integer, String, ForeignKey, DateTime
from sqlalchemy.orm import Mapped, mapped_column, relationship

from config.db import Base


class Channel(StrEnum):
    EMAIL = "email"
    SMS = "sms"
    PUSH_NOTIF = "push"


class Status(StrEnum):
    PENDING = "pending"
    DELIVERED = "delivered"
    FAILED = "failed"


class Notification(Base):
    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    recipient: Mapped[str | None] = mapped_column(String(120))
    channel: Mapped[Channel] = mapped_column(
        SAEnum(Channel, native_enum=False, length=20),
        nullable=False
    )
    status: Mapped[Status] = mapped_column(
        SAEnum(Status, native_enum=False, length=20),
        nullable=False,
        default=Status.PENDING,
        index=True,
    )
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
        index=True,
    )
    user: Mapped["User"] = relationship()
    date_created: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
    )
    date_sent: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True)
    )
    last_error: Mapped[str | None] = mapped_column(String(100))
    payload: Mapped[dict] = mapped_column(JSON)

class PushSubscription(Base):
    __tablename__ = "push_subscriptions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    user_id: Mapped[int] = mapped_column(
        ForeignKey("users.id"),
        nullable=False,
        index=True
    )
    data: Mapped[dict] = mapped_column(JSON)
    date_created: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
    )
    user: Mapped[User] = relationship(back_populates="push_subscriptions")
