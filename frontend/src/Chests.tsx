import { useEffect, useRef, useState } from "react";

interface Timer { id: string; label: string; minutes: number; started: number; ready_at: number; remaining: number }
interface State { minutes: number; timers: Timer[]; now: number }

const api = async (method: string, path: string, body?: unknown): Promise<State> =>
  (await fetch(`/api/timers${path}`, {
    method, headers: { "Content-Type": "application/json" }, body: body ? JSON.stringify(body) : undefined,
  })).json();

function fmt(s: number) {
  s = Math.ceil(s);
  const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), sec = s % 60;
  return h ? `${h}:${String(m).padStart(2, "0")}:${String(sec).padStart(2, "0")}` : `${m}:${String(sec).padStart(2, "0")}`;
}

function chime() {
  try {
    const ctx = new AudioContext();
    [660, 880].forEach((f, i) => {
      const o = ctx.createOscillator(), g = ctx.createGain();
      o.frequency.value = f; o.connect(g); g.connect(ctx.destination);
      const t = ctx.currentTime + i * 0.25;
      g.gain.setValueAtTime(0.0001, t); g.gain.exponentialRampToValueAtTime(0.25, t + 0.02);
      g.gain.exponentialRampToValueAtTime(0.0001, t + 0.22);
      o.start(t); o.stop(t + 0.25);
    });
  } catch { /* no audio device */ }
}

// Polls the backend so timers started with the Ctrl+Alt+C hotkey (in game) show up within a second.
export function useTimers() {
  const [st, setSt] = useState<State | null>(null);
  const skew = useRef(0);       // backend clock minus browser clock
  const [, tick] = useState(0);
  useEffect(() => {
    let alive = true;
    const load = () => fetch("/api/timers").then((r) => r.json()).then((s: State) => {
      if (!alive) return;
      skew.current = s.now - Date.now() / 1000;
      setSt(s);
    }).catch(() => {});
    load();
    const poll = setInterval(load, 1000);
    const t = setInterval(() => tick((n) => n + 1), 1000);
    return () => { alive = false; clearInterval(poll); clearInterval(t); };
  }, []);
  const now = Date.now() / 1000 + skew.current;
  const timers = (st?.timers ?? []).map((t) => ({ ...t, remaining: Math.max(0, t.ready_at - now) }));

  // Chime once when a timer reaches zero while the app is open.
  const rang = useRef<Set<string>>(new Set());
  const first = useRef(true);
  useEffect(() => {
    if (!st) return;
    let ring = false;
    for (const t of timers) {
      const key = `${t.id}:${t.started}`;
      if (t.remaining <= 0 && !rang.current.has(key)) { rang.current.add(key); if (!first.current) ring = true; }
    }
    first.current = false;
    if (ring) chime();
  });
  return { st, setSt, timers, ready: timers.filter((t) => t.remaining <= 0).length };
}

export default function ChestsTab({ data }: { data: ReturnType<typeof useTimers> }) {
  const { st, setSt, timers } = data;
  const [label, setLabel] = useState("");
  const [renaming, setRenaming] = useState<string | null>(null);
  const [name, setName] = useState("");
  if (!st) return null;

  const start = async () => { setSt(await api("POST", "", { label })); setLabel(""); };
  const restart = async (t: Timer) => setSt(await api("PUT", `/${t.id}`, { restart: true }));
  const remove = async (t: Timer) => setSt(await api("DELETE", `/${t.id}`));
  const rename = async (t: Timer) => { setSt(await api("PUT", `/${t.id}`, { label: name })); setRenaming(null); };
  const setMinutes = async (t: Timer, m: number) => setSt(await api("PUT", `/${t.id}`, { minutes: m }));
  const setDefault = async (m: number) => { if (m > 0) setSt(await api("PUT", "/default", { minutes: m })); };

  return (
    <section className="chests">
      <div className="toolbar">
        <input className="search" placeholder="Chest name (optional), e.g. Ancient Spire chest" value={label}
          onChange={(e) => setLabel(e.target.value)} onKeyDown={(e) => e.key === "Enter" && start()} />
        <button className="primary" onClick={start}>+ Just opened a chest</button>
      </div>
      <div className="muted small hint">
        In game, press <b>Ctrl+Alt+C</b> right after looting a chest to start a timer without leaving the game.
        Respawn time&nbsp;
        <input className="mins" type="number" min={1} defaultValue={st.minutes} key={st.minutes}
          onBlur={(e) => setDefault(Number(e.target.value))}
          onKeyDown={(e) => e.key === "Enter" && setDefault(Number((e.target as HTMLInputElement).value))} /> min
        for new timers. Chests only come back while you're away from that area.
      </div>
      {timers.length === 0 && <div className="empty">No chest timers yet.</div>}
      <div className="cards">
        {timers.map((t, i) => {
          const done = t.remaining <= 0;
          const pct = Math.min(100, 100 - (t.remaining / (t.minutes * 60)) * 100);
          return (
            <div key={t.id} className={`row timer ${done ? "ok" : "wait"} ${i === 0 ? "latest" : ""}`}>
              <div className="row-main">
                {renaming === t.id
                  ? <input className="rename" autoFocus value={name} onChange={(e) => setName(e.target.value)}
                      onBlur={() => rename(t)} onKeyDown={(e) => e.key === "Enter" && rename(t)} />
                  : <span className="label" title="Click to rename" onClick={() => { setRenaming(t.id); setName(t.label); }}>
                      {t.label}{i === 0 && <span className="muted small"> · last opened</span>}</span>}
                <span className={`countdown ${done ? "ready-now" : ""}`}>{done ? "Ready" : fmt(t.remaining)}</span>
              </div>
              <div className="bar"><div className={`fill ${done ? "done" : "carried"}`} style={{ width: `${pct}%` }} /></div>
              <div className="sub timer-actions">
                <span>{done ? "Ready since" : "Ready at"} {new Date(t.ready_at * 1000).toLocaleTimeString([], { hour: "numeric", minute: "2-digit" })}</span>
                <select value={t.minutes} onChange={(e) => setMinutes(t, Number(e.target.value))}>
                  {[...new Set([5, 10, 15, 20, 30, 45, 60, 90, 120, t.minutes])].sort((a, b) => a - b)
                    .map((m) => <option key={m} value={m}>{m} min</option>)}
                </select>
                <span style={{ flex: 1 }} />
                <button onClick={() => restart(t)}>Looted again</button>
                <button className="danger" onClick={() => remove(t)}>Remove</button>
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
