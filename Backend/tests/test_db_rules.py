"""Rules enforced by the database itself: foreign-key actions, defaults and constraints."""

import uuid

import pytest
from sqlalchemy import delete, func, select, text
from sqlalchemy.exc import IntegrityError

from app.models.board import Board
from app.models.task import Task
from app.models.user import User
from app.models.workspace_member import WorkspaceMember
from tests.helpers import (
    board_url,
    create_board,
    create_task,
    member_url,
    members_url,
    task_url,
    tasks_url,
)


async def _count(db, model, *conditions):
    result = await db.execute(select(func.count()).select_from(model).where(*conditions))
    return result.scalar_one()


# ------------------------------------------------ deleting a user: SET NULL
async def test_deleting_a_user_keeps_their_tasks_and_nulls_the_links(
    client, team, make_user, db
):
    ws = team.workspace_id
    frank = await make_user("frank")
    added = await client.post(
        members_url(ws),
        json={"email": frank.email, "role": "member"},
        headers=team.owner.headers,
    )
    assert added.status_code == 201
    board = await create_board(client, ws, team.admin.headers)
    made = await create_task(
        client, ws, board, frank.headers, "Frank's task", assignee_id=str(frank.id)
    )
    assert made["created_by"] == str(frank.id)
    assert made["assignee_id"] == str(frank.id)

    await db.execute(delete(User).where(User.id == frank.id))
    await db.commit()

    r = await client.get(task_url(ws, board, made["id"]), headers=team.owner.headers)
    assert r.status_code == 200
    assert r.json()["created_by"] is None
    assert r.json()["assignee_id"] is None


async def test_deleting_a_user_removes_their_membership(client, team, make_user, db):
    ws = team.workspace_id
    frank = await make_user("frank")
    await client.post(
        members_url(ws),
        json={"email": frank.email, "role": "member"},
        headers=team.owner.headers,
    )
    await db.execute(delete(User).where(User.id == frank.id))
    await db.commit()

    listed = await client.get(members_url(ws), headers=team.owner.headers)
    assert frank.email not in {m["email"] for m in listed.json()}
    assert len(listed.json()) == 4
    assert (await client.get("/users/me", headers=frank.headers)).status_code == 401


# -------------------------------------------- a workspace owner: RESTRICT
async def test_a_user_who_owns_a_workspace_cannot_be_deleted(team, db):
    with pytest.raises(IntegrityError):
        await db.execute(delete(User).where(User.id == team.owner.id))
        await db.commit()
    await db.rollback()


# ------------------------------------------------------------- CASCADE
async def test_removing_a_member_keeps_the_tasks_they_created(client, team):
    ws = team.workspace_id
    board = await create_board(client, ws, team.admin.headers)
    made = await create_task(client, ws, board, team.member.headers, "Mine")

    removed = await client.delete(member_url(ws, team.member.id), headers=team.admin.headers)
    assert removed.status_code == 204

    r = await client.get(task_url(ws, board, made["id"]), headers=team.owner.headers)
    assert r.status_code == 200
    assert r.json()["created_by"] == str(team.member.id)


async def test_deleting_a_board_deletes_its_tasks_only(client, team, db):
    ws = team.workspace_id
    doomed = await create_board(client, ws, team.admin.headers, "Doomed")
    survivor = await create_board(client, ws, team.admin.headers, "Survivor")
    await create_task(client, ws, doomed, team.member.headers, "Goes")
    await create_task(client, ws, survivor, team.member.headers, "Stays")
    assert await _count(db, Task, Task.board_id == uuid.UUID(doomed)) == 1

    r = await client.delete(board_url(ws, doomed), headers=team.admin.headers)
    assert r.status_code == 204

    assert await _count(db, Task, Task.board_id == uuid.UUID(doomed)) == 0
    assert await _count(db, Task, Task.board_id == uuid.UUID(survivor)) == 1


async def test_deleting_a_workspace_removes_boards_tasks_and_memberships(client, team, db):
    ws = team.workspace_id
    board = await create_board(client, ws, team.admin.headers)
    await create_task(client, ws, board, team.member.headers, "T1")
    assert await _count(db, WorkspaceMember, WorkspaceMember.workspace_id == uuid.UUID(ws)) == 4

    r = await client.delete(f"/workspaces/{ws}", headers=team.owner.headers)
    assert r.status_code == 204

    assert await _count(db, WorkspaceMember, WorkspaceMember.workspace_id == uuid.UUID(ws)) == 0
    assert await _count(db, Board, Board.workspace_id == uuid.UUID(ws)) == 0
    assert await _count(db, Task, Task.board_id == uuid.UUID(board)) == 0


async def test_deleting_a_workspace_leaves_other_workspaces_alone(client, team, make_user, db):
    other_owner = await make_user("other-owner")
    other_ws = (
        await client.post("/workspaces", json={"name": "Other"}, headers=other_owner.headers)
    ).json()["id"]
    other_board = await create_board(client, other_ws, other_owner.headers)
    await create_task(client, other_ws, other_board, other_owner.headers, "Safe")

    await client.delete(f"/workspaces/{team.workspace_id}", headers=team.owner.headers)

    assert await _count(db, Board, Board.workspace_id == uuid.UUID(other_ws)) == 1
    assert await _count(db, Task, Task.board_id == uuid.UUID(other_board)) == 1
    page = await client.get(tasks_url(other_ws, other_board), headers=other_owner.headers)
    assert page.json()["total"] == 1


# ------------------------------------------------------ stored values
async def test_enum_values_are_stored_as_lowercase_text(client, team, db):
    ws = team.workspace_id
    board = await create_board(client, ws, team.admin.headers)
    await create_task(
        client, ws, board, team.member.headers, "T", status="in_progress", priority="high"
    )
    row = (await db.execute(text("SELECT status, priority FROM tasks"))).one()
    assert tuple(row) == ("in_progress", "high")

    roles = (await db.execute(text("SELECT role FROM workspace_members"))).scalars().all()
    assert set(roles) == {"owner", "admin", "member", "viewer"}


async def test_server_defaults_fill_status_priority_and_position(client, team, db):
    board = await create_board(client, team.workspace_id, team.admin.headers)
    task_id = uuid.uuid4()
    await db.execute(
        text("INSERT INTO tasks (id, board_id, title) VALUES (:id, :board, 'raw insert')"),
        {"id": task_id, "board": uuid.UUID(board)},
    )
    await db.commit()

    row = (
        await db.execute(
            text("SELECT status, priority, position FROM tasks WHERE id = :id"), {"id": task_id}
        )
    ).one()
    assert tuple(row) == ("todo", "medium", 0)


# --------------------------------------------------------- constraints
async def test_membership_primary_key_rejects_a_duplicate(team, db):
    with pytest.raises(IntegrityError):
        await db.execute(
            text(
                "INSERT INTO workspace_members (workspace_id, user_id, role) "
                "VALUES (:ws, :user, 'viewer')"
            ),
            {"ws": uuid.UUID(team.workspace_id), "user": team.member.id},
        )
        await db.commit()
    await db.rollback()


async def test_user_email_is_unique_in_the_database(team, db):
    with pytest.raises(IntegrityError):
        await db.execute(
            text(
                "INSERT INTO users (id, email, hashed_password, fullname, is_active) "
                "VALUES (:id, :email, 'x', 'Duplicate', true)"
            ),
            {"id": uuid.uuid4(), "email": team.owner.email},
        )
        await db.commit()
    await db.rollback()
