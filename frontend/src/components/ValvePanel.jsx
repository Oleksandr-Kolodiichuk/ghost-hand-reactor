import React from "react";
import { useI18n } from "../i18n.jsx";

/**
 * The single actuator in the plant, drawn as a butterfly valve so the
 * position reads at a glance from the back of the room.
 */
export default function ValvePanel({ state, onValve, disabled }) {
  const { t } = useI18n();
  const valve = state?.valve ?? 0;
  const hot = valve >= 0.95;
  const angle = 90 - valve * 90; // 90deg = shut, 0deg = wide open

  return (
    <section className="panel">
      <header className="panel-header">
        <span className="eyebrow">{t("valve.header")}</span>
        <span className="eyebrow">{hot ? t("valve.fullCooling") : t("valve.modulating")}</span>
      </header>

      <div className="valve-row">
        <svg
          className="valve-figure"
          width="76"
          height="76"
          viewBox="0 0 76 76"
          role="img"
          aria-label={t("valve.ariaValve", { value: (valve * 100).toFixed(0) })}
        >
          <circle cx="38" cy="38" r="27" fill="#11151b" stroke="#2b323d" strokeWidth="1.5" />
          <circle
            cx="38"
            cy="38"
            r="27"
            fill="none"
            stroke={hot ? "#ff4438" : "#4ea8de"}
            strokeWidth="2.5"
            strokeDasharray={`${valve * 169.6} 169.6`}
            transform="rotate(-90 38 38)"
            style={{ transition: "stroke-dasharray 0.4s ease" }}
          />
          <line
            x1="38"
            y1="20"
            x2="38"
            y2="56"
            stroke={hot ? "#ff4438" : "#dce2ea"}
            strokeWidth="3.5"
            strokeLinecap="round"
            transform={`rotate(${angle} 38 38)`}
            style={{ transition: "transform 0.4s ease" }}
          />
          <circle cx="38" cy="38" r="3" fill="#0e1116" stroke="#5a6472" strokeWidth="1" />
        </svg>

        <div className="valve-detail">
          <div className="valve-value">{(valve * 100).toFixed(0)}%</div>
          <div className="valve-track">
            <div
              className="valve-fill"
              data-hot={String(hot)}
              style={{ width: `${valve * 100}%` }}
            />
          </div>
          <input
            type="range"
            min="0"
            max="1"
            step="0.05"
            value={valve}
            disabled={disabled}
            onChange={(e) => onValve(Number(e.target.value))}
            aria-label={t("valve.ariaOverride")}
          />
          <p className="valve-note">{t("valve.note")}</p>
        </div>
      </div>
    </section>
  );
}
