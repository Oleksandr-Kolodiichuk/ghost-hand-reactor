import React, { useEffect, useRef } from "react";
import { useI18n } from "../i18n.jsx";

// Tool results are already implied by the tool call and the trend line;
// showing both doubles the volume without adding information.
const HIDDEN = new Set(["tool_result", "sim"]);

const KNOWN_KINDS = new Set([
  "perception",
  "reasoning",
  "tool_call",
  "tool_result",
  "correction",
  "system",
  "sim",
]);

/**
 * The agent's inner monologue, in the order it happened. This is the
 * "verbose mode" the showcase asks for: the audience should be able to read
 * why the machine did what it did, not just watch the outcome.
 */
export default function CognitiveStream({ entries, running }) {
  const { t } = useI18n();
  const scrollRef = useRef(null);
  const pinnedRef = useRef(true);

  // Long quiet stretches are real, but printing "holding" forty times in a
  // row buries the moments that matter. Consecutive no-action cycles are
  // folded into one row with a counter.
  const visible = [];
  for (const e of entries) {
    if (HIDDEN.has(e.kind)) continue;
    const quiet = e.kind === "reasoning" && /holding\.$/.test(e.message.trim());
    const prev = visible[visible.length - 1];
    if (quiet && prev?.folded) {
      prev.count += 1;
      prev.sim_time = e.sim_time;
      prev.message = e.message;
      continue;
    }
    if (e.kind === "perception" && prev?.folded) continue;
    visible.push({ ...e, folded: quiet, count: 1 });
  }

  useEffect(() => {
    const el = scrollRef.current;
    if (el && pinnedRef.current) el.scrollTop = el.scrollHeight;
  }, [visible.length]);

  const onScroll = () => {
    const el = scrollRef.current;
    if (!el) return;
    pinnedRef.current = el.scrollHeight - el.scrollTop - el.clientHeight < 40;
  };

  return (
    <section className="panel feed">
      <header className="panel-header">
        <span className="eyebrow">{t("cognitive.header")}</span>
        <span className="eyebrow">{t("cognitive.events", { count: visible.length })}</span>
      </header>

      <div className="feed-scroll" ref={scrollRef} onScroll={onScroll}>
        {visible.length === 0 ? (
          <div className="feed-empty">
            {running ? t("cognitive.waitingRunning") : t("cognitive.waitingIdle")}
          </div>
        ) : (
          visible.map((e) => (
            <article
              key={e.seq}
              className="entry"
              data-kind={e.kind}
              data-modified={String(Boolean(e.payload?.modified))}
            >
              <div className="entry-time">{e.sim_time.toFixed(0)}s</div>
              <div className="entry-body">
                <span className="entry-kind">
                  {KNOWN_KINDS.has(e.kind) ? t(`cognitive.labels.${e.kind}`) : e.kind}
                  {e.count > 1 && t("cognitive.cycles", { count: e.count })}
                </span>
                <div className="entry-text">{e.message}</div>
              </div>
            </article>
          ))
        )}
      </div>
    </section>
  );
}
