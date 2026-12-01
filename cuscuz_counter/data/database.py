from __future__ import annotations

from pathlib import Path

from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from ..models import Base

SessionFactory = async_sessionmaker[AsyncSession]


class Database:
    """Engine + fábrica de sessões (equivalente ao IDbContextFactory do EF)."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self._engine = create_async_engine(
            f"sqlite+aiosqlite:///{path.as_posix()}",
            connect_args={"timeout": 30},
        )

        # O EF Core liga as foreign keys no SQLite por padrão; aqui precisa ligar na mão.
        @event.listens_for(self._engine.sync_engine, "connect")
        def _enable_foreign_keys(dbapi_connection, _record) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        self.session_factory: SessionFactory = async_sessionmaker(
            self._engine, expire_on_commit=False
        )

    async def create_schema(self) -> None:
        """Cria as tabelas que ainda não existem (não mexe nas que já existem)."""
        async with self._engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

    async def dispose(self) -> None:
        await self._engine.dispose()
