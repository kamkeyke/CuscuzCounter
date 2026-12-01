from __future__ import annotations

from sqlalchemy import exists, select

from ..data import SessionFactory
from ..detectors.cuss_detector import CussDetector
from ..models import CussOccurrence, CussWord
from .cuss_word_removal_result import CussWordRemovalResult


class CussWordService:
    def __init__(self, session_factory: SessionFactory, detector: CussDetector) -> None:
        self._session_factory = session_factory
        self._detector = detector

    async def get_all(self, guild_id: int) -> list[CussWord]:
        async with self._session_factory() as session:
            result = await session.scalars(
                select(CussWord)
                .where(CussWord.guild_id == guild_id, CussWord.is_active)
                .order_by(CussWord.word)
            )
            return list(result)

    async def add(self, guild_id: int, word: str) -> bool:
        word = word.strip().lower()
        if not word:
            return False

        async with self._session_factory() as session:
            existing = await session.scalar(
                select(CussWord).where(
                    CussWord.guild_id == guild_id,
                    CussWord.word == word,
                )
            )

            if existing is not None:
                if existing.is_active:
                    return False
                existing.is_active = True
            else:
                session.add(CussWord(guild_id=guild_id, word=word))

            await session.commit()

        await self.refresh_detector(guild_id)
        return True

    async def remove(self, guild_id: int, word: str) -> CussWordRemovalResult:
        word = word.strip().lower()
        if not word:
            return CussWordRemovalResult.NOT_FOUND

        async with self._session_factory() as session:
            cuss_word = await session.scalar(
                select(CussWord).where(
                    CussWord.guild_id == guild_id,
                    CussWord.word == word,
                    CussWord.is_active,
                )
            )

            if cuss_word is None:
                return CussWordRemovalResult.NOT_FOUND

            is_being_used = await session.scalar(
                select(exists().where(CussOccurrence.cuss_word_id == cuss_word.id))
            )

            if is_being_used:
                # Tem histórico: só desativa para preservar as ocorrências.
                cuss_word.is_active = False
                await session.commit()
                result = CussWordRemovalResult.DEACTIVATED
            else:
                await session.delete(cuss_word)
                await session.commit()
                result = CussWordRemovalResult.DELETED

        await self.refresh_detector(guild_id)
        return result

    async def refresh_detector(self, guild_id: int) -> None:
        words = await self.get_all(guild_id)
        self._detector.update_vocabulary(guild_id, [w.word for w in words])
