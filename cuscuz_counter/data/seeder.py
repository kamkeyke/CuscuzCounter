from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import CussWord

INITIAL_WORDS = [
    "porra",
    "caralho",
    "merda",
    "puta",
    "puto",
    "foda",
    "fodase",
    "foder",
    "cacete",
    "buceta",
    "cu",
    "desgraça",
    "piranha",
    "inferno",
]


async def seed_guild(session: AsyncSession, guild_id: int) -> None:
    existing = set(
        await session.scalars(
            select(CussWord.word).where(
                CussWord.guild_id == guild_id,
                CussWord.word.in_(INITIAL_WORDS),
            )
        )
    )

    for word in INITIAL_WORDS:
        if word not in existing:
            session.add(CussWord(guild_id=guild_id, word=word))

    await session.commit()
