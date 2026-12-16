import pytest
from httpx import AsyncClient

from tests.conftest import create_test_user


@pytest.mark.anyio
async def test_register_user_with_email_taken(client: AsyncClient):
    email = "my-email@example.com"
    await create_test_user(client=client, email=email)

    response = await client.post(
        "/api/v1/users",
        json={
            "username": "second_user",
            "email": email,
            "password": "second_user_password",
        },
    )

    assert response.status_code == 409, f"User should not be created: {response.text}"


@pytest.mark.anyio
async def test_incorrect_password_fails_login(client: AsyncClient):
    pw = "mypassword"
    user = await create_test_user(client=client, password=pw)

    response = await client.post(
        "/api/v1/users/token",
        data={
            "username": user["email"],
            "password": pw + "_something_wrong",
        },
    )

    assert response.status_code == 401, (
        f"User should not be able to login: {response.text}"
    )
