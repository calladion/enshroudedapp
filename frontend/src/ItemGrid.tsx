import { useMemo, useState } from "react";
import { iconFor } from "./icons";
import type { InvRow, Row } from "./types";

type Sort = "low" | "most" | "name";

export default function ItemGrid({ items, watch, onWatch }: {
  items: InvRow[]; watch: Row[]; onWatch: (item: InvRow) => void;
}) {
  const [q, setQ] = useState("");
  const [sort, setSort] = useState<Sort>("low");
  const [cat, setCat] = useState<string>("");
  const [selId, setSelId] = useState<string | null>(null);
  const sel = items.find((i) => i.id === selId) ?? null;   // stays current as saves update

  // name -> worst watch status that covers it
  const watched = useMemo(() => {
    const m = new Map<string, "short" | "grab" | "ok">();
    const rank = { short: 0, grab: 1, ok: 2 };
    for (const r of watch) for (const p of r.items) {
      const cur = m.get(p.name);
      if (!cur || rank[r.status] < rank[cur]) m.set(p.name, r.status);
    }
    return m;
  }, [watch]);

  const [onlyMats, setOnlyMats] = useState(false);
  const pool = useMemo(() => (onlyMats ? items.filter((i) => i.material) : items), [items, onlyMats]);
  const cats = useMemo(() => [...new Set(pool.map((i) => i.category))].sort(), [pool]);
  const shown = useMemo(() => {
    const needle = q.toLowerCase();
    const list = pool.filter((i) => (!cat || i.category === cat) && i.name.toLowerCase().includes(needle));
    const total = (i: InvRow) => i.carried + i.chests;
    const pri = (i: InvRow) => ({ short: 0, grab: 1, ok: 2 }[watched.get(i.name) ?? "ok"] ?? 2) + (watched.has(i.name) ? 0 : 3);
    return list.sort(
      sort === "name" ? (a, b) => a.name.localeCompare(b.name)
        : sort === "most" ? (a, b) => total(b) - total(a)
          : (a, b) => pri(a) - pri(b) || total(a) - total(b) || a.name.localeCompare(b.name));
  }, [pool, q, cat, sort, watched]);

  return (
    <section>
      <div className="grid-tools">
        <input className="search" placeholder={`Search ${pool.length} ${onlyMats ? "crafting materials" : "items"}…`} value={q} onChange={(e) => setQ(e.target.value)} />
        <select value={cat} onChange={(e) => setCat(e.target.value)}>
          <option value="">All kinds</option>
          {cats.map((c) => <option key={c} value={c}>{c}</option>)}
        </select>
        <select value={sort} onChange={(e) => setSort(e.target.value as Sort)}>
          <option value="low">Low stock first</option>
          <option value="most">Most first</option>
          <option value="name">Name</option>
        </select>
        <label className="toggle small" title="Hide weapons, armor, food, potions, arrows and building pieces">
          <input type="checkbox" checked={onlyMats} onChange={(e) => { setOnlyMats(e.target.checked); setCat(""); }} /> Only crafting materials
        </label>
      </div>
      <div className="tiles">
        {shown.map((i) => {
          const [glyph, bg] = iconFor(i.category);
          const st = watched.get(i.name);
          return (
            <div key={i.id} className={`tile ${st ?? ""} ${sel?.id === i.id ? "sel" : ""}`} onClick={() => setSelId(i.id)}
              title={`${i.name}\n${i.carried} carried · ${i.chests} in chests`}>
              <div className="tile-icon" style={{ background: bg }}>
                <span>{glyph}</span>
                <b className="tile-qty">{i.carried + i.chests}</b>
                {st && <i className={`dot ${st}`} />}
              </div>
              <div className="tile-name">{i.name}</div>
            </div>
          );
        })}
      </div>
      {sel && (
        <div className="drawer">
          <div className="drawer-head">
            <span className="drawer-icon" style={{ background: iconFor(sel.category)[1] }}>{iconFor(sel.category)[0]}</span>
            <div style={{ flex: 1 }}>
              <div className="title">{sel.name}</div>
              <div className="muted small">{sel.carried} carried · {sel.chests} in chests · {sel.category}</div>
            </div>
            {!watched.has(sel.name) && <button className="primary" onClick={() => onWatch(sel)}>+ Watch</button>}
            <button onClick={() => setSelId(null)}>×</button>
          </div>
          <div className="where-list">
            {sel.where.map((w) => <div key={w.place}><span>{w.place}</span><b>{w.qty}</b></div>)}
          </div>
        </div>
      )}
    </section>
  );
}
