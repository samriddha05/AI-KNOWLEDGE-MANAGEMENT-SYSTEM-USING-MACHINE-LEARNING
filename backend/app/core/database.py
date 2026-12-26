import os
from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from app.config import settings
from app.models.schema import Base, Workspace

# Ensure local data directory exists if using local sqlite or upload storage
os.makedirs("./data", exist_ok=True)
os.makedirs(settings.DATA_UPLOAD_DIR, exist_ok=True)

# Prepare database URL
db_url = settings.DATABASE_URL
# Handle SQLite path adjustment
if "sqlite" in db_url:
    connect_args = {"check_same_thread": False}
else:
    connect_args = {}

engine = create_async_engine(
    db_url,
    echo=False,
    connect_args=connect_args
)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False
)

DEFAULT_WORKSPACES = [
    (
        settings.DEFAULT_WORKSPACE,
        "Default Workspace",
        "Default team workspace for general knowledge documents.",
    ),
    (
        "engineering",
        "Engineering",
        "Technical architecture, runbooks, and engineering documentation.",
    ),
    (
        "product",
        "Product",
        "Product specifications, roadmaps, and customer research.",
    ),
]


async def init_db():
    """Initializes tables and seeds default workspaces if not present."""
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with AsyncSessionLocal() as session:
        for ws_id, ws_name, ws_desc in DEFAULT_WORKSPACES:
            existing = await session.get(Workspace, ws_id)
            if not existing:
                session.add(
                    Workspace(
                        id=ws_id,
                        name=ws_name,
                        description=ws_desc,
                    )
                )
        await session.commit()

async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Dependency for providing database sessions to API routes."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()
