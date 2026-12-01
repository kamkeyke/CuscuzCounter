from __future__ import annotations

from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class CussLeaderboardEntry:
    user_id: int
    occurrences: int


@dataclass(frozen=True, slots=True)
class CussLeaderboardPage:
    total_users: int
    current_page: int
    total_pages: int
    entries: list[CussLeaderboardEntry] = field(default_factory=list)


@dataclass(frozen=True, slots=True)
class CussWordCount:
    word: str
    occurrences: int
    # None no escopo global (o estado de ativação varia entre servidores).
    is_active: bool | None


@dataclass(frozen=True, slots=True)
class CussUserStats:
    total_occurrences: int
    words: list[CussWordCount] = field(default_factory=list)
