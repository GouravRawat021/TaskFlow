import asyncio
import uuid

from tests.helpers import (
    PASSWORD,
    create_board,
    members_url,
    statuses_of,
    tasks_url,
)


async def test_the_same_email_registered_twice_at_once(client):
    body = {
        "email": f"racer-{uuid.uuid4().hex[:8]}@example.com",
        "password": PASSWORD,
        "fullname": "Racer",
    }

    async def register():
        return await client.post("/auth/register", json=body)

    outcomes = await asyncio.gather(register(), register(), return_exceptions=True)
    assert statuses_of(outcomes) == ["201", "409"]


async def test_the_same_member_added_twice_at_once(client, team, make_user):
    newbie = await make_user("newbie")
    ws = team.workspace_id

    async def add():
        return await client.post(
            members_url(ws),
            json={"email": newbie.email, "role": "member"},
            headers=team.owner.headers,
        )

    outcomes = await asyncio.gather(add(), add(), return_exceptions=True)
    assert statuses_of(outcomes) == ["201", "409"]

    listed = await client.get(members_url(ws), headers=team.owner.headers)
    assert sum(1 for m in listed.json() if m["email"] == newbie.email) == 1


async def test_two_tasks_created_at_once_both_succeed(client, team):
    ws = team.workspace_id
    board = await create_board(client, ws, team.admin.headers)

    async def create(title):
        return await client.post(
            tasks_url(ws, board), json={"title": title}, headers=team.member.headers
        )

    outcomes = await asyncio.gather(create("Race 1"), create("Race 2"), return_exceptions=True)
    assert statuses_of(outcomes) == ["201", "201"]

    first = await client.get(
        tasks_url(ws, board), params={"limit": 100}, headers=team.member.headers
    )
    second = await client.get(
        tasks_url(ws, board), params={"limit": 100}, headers=team.member.headers
    )
    assert first.json()["total"] == 2
    assert {t["title"] for t in first.json()["items"]} == {"Race 1", "Race 2"}
    # Positions may tie, but the order must still be identical on every request.
    assert [t["id"] for t in first.json()["items"]] == [t["id"] for t in second.json()["items"]]
