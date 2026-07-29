"""
Bilingual templates for the trace/log text shown in the console.

Numbers are locale-agnostic (dot decimals, Kelvin, percent); only the prose
around them switches with the UI language selected on the frontend. Tool
names, schema descriptions and other strings the LLM itself reads are left
in English on purpose — they are part of the model contract, not something
a human reads directly.
"""

from __future__ import annotations

MESSAGES: dict[str, dict[str, str]] = {
    "en": {
        "supervision_on": "Cognitive supervision ON, backend={backend}.",
        "supervision_off": (
            "Supervision OFF. Nothing touches the valve automatically: this "
            "is the baseline case, the plant left entirely to its own dynamics."
        ),
        "run_started": "Run started. {supervision}",
        "fouling_injected": (
            "Disturbance injected: cooling jacket fouling set to {level:.0%}. "
            "Heat-transfer capacity is now degraded."
        ),
        "feed_injected": "Disturbance injected: feed temperature set to {temp:.0f} K.",
        "meltdown_halt": "Run halted: the vessel exceeded its integrity limit.",
        "perception": (
            "Telemetry window handed to the agent: T={temperature:.1f} K, "
            "dT/dt={d_temp_dt:+.2f} K/s, valve={valve:.2f}."
        ),
        "llm_failure": (
            "Cognitive layer error: {error}. No automatic fallback — the "
            "valve stays where it is until the next successful call or a "
            "manual override."
        ),
        "manual_action": "Manual operator action.",
        # tools.py
        "tool_sensors_result": "read_sensors returned current plant state.",
        "tool_valve_set": "Cooling valve set to {applied:.2f}.",
        "tool_valve_rationale": " Agent rationale: {reason}",
        "tool_emergency": "EMERGENCY SHUTDOWN executed. {reason}",
        "tool_unknown": "Unknown tool {name!r}.",
        # llm_agent.py prompt directive
        "reply_language_note": "",
    },
    "de": {
        "supervision_on": "Kognitive Überwachung EIN, Backend={backend}.",
        "supervision_off": (
            "Überwachung AUS. Nichts rührt das Ventil automatisch an: das ist "
            "der Ausgangsfall — die Anlage bleibt vollständig sich selbst überlassen."
        ),
        "run_started": "Lauf gestartet. {supervision}",
        "fouling_injected": (
            "Störung injiziert: Verschmutzung des Kühlmantels auf {level:.0%} gesetzt. "
            "Der Wärmeübergang ist nun beeinträchtigt."
        ),
        "feed_injected": "Störung injiziert: Zulauftemperatur auf {temp:.0f} K gesetzt.",
        "meltdown_halt": "Lauf angehalten: Der Kessel hat seine Integritätsgrenze überschritten.",
        "perception": (
            "Telemetriefenster an den Agenten übergeben: T={temperature:.1f} K, "
            "dT/dt={d_temp_dt:+.2f} K/s, Ventil={valve:.2f}."
        ),
        "llm_failure": (
            "Fehler in der kognitiven Ebene: {error}. Kein automatischer Ersatz — "
            "das Ventil bleibt unverändert bis zum nächsten erfolgreichen Aufruf "
            "oder einem manuellen Eingriff."
        ),
        "manual_action": "Manueller Bedienereingriff.",
        # tools.py
        "tool_sensors_result": "read_sensors hat den aktuellen Anlagenzustand geliefert.",
        "tool_valve_set": "Kühlventil auf {applied:.2f} gesetzt.",
        "tool_valve_rationale": " Begründung des Agenten: {reason}",
        "tool_emergency": "NOTABSCHALTUNG ausgeführt. {reason}",
        "tool_unknown": "Unbekanntes Werkzeug {name!r}.",
        # llm_agent.py prompt directive
        "reply_language_note": (
            "\n\nWrite your reasoning sentence in German (Deutsch); keep tool "
            "names and numeric values as they are."
        ),
    },
}


def tr(lang: str, key: str, **kwargs) -> str:
    bank = MESSAGES.get(lang) or MESSAGES["en"]
    template = bank.get(key, MESSAGES["en"].get(key, key))
    return template.format(**kwargs)
