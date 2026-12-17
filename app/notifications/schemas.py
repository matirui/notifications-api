from datetime import datetime
from typing import Annotated, ClassVar, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    EmailStr,
    Field,
    ValidationInfo,
    field_validator,
)
from pydantic_extra_types.phone_numbers import PhoneNumber, PhoneNumberValidator

from notifications.models import Channel, Status

PhoneNumberAR = Annotated[
    str | PhoneNumber,
    PhoneNumberValidator(
        default_region="AR",
        supported_regions=["AR"],
        number_format="E164",
    ),
]


class EmailPayload(BaseModel):
    subject: str
    plain_text: str
    template_id: str | None = None


class SMSPayload(BaseModel):
    text: str = Field(max_length=160)


class PushPayload(BaseModel):
    title: str
    body: str
    url: str | None = None


class EmailNotification(BaseModel):
    recipient: EmailStr
    channel: Literal["email"]
    payload: EmailPayload


class SMSNotification(BaseModel):
    recipient: PhoneNumberAR
    channel: Literal["sms"]
    payload: SMSPayload


class PushNotification(BaseModel):
    # Push goes to every subscription of the logged-in user: there is no recipient
    recipient: None = None
    channel: Literal["push"]
    payload: PushPayload


NotificationCreate = Annotated[
    EmailNotification | SMSNotification | PushNotification,
    Field(discriminator="channel"),
]


class PayloadUpdate(BaseModel):
    nullable_fields: ClassVar[frozenset[str]] = frozenset()

    @field_validator("*")
    @classmethod
    def not_null(cls, v, info: ValidationInfo):
        if v is None and info.field_name not in cls.nullable_fields:
            raise ValueError("cannot be null")
        return v


class EmailPayloadUpdate(PayloadUpdate):
    nullable_fields = frozenset({"template_id"})
    subject: str | None = None
    plain_text: str | None = None
    template_id: str | None = None


class SMSPayloadUpdate(PayloadUpdate):
    text: str | None = Field(None, max_length=160)


class PushPayloadUpdate(PayloadUpdate):
    nullable_fields = frozenset({"url"})
    title: str | None = None
    body: str | None = None
    url: str | None = None


class EmailNotificationUpdate(BaseModel):
    recipient: EmailStr | None = None
    channel: Literal["email"]
    payload: EmailPayloadUpdate | None = None


class SMSNotificationUpdate(BaseModel):
    recipient: PhoneNumberAR | None = None
    channel: Literal["sms"]
    payload: SMSPayloadUpdate | None = None


class PushNotificationUpdate(BaseModel):
    recipient: None = None
    channel: Literal["push"]
    payload: PushPayloadUpdate | None = None


NotificationUpdate = Annotated[
    EmailNotificationUpdate | SMSNotificationUpdate | PushNotificationUpdate,
    Field(discriminator="channel"),
]


class NotificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    channel: Channel
    recipient: str | None
    status: Status
    date_created: datetime
    date_sent: datetime | None
    last_error: str | None
    payload: dict
