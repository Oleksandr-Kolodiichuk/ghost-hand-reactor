"""
These tests exist to back the claims made in the presentation with numbers
rather than assertions of good intent.
"""

import asyncio

import pytest

from app.agent.orchestrator import Orchestrator, RunConfig
from app.simulation.reactor import (
    Reactor,
    T_CRITICAL,
    T_MELTDOWN,
    T_WARNING,
)


# --------------------------------------------------------------- math engine
def test_unsupervised_reactor_runs_away():
    """Left alone, the plant destroys itself. This is the premise."""
    reactor = Reactor()
    for _ in range(200):
        reactor.step(1.0)
    assert reactor.temperature >= T_MELTDOWN - 1.0


def test_runaway_has_an_induction_phase():
    """
    The excursion is not instantaneous: there is a long, quiet ramp before
    ignition. That window is what the agent is supposed to exploit.
    """
    reactor = Reactor()
    crossed_warning = crossed_critical = None
    for _ in range(220):
        state = reactor.step(1.0)
        if crossed_warning is None and state.temperature >= T_WARNING:
            crossed_warning = state.t
        if crossed_critical is None and state.temperature >= T_CRITICAL:
            crossed_critical = state.t
            break
    assert crossed_warning is not None and crossed_critical is not None
    assert crossed_warning < 120.0
    assert crossed_critical - crossed_warning > 40.0


def test_early_intervention_prevents_the_excursion_entirely():
    """Acting in the warning band keeps the reactor out of the alarm zone."""
    reactor = Reactor()
    peak = 0.0
    for _ in range(300):
        state = reactor.step(1.0)
        peak = max(peak, state.temperature)
        if state.temperature >= T_WARNING:
            reactor.set_valve(0.55)
    assert peak < T_CRITICAL
    assert peak < T_WARNING + 5.0


def test_cooling_can_still_recover_a_late_excursion():
    """Even a late intervention pulls the reactor back from the brink."""
    reactor = Reactor()
    for _ in range(400):
        state = reactor.step(1.0)
        if state.temperature >= 400.0:
            reactor.set_valve(1.0)
    assert reactor.temperature < T_CRITICAL + 25.0
    assert reactor.temperature < T_MELTDOWN - 50.0


# --------------------------------------------------------------- closed loop
def test_without_a_cognitive_layer_nothing_touches_the_valve():
    """No API key configured: the agent perceives but never acts on its own.
    Only a tool call from a real agent or a human on the manual override can
    move the valve now — there is no automatic substitute."""

    async def scenario():
        orch = Orchestrator(config=RunConfig(dt=1.0, tick=0.001, agent_period=4.0))
        await orch.start(mode="supervised")
        await asyncio.sleep(2.0)
        await orch.stop()
        return orch

    orch = asyncio.run(scenario())
    assert orch.stats.tool_calls == 0
    assert orch.reactor.valve == 0.0


def test_manual_override_applies_exactly_what_was_asked():
    """No verifier left to second-guess a human (or an agent): a request
    is applied as-is, bounded only by the valve's own physical range."""

    async def scenario():
        orch = Orchestrator(config=RunConfig(dt=1.0, tick=0.001))
        await orch.start(mode="unsupervised")
        ok = orch.manual_valve(0.42)
        clamped = orch.manual_valve(4.2)  # outside [0, 1]: physically meaningless
        await orch.stop()
        return ok, clamped

    ok, clamped = asyncio.run(scenario())
    assert ok["status"] == "ok"
    assert ok["valve_position"] == pytest.approx(0.42)
    assert clamped["valve_position"] == pytest.approx(1.0)


def test_trace_is_replayable_and_ordered():
    async def scenario():
        orch = Orchestrator(config=RunConfig(dt=1.0, tick=0.001, agent_period=4.0))
        await orch.start(mode="supervised")
        await asyncio.sleep(1.0)
        orch.manual_valve(0.4)
        await asyncio.sleep(0.5)
        await orch.stop()
        return orch.tracer.replay()

    events = asyncio.run(scenario())
    assert events
    assert [e["seq"] for e in events] == sorted(e["seq"] for e in events)
    kinds = {e["kind"] for e in events}
    assert {"system", "perception", "tool_result"} <= kinds
