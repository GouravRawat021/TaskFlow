import uuid

import pytest

from tests.helpers import (
    create_board,
    create_workspace,
    member_url,
    members_url,
    tasks_url,
)

MEMBER_KEYS = {"user_id", "email", "fullname", "role", "joined_at"}
ROLES = ["owner", "admin", "member", "viewer"]


def roles_by_email(members):
    return {m["email"]: m["role"] for m in members}


# ---------------------------------------------------------------- creating
async def test_create_workspace(client, make_user):
    owner = await make_user("creator")
    r = await client.post("/workspaces", json={"name": "Alpha"}, headers=owner.headers)
    assert r.status_code == 201
    body = r.json()
    assert body["name"] == "Alpha"
    assert body["owner_id"] == str(owner.id)
    assert set(body) == {"id", "name", "owner_id", "created_at"}


async def test_workspace_name_is_stripped(client, make_user):
    owner = await make_user("creator")
    r = await client.post("/workspaces", json={"name": "  Alpha  "}, headers=owner.headers)
    assert r.status_code == 201
    assert r.json()["name"] == "Alpha"


async def test_creator_becomes_the_owner_member(client, make_user):
    owner = await make_user("creator")
    ws = await create_workspace(client, owner.headers)
    r = await client.get(members_url(ws), headers=owner.headers)
    assert r.status_code == 200
    assert [(m["email"], m["role"]) for m in r.json()] == [(owner.email, "owner")]


async def test_forged_owner_id_is_ignored(client, make_user):
    owner = await make_user("creator")
    other = await make_user("other")
    r = await client.post(
        "/workspaces",
        json={"name": "Forged", "owner_id": str(other.id)},
        headers=owner.headers,
    )
    assert r.status_code == 201
    assert r.json()["owner_id"] == str(owner.id)


@pytest.mark.parametrize(
    "body",
    [
        pytest.param({"name": ""}, id="empty-name"),
        pytest.param({"name": "   "}, id="blank-name"),
        pytest.param({}, id="missing-name"),
    ],
)
async def test_invalid_workspace_names_are_rejected(client, make_user, body):
    owner = await make_user("creator")
    r = await client.post("/workspaces", json=body, headers=owner.headers)
    assert r.status_code == 422


async def test_creating_a_workspace_requires_login(client):
    r = await client.post("/workspaces", json={"name": "Alpha"})
    assert r.status_code == 401


# ----------------------------------------------------------------- listing
@pytest.mark.parametrize("role", ROLES)
async def test_workspace_list_shows_my_role(client, team, role):
    r = await client.get("/workspaces", headers=getattr(team, role).headers)
    assert r.status_code == 200
    assert [(w["name"], w["role"]) for w in r.json()] == [("Test Team", role)]


async def test_workspace_list_is_empty_for_someone_with_none(client, team):
    r = await client.get("/workspaces", headers=team.outsider.headers)
    assert r.status_code == 200
    assert r.json() == []


async def test_workspace_list_covers_every_workspace_i_belong_to(client, team):
    await create_workspace(client, team.member.headers, "Second")
    r = await client.get("/workspaces", headers=team.member.headers)
    assert r.status_code == 200
    assert {(w["name"], w["role"]) for w in r.json()} == {
        ("Test Team", "member"),
        ("Second", "owner"),
    }


# ----------------------------------------------------------------- reading
@pytest.mark.parametrize("role", ROLES)
async def test_any_member_can_read_the_workspace(client, team, role):
    r = await client.get(f"/workspaces/{team.workspace_id}", headers=getattr(team, role).headers)
    assert r.status_code == 200
    assert r.json()["role"] == role
    assert r.json()["name"] == "Test Team"


async def test_unknown_workspace_is_404(client, team):
    r = await client.get(f"/workspaces/{uuid.uuid4()}", headers=team.owner.headers)
    assert r.status_code == 404


async def test_malformed_workspace_id_is_422(client, team):
    r = await client.get("/workspaces/not-a-uuid", headers=team.owner.headers)
    assert r.status_code == 422


async def test_member_list_has_the_right_fields_and_no_secrets(client, team):
    r = await client.get(members_url(team.workspace_id), headers=team.viewer.headers)
    assert r.status_code == 200
    assert len(r.json()) == 4
    for m in r.json():
        assert set(m) == MEMBER_KEYS
        assert "hashed_password" not in m


# ----------------------------------------------------------- adding members
async def test_add_member_defaults_to_the_member_role(client, team, make_user):
    newbie = await make_user("newbie")
    r = await client.post(
        members_url(team.workspace_id), json={"email": newbie.email}, headers=team.admin.headers
    )
    assert r.status_code == 201
    body = r.json()
    assert set(body) == MEMBER_KEYS
    assert body["role"] == "member"
    assert body["user_id"] == str(newbie.id)
    assert body["email"] == newbie.email


@pytest.mark.parametrize("role", ["admin", "member", "viewer"])
async def test_add_member_with_each_assignable_role(client, team, make_user, role):
    newbie = await make_user("newbie")
    r = await client.post(
        members_url(team.workspace_id),
        json={"email": newbie.email, "role": role},
        headers=team.owner.headers,
    )
    assert r.status_code == 201
    assert r.json()["role"] == role


async def test_a_new_member_can_use_the_workspace_straight_away(client, team, make_user):
    newbie = await make_user("newbie")
    await client.post(
        members_url(team.workspace_id),
        json={"email": newbie.email, "role": "viewer"},
        headers=team.owner.headers,
    )
    r = await client.get(f"/workspaces/{team.workspace_id}", headers=newbie.headers)
    assert r.status_code == 200
    assert r.json()["role"] == "viewer"


async def test_add_member_matches_the_email_in_capitals(client, team, make_user):
    newbie = await make_user("newbie")
    r = await client.post(
        members_url(team.workspace_id),
        json={"email": newbie.email.upper(), "role": "member"},
        headers=team.owner.headers,
    )
    assert r.status_code == 201
    assert r.json()["email"] == newbie.email


async def test_cannot_add_someone_twice(client, team):
    r = await client.post(
        members_url(team.workspace_id),
        json={"email": team.member.email, "role": "viewer"},
        headers=team.owner.headers,
    )
    assert r.status_code == 409


async def test_cannot_add_someone_twice_using_capitals(client, team):
    r = await client.post(
        members_url(team.workspace_id),
        json={"email": team.member.email.upper(), "role": "viewer"},
        headers=team.owner.headers,
    )
    assert r.status_code == 409


async def test_cannot_add_an_email_with_no_account(client, team):
    r = await client.post(
        members_url(team.workspace_id),
        json={"email": f"nobody-{uuid.uuid4().hex[:6]}@example.com", "role": "member"},
        headers=team.owner.headers,
    )
    assert r.status_code == 404


async def test_cannot_add_a_member_as_owner(client, team, make_user):
    newbie = await make_user("newbie")
    r = await client.post(
        members_url(team.workspace_id),
        json={"email": newbie.email, "role": "owner"},
        headers=team.owner.headers,
    )
    assert r.status_code == 400


@pytest.mark.parametrize(
    "body",
    [
        pytest.param({"email": "x@example.com", "role": "superuser"}, id="invalid-role"),
        pytest.param({"email": "not-an-email", "role": "member"}, id="invalid-email"),
        pytest.param({"role": "member"}, id="missing-email"),
    ],
)
async def test_add_member_rejects_invalid_input(client, team, body):
    r = await client.post(members_url(team.workspace_id), json=body, headers=team.owner.headers)
    assert r.status_code == 422


# ------------------------------------------------------------ changing roles
async def test_change_role_returns_the_new_role_and_saves_it(client, team):
    ws = team.workspace_id
    r = await client.patch(
        member_url(ws, team.viewer.id), json={"role": "member"}, headers=team.admin.headers
    )
    assert r.status_code == 200
    assert r.json()["role"] == "member"
    assert set(r.json()) == MEMBER_KEYS

    listed = await client.get(members_url(ws), headers=team.owner.headers)
    assert roles_by_email(listed.json())[team.viewer.email] == "member"


async def test_admin_cannot_change_the_owners_role(client, team):
    r = await client.patch(
        member_url(team.workspace_id, team.owner.id),
        json={"role": "viewer"},
        headers=team.admin.headers,
    )
    assert r.status_code == 403


async def test_cannot_promote_anyone_to_owner(client, team):
    r = await client.patch(
        member_url(team.workspace_id, team.viewer.id),
        json={"role": "owner"},
        headers=team.admin.headers,
    )
    assert r.status_code == 400


async def test_change_role_of_someone_who_is_not_a_member(client, team):
    r = await client.patch(
        member_url(team.workspace_id, uuid.uuid4()),
        json={"role": "member"},
        headers=team.admin.headers,
    )
    assert r.status_code == 404


async def test_change_role_rejects_an_invalid_role(client, team):
    r = await client.patch(
        member_url(team.workspace_id, team.viewer.id),
        json={"role": "superuser"},
        headers=team.admin.headers,
    )
    assert r.status_code == 422


async def test_a_role_change_applies_on_the_very_next_request(client, team):
    ws = team.workspace_id
    board = await create_board(client, ws, team.admin.headers)
    url = tasks_url(ws, board)

    r = await client.post(url, json={"title": "x"}, headers=team.viewer.headers)
    assert r.status_code == 403

    await client.patch(
        member_url(ws, team.viewer.id), json={"role": "member"}, headers=team.owner.headers
    )
    r = await client.post(url, json={"title": "x"}, headers=team.viewer.headers)
    assert r.status_code == 201

    await client.patch(
        member_url(ws, team.viewer.id), json={"role": "viewer"}, headers=team.owner.headers
    )
    r = await client.post(url, json={"title": "y"}, headers=team.viewer.headers)
    assert r.status_code == 403


# ---------------------------------------------------------------- removing
async def test_remove_member(client, team):
    ws = team.workspace_id
    r = await client.delete(member_url(ws, team.viewer.id), headers=team.admin.headers)
    assert r.status_code == 204

    listed = await client.get(members_url(ws), headers=team.owner.headers)
    assert len(listed.json()) == 3
    assert team.viewer.email not in roles_by_email(listed.json())


async def test_a_removed_member_loses_access_immediately(client, team):
    ws = team.workspace_id
    await client.delete(member_url(ws, team.viewer.id), headers=team.admin.headers)

    assert (await client.get(f"/workspaces/{ws}", headers=team.viewer.headers)).status_code == 404
    # ...but their account still works
    assert (await client.get("/users/me", headers=team.viewer.headers)).status_code == 200


async def test_removing_someone_twice(client, team):
    ws = team.workspace_id
    assert (
        await client.delete(member_url(ws, team.viewer.id), headers=team.admin.headers)
    ).status_code == 204
    assert (
        await client.delete(member_url(ws, team.viewer.id), headers=team.admin.headers)
    ).status_code == 404


async def test_the_owner_cannot_be_removed(client, team):
    r = await client.delete(
        member_url(team.workspace_id, team.owner.id), headers=team.admin.headers
    )
    assert r.status_code == 403


# ---------------------------------------------------------------- deleting
async def test_owner_deletes_the_workspace(client, team):
    ws = team.workspace_id
    r = await client.delete(f"/workspaces/{ws}", headers=team.owner.headers)
    assert r.status_code == 204

    assert (await client.get(f"/workspaces/{ws}", headers=team.owner.headers)).status_code == 404
    assert (await client.get("/workspaces", headers=team.owner.headers)).json() == []
    assert (await client.get("/workspaces", headers=team.admin.headers)).json() == []
