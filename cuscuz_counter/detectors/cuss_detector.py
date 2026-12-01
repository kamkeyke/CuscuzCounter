from __future__ import annotations

import re
from collections.abc import Iterable


class CussDetector:
    """Detecta xingamentos por servidor usando uma regex compilada por guild."""

    def __init__(self) -> None:
        self._patterns: dict[int, re.Pattern[str]] = {}

    def update_vocabulary(self, guild_id: int, words: Iterable[str]) -> None:
        # Distinct case-insensitive (mantém a primeira ocorrência).
        distinct: dict[str, str] = {}
        for word in words:
            if word and word.strip():
                distinct.setdefault(word.lower(), word)

        # Palavras maiores primeiro, para "fodase" ganhar de "foda".
        ordered = sorted(distinct.values(), key=len, reverse=True)
        alternatives = "|".join(re.escape(word) for word in ordered)

        self._patterns[guild_id] = re.compile(
            r"(?!)" if not alternatives else rf"\b(?:{alternatives})\b",
            re.IGNORECASE,
        )

    def detect(self, guild_id: int, message: str) -> list[str]:
        pattern = self._patterns.get(guild_id)
        if pattern is None:
            return []

        return [match.group(0).lower() for match in pattern.finditer(message)]
