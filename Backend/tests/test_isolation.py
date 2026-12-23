"""Cross-workspace (IDOR) attacks.

team.outsider owns workspace B. team.owner owns workspace A. Each attack tries to reach
one workspace's data through the other's URL, or through the wrong board of the same
workspace. Every single one must be a 404, and must change nothing.
"""

import uuid

import pytest

from tests.helpers import (
    board_url,
    body_kwargs,
    boards_url,
    make_world,
    members_url,
    task_url,
    tasks_url,
)

# (id, method, url builder(world), who attacks, json body)
ATTACKS = [
    ("outsider-reads-A-board-via-B", "GET", lambda w: board_url(w.ws_b, w.board1), "outsider", None),
    (
        "outsider-renames-A-board-via-B",
        "PATCH",
        lambda w: board_url(w.ws_b, w.board1),
        "outsider",
        {"name": "Hacked"},
    ),
    (
        "outsider-deletes-A-board-via-B",
        "DELETE",
        lambda w: board_url(w.ws_b, w.board1),
        "outsider",
        None,
    ),
    (
        "outsider-lists-A-tasks-via-B",
        "GET",
        lambda w: tasks_url(w.ws_b, w.board1),
        "outsider",
        None,
    ),
    (
        "outsider-plants-a-task-on-A-board-via-B",
        "POST",
        lambda w: tasks_url(w.ws_b, w.board1),
        "outsider",
        {"title": "Planted"},
    ),
    (
        "outsider-reads-A-task-via-B",
        "GET",
        lambda w: task_url(w.ws_b, w.board1, w.task1),
        "outsider",
        None,
    ),
    (
        "outsider-edits-A-task-via-B",
        "PATCH",
        lambda w: task_url(w.ws_b, w.board1, w.task1),
        "outsider",
        {"title": "Hacked"},
    ),
    (
        "outsider-deletes-A-task-via-B",
        "DELETE",
        lambda w: task_url(w.ws_b, w.board1, w.task1),
        "outsider",
        None,
    ),
    (
        "outsider-reads-A-board-via-A",
        "GET",
        lambda w: board_url(w.ws, w.board1),
        "outsider",
        None,
    ),
    ("owner-reads-B-board-via-A", "GET", lambda w: board_url(w.ws, w.board_b), "owner", None),
    (
        "owner-renames-B-board-via-A",
        "PATCH",
        lambda w: board_url(w.ws, w.board_b),
        "owner",
        {"name": "Hacked"},
    ),
    (
        "owner-deletes-B-board-via-A",
        "DELETE",
        lambda w: board_url(w.ws, w.board_b),
        "owner",
        None,
    ),
    ("owner-lists-B-tasks-via-A", "GET", lambda w: tasks_url(w.ws, w.board_b), "owner", None),
    (
        "owner-plants-a-task-on-B-board-via-A",
        "POST",
        lambda w: tasks_url(w.ws, w.board_b),
        "owner",
        {"title": "Planted"},
    ),
    (
        "owner-reads-B-task-via-A",
        "GET",
        lambda w: task_url(w.ws, w.board_b, w.task_b),
        "owner",
        None,
    ),
    (
        "owner-edits-B-task-through-an-own-board",
        "PATCH",
        lambda w: task_url(w.ws, w.board1, w.task_b),
        "owner",
        {"title": "Hacked"},
    ),
    (
        "owner-deletes-B-task-through-an-own-board",
        "DELETE",
        lambda w: task_url(w.ws, w.board1, w.task_b),
        "owner",
        None,
    ),
    (
        "owner-reads-a-board2-task-via-board1",
        "GET",
        lambda w: task_url(w.ws, w.board1, w.task_a2),
        "owner",
        None,
    ),
    (
        "owner-edits-a-board1-task-via-board2",
        "PATCH",
        lambda w: task_url(w.ws, w.board2, w.task1),
        "owner",
        {"title": "Hacked"},
    ),
    (
        "owner-deletes-a-board1-task-via-board2",
        "DELETE",
        lambda w: task_url(w.ws, w.board2, w.task1),
        "owner",
        None,
    ),
]


@pytest.mark.parametrize(
    "method, build, actor, body",
    [pytest.param(m, b, a, body, id=i) for i, m, b, a, body in ATTACKS],
)
async def test_the_attack_is_a_404(client, team, method, build, actor, body):
    world = await make_world(client, team)
    r = await client.request(
        method, build(world), headers=getattr(team, actor).headers, **body_kwargs(body)
    )
    assert r.status_code == 404


async def test_all_attacks_together_change_nothing(client, team):
    world = await make_world(client, team)
    for attack_id, method, build, actor, body in ATTACKS:
        r = await client.request(
            method, build(world), headers=getattr(team, actor).headers, **body_kwargs(body)
        )
        assert r.status_code == 404, attack_id

    owner, outsider = team.owner.headers, team.outsider.headers
    board1 = await client.get(board_url(world.ws, world.board1), headers=owner)
    assert board1.json()["name"] == "Board 1"
    board_b = await client.get(board_url(world.ws_b, world.board_b), headers=outsider)
    assert board_b.json()["name"] == "Other Team Board"

    for ws, board, headers, title in [
        (world.ws, world.board1, owner, "T1"),
        (world.ws, world.board2, owner, "A2 task"),
        (world.ws_b, world.board_b, outsider, "B task"),
    ]:
        page = await client.get(tasks_url(ws, board), headers=headers)
        assert page.json()["total"] == 1
        assert page.json()["items"][0]["title"] == title


# ------------------------------------------------ 404s must not reveal anything
async def test_a_foreign_board_and_a_random_board_look_identical(client, team):
    world = await make_world(client, team)
    foreign = await client.get(board_url(world.ws, world.board_b), headers=team.owner.headers)
    random_ = await client.get(board_url(world.ws, uuid.uuid4()), headers=team.owner.headers)
    assert foreign.status_code == random_.status_code == 404
    assert foreign.json() == random_.json()


async def test_a_foreign_task_and_a_random_task_look_identical(client, team):
    world = await make_world(client, team)
    foreign = await client.get(
        task_url(world.ws, world.board1, world.task_a2), headers=team.owner.headers
    )
    random_ = await client.get(
        task_url(world.ws, world.board1, uuid.uuid4()), headers=team.owner.headers
    )
    assert foreign.status_code == random_.status_code == 404
    assert foreign.json() == random_.json()


async def test_a_real_workspace_and_a_random_one_look_identical_to_an_outsider(client, team):
    real = await client.get(boards_url(team.workspace_id), headers=team.outsider.headers)
    random_ = await client.get(boards_url(uuid.uuid4()), headers=team.outsider.headers)
    assert real.status_code == random_.status_code == 404
    assert real.json() == random_.json()


# ------------------------------------------- belonging to two workspaces
async def test_a_member_of_two_workspaces_cannot_cross_them(client, team):
    world = await make_world(client, team)
    # team.member is a plain member of A. Make them an admin of B as well.
    r = await client.post(
        members_url(world.ws_b),
        json={"email": team.member.email, "role": "admin"},
        headers=team.outsider.headers,
    )
    assert r.status_code == 201
    mine = team.member.headers

    # B's admin rights do not reach A's data through B's URL...
    assert (await client.get(board_url(world.ws_b, world.board1), headers=mine)).status_code == 404
    assert (
        await client.get(task_url(world.ws_b, world.board1, world.task1), headers=mine)
    ).status_code == 404
    assert (
        await client.patch(
            task_url(world.ws_b, world.board1, world.task1), json={"title": "x"}, headers=mine
        )
    ).status_code == 404
    # ...nor B's data through A's URL
    assert (await client.get(board_url(world.ws, world.board_b), headers=mine)).status_code == 404

    # In A they are still only a member (cannot rename a board). In B they are an admin.
    renamed_in_a = await client.patch(
        board_url(world.ws, world.board1), json={"name": "x"}, headers=mine
    )
    assert renamed_in_a.status_code == 403
    renamed_in_b = await client.patch(
        board_url(world.ws_b, world.board_b), json={"name": "Renamed by admin"}, headers=mine
    )
    assert renamed_in_b.status_code == 200
