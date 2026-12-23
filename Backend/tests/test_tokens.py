import uuid

import pytest
from sqlalchemy import delete, update

from app.models.user import User
from tests.helpers import bearer, forge_token, raw_token

BAD_TOKENS = [
    pytest.param(lambda p: forge_token(str(p.id), exp_delta=-3600), id="expired"),
    pytest.param(
        lambda p: forge_token(str(p.id), type_="refresh"), id="refresh-type-used-as-access"
    ),
    pytest.param(lambda p: forge_token("not-a-uuid"), id="subject-is-not-a-uuid"),
    pytest.param(lambda p: forge_token(str(uuid.uuid4())), id="subject-is-an-unknown-user"),
    pytest.param(
        lambda p: forge_token(str(p.id), key="x" * 64), id="signed-with-the-wrong-secret"
    ),
    pytest.param(lambda p: forge_token(str(p.id), alg="none"), id="alg-none"),
    pytest.param(
        lambda p: raw_token(p)[:-4] + ("AAAA" if raw_token(p)[-4:] != "AAAA" else "BBBB"),
        id="tampered-signature",
    ),
    pytest.param(lambda p: "abc.def.ghi", id="garbage"),
]


async def test_a_genuine_token_is_accepted(client, make_user):
    person = await make_user("genuine")
    r = await client.get("/users/me", headers=person.headers)
    assert r.status_code == 200


@pytest.mark.parametrize("build", BAD_TOKENS)
async def test_bad_tokens_are_rejected(client, make_user, build):
    person = await make_user("victim")
    r = await client.get("/users/me", headers=bearer(build(person)))
    assert r.status_code == 401
    assert r.headers.get("www-authenticate", "").lower() == "bearer"


async def test_an_expired_token_is_rejected_on_other_routes_too(client, make_user):
    person = await make_user("victim")
    expired = bearer(forge_token(str(person.id), exp_delta=-3600))
    assert (await client.get("/workspaces", headers=expired)).status_code == 401


async def test_a_deactivated_users_existing_token_stops_working(client, make_user, db):
    person = await make_user("soon-inactive")
    assert (await client.get("/users/me", headers=person.headers)).status_code == 200

    await db.execute(update(User).where(User.id == person.id).values(is_active=False))
    await db.commit()

    assert (await client.get("/users/me", headers=person.headers)).status_code == 401


async def test_a_deleted_users_token_stops_working(client, make_user, db):
    person = await make_user("soon-deleted")
    assert (await client.get("/users/me", headers=person.headers)).status_code == 200

    await db.execute(delete(User).where(User.id == person.id))
    await db.commit()

    assert (await client.get("/users/me", headers=person.headers)).status_code == 401
