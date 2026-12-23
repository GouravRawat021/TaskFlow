import pytest

from app.models.enums import ROLE_RANK, Role
from tests.helpers import (
    board_url,
    body_kwargs,
    boards_url,
    member_url,
    members_url,
    task_url,
    tasks_url,
    make_world,
)

RANKS = {"owner": 4, "admin": 3, "member": 2, "viewer": 1}

# (label, builder(team, world) -> (method, url, json body), minimum rank)
ROUTES = [
    ("get-workspace", lambda t, w: ("GET", f"/workspaces/{t.workspace_id}", None), 1),
    ("list-members", lambda t, w: ("GET", members_url(t.workspace_id), None), 1),
    (
        "add-member",
        lambda t, w: (
            "POST",
            members_url(t.workspace_id),
            {"email": t.outsider.email, "role": "member"},
        ),
        3,
    ),
    (
        "change-role",
        lambda t, w: (
            "PATCH",
            member_url(t.workspace_id, t.viewer.id),
            {"role": "member"},
        ),
        3,
    ),
    (
        "remove-member",
        lambda t, w: ("DELETE", member_url(t.workspace_id, t.viewer.id), None),
        3,
    ),
    ("delete-workspace", lambda t, w: ("DELETE", f"/workspaces/{t.workspace_id}", None), 4),
    ("list-boards", lambda t, w: ("GET", boards_url(t.workspace_id), None), 1),
    ("create-board", lambda t, w: ("POST", boards_url(t.workspace_id), {"name": "New"}), 3),
    ("get-board", lambda t, w: ("GET", board_url(t.workspace_id, w.board1), None), 1),
    (
        "rename-board",
        lambda t, w: ("PATCH", board_url(t.workspace_id, w.board1), {"name": "Renamed"}),
        3,
    ),
    ("delete-board", lambda t, w: ("DELETE", board_url(t.workspace_id, w.board1), None), 3),
    ("list-tasks", lambda t, w: ("GET", tasks_url(t.workspace_id, w.board1), None), 1),
    (
        "create-task",
        lambda t, w: ("POST", tasks_url(t.workspace_id, w.board1), {"title": "New"}),
        2,
    ),
    (
        "get-task",
        lambda t, w: ("GET", task_url(t.workspace_id, w.board1, w.task1), None),
        1,
    ),
    (
        "update-task",
        lambda t, w: (
            "PATCH",
            task_url(t.workspace_id, w.board1, w.task1),
            {"title": "Renamed"},
        ),
        2,
    ),
    (
        "delete-task",
        lambda t, w: ("DELETE", task_url(t.workspace_id, w.board1, w.task1), None),
        2,
    ),
]


def _role_cases(allowed):
    return [
        pytest.param(build, role, id=f"{label}-{role}")
        for label, build, min_rank in ROUTES
        for role, rank in RANKS.items()
        if (rank >= min_rank) == allowed
    ]


def _route_cases():
    return [pytest.param(build, id=label) for label, build, _ in ROUTES]


async def _call(client, team, world, build, headers):
    method, url, body = build(team, world)
    return await client.request(method, url, headers=headers, **body_kwargs(body))


# ----------------------------------------------------------- the role ranking
def test_role_ranking_is_in_the_right_order():
    assert (
        ROLE_RANK[Role.OWNER] > ROLE_RANK[Role.ADMIN] > ROLE_RANK[Role.MEMBER] > ROLE_RANK[Role.VIEWER]
    )


# --------------------------------------------------------------- the matrix
@pytest.mark.parametrize("build, role", _role_cases(allowed=False))
async def test_a_role_below_the_minimum_is_refused(client, team, build, role):
    world = await make_world(client, team)
    r = await _call(client, team, world, build, getattr(team, role).headers)
    assert r.status_code == 403


@pytest.mark.parametrize("build, role", _role_cases(allowed=True))
async def test_a_role_at_or_above_the_minimum_is_allowed(client, team, build, role):
    world = await make_world(client, team)
    r = await _call(client, team, world, build, getattr(team, role).headers)
    assert r.status_code in (200, 201, 204), r.text


@pytest.mark.parametrize("build", _route_cases())
async def test_an_outsider_gets_404(client, team, build):
    world = await make_world(client, team)
    r = await _call(client, team, world, build, team.outsider.headers)
    assert r.status_code == 404


@pytest.mark.parametrize("build", _route_cases())
async def test_no_token_gets_401(client, team, build):
    world = await make_world(client, team)
    r = await _call(client, team, world, build, {})
    assert r.status_code == 401


# ------------------------------------------------------ refusals change nothing
async def test_refused_requests_change_nothing(client, team):
    world = await make_world(client, team)
    ws = team.workspace_id
    admin_level = [
        ("POST", members_url(ws), {"email": team.outsider.email, "role": "member"}),
        ("PATCH", member_url(ws, team.admin.id), {"role": "viewer"}),
        ("DELETE", member_url(ws, team.admin.id), None),
        ("POST", boards_url(ws), {"name": "Nope"}),
        ("PATCH", board_url(ws, world.board1), {"name": "Hacked"}),
        ("DELETE", board_url(ws, world.board1), None),
        ("DELETE", f"/workspaces/{ws}", None),
    ]
    for who in (team.member, team.viewer):
        for method, url, body in admin_level:
            r = await client.request(method, url, headers=who.headers, **body_kwargs(body))
            assert r.status_code == 403, f"{who.email}: {method} {url}"

    editing = [
        ("POST", tasks_url(ws, world.board1), {"title": "Nope"}),
        ("PATCH", task_url(ws, world.board1, world.task1), {"title": "Hacked"}),
        ("DELETE", task_url(ws, world.board1, world.task1), None),
    ]
    for method, url, body in editing:
        r = await client.request(method, url, headers=team.viewer.headers, **body_kwargs(body))
        assert r.status_code == 403, f"viewer: {method} {url}"

    members = (await client.get(members_url(ws), headers=team.owner.headers)).json()
    assert {m["email"]: m["role"] for m in members} == {
        team.owner.email: "owner",
        team.admin.email: "admin",
        team.member.email: "member",
        team.viewer.email: "viewer",
    }
    board = await client.get(board_url(ws, world.board1), headers=team.owner.headers)
    assert board.json()["name"] == "Board 1"
    tasks = await client.get(tasks_url(ws, world.board1), headers=team.owner.headers)
    assert tasks.json()["total"] == 1
    assert tasks.json()["items"][0]["title"] == "T1"
