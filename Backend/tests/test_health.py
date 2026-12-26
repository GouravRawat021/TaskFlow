import pytest

from app.core.config import get_settings

EXPECTED_PATHS = [
    "/health",
    "/auth/register",
    "/auth/login",
    "/auth/refresh",
    "/auth/logout",
    "/users/me",
    "/workspaces",
    "/workspaces/{workspace_id}",
    "/workspaces/{workspace_id}/members",
    "/workspaces/{workspace_id}/members/{user_id}",
    "/workspaces/{workspace_id}/boards",
    "/workspaces/{workspace_id}/boards/{board_id}",
    "/workspaces/{workspace_id}/boards/{board_id}/tasks",
    "/workspaces/{workspace_id}/boards/{board_id}/tasks/{task_id}",
]


async def test_health(client):
    r = await client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


async def test_swagger_ui_and_openapi_schema_are_served(client):
    assert (await client.get("/docs")).status_code == 200
    assert (await client.get("/openapi.json")).status_code == 200


@pytest.mark.parametrize("path", EXPECTED_PATHS)
async def test_endpoint_is_registered(client, path):
    schema = (await client.get("/openapi.json")).json()
    assert path in schema["paths"]


def _allowed_origin():
    return get_settings().CORS_ORIGINS.split(",")[0].strip()


async def test_cors_allows_the_configured_origin(client):
    origin = _allowed_origin()
    r = await client.options(
        "/auth/login",
        headers={"Origin": origin, "Access-Control-Request-Method": "POST"},
    )
    assert r.status_code == 200
    assert r.headers.get("access-control-allow-origin") == origin


async def test_cors_gives_unknown_origins_nothing(client):
    r = await client.options(
        "/auth/login",
        headers={"Origin": "http://evil.example", "Access-Control-Request-Method": "POST"},
    )
    assert "access-control-allow-origin" not in r.headers
