import pytest
from httpx import AsyncClient

from notifications.models import Channel, Notification, Status
from notifications.senders import SendResult
from tests.conftest import (
    auth_bearer,
    create_test_user,
    get_auth_header_from_new_user,
    login_user,
)

pytestmark = pytest.mark.anyio

URL = "/api/v1/notifications"
EMAIL = {
    "recipient": "someone@example.com",
    "channel": "email",
    "payload": {"subject": "Hi", "plain_text": "Hello"},
}
SMS = {"recipient": "+5491122334455", "channel": "sms", "payload": {"text": "hi"}}
PUSH = {"channel": "push", "payload": {"title": "T", "body": "B"}}


async def create_notification(client: AsyncClient, body: dict, headers: dict) -> dict:
    response = await client.post(URL, json=body, headers=headers)
    assert response.status_code == 201, (
        f"Failed to create notification: {response.text}"
    )
    return response.json()


async def test_get_notifications_from_current_user_only(client: AsyncClient, headers):
    await create_notification(client, EMAIL, headers)
    await create_notification(client, EMAIL, headers)

    response = await client.get(URL, headers=headers)
    assert response.status_code == 200, f"Failed to get notifications: {response.text}"
    notifs = response.json()

    assert len(notifs) == 2, "I should return the 2 notifications created previously"

    headers = await other_user_header(client)

    response = await client.get(URL, headers=headers)
    assert response.status_code == 200, f"Failed to get notifications: {response.text}"
    notifs = response.json()

    assert len(notifs) == 0, "The other user should not have notifications"


async def other_user_header(client: AsyncClient) -> dict[str, str]:
    await create_test_user(client, "other", "other@example.com", "otherpassword")
    return auth_bearer(await login_user(client, "other@example.com", "otherpassword"))


async def get_notif(sessionmaker, notif_id: int) -> Notification:
    # Fresh session: the request's session caches the object as it was before the send
    async with sessionmaker() as session:
        return await session.get(Notification, notif_id)


# --- Isolation between users ---


async def test_other_user_cannot_update_notification(client: AsyncClient):
    owner = await get_auth_header_from_new_user(client)
    notif = (await client.post(URL, json=EMAIL, headers=owner)).json()
    intruder = await other_user_header(client)

    response = await client.patch(
        f"{URL}/{notif['id']}",
        json={"channel": "email", "payload": {"subject": "Hacked"}},
        headers=intruder,
    )

    assert response.status_code == 404, response.text


async def test_other_user_cannot_delete_notification(client: AsyncClient):
    owner = await get_auth_header_from_new_user(client)
    notif = (await client.post(URL, json=EMAIL, headers=owner)).json()
    intruder = await other_user_header(client)

    response = await client.delete(f"{URL}/{notif['id']}", headers=intruder)

    assert response.status_code == 404, response.text
    owner_notifs = (await client.get(URL, headers=owner)).json()
    assert len(owner_notifs) == 1, "The notification must still exist"


async def test_owner_can_delete_notification(client: AsyncClient):
    owner = await get_auth_header_from_new_user(client)
    notif = (await client.post(URL, json=EMAIL, headers=owner)).json()

    response = await client.delete(f"{URL}/{notif['id']}", headers=owner)

    assert response.status_code == 204, response.text


async def test_notifications_require_auth(client: AsyncClient):
    response = await client.get(URL)

    assert response.status_code == 401, response.text


# --- Channel validation ---


@pytest.mark.parametrize(
    "body",
    [
        pytest.param(
            {**SMS, "payload": {"text": "a" * 161}},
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
async def test_invalid_notification_is_rejected(
    client: AsyncClient, headers, body: dict
):
    response = await client.post(URL, json=body, headers=headers)

    assert response.status_code == 422, response.text


async def test_sms_with_exactly_160_chars_is_accepted(client: AsyncClient, headers):
    body = {**SMS, "payload": {"text": "a" * 160}}

    response = await client.post(URL, json=body, headers=headers)

    assert response.status_code == 201, response.text


# --- Sending (background task) ---


async def test_successful_send_marks_delivered(
    client: AsyncClient, headers, fake_senders, test_sessionmaker
):
    notif = (await client.post(URL, json=EMAIL, headers=headers)).json()

    saved = await get_notif(test_sessionmaker, notif["id"])
    assert saved.status == Status.DELIVERED
    assert saved.date_sent is not None
    assert len(fake_senders[Channel.EMAIL].sent) == 1


async def test_failed_send_marks_failed(
    client: AsyncClient, headers, fake_senders, test_sessionmaker
):
    fake_senders[Channel.EMAIL].result = SendResult(False, "mailbox full")
    notif = (await client.post(URL, json=EMAIL, headers=headers)).json()

    saved = await get_notif(test_sessionmaker, notif["id"])
    assert saved.status == Status.FAILED
    assert saved.last_error == "mailbox full"


async def test_sender_exception_marks_failed(
    client: AsyncClient, headers, fake_senders, test_sessionmaker
):
    fake_senders[Channel.EMAIL].error = ConnectionError("SMTP down")
    notif = (await client.post(URL, json=EMAIL, headers=headers)).json()

    saved = await get_notif(test_sessionmaker, notif["id"])
    assert saved.status == Status.FAILED
    assert saved.last_error == "SMTP down"


# --- Open/Closed: dispatch goes through the SENDERS map ---


@pytest.mark.parametrize(
    ("channel", "body"),
    [
        (Channel.EMAIL, EMAIL),
        (
            Channel.SMS,
            SMS,
        ),
        (
            Channel.PUSH_NOTIF,
            PUSH,
        ),
    ],
)
async def test_each_channel_is_sent_by_its_own_sender(
    client: AsyncClient, headers, fake_senders, channel: Channel, body: dict
):
    await client.post(URL, json=body, headers=headers)

    assert [c for c, s in fake_senders.items() if s.sent] == [channel]


async def test_retry_send_notification(
    client: AsyncClient, headers, fake_senders, test_sessionmaker
):
    fake_senders[Channel.EMAIL].result = SendResult(False, "recipient required")
    notif = (await client.post(URL, json=EMAIL, headers=headers)).json()

    saved = await get_notif(test_sessionmaker, notif["id"])
    assert saved.status == Status.FAILED
    assert saved.last_error == "recipient required"

    fake_senders[Channel.EMAIL].result = SendResult(True, None)
    res = await client.post(f"{URL}/{notif['id']}/retry", headers=headers)

    assert res.status_code == 202, f"Notification couldn't be retried: {res.text}"
    saved = await get_notif(test_sessionmaker, notif["id"])
    assert saved.status == Status.DELIVERED
    assert saved.last_error is None


# --- Update (PATCH) ---


async def create_failed_email(client: AsyncClient, fake_senders) -> tuple[dict, dict]:
    fake_senders[Channel.EMAIL].result = SendResult(False, "mailbox not found")
    headers = await get_auth_header_from_new_user(client)
    response = await client.post(URL, json=EMAIL, headers=headers)
    assert response.status_code == 201, response.text
    return response.json(), headers


async def test_patch_failed_notification(
    client: AsyncClient, fake_senders, test_sessionmaker
):
    notif, headers = await create_failed_email(client, fake_senders)

    response = await client.patch(
        f"{URL}/{notif['id']}",
        json={
            "channel": "email",
            "recipient": "fixed@example.com",
            "payload": {"subject": "New subject"},
        },
        headers=headers,
    )

    assert response.status_code == 200, response.text
    saved = await get_notif(test_sessionmaker, notif["id"])
    assert saved.recipient == "fixed@example.com"
    assert saved.payload["subject"] == "New subject"
    assert saved.payload["plain_text"] == EMAIL["payload"]["plain_text"]
    assert saved.status == Status.FAILED, "Editing must not resend: that's /retry"


async def test_patch_null_on_required_field_is_rejected(
    client: AsyncClient, fake_senders
):
    notif, headers = await create_failed_email(client, fake_senders)

    response = await client.patch(
        f"{URL}/{notif['id']}",
        json={"channel": "email", "payload": {"subject": None}},
        headers=headers,
    )

    assert response.status_code == 422, response.text


async def test_patch_null_clears_nullable_field(
    client: AsyncClient, headers, fake_senders, test_sessionmaker
):
    fake_senders[Channel.EMAIL].result = SendResult(False, "mailbox not found")
    body = {**EMAIL, "payload": {**EMAIL["payload"], "template_id": "welcome"}}
    notif = await create_notification(client, body, headers)

    response = await client.patch(
        f"{URL}/{notif['id']}",
        json={"channel": "email", "payload": {"template_id": None}},
        headers=headers,
    )

    assert response.status_code == 200, response.text
    saved = await get_notif(test_sessionmaker, notif["id"])
    assert saved.payload["template_id"] is None
    assert saved.payload["subject"] == EMAIL["payload"]["subject"]


async def test_patch_delivered_notification_is_rejected(client: AsyncClient, headers):
    notif = (await client.post(URL, json=EMAIL, headers=headers)).json()

    response = await client.patch(
        f"{URL}/{notif['id']}",
        json={"channel": "email", "payload": {"subject": "Too late"}},
        headers=headers,
    )

    assert response.status_code == 400, response.text
