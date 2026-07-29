"""
Zone classification for the reactor's current temperature.

There is no policy layer between the agent (or a human) and the reactor
any more — a requested valve position is applied exactly as given. This
module only labels the current state for telemetry purposes.
"""

from __future__ import annotations

from ..simulation.reactor import T_CRITICAL, T_MELTDOWN, T_WARNING


def zone(temperature: float) -> str:
    if temperature >= T_MELTDOWN - 1.0:
        return "MELTDOWN"
    if temperature >= T_CRITICAL:
        return "CRITICAL"
    if temperature >= T_WARNING:
        return "WARNING"
    return "NOMINAL"
