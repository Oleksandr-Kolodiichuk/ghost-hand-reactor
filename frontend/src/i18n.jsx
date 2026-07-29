import React, { createContext, useContext, useEffect, useMemo, useState } from "react";

const STORAGE_KEY = "gh-lang";

const dictionaries = {
  en: {
    masthead: {
      title: "Ghost Hand",
      subtitle: "/ supervisory console",
      model: "Model",
    },
    zone: {
      NOMINAL: "Nominal",
      WARNING: "Warning",
      CRITICAL: "Critical",
      MELTDOWN: "Vessel lost",
      STALLED: "Stalled",
    },
    trend: {
      header: "TI-101 · reactor temperature trend",
      live: "telemetry live",
      reconnecting: "reconnecting",
      legendTemp: "Temperature",
      legendValve: "Valve position",
      legendWarning: "Warning {{value}} K",
      legendCritical: "Critical {{value}} K",
      empty1: "No process data yet.",
      empty2: "Start a run to bring CSTR-01 online.",
      ariaTrend: "Reactor temperature trend, currently {{value}} Kelvin",
      crit: "CRIT",
      warn: "WARN",
    },
    stats: {
      deliberations: "Deliberations",
      toolCalls: "Tool calls",
      peak: "Peak",
      simSteps: "Sim steps",
    },
    readouts: {
      temperature: "Temperature",
      rateOfChange: "Rate of change",
      reactantA: "Reactant A",
      conversion: "Conversion",
      limitsSub: "warn {{warning}} · crit {{critical}}",
      normalDrift: "within normal drift",
      runawayPrecursor: "runaway precursor",
      feedConc: "feed 1.000 mol/L",
      batchYield: "batch yield to date",
    },
    valve: {
      header: "TCV-101 · coolant jacket valve",
      fullCooling: "full cooling",
      modulating: "modulating",
      ariaValve: "Valve {{value}} percent open",
      ariaOverride: "Manual valve override",
      note: "Applied exactly as set — nothing corrects it, only the valve's own 0-1 range applies. Only available in manual mode: while the agent is running, it has exclusive control of the valve.",
    },
    cognitive: {
      header: "Cognitive layer · live reasoning",
      events: "{{count}} events",
      cycles: " · {{count}} cycles",
      waitingRunning: "Waiting for the first deliberation cycle.",
      waitingIdle: "The agent is idle. Start a run to watch it perceive, reason and act.",
      labels: {
        perception: "Perception",
        reasoning: "Reasoning",
        tool_call: "Tool call",
        tool_result: "Tool result",
        correction: "Self-correction",
        system: "System",
        sim: "Simulation",
      },
    },
    control: {
      header: "Run control",
      running: "running · {{mode}}",
      stopped: "stopped",
      startAgent: "Start with agent",
      startUnsupervised: "Start manual control",
      stop: "Stop",
      unsupervisedHint:
        "Manual control hands the valve to you: no agent, no automatic supervisor. Use the slider below to cool the reactor yourself — if nobody touches it, the reactor reaches its integrity limit after roughly 170 seconds of simulated time.",
      fouling: "Jacket fouling",
      foulingAria: "Cooling jacket fouling",
      foulingHint:
        "Degrades heat transfer. The agent has to notice that the same valve position no longer buys the same cooling.",
      feed: "Feed temperature",
      feedAria: "Feed stream temperature",
      feedHint: "Pushes energy in through the inlet rather than the reaction.",
      modeSupervised: "with agent",
      modeUnsupervised: "manual control",
    },
    links: {
      trace: "causal trace (json)",
      skill: "agent skill",
      docs: "api docs",
    },
    switcher: {
      theme: "Theme",
      light: "White",
      dark: "Black",
      language: "Language",
    },
  },

  de: {
    masthead: {
      title: "Ghost Hand",
      subtitle: "/ Leitwarte",
      model: "Modell",
    },
    zone: {
      NOMINAL: "Normal",
      WARNING: "Warnung",
      CRITICAL: "Kritisch",
      MELTDOWN: "Kessel verloren",
      STALLED: "Gestoppt",
    },
    trend: {
      header: "TI-101 · Reaktortemperatur-Trend",
      live: "Telemetrie live",
      reconnecting: "Verbindung wird wiederhergestellt",
      legendTemp: "Temperatur",
      legendValve: "Ventilstellung",
      legendWarning: "Warnung {{value}} K",
      legendCritical: "Kritisch {{value}} K",
      empty1: "Noch keine Prozessdaten.",
      empty2: "Starte einen Lauf, um CSTR-01 online zu bringen.",
      ariaTrend: "Reaktortemperatur-Trend, aktuell {{value}} Kelvin",
      crit: "KRIT",
      warn: "WARN",
    },
    stats: {
      deliberations: "Überlegungen",
      toolCalls: "Werkzeugaufrufe",
      peak: "Spitzenwert",
      simSteps: "Sim.-Schritte",
    },
    readouts: {
      temperature: "Temperatur",
      rateOfChange: "Änderungsrate",
      reactantA: "Reaktant A",
      conversion: "Umsatz",
      limitsSub: "Warnung {{warning}} · Kritisch {{critical}}",
      normalDrift: "im normalen Bereich",
      runawayPrecursor: "Vorbote eines Durchgehens",
      feedConc: "Zulauf 1,000 mol/L",
      batchYield: "bisherige Chargenausbeute",
    },
    valve: {
      header: "TCV-101 · Kühlmantelventil",
      fullCooling: "volle Kühlung",
      modulating: "moduliert",
      ariaValve: "Ventil zu {{value}} Prozent geöffnet",
      ariaOverride: "Manuelle Ventilübersteuerung",
      note: "Wird genau so angewendet, wie eingestellt — nichts korrigiert es, nur der eigene 0-1-Bereich des Ventils gilt. Nur im manuellen Modus verfügbar: Während der Agent läuft, hat er die alleinige Kontrolle über das Ventil.",
    },
    cognitive: {
      header: "Kognitive Ebene · Live-Überlegung",
      events: "{{count}} Ereignisse",
      cycles: " · {{count}} Zyklen",
      waitingRunning: "Warte auf den ersten Überlegungszyklus.",
      waitingIdle: "Der Agent ist inaktiv. Starte einen Lauf, um Wahrnehmen, Überlegen und Handeln zu beobachten.",
      labels: {
        perception: "Wahrnehmung",
        reasoning: "Überlegung",
        tool_call: "Werkzeugaufruf",
        tool_result: "Werkzeugergebnis",
        correction: "Selbstkorrektur",
        system: "System",
        sim: "Simulation",
      },
    },
    control: {
      header: "Laufsteuerung",
      running: "läuft · {{mode}}",
      stopped: "gestoppt",
      startAgent: "Mit Agent starten",
      startUnsupervised: "Manuelle Steuerung starten",
      stop: "Stopp",
      unsupervisedHint:
        "Manuelle Steuerung übergibt das Ventil an Sie: kein Agent, kein automatischer Supervisor. Nutzen Sie den Regler unten, um den Reaktor selbst zu kühlen — rührt niemand das Ventil an, erreicht der Reaktor seine Integritätsgrenze nach rund 170 Sekunden Simulationszeit.",
      fouling: "Kühlmantel-Verschmutzung",
      foulingAria: "Verschmutzung des Kühlmantels",
      foulingHint:
        "Verschlechtert den Wärmeübergang. Der Agent muss bemerken, dass dieselbe Ventilstellung nicht mehr dieselbe Kühlung bringt.",
      feed: "Zulauftemperatur",
      feedAria: "Temperatur des Zulaufstroms",
      feedHint: "Bringt Energie über den Zulauf ein statt über die Reaktion.",
      modeSupervised: "mit Agent",
      modeUnsupervised: "manuelle Steuerung",
    },
    links: {
      trace: "Kausalspur (JSON)",
      skill: "Agenten-Skill",
      docs: "API-Dokumentation",
    },
    switcher: {
      theme: "Thema",
      light: "Weiß",
      dark: "Schwarz",
      language: "Sprache",
    },
  },
};

const STORAGE = STORAGE_KEY;
const I18nContext = createContext(null);

function readStoredLang() {
  try {
    const v = window.localStorage.getItem(STORAGE);
    return v === "en" || v === "de" ? v : null;
  } catch {
    return null;
  }
}

function resolve(dict, path) {
  return path.split(".").reduce((acc, key) => (acc == null ? acc : acc[key]), dict);
}

function interpolate(str, params) {
  if (!params) return str;
  return str.replace(/\{\{(\w+)\}\}/g, (_, key) => (key in params ? params[key] : `{{${key}}}`));
}

export function I18nProvider({ children }) {
  const [lang, setLang] = useState(() => readStoredLang() || "en");

  useEffect(() => {
    document.documentElement.setAttribute("lang", lang);
    try {
      window.localStorage.setItem(STORAGE, lang);
    } catch {
      // storage unavailable — language just won't persist
    }
    // Keep the backend's trace/reasoning text (system and agent messages)
    // in the same language as the console.
    fetch("/api/language", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ lang }),
    }).catch(() => {
      // best-effort — the console UI stays translated either way
    });
  }, [lang]);

  const t = useMemo(() => {
    return (path, params) => {
      const value = resolve(dictionaries[lang], path) ?? resolve(dictionaries.en, path);
      if (value == null) return path;
      return typeof value === "string" ? interpolate(value, params) : value;
    };
  }, [lang]);

  return (
    <I18nContext.Provider value={{ lang, setLang, t }}>
      {children}
    </I18nContext.Provider>
  );
}

export function useI18n() {
  const ctx = useContext(I18nContext);
  if (!ctx) throw new Error("useI18n must be used within I18nProvider");
  return ctx;
}
