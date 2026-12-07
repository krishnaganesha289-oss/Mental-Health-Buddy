"""Build the opt-in context used for AI personalisation."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from database.db import Database
from modules.memory import memory_context
from modules.mood_tracker import mood_context
from modules.profile import get_profile, profile_context


@dataclass(frozen=True)
class PersonalContext:
    """Approved, aggregate context for one conversation turn."""

    profile_summary: str | None = None
    mood_summary: str | None = None
    memory_summary: str | None = None

    @property
    def has_context(self) -> bool:
        return bool(self.profile_summary or self.mood_summary or self.memory_summary)

    def prompt_block(self) -> str | None:
        """Return a prompt-ready block, or None when nothing is available."""
        parts = [
            part
            for part in (self.profile_summary, self.mood_summary, self.memory_summary)
            if part
        ]
        return "\n\n".join(parts) if parts else None


def build_personal_context(
    db: Database,
    *,
    days: int = 14,
    today: str | date | None = None,
) -> PersonalContext:
    """Combine confirmed profile, recent aggregate mood signals, and consented memories.

    Journal entries and raw conversation text are deliberately excluded.
    """
    profile = get_profile(db)
    return PersonalContext(
        profile_summary=profile_context(profile),
        mood_summary=mood_context(db, days=days, today=today),
        memory_summary=memory_context(db),
    )
