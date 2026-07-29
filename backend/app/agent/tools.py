"""
The tool surface exposed to the cognitive layer.

These are the only verbs the agent has. Everything the LLM wants to do to
the physical plant goes through one of these functions and is applied
exactly as requested — nothing here second-guesses the agent's number.
The only bound left is physical: the valve itself cannot open past 1.0 or
close past 0.0.

Each tool returns a plain dict, recorded in the causal trace.
"""

from __future__ import annotations

from typing import Any

from ..simulation.reactor import Reactor, T_CRITICAL, T_WARNING
from ..trace.tracer import CausalTracer
from . import guardrails
from .messages import tr


class ReactorToolbox:
    """Binds the tool functions to one reactor instance and one tracer."""

    def __init__(self, reactor: Reactor, tracer: CausalTracer):
        self.reactor = reactor
        self.tracer = tracer
        self.lang = "en"

    # ---------------------------------------------------------------- tools
    def read_sensors(self) -> dict[str, Any]:
        """Reads the current instrument values from the reactor.

        Returns temperature in Kelvin, concentration of reactant A in mol/L,
        the current cooling valve position, the rate of temperature change,
        and the active alarm zone.
        """
        state = self.reactor.snapshot()
        result = {
            "temperature_K": round(state.temperature, 2),
            "concentration_mol_L": round(state.concentration, 4),
            "valve_position": round(state.valve, 3),
            "temperature_rate_K_per_s": round(state.d_temp_dt, 3),
            "conversion": round(state.conversion, 3),
            "zone": guardrails.zone(state.temperature),
            "warning_limit_K": T_WARNING,
            "critical_limit_K": T_CRITICAL,
        }
        self.tracer.record(
            "tool_result",
            tr(self.lang, "tool_sensors_result"),
            sim_time=state.t,
            tool="read_sensors",
            result=result,
        )
        return result

    def adjust_valve(self, position: float, reason: str = "") -> dict[str, Any]:
        """Sets the cooling jacket valve position.

        Args:
            position: Target opening from 0.0 (fully closed, no cooling) to
                1.0 (fully open, maximum cooling).
            reason: One short sentence explaining why this position was
                chosen. Recorded in the audit trail.

        Returns:
            The applied valve position, exactly as requested (the reactor
            itself still clamps to the physical range 0.0-1.0).
        """
        sim_time = self.reactor.t
        applied = self.reactor.set_valve(position)

        self.tracer.record(
            "tool_result",
            tr(self.lang, "tool_valve_set", applied=applied)
            + (tr(self.lang, "tool_valve_rationale", reason=reason) if reason else ""),
            sim_time=sim_time,
            tool="adjust_valve",
            requested=position,
            applied=applied,
        )
        return {
            "status": "ok",
            "valve_position": round(applied, 3),
            "requested": position,
            "temperature_K": round(self.reactor.temperature, 2),
        }

    def emergency_shutdown(self, reason: str = "") -> dict[str, Any]:
        """Trips the emergency cooling system: valve fully open, feed cut.

        Use only when the reactor is at or beyond the critical limit and
        proportional cooling is no longer sufficient.
        """
        state = self.reactor.snapshot()
        self.reactor.set_valve(1.0)
        self.reactor.set_feed_temperature(290.0)
        self.tracer.record(
            "tool_result",
            tr(self.lang, "tool_emergency", reason=reason).strip(),
            sim_time=state.t,
            tool="emergency_shutdown",
        )
        return {
            "status": "ok",
            "valve_position": 1.0,
            "feed_temperature_K": 290.0,
            "note": "Emergency cooling latched and feed quenched.",
        }

    # ------------------------------------------------------------- registry
    def schema(self) -> list[dict]:
        """OpenAPI-ish declarations, used by the direct Gemini backend."""
        return [
            {
                "name": "read_sensors",
                "description": (
                    "Read the reactor's current temperature, reactant "
                    "concentration, valve position and temperature rate."
                ),
                "parameters": {"type": "object", "properties": {}},
            },
            {
                "name": "adjust_valve",
                "description": (
                    "Set the cooling jacket valve position between 0.0 "
                    "(closed) and 1.0 (fully open)."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "position": {
                            "type": "number",
                            "description": "Target valve opening, 0.0 to 1.0.",
                        },
                        "reason": {
                            "type": "string",
                            "description": "One short sentence justifying the setting.",
                        },
                    },
                    "required": ["position"],
                },
            },
            {
                "name": "emergency_shutdown",
                "description": (
                    "Trip emergency cooling and quench the feed. Only for "
                    "critical excursions."
                ),
                "parameters": {
                    "type": "object",
                    "properties": {
                        "reason": {"type": "string", "description": "Why the trip was needed."}
                    },
                },
            },
        ]

    def dispatch(self, name: str, args: dict) -> dict:
        """Call a tool by name, as requested by the model."""
        table = {
            "read_sensors": lambda: self.read_sensors(),
            "adjust_valve": lambda: self.adjust_valve(
                position=args.get("position"), reason=args.get("reason", "")
            ),
            "emergency_shutdown": lambda: self.emergency_shutdown(
                reason=args.get("reason", "")
            ),
        }
        if name not in table:
            return {"status": "rejected", "error": tr(self.lang, "tool_unknown", name=name)}
        return table[name]()
