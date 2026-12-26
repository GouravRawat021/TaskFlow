"""Refresh tokens: issue at login, rotate on refresh, detect reuse, revoke on logout."""

import asyncio
import hashlib

import pytest
from sqlalchemy import text

from app.core.config import get_settings
from app.core.security import decode_token
from tests.helpers import PASSWORD, bearer, statuses_of


# ------------------------------------------------------------------ helpers
async def login(client, user):
    r = await client.post("/auth/login", data={"username": user.email, "password": PASSWORD})
    assert r.status_code == 200, r.text
    return r.json()


async def refresh(client, token, **kwargs):
    return await client.post("/auth/refresh", json={"refresh_token": token}, **kwargs)


async def logout(client, token):
    return await client.post("/auth/logout", json={"refresh_token": token})


async def count(db, where="TRUE", **params):
    result = await db.execute(
        text(f"SELECT count(*) FROM refresh_tokens WHERE {where}"), params
    )
    return result.scalar_one()


# -------------------------------------------------------------------- login
async def test_login_returns_both_tokens(client, make_user):
    user = await make_user("login")
    body = await login(client, user)
    assert set(body) == {"access_token", "refresh_token", "token_type"}
    assert body["token_type"] == "bearer"
    assert body["refresh_token"] != body["access_token"]
    assert len(body["refresh_token"]) >= 60


async def test_the_access_token_from_login_still_works(client, make_user):
    user = await make_user("login")
    body = await login(client, user)
    r = await client.get("/users/me", headers=bearer(body["access_token"]))
    assert r.status_code == 200
    assert r.json()["id"] == str(user.id)


async def test_a_failed_login_creates_no_token(client, make_user, db):
    user = await make_user("login")
    r = await client.post(
        "/auth/login", data={"username": user.email, "password": "WrongPassword1"}
    )
    assert r.status_code == 401
    assert await count(db) == 0


async def test_only_a_hash_of_the_token_is_stored(client, make_user, db):
    user = await make_user("login")
    raw = (await login(client, user))["refresh_token"]

    stored = (await db.execute(text("SELECT token_hash FROM refresh_tokens"))).scalar_one()
    assert len(stored) == 64
    assert stored != raw
    assert stored == hashlib.sha256(raw.encode()).hexdigest()

    whole_row = (await db.execute(text("SELECT t::text FROM refresh_tokens t"))).scalar_one()
    assert raw not in whole_row


async def test_the_stored_expiry_matches_the_configured_lifetime(client, make_user, db):
    user = await make_user("login")
    await login(client, user)
    seconds = (
        await db.execute(
            text("SELECT EXTRACT(EPOCH FROM (expires_at - created_at)) FROM refresh_tokens")
        )
    ).scalar_one()
    expected = get_settings().REFRESH_TOKEN_EXPIRE_DAYS * 86400
    assert abs(float(seconds) - expected) < 60


async def test_each_login_starts_its_own_family(client, make_user, db):
    user = await make_user("login")
    await login(client, user)
    await login(client, user)
    families = (
        await db.execute(text("SELECT count(DISTINCT family_id) FROM refresh_tokens"))
    ).scalar_one()
    assert families == 2


# ------------------------------------------------------------------ refresh
async def test_refresh_returns_a_new_working_pair(client, make_user):
    user = await make_user("login")
    first = await login(client, user)

    r = await refresh(client, first["refresh_token"])
    assert r.status_code == 200
    body = r.json()
    assert set(body) == {"access_token", "refresh_token", "token_type"}
    assert body["refresh_token"] != first["refresh_token"]

    claims = decode_token(body["access_token"])
    assert claims["sub"] == str(user.id)
    assert claims["type"] == "access"

    me = await client.get("/users/me", headers=bearer(body["access_token"]))
    assert me.status_code == 200
    assert me.json()["id"] == str(user.id)


async def test_refresh_needs_no_authorization_header(client, make_user):
    """The access token has usually expired by now, so a bad header must be ignored."""
    user = await make_user("login")
    first = await login(client, user)
    r = await refresh(client, first["refresh_token"], headers=bearer("garbage"))
    assert r.status_code == 200


async def test_rotation_keeps_the_family_and_revokes_only_the_old_token(client, make_user, db):
    user = await make_user("login")
    first = await login(client, user)
    assert (await refresh(client, first["refresh_token"])).status_code == 200

    assert await count(db) == 2
    assert await count(db, "revoked_at IS NOT NULL") == 1
    assert await count(db, "revoked_at IS NULL") == 1
    families = (
        await db.execute(text("SELECT count(DISTINCT family_id) FROM refresh_tokens"))
    ).scalar_one()
    assert families == 1


async def test_the_old_token_is_rejected_after_one_use(client, make_user):
    user = await make_user("login")
    first = await login(client, user)
    assert (await refresh(client, first["refresh_token"])).status_code == 200
    assert (await refresh(client, first["refresh_token"])).status_code == 401


async def test_a_chain_of_refreshes_keeps_working(client, make_user):
    user = await make_user("login")
    token = (await login(client, user))["refresh_token"]
    for _ in range(4):
        r = await refresh(client, token)
        assert r.status_code == 200
        token = r.json()["refresh_token"]


# ---------------------------------------------------------- reuse detection
async def test_reuse_revokes_the_whole_family(client, make_user, db):
    user = await make_user("target")
    pair1 = await login(client, user)
    r2 = await refresh(client, pair1["refresh_token"])
    assert r2.status_code == 200
    pair2 = r2.json()
    r3 = await refresh(client, pair2["refresh_token"])
    assert r3.status_code == 200
    pair3 = r3.json()

    # An old token shows up again: a copy of it exists somewhere.
    assert (await refresh(client, pair1["refresh_token"])).status_code == 401

    # The family is dead, including the newest token that was legitimately issued.
    # (This also proves the revocation was committed and not rolled back with the 401.)
    assert (await refresh(client, pair3["refresh_token"])).status_code == 401
    assert await count(db, "revoked_at IS NULL") == 0


async def test_theft_detection_in_one_session_leaves_the_others_alone(client, make_user):
    user = await make_user("login")
    phone = await login(client, user)
    laptop = await login(client, user)

    assert (await refresh(client, phone["refresh_token"])).status_code == 200
    assert (await refresh(client, phone["refresh_token"])).status_code == 401  # reuse

    assert (await refresh(client, laptop["refresh_token"])).status_code == 200


async def test_one_users_reuse_never_touches_another_user(client, make_user):
    alice = await make_user("alice")
    bob = await make_user("bob")
    alice_tokens = await login(client, alice)
    bob_tokens = await login(client, bob)

    assert (await refresh(client, alice_tokens["refresh_token"])).status_code == 200
    assert (await refresh(client, alice_tokens["refresh_token"])).status_code == 401

    assert (await refresh(client, bob_tokens["refresh_token"])).status_code == 200


# ------------------------------------------------------------------- expiry
async def test_an_expired_refresh_token_is_rejected(client, make_user, db):
    user = await make_user("login")
    tokens = await login(client, user)
    await db.execute(text("UPDATE refresh_tokens SET expires_at = now() - interval '1 minute'"))
    await db.commit()

    r = await refresh(client, tokens["refresh_token"])
    assert r.status_code == 401


# ---------------------------------------------------------------- bad input
async def test_an_unknown_token_is_401(client):
    r = await refresh(client, "a" * 64)
    assert r.status_code == 401
    assert r.headers.get("www-authenticate", "").lower() == "bearer"


@pytest.mark.parametrize(
    "body",
    [
        pytest.param({}, id="empty-body"),
        pytest.param({"refresh_token": ""}, id="empty-token"),
        pytest.param({"refresh_token": None}, id="null-token"),
        pytest.param({"refresh_token": "x" * 600}, id="token-too-long"),
        pytest.param({"token": "abc"}, id="wrong-field-name"),
    ],
)
async def test_malformed_refresh_requests_are_422(client, body):
    r = await client.post("/auth/refresh", json=body)
    assert r.status_code == 422


@pytest.mark.parametrize(
    "body",
    [
        pytest.param({}, id="empty-body"),
        pytest.param({"refresh_token": ""}, id="empty-token"),
    ],
)
async def test_malformed_logout_requests_are_422(client, body):
    r = await client.post("/auth/logout", json=body)
    assert r.status_code == 422


async def test_an_access_token_cannot_be_used_as_a_refresh_token(client, make_user):
    user = await make_user("login")
    tokens = await login(client, user)
    r = await refresh(client, tokens["access_token"])
    assert r.status_code == 401


async def test_a_refresh_token_cannot_be_used_as_an_access_token(client, make_user):
    user = await make_user("login")
    tokens = await login(client, user)
    r = await client.get("/users/me", headers=bearer(tokens["refresh_token"]))
    assert r.status_code == 401


async def test_every_refresh_failure_looks_the_same(client, make_user, db):
    """Unknown, expired and revoked tokens must be indistinguishable to a caller."""
    user = await make_user("login")

    expired = await login(client, user)
    await db.execute(text("UPDATE refresh_tokens SET expires_at = now() - interval '1 minute'"))
    await db.commit()

    revoked = await login(client, user)
    assert (await logout(client, revoked["refresh_token"])).status_code == 204

    unknown_r = await refresh(client, "z" * 64)
    expired_r = await refresh(client, expired["refresh_token"])
    revoked_r = await refresh(client, revoked["refresh_token"])

    assert unknown_r.status_code == expired_r.status_code == revoked_r.status_code == 401
    assert unknown_r.json() == expired_r.json() == revoked_r.json()


# --------------------------------------------------------------- user state
async def test_a_deactivated_users_token_is_rejected_and_revoked(client, make_user, db):
    user = await make_user("login")
    tokens = await login(client, user)
    await db.execute(text("UPDATE users SET is_active = false WHERE id = :id"), {"id": user.id})
    await db.commit()

    assert (await refresh(client, tokens["refresh_token"])).status_code == 401
    assert await count(db, "revoked_at IS NULL") == 0


async def test_a_deleted_users_tokens_disappear(client, make_user, db):
    user = await make_user("login")
    tokens = await login(client, user)
    assert await count(db) == 1

    await db.execute(text("DELETE FROM users WHERE id = :id"), {"id": user.id})
    await db.commit()

    assert await count(db) == 0  # ON DELETE CASCADE
    assert (await refresh(client, tokens["refresh_token"])).status_code == 401


# ------------------------------------------------------------------- logout
async def test_logout_revokes_the_token(client, make_user):
    user = await make_user("login")
    tokens = await login(client, user)

    r = await logout(client, tokens["refresh_token"])
    assert r.status_code == 204
    assert r.content == b""

    assert (await refresh(client, tokens["refresh_token"])).status_code == 401


async def test_logout_revokes_the_whole_family(client, make_user, db):
    user = await make_user("login")
    first = await login(client, user)
    second = (await refresh(client, first["refresh_token"])).json()

    assert (await logout(client, second["refresh_token"])).status_code == 204
    assert await count(db, "revoked_at IS NULL") == 0


async def test_logging_out_one_session_leaves_the_others(client, make_user):
    user = await make_user("login")
    phone = await login(client, user)
    laptop = await login(client, user)

    assert (await logout(client, phone["refresh_token"])).status_code == 204
    assert (await refresh(client, phone["refresh_token"])).status_code == 401
    assert (await refresh(client, laptop["refresh_token"])).status_code == 200


async def test_logging_out_twice_is_harmless(client, make_user):
    user = await make_user("login")
    tokens = await login(client, user)
    assert (await logout(client, tokens["refresh_token"])).status_code == 204
    assert (await logout(client, tokens["refresh_token"])).status_code == 204


async def test_logout_with_an_unknown_token_is_204(client):
    r = await logout(client, "never-issued-" + "x" * 40)
    assert r.status_code == 204


async def test_an_access_token_outlives_logout_until_it_expires(client, make_user):
    """Known limitation, written down as a test: access tokens are stateless, so logout
    cannot recall one. It is short-lived (15 minutes), which is why that is acceptable."""
    user = await make_user("login")
    tokens = await login(client, user)
    assert (await logout(client, tokens["refresh_token"])).status_code == 204
    me = await client.get("/users/me", headers=bearer(tokens["access_token"]))
    assert me.status_code == 200


# --------------------------------------------------------------------- race
async def test_two_simultaneous_refreshes_only_one_wins(client, make_user, db):
    user = await make_user("login")
    tokens = await login(client, user)

    outcomes = await asyncio.gather(
        refresh(client, tokens["refresh_token"]),
        refresh(client, tokens["refresh_token"]),
        return_exceptions=True,
    )
    assert statuses_of(outcomes) == ["200", "401"]

    # The loser looks exactly like token reuse, so the family is revoked as a precaution.
    # (This is the "two browser tabs refreshing at once" limitation: the frontend must
    # send one refresh at a time and share the result.)
    assert await count(db, "revoked_at IS NULL") == 0
