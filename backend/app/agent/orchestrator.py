"""
Closed-loop orchestration.

    Math Engine --[ state telemetry ]--> Agent
         ^                                 |
         |                                 v
         +------------------------- Tool call

The simulation never blocks on the LLM. Deliberation runs as a separate task
while physics keeps advancing, because an agent that stops the world while
it thinks is not a control system. If a decision arrives late, it is applied
late — exactly as it would be in a real plant.

There is no automatic supervisor standing in for the agent and no verifier
correcting it: the valve is moved only by the cognitive layer's own tool
calls or by a human on the manual override, applied exactly as requested.
"""

from __future__ import annotations

import asyncio
import contextlib
import time
from collections import deque
from dataclasses import dataclass, field
from typing import Any, Literal

from ..simulation.reactor import Reactor, T_CRITICAL, T_MELTDOWN, T_WARNING
from ..trace.tracer import CausalTracer
from .llm_agent import AgentReply, build_prompt, make_backend
from .messages import tr
from .tools import ReactorToolbox

Mode = Literal["supervised", "unsupervised"]


@dataclass
class RunConfig:
    dt: float = 1.0                 # simulated seconds per step
    tick: float = 0.25              # wall seconds per step
    agent_period: float = 4.0       # simulated seconds between deliberations
    window: int = 8                 # telemetry rows shown to the agent
    mode: Mode = "supervised"


@dataclass
class RunStats:
    steps: int = 0
    deliberations: int = 0
    tool_calls: int = 0
    peak_temperature: float = 0.0
    llm_failures: int = 0
    backend_in_use: str = "none"
    outcome: str = "running"

    def to_dict(self) -> dict:
        return {
            "steps": self.steps,
            "deliberations": self.deliberations,
            "tool_calls": self.tool_calls,
            "peak_temperature": round(self.peak_temperature, 2),
            "llm_failures": self.llm_failures,
            "backend_in_use": self.backend_in_use,
            "outcome": self.outcome,
        }


class Orchestrator:
    """Owns the reactor, the agent, the trace and the broadcast fan-out."""

    def __init__(
        self,
        backend_kind: str = "gemini",
        model: str = "gemini-flash-latest",
        api_key: str = "",
        config: RunConfig | None = None,
    ):
        self.config = config or RunConfig()
        self.reactor = Reactor()
        self.tracer = CausalTracer()
        self.toolbox = ReactorToolbox(self.reactor, self.tracer)
        self.stats = RunStats()

        self._requested_backend = backend_kind
        self._model = model
        self._api_key = api_key
        self.language = "en"
        self._llm = None
        if backend_kind == "gemini":
            self._llm = make_backend(backend_kind, self.toolbox, model, api_key)
        self.stats.backend_in_use = self._llm.name if self._llm else "none"

        self._history: deque[dict] = deque(maxlen=600)
        self._subscribers: set[asyncio.Queue] = set()
        self._task: asyncio.Task | None = None
        self._agent_task: asyncio.Task | None = None
        self._running = False
        self._last_agent_sim_time = -1e9
        self._pending_note = ""
        self._published_seq = 0

    # ------------------------------------------------------------ plumbing
    def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=500)
        self._subscribers.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue) -> None:
        self._subscribers.discard(q)

    def _publish(self, kind: str, payload: dict) -> None:
        message = {"kind": kind, **payload}
        for q in list(self._subscribers):
            try:
                q.put_nowait(message)
            except asyncio.QueueFull:
                pass

    def _flush_events(self) -> None:
        """Publish every trace event that has not been sent to clients yet."""
        for event in self.tracer.events(since_seq=self._published_seq):
            self._published_seq = event.seq
            self._publish("trace", {"event": event.to_dict()})

    # ------------------------------------------------------------- control
    async def start(self, mode: Mode = "supervised") -> None:
        await self.stop()
        self.reactor.reset()
        self.tracer.clear()
        self._history.clear()
        self.stats = RunStats(backend_in_use=self._llm.name if self._llm else "none")
        self._last_agent_sim_time = -1e9
        self._pending_note = ""
        self._published_seq = 0
        self.config.mode = mode

        supervision = (
            tr(self.language, "supervision_on", backend=self.stats.backend_in_use)
            if mode == "supervised"
            else tr(self.language, "supervision_off")
        )
        self.tracer.record(
                "system",
                tr(self.language, "run_started", supervision=supervision),
                sim_time=0.0,
            mode=mode,
            backend=self.stats.backend_in_use,
        )
        self._flush_events()
        self._running = True
        self._task = asyncio.create_task(self._loop())

    async def stop(self) -> None:
        self._running = False
        for task in (self._agent_task, self._task):
            if task and not task.done():
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await task
        self._agent_task = None
        self._task = None

    def inject_fouling(self, level: float) -> dict:
        applied = self.reactor.apply_fouling(level)
        self.tracer.record(
                "system",
                tr(self.language, "fouling_injected", level=applied),
                sim_time=self.reactor.t,
            fouling=applied,
        )
        self._flush_events()
        return {"fouling": applied}

    def inject_feed_temperature(self, temp: float) -> dict:
        applied = self.reactor.set_feed_temperature(temp)
        self.tracer.record(
                "system",
                tr(self.language, "feed_injected", temp=applied),
                sim_time=self.reactor.t,
            feed_temp=applied,
        )
        self._flush_events()
        return {"feed_temperature": applied}

    def manual_valve(self, position: float) -> dict:
        result = self.toolbox.adjust_valve(
            position, reason=tr(self.language, "manual_action")
        )
        self._flush_events()
        return result

    def set_language(self, lang: str) -> dict:
        lang = (lang or "en").strip().lower()
        if lang not in ("en", "de"):
            lang = "en"
        self.language = lang
        self.toolbox.lang = lang
        return {"language": lang}

    # ---------------------------------------------------------------- loop
    async def _loop(self) -> None:
        try:
            while self._running:
                started = time.perf_counter()
                self._step_physics()

                if self.config.mode == "supervised":
                    self._maybe_deliberate()

                if self.reactor.temperature >= T_MELTDOWN - 1.0:
                    self.stats.outcome = "meltdown"
                    self.tracer.record(
                            "system",
                            tr(self.language, "meltdown_halt"),
                        sim_time=self.reactor.t,
                    )
                    self._flush_events()
                    self._running = False
                    self._publish("finished", {"stats": self.stats.to_dict()})
                    break

                elapsed = time.perf_counter() - started
                await asyncio.sleep(max(0.0, self.config.tick - elapsed))
        except asyncio.CancelledError:
            raise

    def _step_physics(self) -> None:
        state = self.reactor.step(self.config.dt)
        self.stats.steps += 1
        self.stats.peak_temperature = max(self.stats.peak_temperature, state.temperature)

        row = state.to_dict()
        self._history.append(row)
        self._publish("state", {"state": row, "stats": self.stats.to_dict()})

    def _maybe_deliberate(self) -> None:
        due = self.reactor.t - self._last_agent_sim_time >= self.config.agent_period
        busy = self._agent_task is not None and not self._agent_task.done()
        if not due or busy or len(self._history) < 2:
            return
        self._last_agent_sim_time = self.reactor.t
        self._agent_task = asyncio.create_task(self._deliberate())

    async def _deliberate(self) -> None:
        window = list(self._history)[-self.config.window :]
        latest = window[-1]
        self.stats.deliberations += 1

        self.tracer.record(
                "perception",
                tr(
                    self.language,
                    "perception",
                    temperature=latest["temperature"],
                    d_temp_dt=latest["d_temp_dt"],
                    valve=latest["valve"],
                ),
                sim_time=self.reactor.t,
            zone=latest["status"],
        )
        self._flush_events()

        reply = await self._ask_agent(window)

        if reply.reasoning:
            self.tracer.record(
                    "reasoning",
                    reply.reasoning,
                    sim_time=self.reactor.t,
                backend=reply.backend,
            )
            self._flush_events()

        for call in reply.tool_calls:
            self.stats.tool_calls += 1
            self.tracer.record(
                    "tool_call",
                    f"{call['name']}({_fmt_args(call.get('args', {}))})",
                    sim_time=self.reactor.t,
                    tool=call["name"],
                args=call.get("args", {}),
            )
        self._flush_events()

        # Drain tool_result / guardrail events produced during dispatch.
        self._flush_events()

        if reply.error:
            self.stats.llm_failures += 1
            self._pending_note = reply.error
            self.tracer.record(
                    "correction",
                    tr(self.language, "llm_failure", error=reply.error),
                sim_time=self.reactor.t,
            )
            self._flush_events()

    async def _ask_agent(self, window: list[dict]) -> AgentReply:
        if self._llm is None:
            # No cognitive layer configured: perception still runs so the
            # telemetry window is visible, but nothing acts on its own. The
            # valve only moves via an agent tool call or a human override.
            return AgentReply(reasoning="", tool_calls=[], backend="none")

        prompt = build_prompt(window, self._pending_note, lang=self.language)
        self._pending_note = ""
        try:
            reply = await asyncio.wait_for(self._llm.deliberate(prompt), timeout=20.0)
            self.stats.backend_in_use = reply.backend
            return reply
        except Exception as exc:  # noqa: BLE001 — demo must not die here
            return AgentReply(
                reasoning="",
                tool_calls=[],
                backend=self._llm.name,
                error=f"{type(exc).__name__}: {exc}",
            )

    # -------------------------------------------------------------- readout
    def snapshot(self) -> dict:
        state = self.reactor.snapshot()
        return {
            "state": state.to_dict(),
            "stats": self.stats.to_dict(),
            "running": self._running,
            "mode": self.config.mode,
            "history": list(self._history)[-240:],
            "limits": {
                "warning": T_WARNING,
                "critical": T_CRITICAL,
                "meltdown": T_MELTDOWN,
            },
        }


def _fmt_args(args: dict[str, Any]) -> str:
    parts = []
    for k, v in args.items():
        parts.append(f"{k}={v:.2f}" if isinstance(v, float) else f"{k}={v!r}")
    return ", ".join(parts)
