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


def get_database_path() -> Path:
    """Mesmo local do C#: `cuscuz.db` na raiz do projeto (ou CUSCUZ_DB_PATH)."""
    custom = os.getenv("CUSCUZ_DB_PATH")
    if custom:
        return Path(custom).expanduser().resolve()
    return PROJECT_ROOT / "cuscuz.db"
