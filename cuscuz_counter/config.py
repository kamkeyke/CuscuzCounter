from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def load_token() -> str:
    """Lê o token do bot (equivalente ao user-secrets `Discord:Token` do C#)."""
    load_dotenv(PROJECT_ROOT / ".env")

    token = os.getenv("DISCORD_TOKEN")
    if not token:
        raise RuntimeError(
            "Discord token not configured. "
            "Defina DISCORD_TOKEN no arquivo .env ou nas variáveis de ambiente."
        )
    return token


def get_database_url() -> str:
    """URL do banco.

    - `DATABASE_URL` definida (ex.: a connection string do Neon) -> PostgreSQL.
    - Caso contrário -> SQLite local (`cuscuz.db` ou `CUSCUZ_DB_PATH`), como no C#.
    """
    load_dotenv(PROJECT_ROOT / ".env")

    url = os.getenv("DATABASE_URL")
    if url:
        return url

    custom = os.getenv("CUSCUZ_DB_PATH")
    path = Path(custom).expanduser().resolve() if custom else PROJECT_ROOT / "cuscuz.db"
    return f"sqlite+aiosqlite:///{path.as_posix()}"
