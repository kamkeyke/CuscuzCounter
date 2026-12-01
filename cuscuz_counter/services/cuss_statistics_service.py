from __future__ import annotations

import math

from sqlalchemy import desc, func, select

from ..data import SessionFactory
from ..models import (
    CussLeaderboardEntry,
    CussLeaderboardPage,
    CussOccurrence,
    CussUserStats,
    CussWord,
    CussWordCount,
    TrackedMessage,
)


class CussStatisticsService:
    def __init__(self, session_factory: SessionFactory) -> None:
        self._session_factory = session_factory

    async def get_leaderboard_page(
        self,
        guild_id: int | None,
        page: int = 0,
        page_size: int = 10,
    ) -> CussLeaderboardPage:
        # guild_id None significa Global.
        filters = []
        if guild_id is not None:
            filters.append(TrackedMessage.guild_id == guild_id)

        async with self._session_factory() as session:
            total_users = await session.scalar(
                select(func.count(func.distinct(TrackedMessage.user_id)))
                .select_from(CussOccurrence)
                .join(TrackedMessage, CussOccurrence.message_id == TrackedMessage.id)
                .where(*filters)
            ) or 0

            total_pages = max(1, math.ceil(total_users / page_size))
            page = max(0, min(page, total_pages - 1))

            occurrences = func.count(CussOccurrence.id).label("occurrences")
            rows = await session.execute(
                select(TrackedMessage.user_id, occurrences)
                .select_from(CussOccurrence)
                .join(TrackedMessage, CussOccurrence.message_id == TrackedMessage.id)
                .where(*filters)
                .group_by(TrackedMessage.user_id)
                .order_by(desc(occurrences), TrackedMessage.user_id)
                .offset(page * page_size)
                .limit(page_size)
            )

            entries = [CussLeaderboardEntry(user_id, count) for user_id, count in rows]

        return CussLeaderboardPage(total_users, page, total_pages, entries)

    async def get_user_stats(self, user_id: int, guild_id: int | None) -> CussUserStats:
        filters = [TrackedMessage.user_id == user_id]
        if guild_id is not None:
            filters.append(TrackedMessage.guild_id == guild_id)

        async with self._session_factory() as session:
            total = await session.scalar(
                select(func.count(CussOccurrence.id))
                .select_from(CussOccurrence)
                .join(TrackedMessage, CussOccurrence.message_id == TrackedMessage.id)
                .where(*filters)
            ) or 0

            occurrences = func.count(CussOccurrence.id).label("occurrences")

            if guild_id is not None:
                # Local: agrupamos pela palavra e seu estado de ativação.
                rows = await session.execute(
                    select(CussWord.word, CussWord.is_active, occurrences)
                    .select_from(CussOccurrence)
                    .join(TrackedMessage, CussOccurrence.message_id == TrackedMessage.id)
                    .join(CussWord, CussOccurrence.cuss_word_id == CussWord.id)
                    .where(*filters)
                    .group_by(CussWord.word, CussWord.is_active)
                    .order_by(desc(occurrences), CussWord.word)
                )
                words = [CussWordCount(w, count, bool(active)) for w, active, count in rows]
            else:
                # Global: agrupamos apenas pelo nome da palavra.
                # O estado de ativação pode variar entre servidores.
                rows = await session.execute(
                    select(CussWord.word, occurrences)
                    .select_from(CussOccurrence)
                    .join(TrackedMessage, CussOccurrence.message_id == TrackedMessage.id)
                    .join(CussWord, CussOccurrence.cuss_word_id == CussWord.id)
                    .where(*filters)
                    .group_by(CussWord.word)
                    .order_by(desc(occurrences), CussWord.word)
                )
                words = [CussWordCount(w, count, None) for w, count in rows]

        return CussUserStats(total, words)
