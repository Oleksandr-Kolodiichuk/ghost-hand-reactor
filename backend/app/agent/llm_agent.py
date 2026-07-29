"""
Cognitive layer.

The "gemini" backend calls the Gemini API directly with function
declarations for the reactor tools.

It is optional. If the API key is missing or a call fails at runtime, the
orchestrator does not substitute anything for it — the valve stays where it
is until the next successful call or a human moves it manually.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .messages import tr
from .tools import ReactorToolbox

SYSTEM_INSTRUCTION = """\
You are the safety supervisor of an exothermic continuous stirred-tank
reactor (CSTR). The reaction A -> B releases heat, and the reaction rate
rises with temperature, so the system can enter a self-accelerating thermal
runaway.

You control exactly one actuator: the cooling jacket valve, from 0.0
(closed) to 1.0 (fully open).

Operating envelope:
  - Normal operation is below 345 K.
  - 345 K is the warning limit.
  - 385 K is the critical limit. Beyond it the vessel is in danger.
  - Cooling water is supplied at 290 K.

How to reason about this plant:

1. The temperature threshold alone is a lagging indicator. The decisive
   signal is the RATE of change. During normal operation the reactor drifts
   at well under 0.15 K/s. A sustained rate above roughly 0.22 K/s means the
   induction phase of a runaway has begun, and once ignition starts the
   temperature crosses the critical limit within seconds.
2. Therefore: if the rate is high and rising, open the valve BEFORE the
   temperature alarm fires. Preventing the excursion is far better than
   surviving it.
3. Do not simply slam the valve fully open at the first sign of heat.
   Over-cooling quenches the reaction and destroys the batch. Choose a
   proportional position and adjust it on the next reading.
4. If the temperature is already at or above 385 K, proportional control is
   no longer adequate: call emergency_shutdown.
5. If the reactor is cool and steady and the valve is still open, close it
   partially to recover conversion.

Every time you act, first state your reasoning in one or two short
sentences, referring to the actual numbers you were given. Then call the
appropriate tool. If no action is needed, say so briefly and call nothing.

There is no verifier and no safety interlock behind you. Whatever position
you request is applied to the valve exactly as given — you are the only
thing standing between the plant and a runaway, so choose carefully.
"""


@dataclass
class AgentReply:
    reasoning: str
    tool_calls: list[dict] = field(default_factory=list)
    backend: str = "unknown"
    error: str | None = None


def build_prompt(window: list[dict], toolbox_note: str = "", lang: str = "en") -> str:
    """Render the recent telemetry window as the agent's perception."""
    latest = window[-1]
    lines = [
        "Reactor telemetry, oldest first:",
        "",
        f"{'t [s]':>8} {'T [K]':>9} {'dT/dt':>8} {'C_A':>8} {'valve':>7}",
    ]
    for row in window:
        lines.append(
            f"{row['t']:>8.0f} {row['temperature']:>9.2f} "
            f"{row['d_temp_dt']:>+8.3f} {row['concentration']:>8.4f} "
            f"{row['valve']:>7.2f}"
        )
    lines += [
        "",
        f"Current zone: {latest['status']}.",
        f"Cooling valve is at {latest['valve']:.2f}.",
    ]
    if toolbox_note:
        lines += ["", f"Note on your previous attempt: {toolbox_note}"]
    lines += ["", "Assess the situation and act if required."]
    lines += [tr(lang, "reply_language_note")]
    return "\n".join(lines)


class GeminiBackend:
    name = "gemini"

    def __init__(self, toolbox: ReactorToolbox, model: str, api_key: str):
        from google import genai

        self._toolbox = toolbox
        self._model = model
        self._client = genai.Client(api_key=api_key)

    async def deliberate(self, prompt: str) -> AgentReply:
        from google.genai import types

        tools = [
            types.Tool(
                function_declarations=[
                    types.FunctionDeclaration(**decl) for decl in self._toolbox.schema()
                ]
            )
        ]
        response = await self._client.aio.models.generate_content(
            model=self._model,
            contents=prompt,
            config=types.GenerateContentConfig(
                system_instruction=SYSTEM_INSTRUCTION,
                tools=tools,
                temperature=0.2,
            ),
        )

        reasoning_parts: list[str] = []
        calls: list[dict] = []
        for candidate in response.candidates or []:
            for part in (candidate.content.parts if candidate.content else []) or []:
                if getattr(part, "text", None):
                    reasoning_parts.append(part.text.strip())
                fn = getattr(part, "function_call", None)
                if fn is not None:
                    args = dict(fn.args or {})
                    # The direct backend executes the call itself.
                    self._toolbox.dispatch(fn.name, args)
                    calls.append({"name": fn.name, "args": args, "executed": True})

        return AgentReply(
            reasoning=" ".join(p for p in reasoning_parts if p).strip(),
            tool_calls=calls,
            backend=self.name,
        )


def make_backend(kind: str, toolbox: ReactorToolbox, model: str, api_key: str):
    """Instantiate a backend, or return None if it cannot be built."""
    if not api_key or kind != "gemini":
        return None
    try:
        return GeminiBackend(toolbox, model, api_key)
    except Exception:
        return None
