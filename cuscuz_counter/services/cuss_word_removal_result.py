from __future__ import annotations

from enum import Enum, auto


class CussWordRemovalResult(Enum):
    NOT_FOUND = auto()
    DEACTIVATED = auto()
    DELETED = auto()
