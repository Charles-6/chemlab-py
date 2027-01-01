"""Reaction intensity tags shared by reaction logic and phenomena.

The tag belongs to the reaction layer.  Phenomenon code consumes its numeric
``strength``; frontend code never chooses or invents intensity.
"""

from __future__ import annotations

from enum import StrEnum


class ReactionIntensity(StrEnum):
    """Qualitative severity of a reaction event."""

    MILD = "mild"
    MODERATE = "moderate"
    VIGOROUS = "vigorous"
    VIOLENT = "violent"

    @property
    def strength(self) -> float:
        """Normalised 0..1 value used by phenomenon logic."""
        return {
            "mild": 0.25,
            "moderate": 0.55,
            "vigorous": 0.80,
            "violent": 1.00,
        }[self.value]

    @property
    def label(self) -> str:
        return {
            "mild": "轻微",
            "moderate": "中等",
            "vigorous": "剧烈",
            "violent": "暴烈",
        }[self.value]

    @classmethod
    def from_strength(cls, strength: float) -> "ReactionIntensity":
        """Map a bounded observable-strength score to the four display bands."""
        value = max(0.0, min(1.0, strength))
        if value < 0.35:
            return cls.MILD
        if value < 0.58:
            return cls.MODERATE
        if value < 0.82:
            return cls.VIGOROUS
        return cls.VIOLENT
