"""
Shared pytest fixtures — in-memory SQLite, no Postgres needed.
The engine and schema are created once per session; each test gets its own
transaction that is rolled back at teardown, keeping tests independent.
"""
import asyncio
from typing import AsyncGenerator

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.enums import RoleName
from app.core.security import hash_password
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.role import Role
from app.models.user import User

TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"


# ── session-scoped engine ──────────────────────────────────────────────────────

@pytest_asyncio.fixture(scope="session")
async def engine():
    eng = create_async_engine(TEST_DATABASE_URL, echo=False)
    async with eng.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield eng
    await eng.dispose()


# ── session-scoped seed (roles + users inserted once) ─────────────────────────

@pytest_asyncio.fixture(scope="session")
async def seeded_engine(engine):
    """Seed roles and users into the shared in-memory DB once per session."""
    SessionLocal = async_sessionmaker(bind=engine, expire_on_commit=False)
    async with SessionLocal() as session:
        for name, desc in [
            (RoleName.ADMIN, "Admin"),
            (RoleName.MANAGER, "Manager"),
            (RoleName.USER, "User"),
        ]:
            session.add(Role(name=name.value, description=desc))
        await session.flush()

        from sqlalchemy import select
        roles = {r.name: r for r in (await session.execute(select(Role))).scalars().all()}

        for full_name, email, role_key in [
            ("Test Admin",   "admin@test.com",   RoleName.ADMIN.value),
            ("Test Manager", "manager@test.com", RoleName.MANAGER.value),
            ("Test User",    "user@test.com",    RoleName.USER.value),
        ]:
            session.add(User(
                full_name=full_name,
                email=email,
                hashed_password=hash_password("Password1"),
                role_id=roles[role_key].id,
            ))
        await session.commit()
    return engine


# ── function-scoped DB session (each test isolated) ───────────────────────────

@pytest_asyncio.fixture
async def db_session(seeded_engine) -> AsyncGenerator[AsyncSession, None]:
    """
    Each test runs inside a SAVEPOINT so all mutations are rolled back.
    The session is handed to the FastAPI app via dependency override.
    """
    connection = await seeded_engine.connect()
    trans = await connection.begin()

    # Wrap in a nested transaction (SAVEPOINT) so we can roll back per-test
    await connection.begin_nested()

    SessionLocal = async_sessionmaker(bind=connection, expire_on_commit=False)
    session = SessionLocal()

    # Re-issue SAVEPOINT after each flush so nested rollbacks work properly
    @event.listens_for(session.sync_session, "after_transaction_end")
    def restart_savepoint(sess, transaction):
        if transaction.nested and not transaction._parent.nested:
            sess.begin_nested()

    yield session

    await session.close()
    await trans.rollback()
    await connection.close()


# ── HTTP client ───────────────────────────────────────────────────────────────

@pytest_asyncio.fixture
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    async def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


# ── Token helpers ─────────────────────────────────────────────────────────────

async def _login(client: AsyncClient, email: str, password: str = "Password1") -> str:
    resp = await client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return resp.json()["access_token"]


@pytest_asyncio.fixture
async def admin_token(client: AsyncClient) -> str:
    return await _login(client, "admin@test.com")


@pytest_asyncio.fixture
async def manager_token(client: AsyncClient) -> str:
    return await _login(client, "manager@test.com")


@pytest_asyncio.fixture
async def user_token(client: AsyncClient) -> str:
    return await _login(client, "user@test.com")
