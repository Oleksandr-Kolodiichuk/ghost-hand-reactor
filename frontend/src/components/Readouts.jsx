import React from "react";
import { useI18n } from "../i18n.jsx";

function Readout({ label, value, unit, sub, alarm }) {
  return (
    <div className="readout" data-alarm={alarm || "none"}>
      <span className="eyebrow">{label}</span>
      <div className="readout-value">
        {value}
        {unit && <span className="unit">{unit}</span>}
      </div>
      <span className="readout-sub">{sub}</span>
    </div>
  );
}

/** The four numbers an operator actually watches on this unit. */
export default function Readouts({ state, limits }) {
  const { t } = useI18n();
  const tVal = state?.temperature ?? 0;
  const rate = state?.d_temp_dt ?? 0;
  const conc = state?.concentration ?? 0;
  const conv = state?.conversion ?? 0;

  const tempAlarm =
    tVal >= limits.critical ? "alarm" : tVal >= limits.warning ? "warn" : "none";

  // The rate is the leading indicator, so it gets its own alarm logic:
  // a fast climb is worth flagging even while the temperature still reads
  // as perfectly normal.
  const rateAlarm = rate >= 0.35 ? "alarm" : rate >= 0.22 ? "warn" : "none";

  return (
    <div className="readout-bank">
      <Readout
        label={t("readouts.temperature")}
        value={tVal.toFixed(1)}
        unit="K"
        sub={t("readouts.limitsSub", { warning: limits.warning, critical: limits.critical })}
        alarm={tempAlarm}
      />
      <Readout
        label={t("readouts.rateOfChange")}
        value={`${rate >= 0 ? "+" : ""}${rate.toFixed(2)}`}
        unit="K/s"
        sub={rateAlarm === "none" ? t("readouts.normalDrift") : t("readouts.runawayPrecursor")}
        alarm={rateAlarm}
      />
      <Readout
        label={t("readouts.reactantA")}
        value={conc.toFixed(3)}
        unit="mol/L"
        sub={t("readouts.feedConc")}
      />
      <Readout
        label={t("readouts.conversion")}
        value={`${(conv * 100).toFixed(1)}`}
        unit="%"
        sub={t("readouts.batchYield")}
      />
    </div>
  );
}
