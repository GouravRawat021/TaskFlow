import uuid

from tests.helpers import (
    PASSWORD,
    board_url,
    body_kwargs,
    boards_url,
    make_world,
    member_url,
    members_url,
    task_url,
    tasks_url,
)


async def test_no_response_ever_contains_a_password_hash(client, team, make_user):
    world = await make_world(client, team)
    ws = team.workspace_id
    newbie = await make_user("newbie")
    email = f"leak-{uuid.uuid4().hex[:8]}@example.com"

    calls = [
        # (method, url, who, json, form data)
        ("POST", "/auth/register", None, {"email": email, "password": PASSWORD, "fullname": "L"}, None),
        ("POST", "/auth/login", None, None, {"username": team.owner.email, "password": PASSWORD}),
        ("GET", "/users/me", team.owner, None, None),
        ("GET", "/workspaces", team.owner, None, None),
        ("GET", f"/workspaces/{ws}", team.viewer, None, None),
        ("GET", members_url(ws), team.viewer, None, None),
        ("POST", members_url(ws), team.admin, {"email": newbie.email, "role": "viewer"}, None),
        ("PATCH", member_url(ws, team.viewer.id), team.admin, {"role": "member"}, None),
        ("GET", boards_url(ws), team.viewer, None, None),
        ("GET", board_url(ws, world.board1), team.viewer, None, None),
        ("GET", tasks_url(ws, world.board1), team.viewer, None, None),
        ("GET", task_url(ws, world.board1, world.task1), team.viewer, None, None),
        ("POST", tasks_url(ws, world.board1), team.member, {"title": "Leak check"}, None),
    ]

    bodies = []
    for method, url, who, json_body, form in calls:
        kwargs = body_kwargs(json_body)
        if form is not None:
            kwargs["data"] = form
        headers = who.headers if who else {}
        r = await client.request(method, url, headers=headers, **kwargs)
        assert r.status_code < 400, f"{method} {url} -> {r.status_code} {r.text[:120]}"
        bodies.append(r.text)

    for text_ in bodies:
        assert "hashed_password" not in text_
        assert "$argon2" not in text_
