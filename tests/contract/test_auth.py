import pytest


@pytest.mark.asyncio
async def test_student_can_register_login_and_change_level(client) -> None:
    registration = await client.post(
        "/api/v1/auth/register",
        json={
            "name": "Helena",
            "email": "HELENA@example.com",
            "password": "correct horse battery staple",
            "education_level": "high_school",
        },
    )
    assert registration.status_code == 201
    assert registration.json()["email"] == "helena@example.com"
    assert registration.json()["role"] == "student"

    login = await client.post(
        "/api/v1/auth/login",
        json={"email": "helena@example.com", "password": "correct horse battery staple"},
    )
    assert login.status_code == 200
    tokens = login.json()

    current = await client.get(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
    )
    assert current.status_code == 200
    assert current.json() == registration.json()

    update = await client.patch(
        "/api/v1/users/me",
        json={"education_level": "university"},
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
    )
    assert update.status_code == 200
    assert update.json()["education_level"] == "university"


@pytest.mark.asyncio
async def test_current_user_requires_authentication(client) -> None:
    response = await client.get("/api/v1/users/me")

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_logout_revokes_refresh_token_idempotently(client) -> None:
    payload = {
        "name": "Helena",
        "email": "helena@example.com",
        "password": "correct horse battery staple",
        "education_level": "high_school",
    }
    assert (await client.post("/api/v1/auth/register", json=payload)).status_code == 201
    login = await client.post(
        "/api/v1/auth/login",
        json={"email": payload["email"], "password": payload["password"]},
    )
    refresh_token = login.json()["refresh_token"]

    first = await client.post("/api/v1/auth/logout", json={"refresh_token": refresh_token})
    second = await client.post("/api/v1/auth/logout", json={"refresh_token": refresh_token})
    refresh = await client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})

    assert first.status_code == 204
    assert second.status_code == 204
    assert refresh.status_code == 401


@pytest.mark.asyncio
async def test_registration_rejects_duplicate_normalized_email(client) -> None:
    payload = {
        "name": "Helena",
        "email": "helena@example.com",
        "password": "correct horse battery staple",
        "education_level": "high_school",
    }
    assert (await client.post("/api/v1/auth/register", json=payload)).status_code == 201

    duplicate = await client.post(
        "/api/v1/auth/register",
        json={**payload, "email": " HELENA@EXAMPLE.COM "},
    )

    assert duplicate.status_code == 409
