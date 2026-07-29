# Agent Skill — Reactor Safety Supervisor

**Project:** The Ghost Hand (AMS 2026, Week 13 · Topic 2)
**Runtime:** Gemini API (google-genai), model `gemini-flash-latest`

## Purpose

Keep an exothermic CSTR inside its safe operating envelope by operating a
single actuator — the cooling jacket valve — based on streamed process
telemetry.

## Why this is not a threshold controller

The reaction rate follows Arrhenius kinetics, so heat release grows
exponentially with temperature. Once ignition begins, the reactor crosses
its critical limit within seconds. In the tuned model:

| Event | Simulated time | Temperature |
|---|---|---|
| Induction phase begins | ~81 s | 345 K |
| Ignition | ~156 s | 385 K |
| Vessel lost | ~171 s | 500 K |

A controller that waits for the 385 K alarm has roughly fifteen seconds to
act. The skill therefore instructs the agent to reason about **dT/dt**, not
absolute temperature: a sustained rate above ~0.22 K/s identifies the
induction phase, long before any alarm fires.

Measured outcomes:

| Policy | Peak temperature | Result |
|---|---|---|
| No supervision | 500 K | Vessel lost |
| Threshold at 400 K | 403 K | Survives, hot excursion |
| Rate-based, acts at 345 K | 345 K | Excursion never happens |

## Decision policy

1. **Critical** (T ≥ 385 K) — call `emergency_shutdown`.
2. **Rate precursor** (dT/dt ≥ 0.22 K/s near the warning band) — open the
   valve proportionally *before* the alarm.
3. **Warning band** (T ≥ 345 K) — apply proportional cooling.
4. **Over-cooled and steady** (T well below the band, valve still open) —
   close partially to recover conversion.
5. Otherwise hold and call nothing.

## No verifier, no interlock

There is no rule-based layer correcting the agent's number. Whatever
`adjust_valve` is called with is applied exactly as given — the only bound
left is that the valve itself cannot physically open past 1.0 or close
past 0.0. A bad or panicked decision reaches the reactor unmodified; the
model's own judgement is the only thing standing between the plant and a
runaway.

## Failure behaviour

There is no automatic substitute controller. If the API key is missing, the
request times out, or the cognitive layer raises, the failure is written to
the causal trace and the valve simply stays where it is until the next
successful call — or until a human moves it manually.

## Manual override

The agent and a human operator are never in control at the same time.
`run/start` takes a `mode`:

- `supervised` — the agent has exclusive control of the valve.
- `unsupervised` — nothing calls the agent; the valve is manual-only.

Manual moves are applied exactly the same way as the agent's tool calls —
no correction, same physical `[0, 1]` bound.
