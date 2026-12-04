from __future__ import annotations

import ssl
from typing import Any

from sqlalchemy import event
from sqlalchemy.engine import URL, make_url
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from ..models import Base

SessionFactory = async_sessionmaker[AsyncSession]


def build_engine_config(raw_url: str) -> tuple[URL, dict[str, Any], dict[str, Any]]:
    """Converte a URL (formato Neon/libpq ou SQLAlchemy) em URL + connect_args + opções do engine."""
    if raw_url.startswith("postgres://"):
        raw_url = "postgresql://" + raw_url.removeprefix("postgres://")

    url = make_url(raw_url)

    if url.get_backend_name() == "sqlite":
        return url, {"timeout": 30}, {}

    if url.get_backend_name() != "postgresql":
        raise ValueError(f"Banco não suportado: {url.get_backend_name()}")

    # A connection string do Neon vem com `sslmode=require&channel_binding=require`.
    # São parâmetros do libpq que o asyncpg não entende, então viram connect_args.
    query = dict(url.query)
    sslmode = str(query.pop("sslmode", "require")).lower()
    query.pop("channel_binding", None)
    query.pop("ssl", None)

    connect_args: dict[str, Any] = {
        "timeout": 30,  # tolera o cold start do compute do Neon (scale-to-zero)
    }
    if sslmode in ("disable", "allow"):
        # Só para banco local de desenvolvimento. (Sem isso o asyncpg tentaria TLS por conta própria.)
        connect_args["ssl"] = False
    else:
        # Contexto padrão: criptografa E verifica o certificado do servidor.
        connect_args["ssl"] = ssl.create_default_context()

    url = url.set(drivername="postgresql+asyncpg", query=query)

    engine_options = {
        "pool_size": 5,
        "max_overflow": 5,
        # O Neon suspende o compute ocioso e derruba as conexões: testa antes de usar.
        "pool_pre_ping": True,
        "pool_recycle": 300,
    }
    return url, connect_args, engine_options


class Database:
    """Engine + fábrica de sessões (equivalente ao IDbContextFactory do EF)."""

    def __init__(self, url: str) -> None:
        engine_url, connect_args, options = build_engine_config(url)
        self.dialect = engine_url.get_backend_name()

        self._engine = create_async_engine(engine_url, connect_args=connect_args, **options)

        if self.dialect == "sqlite":
            # O EF Core liga as foreign keys no SQLite por padrão; aqui precisa ligar na mão.
            @event.listens_for(self._engine.sync_engine, "connect")
            def _enable_foreign_keys(dbapi_connection, _record) -> None:
                cursor = dbapi_connection.cursor()
                cursor.execute("PRAGMA foreign_keys=ON")
                cursor.close()

        self.session_factory: SessionFactory = async_sessionmaker(
            self._engine, expire_on_commit=False
        )

    @property
    def engine(self):
        return self._engine

    async def create_schema(self) -> None:
        """Cria as tabelas que ainda não existem (não mexe nas que já existem)."""
        async with self._engine.begin() as connection:
            await connection.run_sync(Base.metadata.create_all)

    async def dispose(self) -> None:
        await self._engine.dispose()
