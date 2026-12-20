import asyncio
import uuid
from dataclasses import dataclass

import httpx
import pytest
import pytest_asyncio
from sqlalchemy import text
from sqlalchemy.engine import make_url
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

from app import models  # noqa: F401  (registers every table on Base.metadata)
from app.core.config import get_settings
from app.core.security import create_access_token, hash_password
from app.db.base import Base
from app.db.sessions import get_db
from app.main import app as fastapi_app
from app.models.enums import Role
from app.repositories import user_repo
from app.schemas.workspace import MemberAdd, WorkspaceCreate
from app.services import workspace_service

PASSWORD = "StrongPass123"
PASSWORD_HASH = hash_password(PASSWORD)  # hashed once; Argon2 is deliberately slow


def _test_url() -> str:
    """Safety guard: refuse to run against anything that is not a *_test database."""
    settings = get_settings()
    url = settings.TEST_DATABASE_URL
    if not url:
        pytest.exit("TEST_DATABASE_URL is not set. Refusing to run.", returncode=2)
    name = make_url(url).database or ""
    if not name.endswith("_test") or url == settings.DATABASE_URL:
        pytest.exit(
            f"Refusing to run: '{name}' is not a dedicated *_test database.", returncode=2
        )
    return url


@pytest.fixture(scope="session", autouse=True)
def database():
    """Create all tables once per run, and drop them at the end."""
    url = _test_url()

    async def reset(create: bool):
        eng = create_async_engine(url, poolclass=NullPool)
        async with eng.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)
            if create:
                await conn.run_sync(Base.metadata.create_all)
        await eng.dispose()

    asyncio.run(reset(create=True))
    yield
    asyncio.run(reset(create=False))


@pytest_asyncio.fixture
async def engine():
    """A fresh engine per test. NullPool avoids 'attached to a different loop' errors.
    After the test, every table is emptied so tests never see each other's data."""
    eng = create_async_engine(_test_url(), poolclass=NullPool)
    yield eng
    tables = ", ".join(f'"{t.name}"' for t in Base.metadata.sorted_tables)
    async with eng.begin() as conn:
        await conn.execute(text(f"TRUNCATE {tables} CASCADE"))
    await eng.dispose()


@pytest_asyncio.fixture
async def session_factory(engine):
    return async_sessionmaker(engine, expire_on_commit=False)


@pytest_asyncio.fixture
async def db(session_factory):
    """A session for tests that want to prepare or inspect data directly."""
    async with session_factory() as session:
        yield session


@pytest_asyncio.fixture
async def client(session_factory):
    """An HTTP client talking to the real app, wired to the TEST database."""

    async def override_get_db():
        async with session_factory() as session:
            yield session

    fastapi_app.dependency_overrides[get_db] = override_get_db
    transport = httpx.ASGITransport(app=fastapi_app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
    fastapi_app.dependency_overrides.clear()


@dataclass
class Person:
    id: uuid.UUID
    email: str
    headers: dict


@pytest_asyncio.fixture
async def make_user(session_factory):
    """Returns a function that creates a user and gives back their id, email and auth headers.
    It skips /auth/register and /auth/login, so no slow hashing happens per test."""

    async def _make(name: str, *, active: bool = True) -> Person:
        email = f"{name}-{uuid.uuid4().hex[:6]}@example.com"
        async with session_factory() as s:
            user = await user_repo.create(
                s, email=email, hashpassword=PASSWORD_HASH, fullname=name.title()
            )
            if not active:
                user.is_active = False
            await s.commit()
            user_id = user.id
        token = create_access_token(str(user_id))
        return Person(id=user_id, email=email, headers={"Authorization": f"Bearer {token}"})

    return _make


@dataclass
class Team:
    workspace_id: str
    owner: Person
    admin: Person
    member: Person
    viewer: Person
    outsider: Person


@pytest_asyncio.fixture
async def team(make_user, session_factory):
    """A ready-made cast: one workspace with an owner, admin, member and viewer, plus an outsider."""
    owner = await make_user("owner")
    admin = await make_user("admin")
    member = await make_user("member")
    viewer = await make_user("viewer")
    outsider = await make_user("outsider")

    async with session_factory() as s:
        owner_row = await user_repo.get_by_id(s, owner.id)
        ws = await workspace_service.create_workspace(
            s, owner_row, WorkspaceCreate(name="Test Team")
        )
        for person, role in ((admin, Role.ADMIN), (member, Role.MEMBER), (viewer, Role.VIEWER)):
            await workspace_service.add_member(s, ws.id, MemberAdd(email=person.email, role=role))
        workspace_id = str(ws.id)

    return Team(workspace_id, owner, admin, member, viewer, outsider)