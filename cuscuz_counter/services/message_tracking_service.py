from __future__ import annotations

from datetime import datetime

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..data import SessionFactory
from ..detectors.cuss_detector import CussDetector
from ..models import CussOccurrence, CussWord, TrackedMessage


class MessageTrackingService:
    def __init__(self, session_factory: SessionFactory, detector: CussDetector) -> None:
        self._session_factory = session_factory
        self._detector = detector

    async def track_message(
        self,
        guild_id: int,
        message_id: int,
        user_id: int,
        channel_id: int,
        timestamp: datetime,
        content: str,
    ) -> None:
        async with self._session_factory() as session:
            already_tracked = await session.scalar(
                select(TrackedMessage.id).where(TrackedMessage.id == message_id)
            )

            if already_tracked is not None:
                await self.update_message(guild_id, message_id, content)
                return

            session.add(
                TrackedMessage(
                    id=message_id,
                    guild_id=guild_id,
                    user_id=user_id,
                    channel_id=channel_id,
                    timestamp=timestamp,
                )
            )

            for word_id in await self._get_word_ids(session, guild_id, content):
                session.add(CussOccurrence(message_id=message_id, cuss_word_id=word_id))

            await session.commit()

    async def update_message(self, guild_id: int, message_id: int, content: str) -> None:
        async with self._session_factory() as session:
            tracked = await session.scalar(
                select(TrackedMessage.id).where(
                    TrackedMessage.id == message_id,
                    TrackedMessage.guild_id == guild_id,
                )
            )

            if tracked is None:
                return

            # Remove todas as ocorrências antigas...
            await session.execute(
                delete(CussOccurrence).where(CussOccurrence.message_id == message_id)
            )

            # ...e registra novamente as ocorrências encontradas.
            for word_id in await self._get_word_ids(session, guild_id, content):
                session.add(CussOccurrence(message_id=message_id, cuss_word_id=word_id))

            await session.commit()

    async def delete_message(self, message_id: int) -> None:
        async with self._session_factory() as session:
            await session.execute(
                delete(CussOccurrence).where(CussOccurrence.message_id == message_id)
            )
            await session.execute(
                delete(TrackedMessage).where(TrackedMessage.id == message_id)
            )
            await session.commit()

    async def rescan_message(
        self,
        guild_id: int,
        message_id: int,
        user_id: int,
        channel_id: int,
        timestamp: datetime,
        content: str,
        clear_disabled: bool,
    ) -> int:
        async with self._session_factory() as session:
            message = await session.get(TrackedMessage, message_id)

            if message is None:
                session.add(
                    TrackedMessage(
                        id=message_id,
                        guild_id=guild_id,
                        user_id=user_id,
                        channel_id=channel_id,
                        timestamp=timestamp,
                    )
                )
            else:
                message.guild_id = guild_id
                message.user_id = user_id
                message.channel_id = channel_id
                message.timestamp = timestamp

                if clear_disabled:
                    # Apaga tudo, inclusive ocorrências de palavras desativadas.
                    await session.execute(
                        delete(CussOccurrence).where(CussOccurrence.message_id == message_id)
                    )
                else:
                    # Só refaz as ocorrências de palavras ativas; preserva as desativadas.
                    active_word_ids = select(CussWord.id).where(
                        CussWord.guild_id == guild_id,
                        CussWord.is_active,
                    )
                    await session.execute(
                        delete(CussOccurrence).where(
                            CussOccurrence.message_id == message_id,
                            CussOccurrence.cuss_word_id.in_(active_word_ids),
                        )
                    )

            word_ids = await self._get_word_ids(session, guild_id, content)

            for word_id in word_ids:
                session.add(CussOccurrence(message_id=message_id, cuss_word_id=word_id))

            await session.commit()
            return len(word_ids)

    async def _get_word_ids(
        self, session: AsyncSession, guild_id: int, content: str
    ) -> list[int]:
        """IDs das palavras detectadas (repetidas contam várias vezes)."""
        detected = self._detector.detect(guild_id, content)
        if not detected:
            return []

        rows = await session.execute(
            select(CussWord.word, CussWord.id).where(
                CussWord.guild_id == guild_id,
                CussWord.is_active,
            )
        )
        word_ids = {word: word_id for word, word_id in rows}

        return [word_ids[word] for word in detected if word in word_ids]
