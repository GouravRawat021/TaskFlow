from sqlalchemy import func, select

from app.models.user import User


async def test_make_user_headers_work(client, make_user):
    alice = await make_user("alice")
    r = await client.get("/users/me", headers=alice.headers)
    assert r.status_code == 200
    assert r.json()["email"] == alice.email


async def test_inactive_user_token_is_rejected(client, make_user):
    ghost = await make_user("ghost", active=False)
    r = await client.get("/users/me", headers=ghost.headers)
    assert r.status_code == 401


async def test_team_has_the_right_roles(client, team):
    r = await client.get(f"/workspaces/{team.workspace_id}/members", headers=team.owner.headers)
    assert r.status_code == 200
    roles = {m["email"]: m["role"] for m in r.json()}
    assert roles == {
        team.owner.email: "owner",
        team.admin.email: "admin",
        team.member.email: "member",
        team.viewer.email: "viewer",
    }


async def test_outsider_is_refused(client, team):
    r = await client.get(f"/workspaces/{team.workspace_id}", headers=team.outsider.headers)
    assert r.status_code == 404


async def test_database_starts_empty(db):
    """Runs last on purpose: the tests above created users, and cleanup must have removed them."""
    count = (await db.execute(select(func.count()).select_from(User))).scalar_one()
    assert count == 0