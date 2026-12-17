from collections.abc import AsyncGenerator

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import NullPool, make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from config.db import Base, get_db
from config.settings import settings
from main import app
from notifications.models import Channel, Notification
from notifications.senders import NotificationSender, SendResult

pytest_plugins = ["anyio"]


class FakeSender(NotificationSender):
    """Records what it would send instead of hitting SMTP, Twilio or webpush"""

    def __init__(self):
        self.sent: list[Notification] = []
        self.result = SendResult(True, None)
        self.error: Exception | None = None

    async def send(self, notif: Notification) -> SendResult:
        self.sent.append(notif)
        if self.error:
            raise self.error
        return self.result


@pytest.fixture(autouse=True)
def fake_senders(monkeypatch) -> dict[Channel, FakeSender]:
    fakes = {channel: FakeSender() for channel in Channel}
    monkeypatch.setattr("notifications.senders.SENDERS", fakes)
    return fakes


@pytest.fixture(scope="session")
def anyio_backend():
    return "asyncio"


@pytest.fixture(scope="session")
def test_engine():
    return create_async_engine(
        make_url(settings.db_url.get_secret_value()).set(database="thc_test"),
        poolclass=NullPool,
    )


@pytest.fixture(scope="session")
async def setup_database(test_engine):
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await test_engine.dispose()


@pytest.fixture
async def test_sessionmaker(test_engine, setup_database):
    conn = await test_engine.connect()
    tx = await conn.begin()
    test_async_session = async_sessionmaker(
        bind=conn,
        class_=AsyncSession,
        expire_on_commit=False,
        # when calling .commit(), instead of saving to the db, SA intercepts this and creates a savepoint
        # so we can rollback everything at the end
        join_transaction_mode="create_savepoint",
    )
    yield test_async_session
    await tx.rollback()
    await conn.close()


@pytest.fixture
async def db_session(test_sessionmaker) -> AsyncGenerator[AsyncSession]:
    async with test_sessionmaker() as session:
        try:
            yield session
        finally:
            await session.close()


@pytest.fixture
async def task_monkeypatch(monkeypatch, test_sessionmaker):
    # this is for the session opened in the background task send_notification_task
    monkeypatch.setattr("notifications.service.AsyncSessionLocal", test_sessionmaker)


@pytest.fixture
async def client(
    db_session: AsyncSession, task_monkeypatch
) -> AsyncGenerator[AsyncClient]:
    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db

    async with AsyncClient(
        transport=ASGITransport(app=app),
        base_url="http://test",
    ) as ac:
        yield ac

    app.dependency_overrides.clear()


async def create_test_user(
    client: AsyncClient,
    username: str = "test",
    email: str = "test@example.com",
    password: str = "testuser",
) -> dict:
    response = await client.post(
        "/api/v1/users",
        json={
            "username": username,
            "email": email,
            "password": password,
        },
    )
    assert response.status_code == 201, f"Failed to create user: {response.text}"
    return response.json()


async def login_user(
    client: AsyncClient, email: str = "test@example.com", password: str = "testuser"
):
    response = await client.post(
        "/api/v1/users/token",
        data={
            "username": email,
            "password": password,
        },
    )
    assert response.status_code == 200, f"Failed to login: {response.text}"
    return response.json()["access_token"]


def auth_bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def get_auth_header_from_new_user(client: AsyncClient):
    await create_test_user(
        client,
    )
    return auth_bearer(await login_user(client))


@pytest.fixture
async def headers(client: AsyncClient) -> dict[str, str]:
    """Auth header of a freshly registered user"""
    return await get_auth_header_from_new_user(client)
