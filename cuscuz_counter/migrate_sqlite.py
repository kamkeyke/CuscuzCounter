"""Copia os dados de um `cuscuz.db` (SQLite) para o PostgreSQL de `DATABASE_URL`.

Uso:
    python -m cuscuz_counter.migrate_sqlite caminho/para/cuscuz.db

Preserva os IDs e acerta as sequences do Postgres. Recusa-se a rodar se o
destino já tiver dados, para não duplicar nada.
"""
from __future__ import annotations

import argparse
import asyncio
from pathlib import Path

from sqlalchemy import func, select, text

from .config import get_database_url
from .data import Database
from .models import CussOccurrence, CussWord, TrackedMessage

BATCH_SIZE = 5000

# Ordem importa por causa das foreign keys.
TABLES = [CussWord.__table__, TrackedMessage.__table__, CussOccurrence.__table__]


async def migrate(sqlite_path: Path) -> None:
    if not sqlite_path.is_file():
        raise SystemExit(f"Arquivo não encontrado: {sqlite_path}")

    source = Database(f"sqlite+aiosqlite:///{sqlite_path.resolve().as_posix()}")
    target = Database(get_database_url())

    if target.dialect != "postgresql":
        raise SystemExit("DATABASE_URL precisa apontar para um PostgreSQL (ex.: a string do Neon).")

    try:
        await target.create_schema()

        async with target.engine.connect() as connection:
            for table in TABLES:
                existing = await connection.scalar(select(func.count()).select_from(table))
                if existing:
                    raise SystemExit(
                        f"O destino já tem dados em {table.name} ({existing} linhas). Abortando."
                    )

        # Uma única transação: ou migra tudo, ou nada.
        async with source.engine.connect() as src, target.engine.begin() as dst:
            for table in TABLES:
                copied = 0
                result = await src.stream(select(table))
                async for batch in result.mappings().partitions(BATCH_SIZE):
                    await dst.execute(table.insert(), [dict(row) for row in batch])
                    copied += len(batch)
                print(f"{table.name}: {copied} linhas copiadas")

            # Inserimos IDs explícitos, então as sequences precisam alcançar o MAX(Id).
            for table_name in ("CussWords", "CussOccurrences"):
                await dst.execute(
                    text(
                        f"""SELECT setval(
                                pg_get_serial_sequence('"{table_name}"', 'Id'),
                                COALESCE((SELECT MAX("Id") FROM "{table_name}"), 1),
                                (SELECT MAX("Id") FROM "{table_name}") IS NOT NULL)"""
                    )
                )

        async with target.engine.connect() as connection:
            for table in TABLES:
                total = await connection.scalar(select(func.count()).select_from(table))
                print(f"[destino] {table.name}: {total} linhas")
    finally:
        await source.dispose()
        await target.dispose()


def main() -> None:
    parser = argparse.ArgumentParser(description="Migra o cuscuz.db (SQLite) para o PostgreSQL.")
    parser.add_argument("sqlite_path", type=Path, help="Caminho do cuscuz.db de origem")
    args = parser.parse_args()
    asyncio.run(migrate(args.sqlite_path))


if __name__ == "__main__":
    main()
