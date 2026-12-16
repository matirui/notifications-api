import pytest
from httpx import AsyncClient

from notifications.models import Channel, Notification, Status
from notifications.schemas import EmailNotification, EmailPayload, NotificationCreate
from notifications.senders import SendResult
from tests.conftest import (
    auth_bearer,
    create_test_user,
    get_auth_header_from_new_user,
    login_user,
)


async def create_notification(
    client: AsyncClient, notif: NotificationCreate, headers: dict
):
    response = await client.post(
        "/api/v1/notifications", json=notif.model_dump(mode="json"), headers=headers
    )
    assert response.status_code == 201, (
        f"Failed to create notification: {response.text}"
    )
    return response.json()


@pytest.mark.anyio
async def test_get_notifications_from_current_user_only(client: AsyncClient):
    header = await get_auth_header_from_new_user(client)
    await create_notification(
        client,
        EmailNotification(
            recipient="test@example.com",
            channel="email",
            payload=EmailPayload(
                subject="This is a Test",
                plain_text="Hello, this is a test",
            ),
        ),
        headers=header,
    )
    await create_notification(
        client,
        EmailNotification(
            recipient="test@example.com",
            channel="email",
            payload=EmailPayload(
                subject="Hello Again",
                plain_text="Hello, this is a second test",
            ),
        ),
        headers=header,
    )

    response = await client.get("/api/v1/notifications", headers=header)
    assert response.status_code == 200, f"Failed to get notifications: {response.text}"
    notifs = response.json()

    assert len(notifs) == 2, "I should return the 2 notifications created previously"

    pw = "password2"
    other_user = await create_test_user(client, "test2", "test2@example.com", pw)
    other_token = await login_user(client, other_user["email"], pw)
    header = auth_bearer(other_token)

    response = await client.get("/api/v1/notifications", headers=header)
    assert response.status_code == 200, f"Failed to get notifications: {response.text}"
    notifs = response.json()

    assert len(notifs) == 0, "The other user should not have notifications"


EMAIL = {
    "recipient": "someone@example.com",
    "channel": "email",
    "payload": {"subject": "Hi", "plain_text": "Hello"},
}


async def other_user_header(client: AsyncClient) -> dict[str, str]:
    await create_test_user(client, "other", "other@example.com", "otherpassword")
    return auth_bearer(await login_user(client, "other@example.com", "otherpassword"))


async def get_notif(sessionmaker, notif_id: int) -> Notification:
    # Fresh session: the request's session caches the object as it was before the send
    async with sessionmaker() as session:
        return await session.get(Notification, notif_id)


# --- Isolation between users ---


@pytest.mark.anyio
async def test_other_user_cannot_update_notification(client: AsyncClient):
    owner = await get_auth_header_from_new_user(client)
    notif = (
        await client.post("/api/v1/notifications", json=EMAIL, headers=owner)
    ).json()
    intruder = await other_user_header(client)

    response = await client.patch(
        f"/api/v1/notifications/{notif['id']}",
        json={"channel": "email", "payload": {"subject": "Hacked"}},
        headers=intruder,
    )

    assert response.status_code == 404, response.text


@pytest.mark.anyio
async def test_other_user_cannot_delete_notification(client: AsyncClient):
    owner = await get_auth_header_from_new_user(client)
    notif = (
        await client.post("/api/v1/notifications", json=EMAIL, headers=owner)
    ).json()
    intruder = await other_user_header(client)

    response = await client.delete(
        f"/api/v1/notifications/{notif['id']}", headers=intruder
    )

    assert response.status_code == 404, response.text
    owner_notifs = (await client.get("/api/v1/notifications", headers=owner)).json()
    assert len(owner_notifs) == 1, "The notification must still exist"


@pytest.mark.anyio
async def test_owner_can_delete_notification(client: AsyncClient):
    owner = await get_auth_header_from_new_user(client)
    notif = (
        await client.post("/api/v1/notifications", json=EMAIL, headers=owner)
    ).json()

    response = await client.delete(
        f"/api/v1/notifications/{notif['id']}", headers=owner
    )

    assert response.status_code == 204, response.text


@pytest.mark.anyio
async def test_notifications_require_auth(client: AsyncClient):
    response = await client.get("/api/v1/notifications")

    assert response.status_code == 401, response.text


# --- Channel validation ---


@pytest.mark.anyio
@pytest.mark.parametrize(
    "body",
    [
        pytest.param(
            {
                "recipient": "+5491122334455",
                "channel": "sms",
                "payload": {"text": "a" * 161},
            },
            id="sms-over-160-chars",
        ),
        pytest.param(
            {"recipient": "12345", "channel": "sms", "payload": {"text": "hi"}},
            id="sms-invalid-phone",
        ),
        pytest.param(
            {**EMAIL, "recipient": "not-an-email"}, id="email-invalid-recipient"
        ),
        pytest.param(
            {"channel": "email", "payload": {"subject": "Hi"}},
            id="email-missing-fields",
        ),
        pytest.param(
            {"channel": "push", "payload": {"body": "hi"}}, id="push-missing-title"
        ),
        pytest.param({**EMAIL, "channel": "fax"}, id="unknown-channel"),
    ],
)
async def test_invalid_notification_is_rejected(client: AsyncClient, body: dict):
    headers = await get_auth_header_from_new_user(client)

    response = await client.post("/api/v1/notifications", json=body, headers=headers)

    assert response.status_code == 422, response.text


@pytest.mark.anyio
async def test_sms_with_exactly_160_chars_is_accepted(client: AsyncClient):
    headers = await get_auth_header_from_new_user(client)
    body = {
        "recipient": "+5491122334455",
        "channel": "sms",
        "payload": {"text": "a" * 160},
    }

    response = await client.post("/api/v1/notifications", json=body, headers=headers)

    assert response.status_code == 201, response.text


# --- Sending (background task) ---


@pytest.mark.anyio
async def test_successful_send_marks_delivered(
    client: AsyncClient, fake_senders, test_sessionmaker
):
    headers = await get_auth_header_from_new_user(client)

    notif = (
        await client.post("/api/v1/notifications", json=EMAIL, headers=headers)
    ).json()

    saved = await get_notif(test_sessionmaker, notif["id"])
    assert saved.status == Status.DELIVERED
    assert saved.date_sent is not None
    assert len(fake_senders[Channel.EMAIL].sent) == 1


@pytest.mark.anyio
async def test_failed_send_marks_failed(
    client: AsyncClient, fake_senders, test_sessionmaker
):
    fake_senders[Channel.EMAIL].result = SendResult(False, "mailbox full")
    headers = await get_auth_header_from_new_user(client)

    notif = (
        await client.post("/api/v1/notifications", json=EMAIL, headers=headers)
    ).json()

    saved = await get_notif(test_sessionmaker, notif["id"])
    assert saved.status == Status.FAILED
    assert saved.last_error == "mailbox full"


@pytest.mark.anyio
async def test_sender_exception_marks_failed(
    client: AsyncClient, fake_senders, test_sessionmaker
):
    fake_senders[Channel.EMAIL].error = ConnectionError("SMTP down")
    headers = await get_auth_header_from_new_user(client)

    notif = (
        await client.post("/api/v1/notifications", json=EMAIL, headers=headers)
    ).json()

    saved = await get_notif(test_sessionmaker, notif["id"])
    assert saved.status == Status.FAILED
    assert saved.last_error == "SMTP down"


# --- Open/Closed: dispatch goes through the SENDERS map ---


@pytest.mark.anyio
@pytest.mark.parametrize(
    ("channel", "body"),
    [
        (Channel.EMAIL, EMAIL),
        (
            Channel.SMS,
            {
                "recipient": "+5491122334455",
                "channel": "sms",
                "payload": {"text": "hi"},
            },
        ),
        (
            Channel.PUSH_NOTIF,
            {"channel": "push", "payload": {"title": "T", "body": "B"}},
        ),
    ],
)
async def test_each_channel_is_sent_by_its_own_sender(
    client: AsyncClient, fake_senders, channel: Channel, body: dict
):
    headers = await get_auth_header_from_new_user(client)

    await client.post("/api/v1/notifications", json=body, headers=headers)

    assert [c for c, s in fake_senders.items() if s.sent] == [channel]
