import { useCallback, useEffect, useRef, useState } from "react";

const MAX_POINTS = 260;
const MAX_ENTRIES = 300;

/**
 * Single source of truth for the console: opens the WebSocket, keeps the
 * rolling telemetry window and the agent's event feed, and reconnects on
 * its own so a dropped socket never ends the demo.
 */
export function useTelemetry() {
  const [connected, setConnected] = useState(false);
  const [state, setState] = useState(null);
  const [stats, setStats] = useState(null);
  const [history, setHistory] = useState([]);
  const [entries, setEntries] = useState([]);
  const [limits, setLimits] = useState({ warning: 345, critical: 385, meltdown: 500 });
  const [running, setRunning] = useState(false);
  const [mode, setMode] = useState("supervised");

  const socketRef = useRef(null);
  const retryRef = useRef(null);

  useEffect(() => {
    let disposed = false;

    const connect = () => {
      if (disposed) return;
      const proto = window.location.protocol === "https:" ? "wss" : "ws";
      const ws = new WebSocket(`${proto}://${window.location.host}/ws`);
      socketRef.current = ws;

      ws.onopen = () => setConnected(true);

      ws.onmessage = (event) => {
        const msg = JSON.parse(event.data);

        if (msg.kind === "snapshot") {
          setState(msg.state);
          setStats(msg.stats);
          setHistory(msg.history || []);
          setLimits(msg.limits || limits);
          setRunning(msg.running);
          setMode(msg.mode);
          return;
        }

        if (msg.kind === "state") {
          setState(msg.state);
          setStats(msg.stats);
          setHistory((prev) => {
            const next = [...prev, msg.state];
            return next.length > MAX_POINTS ? next.slice(-MAX_POINTS) : next;
          });
          return;
        }

        if (msg.kind === "trace") {
          setEntries((prev) => {
            const next = [...prev, msg.event];
            return next.length > MAX_ENTRIES ? next.slice(-MAX_ENTRIES) : next;
          });
          if (msg.event.kind === "system" && msg.event.message.startsWith("Run started")) {
            setRunning(true);
            setHistory([]);
          }
          return;
        }

        if (msg.kind === "finished") {
          setRunning(false);
          setStats(msg.stats);
        }
      };

      ws.onclose = () => {
        setConnected(false);
        if (!disposed) retryRef.current = setTimeout(connect, 1200);
      };

      ws.onerror = () => ws.close();
    };

    connect();
    return () => {
      disposed = true;
      clearTimeout(retryRef.current);
      socketRef.current?.close();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const post = useCallback(async (path, body) => {
    const res = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body ?? {}),
    });
    return res.json();
  }, []);

  const start = useCallback(
    async (nextMode) => {
      setEntries([]);
      setHistory([]);
      setMode(nextMode);
      setRunning(true);
      await post("/api/run/start", { mode: nextMode });
    },
    [post]
  );

  const stop = useCallback(async () => {
    await post("/api/run/stop");
    setRunning(false);
  }, [post]);

  return {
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
    setValve: (position) => post("/api/valve", { position }),
    setFouling: (level) => post("/api/disturbance/fouling", { level }),
    setFeed: (temperature) => post("/api/disturbance/feed", { temperature }),
  };
}
