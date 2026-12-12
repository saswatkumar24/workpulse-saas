import os
import tempfile
from typing import AsyncGenerator

import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

_tmp = tempfile.mkdtemp(prefix="wp_saas_test_")
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{_tmp}/saas_test.db"
os.environ["ADMIN_SECRET"] = "test-saas-secret-key-at-least-32-chars"

from app.database import Base, get_db  # noqa: E402
from app.seed import seed_demo_data  # noqa: E402
from main import app  # noqa: E402

test_engine = create_async_engine(os.environ["DATABASE_URL"], echo=False)
TestSessionLocal = async_sessionmaker(bind=test_engine, class_=AsyncSession, expire_on_commit=False, autoflush=False)


async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
    async with TestSessionLocal() as session:
        yield session


app.dependency_overrides[get_db] = override_get_db


@pytest_asyncio.fixture(scope="session", autouse=True)
async def setup_db():
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    async with TestSessionLocal() as session:
        await seed_demo_data(session)
    yield
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)


@pytest_asyncio.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac
