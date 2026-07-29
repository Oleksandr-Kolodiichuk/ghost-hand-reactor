import React, { useMemo } from "react";
import { useI18n } from "../i18n.jsx";

const W = 900;
const H = 340;
const PAD = { top: 16, right: 54, bottom: 26, left: 46 };

/**
 * Temperature trend with the alarm bands drawn as territory rather than
 * lines, plus the valve position as a stepped trace on its own axis.
 *
 * The two series share an x-axis on purpose: the moment the agent opens the
 * valve is visible directly underneath the moment the temperature stops
 * rising. That vertical alignment is the whole argument of the project.
 */
export default function TrendChart({ history, limits }) {
  const { t } = useI18n();
  const plot = useMemo(() => {
    if (!history.length) return null;

    const innerW = W - PAD.left - PAD.right;
    const innerH = H - PAD.top - PAD.bottom;

    const times = history.map((d) => d.t);
    const tMin = times[0];
    const tMax = Math.max(times[times.length - 1], tMin + 1);

    const temps = history.map((d) => d.temperature);
    const yLow = Math.min(300, Math.floor(Math.min(...temps) / 10) * 10 - 5);
    const yHigh = Math.max(
      limits.critical + 25,
      Math.ceil(Math.max(...temps) / 10) * 10 + 10
    );

    const x = (t) => PAD.left + ((t - tMin) / (tMax - tMin)) * innerW;
    const y = (v) => PAD.top + innerH - ((v - yLow) / (yHigh - yLow)) * innerH;
    const yValve = (v) => PAD.top + innerH - v * innerH;

    const tempPath = history
      .map((d, i) => `${i === 0 ? "M" : "L"}${x(d.t).toFixed(1)},${y(d.temperature).toFixed(1)}`)
      .join(" ");

    // stepped, because a valve holds its position between commands
    let valvePath = "";
    history.forEach((d, i) => {
      const px = x(d.t).toFixed(1);
      const py = yValve(d.valve).toFixed(1);
      if (i === 0) valvePath += `M${px},${py}`;
      else {
        const prev = history[i - 1];
        valvePath += ` L${px},${yValve(prev.valve).toFixed(1)} L${px},${py}`;
      }
    });

    const ticks = [];
    const step = yHigh - yLow > 150 ? 40 : 20;
    for (let v = Math.ceil(yLow / step) * step; v <= yHigh; v += step) ticks.push(v);

    return {
      x,
      y,
      yValve,
      tempPath,
      valvePath,
      ticks,
      yLow,
      yHigh,
      innerW,
      innerH,
      last: history[history.length - 1],
      tMin,
      tMax,
    };
  }, [history, limits]);

  if (!plot) {
    return (
      <div className="feed-empty">
        {t("trend.empty1")}
        <br />
        {t("trend.empty2")}
      </div>
    );
  }

  const bandTop = PAD.top;
  const criticalY = plot.y(limits.critical);
  const warningY = plot.y(limits.warning);
  const floorY = PAD.top + plot.innerH;

  return (
    <svg
      className="trend-svg"
      viewBox={`0 0 ${W} ${H}`}
      preserveAspectRatio="xMidYMid meet"
      role="img"
      aria-label={t("trend.ariaTrend", { value: plot.last.temperature.toFixed(1) })}
    >
      {/* alarm territory: drawn first so the data sits on top of it */}
      <rect
        x={PAD.left}
        y={bandTop}
        width={plot.innerW}
        height={Math.max(0, criticalY - bandTop)}
        style={{ fill: "var(--alarm-bg)" }}
      />
      <rect
        x={PAD.left}
        y={criticalY}
        width={plot.innerW}
        height={Math.max(0, warningY - criticalY)}
        style={{ fill: "var(--warn-bg)" }}
      />

      {/* horizontal grid */}
      {plot.ticks.map((v) => (
        <g key={v}>
          <line
            x1={PAD.left}
            x2={PAD.left + plot.innerW}
            y1={plot.y(v)}
            y2={plot.y(v)}
            style={{ stroke: "var(--rule)" }}
            strokeWidth="1"
          />
          <text
            x={PAD.left - 8}
            y={plot.y(v) + 3.5}
            textAnchor="end"
            style={{ fill: "var(--ink-faint)" }}
            fontSize="10"
            fontFamily="IBM Plex Mono, monospace"
          >
            {v}
          </text>
        </g>
      ))}

      {/* limit lines */}
      <line
        x1={PAD.left}
        x2={PAD.left + plot.innerW}
        y1={criticalY}
        y2={criticalY}
        style={{ stroke: "var(--alarm)" }}
        strokeWidth="1"
        strokeDasharray="5 4"
        opacity="0.75"
      />
      <text
        x={PAD.left + plot.innerW + 6}
        y={criticalY + 3.5}
        style={{ fill: "var(--alarm)" }}
        fontSize="9.5"
        fontFamily="IBM Plex Mono, monospace"
      >
        {t("trend.crit")}
      </text>
      <line
        x1={PAD.left}
        x2={PAD.left + plot.innerW}
        y1={warningY}
        y2={warningY}
        style={{ stroke: "var(--warn)" }}
        strokeWidth="1"
        strokeDasharray="5 4"
        opacity="0.7"
      />
      <text
        x={PAD.left + plot.innerW + 6}
        y={warningY + 3.5}
        style={{ fill: "var(--warn)" }}
        fontSize="9.5"
        fontFamily="IBM Plex Mono, monospace"
      >
        {t("trend.warn")}
      </text>

      {/* valve trace, kept visually subordinate to the process value */}
      <path
        d={plot.valvePath}
        fill="none"
        style={{ stroke: "var(--cognition)" }}
        strokeWidth="1.4"
        opacity="0.62"
        strokeLinejoin="miter"
      />

      {/* the measured process value */}
      <path
        d={plot.tempPath}
        fill="none"
        style={{ stroke: "var(--ink)" }}
        strokeWidth="1.9"
        strokeLinejoin="round"
        strokeLinecap="round"
      />

      {/* live head */}
      <circle
        cx={plot.x(plot.last.t)}
        cy={plot.y(plot.last.temperature)}
        r="3.2"
        style={{
          fill:
            plot.last.temperature >= limits.critical
              ? "var(--alarm)"
              : plot.last.temperature >= limits.warning
              ? "var(--warn)"
              : "var(--ink)",
        }}
      />

      {/* axes */}
      <line
        x1={PAD.left}
        x2={PAD.left + plot.innerW}
        y1={floorY}
        y2={floorY}
        style={{ stroke: "var(--rule)" }}
        strokeWidth="1"
      />
      <text
        x={PAD.left}
        y={H - 8}
        style={{ fill: "var(--ink-faint)" }}
        fontSize="10"
        fontFamily="IBM Plex Mono, monospace"
      >
        t = {plot.tMin.toFixed(0)} s
      </text>
      <text
        x={PAD.left + plot.innerW}
        y={H - 8}
        textAnchor="end"
        style={{ fill: "var(--ink-faint)" }}
        fontSize="10"
        fontFamily="IBM Plex Mono, monospace"
      >
        {plot.tMax.toFixed(0)} s
      </text>

      {/* valve axis on the right */}
      <text
        x={PAD.left + plot.innerW + 6}
        y={PAD.top + plot.innerH}
        style={{ fill: "var(--cognition)" }}
        fontSize="9.5"
        opacity="0.8"
        fontFamily="IBM Plex Mono, monospace"
      >
        0%
      </text>
      <text
        x={PAD.left + plot.innerW + 6}
        y={PAD.top + 8}
        style={{ fill: "var(--cognition)" }}
        fontSize="9.5"
        opacity="0.8"
        fontFamily="IBM Plex Mono, monospace"
      >
        100%
      </text>
    </svg>
  );
}
