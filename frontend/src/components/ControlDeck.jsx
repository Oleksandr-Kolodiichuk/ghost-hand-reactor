import React, { useState } from "react";
import { useI18n } from "../i18n.jsx";

/**
 * Run lifecycle plus the two disturbances that make the demo interesting:
 * a fouled cooling jacket and a hot feed stream. Both are ways to break the
 * plant while the agent is watching.
 */
export default function ControlDeck({
  running,
  mode,
  onStart,
  onStop,
  onFouling,
  onFeed,
}) {
  const { t } = useI18n();
  const [fouling, setFouling] = useState(0);
  const [feed, setFeed] = useState(325);

  const modeLabel =
    mode === "unsupervised" ? t("control.modeUnsupervised") : t("control.modeSupervised");

  return (
    <section className="panel">
      <header className="panel-header">
        <span className="eyebrow">{t("control.header")}</span>
        <span className="eyebrow">
          {running ? t("control.running", { mode: modeLabel }) : t("control.stopped")}
        </span>
      </header>

      <div className="control-block">
        <div className="button-row">
          <button className="primary" onClick={() => onStart("supervised")}>
            {t("control.startAgent")}
          </button>
          <button onClick={() => onStart("unsupervised")}>
            {t("control.startUnsupervised")}
          </button>
          <button className="danger" onClick={onStop} disabled={!running}>
            {t("control.stop")}
          </button>
        </div>

        <p className="hint">{t("control.unsupervisedHint")}</p>

        <div className="field">
          <div className="field-label">
            <span className="eyebrow">{t("control.fouling")}</span>
            <span className="num">{(fouling * 100).toFixed(0)}%</span>
          </div>
          <input
            type="range"
            min="0"
            max="0.9"
            step="0.05"
            value={fouling}
            onChange={(e) => {
              const v = Number(e.target.value);
              setFouling(v);
              onFouling(v);
            }}
            aria-label={t("control.foulingAria")}
          />
          <p className="hint">{t("control.foulingHint")}</p>
        </div>

        <div className="field">
          <div className="field-label">
            <span className="eyebrow">{t("control.feed")}</span>
            <span className="num">{feed} K</span>
          </div>
          <input
            type="range"
            min="300"
            max="400"
            step="5"
            value={feed}
            onChange={(e) => {
              const v = Number(e.target.value);
              setFeed(v);
              onFeed(v);
            }}
            aria-label={t("control.feedAria")}
          />
          <p className="hint">{t("control.feedHint")}</p>
        </div>
      </div>
    </section>
  );
}
