"""Shared helpers for the test suite: URL builders, token forging, create_* helpers.

These are plain functions (no fixtures), imported with `from tests.helpers import ...`.
"""

import time
from dataclasses import dataclass

import jwt

from app.core.config import get_settings

PASSWORD = "StrongPass123"  # the password conftest.py hashes for make_user()


# ------------------------------------------------------------------- URLs
def members_url(ws):
    return f"/workspaces/{ws}/members"


def member_url(ws, user_id):
    return f"/workspaces/{ws}/members/{user_id}"


def boards_url(ws):
    return f"/workspaces/{ws}/boards"


def board_url(ws, board):
    return f"/workspaces/{ws}/boards/{board}"


def tasks_url(ws, board):
    return f"/workspaces/{ws}/boards/{board}/tasks"


def task_url(ws, board, task):
    return f"/workspaces/{ws}/boards/{board}/tasks/{task}"


# ----------------------------------------------------------------- tokens
def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def raw_token(person):
    """The bare JWT string of a Person built by the make_user fixture."""
    return person.headers["Authorization"].split(" ", 1)[1]


def forge_token(sub, *, type_="access", exp_delta=3600, key=None, alg="HS256"):
    """Build a JWT by hand, so tests can create expired, wrong-type or badly signed tokens."""
    if alg != "none" and key is None:
        key = get_settings().SECRET_KEY
    now = int(time.time())
    payload = {"sub": sub, "type": type_, "iat": now, "exp": now + exp_delta}
    return jwt.encode(payload, key, algorithm=alg)


def statuses_of(outcomes):
    """Sorted status codes from asyncio.gather(..., return_exceptions=True)."""
    return sorted(
        str(o.status_code) if not isinstance(o, BaseException) else f"EXC:{type(o).__name__}"
        for o in outcomes
    )


def body_kwargs(body):
    """json= only when there is a body (DELETE and GET send none)."""
    return {} if body is None else {"json": body}


# ------------------------------------------------------- create-through-the-API
async def create_workspace(client, headers, name="Workspace"):
    r = await client.post("/workspaces", json={"name": name}, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()["id"]


async def create_board(client, ws, headers, name="Board", **extra):
    r = await client.post(boards_url(ws), json={"name": name, **extra}, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()["id"]


async def create_task(client, ws, board, headers, title="Task", **extra):
    r = await client.post(tasks_url(ws, board), json={"title": title, **extra}, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()


@dataclass
class World:
    ws: str  # the team's workspace (A)
    board1: str  # "Board 1" in A, created by the admin
    board2: str  # "Board 2" in A, created by the owner
    ws_b: str  # a second workspace (B), owned by team.outsider
    board_b: str  # "Other Team Board" in B
    task1: str  # "T1" on board1, created by the member
    task_a2: str  # "A2 task" on board2
    task_b: str  # "B task" on board_b


async def make_world(client, team):
    """Two workspaces, two boards in A, one in B, and one task on each of three boards."""
    ws = team.workspace_id
    board1 = await create_board(client, ws, team.admin.headers, "Board 1", description="First")
    board2 = await create_board(client, ws, team.owner.headers, "Board 2")
    ws_b = await create_workspace(client, team.outsider.headers, "Workspace B")
    board_b = await create_board(client, ws_b, team.outsider.headers, "Other Team Board")
    task1 = (await create_task(client, ws, board1, team.member.headers, "T1"))["id"]
    task_a2 = (await create_task(client, ws, board2, team.owner.headers, "A2 task"))["id"]
    task_b = (await create_task(client, ws_b, board_b, team.outsider.headers, "B task"))["id"]
    return World(ws, board1, board2, ws_b, board_b, task1, task_a2, task_b)
