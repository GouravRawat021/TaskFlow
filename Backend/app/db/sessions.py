from collections.abc import AsyncGenerator
from sqlalchemy.ext.asyncio import async_session,async_sessionmaker,create_async_engine

from app.core.config import get_settings

settings = get_settings()

engine = create_async_engine(
    settings.DATABASE_URL,
    echo=True,
    pool_pre_ping = True
    )

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    expire_on_commit=False
)

async def get_db() -> AsyncGenerator[async_session,None]:
    async with AsyncSessionLocal() as session:
        yield session

