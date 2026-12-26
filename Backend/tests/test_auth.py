import time
import uuid

import pytest
from sqlalchemy import text

from tests.helpers import PASSWORD, bearer


def new_email(prefix="user"):
    return f"{prefix}-{uuid.uuid4().hex[:8]}@example.com"


def register_body(email=None, **overrides):
    body = {"email": email or new_email(), "password": PASSWORD, "fullname": "Test User"}
    body.update(overrides)
    return body


async def login(client, email, password=PASSWORD):
    return await client.post("/auth/login", data={"username": email, "password": password})


# ----------------------------------------------------------- registration
async def test_register_returns_the_new_user(client):
    email = new_email()
    r = await client.post("/auth/register", json=register_body(email))
    assert r.status_code == 201
    body = r.json()
    assert body["email"] == email
    assert body["fullname"] == "Test User"
    assert body["is_active"] is True
    assert set(body) == {"id", "email", "fullname", "is_active", "created_at"}


async def test_register_lowercases_the_email(client):
    local = f"Mixed-{uuid.uuid4().hex[:8]}"
    r = await client.post("/auth/register", json=register_body(f"{local}@Example.COM"))
    assert r.status_code == 201
    assert r.json()["email"] == f"{local}@example.com".lower()


async def test_register_rejects_a_duplicate_email(client):
    body = register_body()
    assert (await client.post("/auth/register", json=body)).status_code == 201
    r = await client.post("/auth/register", json=body)
    assert r.status_code == 409


async def test_register_rejects_a_duplicate_email_in_capitals(client):
    body = register_body()
    assert (await client.post("/auth/register", json=body)).status_code == 201
    r = await client.post("/auth/register", json={**body, "email": body["email"].upper()})
    assert r.status_code == 409


@pytest.mark.parametrize(
    "overrides",
    [
        pytest.param({"email": "not-an-email"}, id="invalid-email"),
        pytest.param({"password": "abc"}, id="password-too-short"),
        pytest.param({"password": "a" * 129}, id="password-too-long"),
        pytest.param({"fullname": ""}, id="empty-fullname"),
    ],
)
async def test_register_rejects_invalid_input(client, overrides):
    r = await client.post("/auth/register", json=register_body(**overrides))
    assert r.status_code == 422


@pytest.mark.parametrize("missing", ["email", "password", "fullname"])
async def test_register_requires_every_field(client, missing):
    body = register_body()
    del body[missing]
    r = await client.post("/auth/register", json=body)
    assert r.status_code == 422


async def test_register_rejects_an_empty_body(client):
    r = await client.post("/auth/register", json={})
    assert r.status_code == 422


async def test_register_ignores_forged_id_and_is_active(client):
    forged_id = str(uuid.uuid4())
    r = await client.post(
        "/auth/register", json=register_body(id=forged_id, is_active=False)
    )
    assert r.status_code == 201
    assert r.json()["id"] != forged_id
    assert r.json()["is_active"] is True


async def test_password_is_stored_as_an_argon2_hash(client, db):
    body = register_body()
    assert (await client.post("/auth/register", json=body)).status_code == 201
    stored = (
        await db.execute(
            text("SELECT hashed_password FROM users WHERE email = :e"), {"e": body["email"]}
        )
    ).scalar_one()
    assert stored.startswith("$argon2id$")
    assert PASSWORD not in stored


# ------------------------------------------------------------------ login
async def test_login_returns_a_bearer_token(client, make_user):
    user = await make_user("login")
    r = await login(client, user.email)
    assert r.status_code == 200
    body = r.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"].count(".") == 2
    assert body["refresh_token"] != body["access_token"]
    assert body["refresh_token"] != body["access_token"]


async def test_login_token_opens_users_me(client, make_user):
    user = await make_user("login")
    token = (await login(client, user.email)).json()["access_token"]
    r = await client.get("/users/me", headers=bearer(token))
    assert r.status_code == 200
    assert r.json()["id"] == str(user.id)


async def test_login_accepts_the_email_in_capitals(client, make_user):
    user = await make_user("login")
    r = await login(client, user.email.upper())
    assert r.status_code == 200


async def test_login_rejects_a_wrong_password(client, make_user):
    user = await make_user("login")
    r = await login(client, user.email, "WrongPassword1")
    assert r.status_code == 401


async def test_unknown_email_gives_the_identical_response(client, make_user):
    user = await make_user("login")
    wrong = await login(client, user.email, "WrongPassword1")
    unknown = await login(client, new_email("nobody"))
    assert unknown.status_code == wrong.status_code == 401
    assert unknown.json() == wrong.json()


async def test_unknown_email_takes_about_as_long_as_a_wrong_password(client, make_user):
    """The dummy-hash defence: an attacker must not learn which emails exist from timing."""
    user = await make_user("timing")

    async def timed(email, password):
        start = time.perf_counter()
        r = await login(client, email, password)
        assert r.status_code == 401
        return time.perf_counter() - start

    wrong = [await timed(user.email, "WrongPassword1") for _ in range(3)]
    unknown = [await timed(new_email("nobody"), PASSWORD) for _ in range(3)]
    assert min(unknown) >= 0.5 * min(wrong)


async def test_login_rejects_an_inactive_user(client, make_user):
    ghost = await make_user("ghost", active=False)
    r = await login(client, ghost.email)
    assert r.status_code == 401


async def test_login_expects_form_data_not_json(client, make_user):
    user = await make_user("login")
    r = await client.post("/auth/login", json={"username": user.email, "password": PASSWORD})
    assert r.status_code == 422


async def test_login_requires_a_password(client, make_user):
    user = await make_user("login")
    r = await client.post("/auth/login", data={"username": user.email})
    assert r.status_code == 422


# -------------------------------------------------------------- /users/me
async def test_users_me_returns_the_logged_in_user(client, make_user):
    user = await make_user("me")
    r = await client.get("/users/me", headers=user.headers)
    assert r.status_code == 200
    body = r.json()
    assert body["id"] == str(user.id)
    assert body["email"] == user.email
    assert "hashed_password" not in body


async def test_users_me_without_a_token(client):
    r = await client.get("/users/me")
    assert r.status_code == 401
    assert r.headers.get("www-authenticate", "").lower() == "bearer"


async def test_users_me_with_the_wrong_authorization_scheme(client):
    r = await client.get("/users/me", headers={"Authorization": "Token abc"})
    assert r.status_code == 401


# ----------------------------------------------------------- full journey
async def test_register_login_and_read_profile(client):
    body = register_body()
    registered = await client.post("/auth/register", json=body)
    assert registered.status_code == 201
    token = (await login(client, body["email"])).json()["access_token"]
    me = await client.get("/users/me", headers=bearer(token))
    assert me.status_code == 200
    assert me.json()["id"] == registered.json()["id"]
