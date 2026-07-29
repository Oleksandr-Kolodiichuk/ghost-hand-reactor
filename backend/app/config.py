"""Runtime configuration, read from the environment."""

from __future__ import annotations

import os
from dataclasses import dataclass


def _float(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, default))
    except (TypeError, ValueError):
        return default


@dataclass
class Settings:
    model: str = os.getenv("GHOST_HAND_MODEL", "gemini-flash-latest").strip()
    api_key: str = (
        os.getenv("GOOGLE_API_KEY") or os.getenv("GEMINI_API_KEY") or ""
    ).strip()

    dt: float = _float("GHOST_HAND_DT", 1.0)
    tick: float = _float("GHOST_HAND_TICK", 0.25)
    agent_period: float = _float("GHOST_HAND_AGENT_PERIOD", 4.0)

    cors_origins: str = os.getenv("GHOST_HAND_CORS", "*")

    @property
    def effective_backend(self) -> str:
        """"gemini" if a key is configured, otherwise no cognitive layer at all."""
        return "gemini" if self.api_key else "none"


settings = Settings()
