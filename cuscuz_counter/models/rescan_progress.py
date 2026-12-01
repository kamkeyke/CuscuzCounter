from __future__ import annotations

from dataclasses import dataclass


@dataclass(slots=True)
class RescanProgress:
    channels_processed: int = 0
    channels_total: int = 0
    channels_skipped: int = 0
    messages_processed: int = 0
    occurrences_found: int = 0
    current_channel: str = ""
