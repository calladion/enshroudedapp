import { useEffect, useMemo, useState } from "react";
import { useStock } from "./useStock";
import type { Row, Status } from "./types";
import Settings from "./Settings";

// Present when running inside the desktop app window (pywebview).
declare global { interface Window { pywebview?: { api: Record<string, (...a: unknown[]) => Promise<unknown>> } } }
const desk = () => window.pywebview?.api;

const STATUS_TEXT: Record<Status, string> = { short: "Craft", grab: "Grab", ok: "Stocked" };

function ago(ts?: number) {
  if (!ts) return "never";
  const s = Math.max(0, Math.round(Date.now() / 1000 - ts));
  if (s < 60) return `${s}s ago`;
  if (s < 3600) return `${Math.floor(s / 60)}m ago`;
  return `${Math.floor(s / 3600)}h ago`;
}

function useTick(ms: number) {
  const [, set] = useState(0);
  useEffect(() => { const t = setInterval(() => set((n) => n + 1), ms); return () => clearInterval(t); }, [ms]);
}

function WatchRow({ r }: { r: Row }) {
  const [open, setOpen] = useState(false);
  const pct = r.min ? Math.min(100, (r.total / r.min) * 100) : 100;
  const carriedPct = r.min ? Math.min(100, (r.carried / r.min) * 100) : 0;
  const action = r.status === "short" ? `Craft ${r.need}` : r.status === "grab" ? `Grab ${r.grab}` : "";
  return (
    <div className={`row ${r.status}`} onClick={() => setOpen(!open)}>
      <div className="row-main">
        <span className="label">{r.label}</span>
        <span className="qty"><b>{r.total}</b> / {r.min}</span>
        <span className={`badge ${r.status}`}>{action || STATUS_TEXT[r.status]}</span>
      </div>
      <div className="bar" title={`${r.carried} carried, ${r.chests} in chests`}>
        <div className="fill chests" style={{ width: `${pct}%` }} />
        <div className="fill carried" style={{ width: `${carriedPct}%` }} />
      </div>
      <div className="sub">
        {r.carried} carried{r.carry ? ` (want ${r.carry})` : ""} · {r.chests} in chests
      </div>
      {open && (
        <div className="detail">
          {r.items.length === 0 && <div className="muted">None found in this character or world.</div>}
          {r.items.map((p) => (
            <div key={p.name} className="part">
              <div className="part-name">{p.name} <span className="muted">×{p.carried + p.chests}</span></div>
              {p.where.map((w) => <div key={w.place} className="where">{w.place}: {w.qty}</div>)}
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export default function App() {
  const { snap, online } = useStock();
  const [tab, setTab] = useState<"watch" | "inv" | "settings">("watch");
  const [q, setQ] = useState("");
  const [onlyProblems, setOnlyProblems] = useState(false);
  const [onTop, setOnTop] = useState(false);
  const [hasDesk, setHasDesk] = useState(!!window.pywebview);
  useEffect(() => {
    const f = () => setHasDesk(true);
    window.addEventListener("pywebviewready", f);
    return () => window.removeEventListener("pywebviewready", f);
  }, []);
  useTick(5000);

  const groups = useMemo(() => {
    const m = new Map<string, Row[]>();
    for (const r of snap?.watch ?? []) {
      if (onlyProblems && r.status === "ok") continue;
      m.set(r.group, [...(m.get(r.group) ?? []), r]);
    }
    return [...m.entries()];
  }, [snap, onlyProblems]);

  if (!snap) return <div className="app"><div className="muted pad">Waiting for the ShroudStock backend…</div></div>;
  const ready = snap.summary && snap.summary.short === 0 && snap.summary.grab === 0;
  const inv = snap.inventory.filter((i) => i.name.toLowerCase().includes(q.toLowerCase()));

  return (
    <div className="app">
      <header>
        <div>
          <div className="title">{snap.character ?? "No character"}</div>
          <div className="muted small">
            {snap.files.world?.file ?? "no world"} · {snap.chests} chests{snap.share_mode === "host" ? " · sharing" : ""} · saved {ago(snap.files.character?.saved_at)}
          </div>
        </div>
        <div className={`ready ${ready ? "ok" : "short"}`}>
          {ready ? "Ready to head out" : `${snap.summary.short} to craft · ${snap.summary.grab} to grab`}
        </div>
      </header>
      {!online && <div className="banner">Backend offline, retrying…</div>}
      {snap.share_mode === "client" && snap.remote && !snap.remote.ok && (
        <div className="banner">Can't get chests from host {snap.remote.host || "(no host_url set)"}: {snap.remote.error}</div>
      )}
      {snap.error && <div className="banner">Last read failed: {snap.error} (showing previous data)</div>}
      <nav>
        <button className={tab === "watch" ? "on" : ""} onClick={() => setTab("watch")}>Watch list</button>
        <button className={tab === "inv" ? "on" : ""} onClick={() => setTab("inv")}>Everything</button>
        <button className={tab === "settings" ? "on" : ""} onClick={() => setTab("settings")}>Settings</button>
        <div className="tools">
          {tab === "watch" && (
            <label className="toggle"><input type="checkbox" checked={onlyProblems}
              onChange={(e) => setOnlyProblems(e.target.checked)} /> Only problems</label>
          )}
          {hasDesk && (
            <>
              <button title="Keep this window above the game" className={onTop ? "on" : ""}
                onClick={async () => setOnTop(!!(await desk()!.set_on_top(!onTop)))}>📌</button>
              <button title="Edit watch list (config.toml)" onClick={() => desk()!.open_config()}>✎</button>
            </>
          )}
        </div>
      </nav>
      {tab === "settings" ? <Settings /> : tab === "watch" ? (
        groups.map(([g, rows]) => (
          <section key={g}>
            <h2>{g}</h2>
            {rows.map((r) => <WatchRow key={r.label} r={r} />)}
          </section>
        ))
      ) : (
        <section>
          <input className="search" placeholder="Filter items…" value={q} onChange={(e) => setQ(e.target.value)} />
          <table>
            <thead><tr><th>Item</th><th>Carried</th><th>Chests</th></tr></thead>
            <tbody>
              {inv.map((i) => (
                <tr key={i.id}><td title={i.id}>{i.name}</td><td>{i.carried || ""}</td><td>{i.chests || ""}</td></tr>
              ))}
            </tbody>
          </table>
        </section>
      )}
      <footer className="muted small">Read-only · parsed in {snap.parse_ms} ms · v{snap.version}</footer>
    </div>
  );
}
