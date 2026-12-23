import uuid

import pytest
import pytest_asyncio

from tests.helpers import create_board, create_task, task_url, tasks_url

TASK_KEYS = {
    "id",
    "board_id",
    "title",
    "description",
    "status",
    "priority",
    "assignee_id",
    "due_date",
    "position",
    "created_by",
    "created_at",
    "updated_at",
}


# ---------------------------------------------------------------- fixtures
@pytest_asyncio.fixture
async def board(client, team):
    return await create_board(client, team.workspace_id, team.admin.headers, "Sprint")


@pytest_asyncio.fixture
async def task(client, team, board):
    return await create_task(client, team.workspace_id, board, team.member.headers, "T1")


@pytest_asyncio.fixture
async def columns(client, team, board):
    """todo = T1(0) T2(1) T3(2); done = T4(0) T5(1); review = empty."""
    ids = {}
    plan = [("T1", "todo"), ("T2", "todo"), ("T3", "todo"), ("T4", "done"), ("T5", "done")]
    for title, status in plan:
        made = await create_task(
            client, team.workspace_id, board, team.member.headers, title, status=status
        )
        ids[title] = made["id"]
    return ids


@pytest_asyncio.fixture
async def varied(client, team, board):
    """A todo/high/admin, B todo/medium, C in_progress/high/admin, D done/low, E todo/low/owner."""
    ws, h = team.workspace_id, team.member.headers
    admin_id, owner_id = str(team.admin.id), str(team.owner.id)
    specs = [
        ("A", {"status": "todo", "priority": "high", "assignee_id": admin_id}),
        ("B", {"status": "todo", "priority": "medium"}),
        ("C", {"status": "in_progress", "priority": "high", "assignee_id": admin_id}),
        ("D", {"status": "done", "priority": "low"}),
        ("E", {"status": "todo", "priority": "low", "assignee_id": owner_id}),
    ]
    for title, extra in specs:
        await create_task(client, ws, board, h, title, **extra)
    return board


# ----------------------------------------------------------------- helpers
async def _list(client, team, board, **params):
    r = await client.get(
        tasks_url(team.workspace_id, board), params=params, headers=team.viewer.headers
    )
    assert r.status_code == 200, r.text
    return r.json()


async def _get(client, team, board, task_id):
    return await client.get(
        task_url(team.workspace_id, board, task_id), headers=team.viewer.headers
    )


async def _patch(client, team, board, task_id, body, who=None):
    who = who or team.member
    return await client.patch(
        task_url(team.workspace_id, board, task_id), json=body, headers=who.headers
    )


# ---------------------------------------------------------------- creating
async def test_create_task_sets_defaults_and_ownership(client, team, board):
    r = await client.post(
        tasks_url(team.workspace_id, board), json={"title": "T1"}, headers=team.member.headers
    )
    assert r.status_code == 201
    body = r.json()
    assert set(body) == TASK_KEYS
    assert body["status"] == "todo"
    assert body["priority"] == "medium"
    assert body["position"] == 0
    assert body["board_id"] == board
    assert body["created_by"] == str(team.member.id)
    assert body["assignee_id"] is None
    assert body["description"] is None
    assert body["due_date"] is None


@pytest.mark.parametrize("role", ["owner", "admin", "member"])
async def test_each_editing_role_can_create_tasks(client, team, board, role):
    r = await client.post(
        tasks_url(team.workspace_id, board),
        json={"title": "From " + role},
        headers=getattr(team, role).headers,
    )
    assert r.status_code == 201
    assert r.json()["created_by"] == str(getattr(team, role).id)


async def test_create_task_with_priority_assignee_and_due_date(client, team, board):
    r = await client.post(
        tasks_url(team.workspace_id, board),
        json={
            "title": "Full",
            "priority": "high",
            "assignee_id": str(team.admin.id),
            "due_date": "2026-12-31",
            "description": "Details",
        },
        headers=team.member.headers,
    )
    assert r.status_code == 201
    body = r.json()
    assert body["priority"] == "high"
    assert body["assignee_id"] == str(team.admin.id)
    assert body["due_date"] == "2026-12-31"
    assert body["description"] == "Details"


async def test_positions_climb_within_each_column(client, team, board):
    ws, h = team.workspace_id, team.member.headers
    todo = [(await create_task(client, ws, board, h, f"todo{i}"))["position"] for i in range(3)]
    done = [
        (await create_task(client, ws, board, h, f"done{i}", status="done"))["position"]
        for i in range(2)
    ]
    assert todo == [0, 1, 2]
    assert done == [0, 1]


@pytest.mark.parametrize(
    "body",
    [
        pytest.param({"title": ""}, id="empty-title"),
        pytest.param({"title": "x" * 300}, id="title-too-long"),
        pytest.param({"title": "Bad", "status": "blocked"}, id="invalid-status"),
        pytest.param({"title": "Bad", "priority": "urgent"}, id="invalid-priority"),
        pytest.param({"title": "Bad", "due_date": "not-a-date"}, id="invalid-due-date"),
        pytest.param({}, id="missing-title"),
    ],
)
async def test_invalid_task_input_is_rejected(client, team, board, body):
    r = await client.post(
        tasks_url(team.workspace_id, board), json=body, headers=team.member.headers
    )
    assert r.status_code == 422


async def test_forged_creator_board_and_position_are_ignored(client, team, board):
    r = await client.post(
        tasks_url(team.workspace_id, board),
        json={
            "title": "Forged",
            "created_by": str(team.outsider.id),
            "board_id": str(uuid.uuid4()),
            "position": 99,
        },
        headers=team.member.headers,
    )
    assert r.status_code == 201
    body = r.json()
    assert body["created_by"] == str(team.member.id)
    assert body["board_id"] == board
    assert body["position"] == 0


@pytest.mark.parametrize(
    "assignee",
    [
        pytest.param(lambda team: str(team.outsider.id), id="user-outside-the-workspace"),
        pytest.param(lambda team: str(uuid.uuid4()), id="user-that-does-not-exist"),
    ],
)
async def test_assignee_must_belong_to_the_workspace(client, team, board, assignee):
    r = await client.post(
        tasks_url(team.workspace_id, board),
        json={"title": "Bad", "assignee_id": assignee(team)},
        headers=team.member.headers,
    )
    assert r.status_code == 400
    assert (await _list(client, team, board))["total"] == 0


# ----------------------------------------------------------------- listing
async def test_list_has_the_page_shape_and_defaults(client, team, varied):
    page = await _list(client, team, varied)
    assert set(page) == {"items", "total", "limit", "offset"}
    assert page["total"] == 5
    assert len(page["items"]) == 5
    assert page["limit"] == 50
    assert page["offset"] == 0
    assert all(set(t) == TASK_KEYS for t in page["items"])


@pytest.mark.parametrize(
    "params, expected",
    [
        pytest.param({"status": "todo"}, {"A", "B", "E"}, id="status"),
        pytest.param({"priority": "high"}, {"A", "C"}, id="priority"),
        pytest.param({"status": "todo", "priority": "high"}, {"A"}, id="status-and-priority"),
        pytest.param({"status": "review"}, set(), id="empty-result"),
    ],
)
async def test_list_filters(client, team, varied, params, expected):
    page = await _list(client, team, varied, **params)
    assert {t["title"] for t in page["items"]} == expected
    assert page["total"] == len(expected)


async def test_list_filters_by_assignee(client, team, varied):
    page = await _list(client, team, varied, assignee_id=str(team.admin.id))
    assert {t["title"] for t in page["items"]} == {"A", "C"}


async def test_a_column_is_listed_in_position_order(client, team, varied):
    page = await _list(client, team, varied, status="todo")
    assert [t["title"] for t in page["items"]] == ["A", "B", "E"]
    assert [t["position"] for t in page["items"]] == [0, 1, 2]


async def test_paging_walks_every_task_exactly_once(client, team, varied):
    everything = [t["id"] for t in (await _list(client, team, varied, limit=100))["items"]]
    assert len(everything) == 5

    pages = [await _list(client, team, varied, limit=2, offset=o) for o in (0, 2, 4)]
    assert [len(p["items"]) for p in pages] == [2, 2, 1]
    assert [p["total"] for p in pages] == [5, 5, 5]
    assert [t["id"] for p in pages for t in p["items"]] == everything


async def test_offset_past_the_end_gives_an_empty_page(client, team, varied):
    page = await _list(client, team, varied, limit=2, offset=50)
    assert page["items"] == []
    assert page["total"] == 5


@pytest.mark.parametrize(
    "params",
    [
        pytest.param({"limit": 1000}, id="limit-above-the-cap"),
        pytest.param({"limit": 0}, id="limit-of-zero"),
        pytest.param({"offset": -1}, id="negative-offset"),
        pytest.param({"status": "bogus"}, id="invalid-status"),
        pytest.param({"priority": "bogus"}, id="invalid-priority"),
        pytest.param({"assignee_id": "not-a-uuid"}, id="malformed-assignee"),
    ],
)
async def test_invalid_list_parameters_are_rejected(client, team, board, params):
    r = await client.get(
        tasks_url(team.workspace_id, board), params=params, headers=team.viewer.headers
    )
    assert r.status_code == 422


# ------------------------------------------------------------- reading one
async def test_read_one_task(client, team, board, task):
    r = await _get(client, team, board, task["id"])
    assert r.status_code == 200
    assert r.json()["id"] == task["id"]
    assert set(r.json()) == TASK_KEYS


async def test_unknown_task_is_404(client, team, board):
    r = await _get(client, team, board, uuid.uuid4())
    assert r.status_code == 404


async def test_malformed_task_id_is_422(client, team, board):
    r = await _get(client, team, board, "not-a-uuid")
    assert r.status_code == 422


async def test_a_task_is_not_found_through_another_board(client, team, board, task):
    other = await create_board(client, team.workspace_id, team.admin.headers, "Other")
    r = await _get(client, team, other, task["id"])
    assert r.status_code == 404


# ---------------------------------------------------------------- updating
async def test_rename_leaves_everything_else_alone(client, team, board):
    made = await create_task(
        client,
        team.workspace_id,
        board,
        team.member.headers,
        "Before",
        priority="high",
        due_date="2027-01-01",
        assignee_id=str(team.admin.id),
    )
    r = await _patch(client, team, board, made["id"], {"title": "After"})
    assert r.status_code == 200
    body = r.json()
    assert body["title"] == "After"
    assert body["priority"] == "high"
    assert body["due_date"] == "2027-01-01"
    assert body["assignee_id"] == str(team.admin.id)
    assert body["status"] == "todo"
    assert body["position"] == 0


async def test_an_update_is_saved(client, team, board, task):
    await _patch(client, team, board, task["id"], {"title": "Saved"})
    r = await _get(client, team, board, task["id"])
    assert r.json()["title"] == "Saved"


async def test_updated_at_is_returned_after_an_update(client, team, board, task):
    r = await _patch(client, team, board, task["id"], {"priority": "high"})
    assert r.status_code == 200
    assert r.json()["updated_at"] is not None


@pytest.mark.parametrize(
    "body",
    [
        pytest.param({"title": None}, id="null-title"),
        pytest.param({"status": None}, id="null-status"),
        pytest.param({"priority": None}, id="null-priority"),
        pytest.param({"position": None}, id="null-position"),
        pytest.param({"titel": "typo"}, id="unknown-field"),
        pytest.param({"position": -1}, id="negative-position"),
        pytest.param({"title": ""}, id="empty-title"),
        pytest.param({"status": "blocked"}, id="invalid-status"),
    ],
)
async def test_invalid_task_updates_are_rejected(client, team, board, task, body):
    r = await _patch(client, team, board, task["id"], body)
    assert r.status_code == 422


async def test_explicit_null_unassigns_and_a_member_can_be_reassigned(client, team, board):
    made = await create_task(
        client,
        team.workspace_id,
        board,
        team.member.headers,
        "Assigned",
        priority="high",
        assignee_id=str(team.admin.id),
    )
    r = await _patch(client, team, board, made["id"], {"assignee_id": None})
    assert r.status_code == 200
    assert r.json()["assignee_id"] is None
    assert r.json()["priority"] == "high"

    r = await _patch(client, team, board, made["id"], {"assignee_id": str(team.owner.id)})
    assert r.status_code == 200
    assert r.json()["assignee_id"] == str(team.owner.id)


async def test_an_outsider_cannot_be_assigned_and_nothing_changes(client, team, board):
    made = await create_task(
        client,
        team.workspace_id,
        board,
        team.member.headers,
        "Assigned",
        assignee_id=str(team.admin.id),
    )
    r = await _patch(client, team, board, made["id"], {"assignee_id": str(team.outsider.id)})
    assert r.status_code == 400
    again = await _get(client, team, board, made["id"])
    assert again.json()["assignee_id"] == str(team.admin.id)


@pytest.mark.parametrize(
    "field, value",
    [("due_date", "2027-01-15"), ("description", "Some notes")],
)
async def test_nullable_fields_can_be_set_and_cleared(client, team, board, task, field, value):
    r = await _patch(client, team, board, task["id"], {field: value})
    assert r.status_code == 200
    assert r.json()[field] == value

    r = await _patch(client, team, board, task["id"], {field: None})
    assert r.status_code == 200
    assert r.json()[field] is None


# ------------------------------------------------------- the column-move rule
async def test_move_with_no_position_lands_at_the_bottom(client, team, board, columns):
    r = await _patch(client, team, board, columns["T3"], {"status": "done"})
    assert r.status_code == 200
    assert r.json()["status"] == "done"
    assert r.json()["position"] == 2  # done already holds positions 0 and 1


async def test_move_into_an_empty_column_starts_at_zero(client, team, board, columns):
    r = await _patch(client, team, board, columns["T2"], {"status": "review"})
    assert r.status_code == 200
    assert r.json()["status"] == "review"
    assert r.json()["position"] == 0


async def test_resending_the_same_status_is_not_a_move(client, team, board, columns):
    # T5 sits at position 1 in "done". A real move would put it at position 2.
    r = await _patch(client, team, board, columns["T5"], {"status": "done"})
    assert r.status_code == 200
    assert r.json()["status"] == "done"
    assert r.json()["position"] == 1


async def test_move_with_an_explicit_position_keeps_it(client, team, board, columns):
    r = await _patch(client, team, board, columns["T1"], {"status": "review", "position": 5})
    assert r.status_code == 200
    assert r.json()["status"] == "review"
    assert r.json()["position"] == 5


async def test_position_only_update_reorders_inside_the_column(client, team, board, columns):
    r = await _patch(client, team, board, columns["T5"], {"position": 0})
    assert r.status_code == 200
    assert r.json()["status"] == "done"
    assert r.json()["position"] == 0


async def test_a_column_move_is_saved(client, team, board, columns):
    await _patch(client, team, board, columns["T3"], {"status": "done"})
    r = await _get(client, team, board, columns["T3"])
    assert r.json()["status"] == "done"
    assert r.json()["position"] == 2


async def test_a_moved_column_lists_in_position_order(client, team, board, columns):
    await _patch(client, team, board, columns["T2"], {"status": "review"})
    await _patch(client, team, board, columns["T1"], {"status": "review", "position": 5})
    page = await _list(client, team, board, status="review")
    assert page["total"] == 2
    assert [t["title"] for t in page["items"]] == ["T2", "T1"]
    assert [t["position"] for t in page["items"]] == [0, 5]


# ---------------------------------------------------------------- deleting
async def test_member_deletes_a_task(client, team, board, columns):
    url = task_url(team.workspace_id, board, columns["T4"])
    r = await client.delete(url, headers=team.member.headers)
    assert r.status_code == 204
    assert (await _get(client, team, board, columns["T4"])).status_code == 404
    assert (await _list(client, team, board))["total"] == 4


async def test_deleting_a_task_twice(client, team, board, task):
    url = task_url(team.workspace_id, board, task["id"])
    assert (await client.delete(url, headers=team.member.headers)).status_code == 204
    assert (await client.delete(url, headers=team.member.headers)).status_code == 404
