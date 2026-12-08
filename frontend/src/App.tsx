import { useEffect, useMemo, useState } from "react";
import { useStock } from "./useStock";
import type { Row, Status, WatchDef } from "./types";
import Settings from "./Settings";
import ItemGrid from "./ItemGrid";
import { FarmingTab, GatheredTab } from "./Planner";
import ChestsTab, { useTimers } from "./Chests";
import WatchEditor, { loadWatchlist, saveWatchlist } from "./WatchEditor";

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

function WatchCard({ r, editing, onEdit }: { r: Row; editing: boolean; onEdit: () => void }) {
  const [open, setOpen] = useState(false);
  const pct = r.min ? Math.min(100, (r.total / r.min) * 100) : 100;
  const carriedPct = r.min ? Math.min(100, (r.carried / r.min) * 100) : 0;
  const action = r.status === "short" ? `Craft ${r.need}` : r.status === "grab" ? `Grab ${r.grab}` : "";
  return (
    <div className={`row ${r.status} ${editing ? "editing" : ""}`} onClick={() => (editing ? onEdit() : setOpen(!open))}>
      <div className="row-main">
        <span className="label">{r.label}</span>
        <span className="qty"><b>{r.total}</b> / {r.min}</span>
        {editing ? <span className="badge edit">Edit</span>
          : <span className={`badge ${r.status}`}>{action || STATUS_TEXT[r.status]}</span>}
      </div>
      <div className="bar" title={`${r.carried} carried, ${r.chests} in chests`}>
        <div className="fill chests" style={{ width: `${pct}%` }} />
        <div className="fill carried" style={{ width: `${carriedPct}%` }} />
      </div>
      <div className="sub">
        {r.carried} carried{r.carry ? ` (want ${r.carry})` : ""} · {r.chests} in chests
      </div>
      {open && !editing && (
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

// Suggest a group for an item picked from the grid, preferring groups that already exist.
function groupFor(category: string, existing: string[]) {
  const want = { arrow: "Ammo", potion: "Healing", bandage: "Healing", food: "Food", spell: "Magic" }[category] ?? "Other";
  return existing.find((g) => g.toLowerCase() === want.toLowerCase()) ?? want;
}

const BLANK: WatchDef = { label: "", group: "Watch list", items: [], match: [], exclude: [], min: 10, carry: 0 };

export default function App() {
  const { snap, online } = useStock();
  const [tab, setTab] = useState<"watch" | "gathered" | "farming" | "chests" | "inv" | "settings">("watch");
  const [onlyProblems, setOnlyProblems] = useState(false);
  const [editing, setEditing] = useState(false);
  const [defs, setDefs] = useState<WatchDef[]>([]);
  const [editIdx, setEditIdx] = useState<number | null>(null);   // -1 = new row
  const [draft, setDraft] = useState<WatchDef>(BLANK);
  useTick(5000);
  const timers = useTimers();

  useEffect(() => { if (snap) loadWatchlist().then(setDefs); }, [snap?.version]);

  const groups = useMemo(() => {
    const m = new Map<string, { r: Row; i: number }[]>();
    (snap?.watch ?? []).forEach((r, i) => {
      if (onlyProblems && !editing && r.status === "ok") return;
      m.set(r.group, [...(m.get(r.group) ?? []), { r, i }]);
    });
    return [...m.entries()];
  }, [snap, onlyProblems, editing]);
  const groupNames = useMemo(() => [...new Set(defs.map((d) => d.group))], [defs]);

  const openEditor = (idx: number, init?: WatchDef) => {
    setDraft(init ?? (idx >= 0 ? defs[idx] : { ...BLANK, group: groupNames[0] ?? "Watch list" }));
    setEditIdx(idx);
  };
  const commit = async (list: WatchDef[]) => {
    const err = await saveWatchlist(list);
    if (!err) { setDefs(list); setEditIdx(null); }
    return err;
  };

  if (!snap) return <div className="app"><div className="muted pad">Waiting for the ShroudStock backend…</div></div>;
  const ready = snap.summary && snap.summary.short === 0 && snap.summary.grab === 0;

  return (
    <div className="app">
      <header>
        <div>
          <div className="title">{snap.character ?? "No character"}</div>
          <div className="muted small">
            {snap.files.world?.file ?? "no world"} · {snap.chests} chests{snap.share_mode === "host" ? " · sharing" : ""} · saved {ago(snap.files.character?.saved_at)}
          </div>
        </div>
        <nav>
          <button className={tab === "watch" ? "on" : ""} onClick={() => setTab("watch")}>Watch list</button>
          <button className={tab === "gathered" ? "on" : ""} onClick={() => setTab("gathered")}>Gathered</button>
          <button className={tab === "farming" ? "on" : ""} onClick={() => setTab("farming")}>Farming</button>
          <button className={tab === "chests" ? "on" : ""} onClick={() => setTab("chests")}>
            Chests{timers.ready > 0 && <span className="pill" title="ready to loot again">{timers.ready}</span>}</button>
          <button className={tab === "inv" ? "on" : ""} onClick={() => setTab("inv")}>Everything</button>
          <button className={tab === "settings" ? "on" : ""} onClick={() => setTab("settings")}>Settings</button>
        </nav>
        <div className={`ready ${ready ? "ok" : "short"}`}>
          {ready ? "Ready to head out" : `${snap.summary.short} to craft · ${snap.summary.grab} to grab`}
        </div>
      </header>
      {!online && <div className="banner">Backend offline, retrying…</div>}
      {snap.error && <div className="banner">Last read failed: {snap.error} (showing previous data)</div>}
      {snap.share_mode === "client" && snap.remote && !snap.remote.ok && (
        <div className="banner">Can't get chests from host {snap.remote.host || "(no host_url set)"}: {snap.remote.error}</div>
      )}

      {tab === "settings" && <Settings />}
      {tab === "gathered" && <GatheredTab blockers={snap.blockers} items={snap.inventory} out={snap.gathered_out ?? []} />}
      {tab === "farming" && <FarmingTab blockers={snap.blockers} crops={snap.farming} items={snap.inventory} />}
      {tab === "chests" && <ChestsTab data={timers} />}
      {tab === "inv" && <ItemGrid items={snap.inventory} watch={snap.watch}
        onWatch={(it) => openEditor(-1, { ...BLANK, label: it.name, items: [it.name], group: groupFor(it.category, groupNames) })} />}
      {tab === "watch" && (
        <>
          <div className="toolbar">
            {!editing && <label className="toggle"><input type="checkbox" checked={onlyProblems}
              onChange={(e) => setOnlyProblems(e.target.checked)} /> Only problems</label>}
            <span style={{ flex: 1 }} />
            {editing && <button className="primary" onClick={() => openEditor(-1)}>+ Add row</button>}
            <button className={editing ? "on" : ""} onClick={() => setEditing(!editing)}>
              {editing ? "Done editing" : "Edit watch list"}</button>
          </div>
          {snap.watch.length === 0 && (
            <div className="empty">Your watch list is empty. Click <b>Edit watch list</b>, or pick items from <b>Everything</b>.</div>
          )}
          {groups.map(([g, rows]) => (
            <section key={g}>
              <h2>{g}</h2>
              <div className="cards">
                {rows.map(({ r, i }) => <WatchCard key={r.label + i} r={r} editing={editing} onEdit={() => openEditor(i)} />)}
              </div>
            </section>
          ))}
        </>
      )}
      {editIdx !== null && (
        <WatchEditor initial={draft} groups={groupNames}
          onCancel={() => setEditIdx(null)}
          onSave={(w) => commit(editIdx >= 0 ? defs.map((d, i) => (i === editIdx ? w : d)) : [...defs, w])}
          onDelete={editIdx >= 0 ? () => commit(defs.filter((_, i) => i !== editIdx)) : undefined} />
      )}
      <footer className="muted small">Read-only · parsed in {snap.parse_ms} ms · v{snap.version}</footer>
    </div>
  );
}
