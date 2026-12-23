import uuid

import pytest

from tests.helpers import board_url, boards_url, create_board, create_workspace

BOARD_KEYS = {"id", "workspace_id", "name", "description", "created_at"}


# ---------------------------------------------------------------- creating
async def test_admin_creates_a_board(client, team):
    r = await client.post(
        boards_url(team.workspace_id),
        json={"name": "Sprint 1", "description": "First"},
        headers=team.admin.headers,
    )
    assert r.status_code == 201
    body = r.json()
    assert set(body) == BOARD_KEYS
    assert body["name"] == "Sprint 1"
    assert body["description"] == "First"
    assert body["workspace_id"] == team.workspace_id


async def test_owner_creates_a_board_and_description_defaults_to_null(client, team):
    r = await client.post(
        boards_url(team.workspace_id), json={"name": "Sprint 2"}, headers=team.owner.headers
    )
    assert r.status_code == 201
    assert r.json()["description"] is None


async def test_board_name_is_stripped(client, team):
    r = await client.post(
        boards_url(team.workspace_id), json={"name": "  Roadmap  "}, headers=team.admin.headers
    )
    assert r.status_code == 201
    assert r.json()["name"] == "Roadmap"


@pytest.mark.parametrize(
    "body",
    [
        pytest.param({"name": ""}, id="empty-name"),
        pytest.param({"name": "     "}, id="blank-name"),
        pytest.param({"name": "Long", "description": "x" * 600}, id="description-too-long"),
        pytest.param({}, id="missing-name"),
    ],
)
async def test_invalid_board_input_is_rejected(client, team, body):
    r = await client.post(boards_url(team.workspace_id), json=body, headers=team.admin.headers)
    assert r.status_code == 422


async def test_forged_workspace_id_is_ignored(client, team):
    r = await client.post(
        boards_url(team.workspace_id),
        json={"name": "Forged", "workspace_id": str(uuid.uuid4())},
        headers=team.admin.headers,
    )
    assert r.status_code == 201
    assert r.json()["workspace_id"] == team.workspace_id


# ----------------------------------------------------------------- reading
async def test_board_list_starts_empty(client, team):
    r = await client.get(boards_url(team.workspace_id), headers=team.viewer.headers)
    assert r.status_code == 200
    assert r.json() == []


async def test_viewer_lists_only_this_workspaces_boards(client, team):
    ws = team.workspace_id
    await create_board(client, ws, team.admin.headers, "Sprint 1")
    await create_board(client, ws, team.admin.headers, "Sprint 2")
    ws_b = await create_workspace(client, team.outsider.headers, "Workspace B")
    await create_board(client, ws_b, team.outsider.headers, "Other Team Board")

    r = await client.get(boards_url(ws), headers=team.viewer.headers)
    assert r.status_code == 200
    assert {b["name"] for b in r.json()} == {"Sprint 1", "Sprint 2"}


async def test_viewer_reads_one_board(client, team):
    board = await create_board(client, team.workspace_id, team.admin.headers, "Sprint 1")
    r = await client.get(board_url(team.workspace_id, board), headers=team.viewer.headers)
    assert r.status_code == 200
    assert r.json()["id"] == board
    assert set(r.json()) == BOARD_KEYS


async def test_unknown_board_is_404(client, team):
    r = await client.get(board_url(team.workspace_id, uuid.uuid4()), headers=team.viewer.headers)
    assert r.status_code == 404


async def test_malformed_board_id_is_422(client, team):
    r = await client.get(board_url(team.workspace_id, "not-a-uuid"), headers=team.viewer.headers)
    assert r.status_code == 422


# ---------------------------------------------------------------- updating
async def test_rename_keeps_the_description(client, team):
    ws = team.workspace_id
    board = await create_board(client, ws, team.admin.headers, "Old", description="Keep me")
    r = await client.patch(board_url(ws, board), json={"name": "New"}, headers=team.admin.headers)
    assert r.status_code == 200
    assert r.json()["name"] == "New"
    assert r.json()["description"] == "Keep me"


async def test_explicit_null_clears_the_description_only(client, team):
    ws = team.workspace_id
    board = await create_board(client, ws, team.admin.headers, "Keep", description="Drop me")
    r = await client.patch(
        board_url(ws, board), json={"description": None}, headers=team.admin.headers
    )
    assert r.status_code == 200
    assert r.json()["description"] is None
    assert r.json()["name"] == "Keep"


async def test_an_empty_patch_changes_nothing(client, team):
    ws = team.workspace_id
    board = await create_board(client, ws, team.admin.headers, "Same", description="Same too")
    r = await client.patch(board_url(ws, board), json={}, headers=team.admin.headers)
    assert r.status_code == 200
    assert r.json()["name"] == "Same"
    assert r.json()["description"] == "Same too"


@pytest.mark.parametrize(
    "body",
    [
        pytest.param({"name": None}, id="null-name"),
        pytest.param({"name": ""}, id="empty-name"),
        pytest.param({"nmae": "typo"}, id="unknown-field"),
        pytest.param({"description": "x" * 600}, id="description-too-long"),
    ],
)
async def test_invalid_board_updates_are_rejected(client, team, body):
    ws = team.workspace_id
    board = await create_board(client, ws, team.admin.headers, "Stable")
    r = await client.patch(board_url(ws, board), json=body, headers=team.admin.headers)
    assert r.status_code == 422


async def test_an_update_is_saved(client, team):
    ws = team.workspace_id
    board = await create_board(client, ws, team.admin.headers, "Before")
    await client.patch(board_url(ws, board), json={"name": "After"}, headers=team.admin.headers)
    r = await client.get(board_url(ws, board), headers=team.viewer.headers)
    assert r.json()["name"] == "After"


# ---------------------------------------------------------------- deleting
async def test_admin_deletes_a_board(client, team):
    ws = team.workspace_id
    board = await create_board(client, ws, team.admin.headers, "Doomed")
    other = await create_board(client, ws, team.admin.headers, "Survivor")

    r = await client.delete(board_url(ws, board), headers=team.admin.headers)
    assert r.status_code == 204

    assert (await client.get(board_url(ws, board), headers=team.admin.headers)).status_code == 404
    listed = await client.get(boards_url(ws), headers=team.admin.headers)
    assert [b["id"] for b in listed.json()] == [other]


async def test_deleting_a_board_twice(client, team):
    ws = team.workspace_id
    board = await create_board(client, ws, team.admin.headers, "Doomed")
    assert (await client.delete(board_url(ws, board), headers=team.admin.headers)).status_code == 204
    assert (await client.delete(board_url(ws, board), headers=team.admin.headers)).status_code == 404
