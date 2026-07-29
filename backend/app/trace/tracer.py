"""
Causal tracing.

Week 13 asks for structured transitions that can be replayed step by step
after a failure. Every perception, thought, tool call and result is
appended here as an immutable record, so a run can be reconstructed exactly
from the trace alone.
"""

from __future__ import annotations

import itertools
import time
from dataclasses import dataclass, field, asdict
from typing import Any, Literal

EventKind = Literal[
    "sim",          # a simulation step
    "perception",   # telemetry handed to the agent
    "reasoning",    # the agent's stated rationale
    "tool_call",    # the agent asked for a tool
    "tool_result",  # what the tool returned
    "correction",   # error fed back into the agent for self-correction
    "system",       # lifecycle messages
]


@dataclass
class TraceEvent:
    seq: int
    wall_time: float
    sim_time: float
    kind: EventKind
    message: str
    payload: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


class CausalTracer:
    """Append-only event log with a bounded in-memory window."""

    def __init__(self, max_events: int = 4000):
        self._counter = itertools.count(1)
        self._events: list[TraceEvent] = []
        self._max = max_events

    def record(
        self,
        kind: EventKind,
        message: str,
        sim_time: float = 0.0,
        **payload: Any,
    ) -> TraceEvent:
        event = TraceEvent(
            seq=next(self._counter),
            wall_time=time.time(),
            sim_time=round(sim_time, 2),
            kind=kind,
            message=message,
            payload=payload,
        )
        self._events.append(event)
        if len(self._events) > self._max:
            del self._events[: len(self._events) - self._max]
        return event

    def events(self, since_seq: int = 0) -> list[TraceEvent]:
        return [e for e in self._events if e.seq > since_seq]

    def replay(self) -> list[dict]:
        """Full ordered transcript, suitable for post-mortem replay."""
        return [e.to_dict() for e in self._events]

    def clear(self) -> None:
        self._events.clear()
        self._counter = itertools.count(1)
