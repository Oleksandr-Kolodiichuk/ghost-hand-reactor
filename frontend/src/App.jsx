import React, { useEffect, useState } from "react";
import { useTelemetry } from "./useTelemetry.js";
import { useTheme } from "./theme.jsx";
import { useI18n } from "./i18n.jsx";
import TrendChart from "./components/TrendChart.jsx";
import CognitiveStream from "./components/CognitiveStream.jsx";
import Readouts from "./components/Readouts.jsx";
import ValvePanel from "./components/ValvePanel.jsx";
import ControlDeck from "./components/ControlDeck.jsx";

function SettingsSwitch() {
  const { theme, setTheme } = useTheme();
  const { lang, setLang, t } = useI18n();

  return (
    <div className="switcher">
      <div className="switcher-group" role="group" aria-label={t("switcher.theme")}>
        <button
          type="button"
          aria-pressed={theme === "light"}
          onClick={() => setTheme("light")}
        >
          {t("switcher.light")}
        </button>
        <button
          type="button"
          aria-pressed={theme === "dark"}
          onClick={() => setTheme("dark")}
        >
          {t("switcher.dark")}
        </button>
      </div>
      <div className="switcher-group" role="group" aria-label={t("switcher.language")}>
        <button type="button" aria-pressed={lang === "en"} onClick={() => setLang("en")}>
          EN
        </button>
        <button type="button" aria-pressed={lang === "de"} onClick={() => setLang("de")}>
          DE
        </button>
      </div>
    </div>
  );
}

export default function App() {
  const {
    connected,
    state,
    stats,
    history,
    entries,
    limits,
    running,
    mode,
    start,
    stop,
    setValve,
    setFouling,
    setFeed,
  } = useTelemetry();

  const { t } = useI18n();
  const [health, setHealth] = useState(null);

  useEffect(() => {
    fetch("/api/health")
      .then((r) => r.json())
      .then(setHealth)
      .catch(() => setHealth(null));
  }, []);

  const zone = state?.status ?? "NOMINAL";

  return (
    <div className="console">
      <header className="masthead">
        <div className="masthead-id">
          <h1 className="wordmark">
            {t("masthead.title")} <span>{t("masthead.subtitle")}</span>
          </h1>
          <span className="tag-unit">CSTR-01 · Spreeland Works</span>
        </div>

        <div className="masthead-meta">
          <div className="meta-cell">
            <span className="eyebrow">{t("masthead.model")}</span>
            <span className="meta-value">{health?.model ?? "—"}</span>
          </div>
          <div className="annunciator" data-zone={zone}>
            <span className="lamp" />
            {t(`zone.${zone}`)}
          </div>
          <SettingsSwitch />
        </div>
      </header>

      <Readouts state={state} limits={limits} />

      <div className="deck">
        <div className="stack">
          <section className="panel">
            <header className="panel-header">
              <span className="eyebrow">{t("trend.header")}</span>
              <span className="conn" data-live={String(connected)}>
                <span className="dot" />
                {connected ? t("trend.live") : t("trend.reconnecting")}
              </span>
            </header>
            <div className="trend-body">
              <TrendChart history={history} limits={limits} />
            </div>
            <div className="legend">
              <span className="legend-item">
                <span className="legend-swatch" style={{ background: "var(--ink)" }} />
                {t("trend.legendTemp")}
              </span>
              <span className="legend-item">
                <span
                  className="legend-swatch"
                  style={{ background: "var(--cognition)", opacity: 0.7 }}
                />
                {t("trend.legendValve")}
              </span>
              <span className="legend-item">
                <span className="legend-swatch" style={{ background: "var(--warn)" }} />
                {t("trend.legendWarning", { value: limits.warning })}
              </span>
              <span className="legend-item">
                <span className="legend-swatch" style={{ background: "var(--alarm)" }} />
                {t("trend.legendCritical", { value: limits.critical })}
              </span>
            </div>
          </section>

          <div className="stats-strip">
            <div className="stat" data-accent="cognition">
              <span className="eyebrow">{t("stats.deliberations")}</span>
              <span className="stat-value">{stats?.deliberations ?? 0}</span>
            </div>
            <div className="stat" data-accent="cognition">
              <span className="eyebrow">{t("stats.toolCalls")}</span>
              <span className="stat-value">{stats?.tool_calls ?? 0}</span>
            </div>
            <div
              className="stat"
              data-accent={
                (stats?.peak_temperature ?? 0) >= limits.critical
                  ? "alarm"
                  : (stats?.peak_temperature ?? 0) >= limits.warning
                  ? "warn"
                  : undefined
              }
            >
              <span className="eyebrow">{t("stats.peak")}</span>
              <span className="stat-value">
                {(stats?.peak_temperature ?? 0).toFixed(0)} K
              </span>
            </div>
            <div className="stat">
              <span className="eyebrow">{t("stats.simSteps")}</span>
              <span className="stat-value">{stats?.steps ?? 0}</span>
            </div>
          </div>

          <ValvePanel
            state={state}
            onValve={setValve}
            disabled={!running || mode !== "unsupervised"}
          />
        </div>

        <div className="stack">
          <CognitiveStream entries={entries} running={running} />
          <ControlDeck
            running={running}
            mode={mode}
            onStart={start}
            onStop={stop}
            onFouling={setFouling}
            onFeed={setFeed}
          />
          <div className="link-bar">
            <a href="/api/trace" target="_blank" rel="noreferrer">
              {t("links.trace")}
            </a>
            <a href="/api/skill" target="_blank" rel="noreferrer">
              {t("links.skill")}
            </a>
            <a href="/docs" target="_blank" rel="noreferrer">
              {t("links.docs")}
            </a>
          </div>
        </div>
      </div>
    </div>
  );
}
