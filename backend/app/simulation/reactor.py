"""
Math Engine — CSTR (Continuous Stirred-Tank Reactor).

This module is the deterministic half of the hybrid architecture. It knows
nothing about agents, LLMs or HTTP. It only solves ODEs.

Physical model
--------------
An irreversible, exothermic, first-order reaction A -> B runs in a
continuously stirred tank with a cooling jacket:

    dC_A/dt = (C_A0 - C_A) / tau  -  k(T) * C_A
    dT/dt   = (T0 - T) / tau  +  (-dH) * k(T) * C_A / (rho*cp)
              -  u * UA_max * (T - T_cool) / (V * rho*cp)

    k(T) = k0 * exp(-Ea / (R*T))            (Arrhenius)

The coupling between k(T) and dT/dt is what makes this system dangerous:
higher temperature -> faster reaction -> more heat released -> higher
temperature. That positive feedback loop is a thermal runaway.

`u` (valve position, 0..1) is the ONLY control input. It is the single
lever the cognitive layer is allowed to pull.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from scipy.integrate import solve_ivp

# --------------------------------------------------------------------------
# Physical constants. Tuned so the scenario is reproducible on every run:
#   u = 0.0  -> slow induction, then ignition at ~165 s, meltdown at ~180 s
#   u >= 0.5 applied at 345 K -> runaway never happens at all
# --------------------------------------------------------------------------
R_GAS = 8.314          # J/(mol*K)
E_A = 55_000.0         # activation energy, J/mol
K0 = 7.0e5             # Arrhenius pre-exponential factor, 1/s
DELTA_H = -1.85e5      # heat of reaction, J/mol (negative => exothermic)
RHO_CP = 1000.0        # density * heat capacity, J/(L*K)
TAU = 60.0             # residence time, s
C_A_FEED = 1.0         # feed concentration, mol/L
T_FEED = 325.0         # feed temperature, K
T_COOLANT = 290.0      # coolant supply temperature, K
UA_MAX = 5.0e3         # UA at fully open valve, J/(K*s)
VOLUME = 100.0         # reactor volume, L

# Operating envelope.
# Verified behaviour of the tuned model, starting from T=332 K, u=0:
#   t ~  78 s : crosses 345 K  (induction phase begins, dT/dt accelerating)
#   t ~ 157 s : crosses 385 K  (ignition imminent)
#   t ~ 180 s : 500 K          (vessel lost)
# Intervening at 345 K holds the reactor at ~344 K indefinitely.
# Intervening only at 400 K still recovers, but peaks near 403 K.
T_WARNING = 345.0      # K — precursor zone, a good agent acts here
T_CRITICAL = 385.0     # K — ignition imminent, danger territory
T_MELTDOWN = 500.0     # K — vessel is considered lost
T_COLD = 305.0         # K — reaction has effectively stalled


def arrhenius(T: float) -> float:
    """Rate constant k(T) in 1/s. Guarded against absurd temperatures."""
    T = max(float(T), 1.0)
    return K0 * math.exp(-E_A / (R_GAS * T))


def _rhs(t, y, u: float, fouling: float, feed_temp: float):
    """Right-hand side of the CSTR system. Signature matches solve_ivp."""
    c_a, temp = y
    c_a = max(c_a, 0.0)
    k = arrhenius(temp)

    dc_a = (C_A_FEED - c_a) / TAU - k * c_a

    heat_generated = (-DELTA_H) * k * c_a / RHO_CP
    # `fouling` degrades the heat exchanger: 0.0 = clean, 1.0 = useless
    effective_ua = UA_MAX * (1.0 - fouling)
    heat_removed = u * effective_ua * (temp - T_COOLANT) / (VOLUME * RHO_CP)
    d_temp = (feed_temp - temp) / TAU + heat_generated - heat_removed

    return [dc_a, d_temp]


@dataclass
class ReactorState:
    """A single snapshot of the plant."""

    t: float
    temperature: float
    concentration: float
    valve: float
    conversion: float
    d_temp_dt: float
    heat_duty: float
    status: str
    fouling: float
    feed_temp: float

    def to_dict(self) -> dict:
        return {
            "t": round(self.t, 2),
            "temperature": round(self.temperature, 2),
            "concentration": round(self.concentration, 4),
            "valve": round(self.valve, 3),
            "conversion": round(self.conversion, 4),
            "d_temp_dt": round(self.d_temp_dt, 3),
            "heat_duty": round(self.heat_duty, 1),
            "status": self.status,
            "fouling": round(self.fouling, 3),
            "feed_temp": round(self.feed_temp, 1),
        }


@dataclass
class Reactor:
    """
    Steppable CSTR.

    The simulation advances in fixed increments so that an external
    supervisor can intervene between steps. Nothing inside this class ever
    calls the agent — the direction of control is strictly outside-in.
    """

    concentration: float = 0.92
    temperature: float = 332.0
    valve: float = 0.0
    fouling: float = 0.0
    feed_temp: float = T_FEED
    t: float = 0.0
    _last_d_temp: float = field(default=0.0, repr=False)

    # ---------------- control input ----------------
    def set_valve(self, position: float) -> float:
        """Clamp and apply a new valve position. Returns what was applied."""
        self.valve = float(np.clip(position, 0.0, 1.0))
        return self.valve

    def apply_fouling(self, level: float) -> float:
        """Degrade the cooling jacket (disturbance injection)."""
        self.fouling = float(np.clip(level, 0.0, 0.95))
        return self.fouling

    def set_feed_temperature(self, temp: float) -> float:
        """Change the feed stream temperature (disturbance injection)."""
        self.feed_temp = float(np.clip(temp, 250.0, 420.0))
        return self.feed_temp

    # ---------------- integration ----------------
    def step(self, dt: float = 1.0) -> ReactorState:
        """Advance the plant by `dt` seconds of simulated time."""
        sol = solve_ivp(
            _rhs,
            (self.t, self.t + dt),
            [self.concentration, self.temperature],
            args=(self.valve, self.fouling, self.feed_temp),
            method="LSODA",
            rtol=1e-6,
            atol=1e-8,
        )
        c_a, temp = sol.y[:, -1]

        # Numerical hygiene: an exploded solver must not poison the UI.
        if not np.isfinite(temp):
            temp = T_MELTDOWN
        if not np.isfinite(c_a):
            c_a = 0.0

        prev_temp = self.temperature
        self.concentration = float(max(c_a, 0.0))
        self.temperature = float(min(temp, T_MELTDOWN))
        self.t += dt
        self._last_d_temp = (self.temperature - prev_temp) / dt

        return self.snapshot()

    # ---------------- observation ----------------
    def snapshot(self) -> ReactorState:
        conversion = (C_A_FEED - self.concentration) / C_A_FEED
        effective_ua = UA_MAX * (1.0 - self.fouling)
        heat_duty = self.valve * effective_ua * (self.temperature - T_COOLANT)
        return ReactorState(
            t=self.t,
            temperature=self.temperature,
            concentration=self.concentration,
            valve=self.valve,
            conversion=float(np.clip(conversion, 0.0, 1.0)),
            d_temp_dt=self._last_d_temp,
            heat_duty=heat_duty,
            status=self.status(),
            fouling=self.fouling,
            feed_temp=self.feed_temp,
        )

    def status(self) -> str:
        if self.temperature >= T_MELTDOWN - 1.0:
            return "MELTDOWN"
        if self.temperature >= T_CRITICAL:
            return "CRITICAL"
        if self.temperature >= T_WARNING:
            return "WARNING"
        if self.temperature <= T_COLD:
            return "STALLED"
        return "NOMINAL"

    def reset(self, temperature: float = 332.0, concentration: float = 0.92) -> None:
        self.temperature = temperature
        self.concentration = concentration
        self.valve = 0.0
        self.fouling = 0.0
        self.feed_temp = T_FEED
        self.t = 0.0
        self._last_d_temp = 0.0
