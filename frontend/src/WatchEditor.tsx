import { useEffect, useMemo, useState } from "react";
import type { CatalogItem, WatchDef } from "./types";

const split = (s: string) => s.split(",").map((x) => x.trim()).filter(Boolean);

let catalogCache: CatalogItem[] | null = null;
export function useCatalog() {
  const [cat, setCat] = useState<CatalogItem[]>(catalogCache ?? []);
  useEffect(() => {
    if (!catalogCache) fetch("/api/catalog").then((r) => r.json()).then((c) => { catalogCache = c; setCat(c); });
  }, []);
  return cat;
}

export async function saveWatchlist(list: WatchDef[]): Promise<string | null> {
  const r = await fetch("/api/watchlist", {
    method: "PUT", headers: { "Content-Type": "application/json" }, body: JSON.stringify(list),
  });
  return r.ok ? null : ((await r.json()).detail ?? "Save failed");
}

export async function loadWatchlist(): Promise<WatchDef[]> {
  return (await fetch("/api/watchlist")).json();
}

/** Modal to add or edit one watch-list row. */
export default function WatchEditor({ initial, groups, onSave, onCancel, onDelete }: {
  initial: WatchDef; groups: string[];
  onSave: (w: WatchDef) => Promise<string | null>; onCancel: () => void; onDelete?: () => void;
}) {
  const catalog = useCatalog();
  const [w, setW] = useState<WatchDef>(initial);
  const [pick, setPick] = useState("");
  const [patterns, setPatterns] = useState(initial.match.join(", "));
  const [exclude, setExclude] = useState(initial.exclude.join(", "));
  const [err, setErr] = useState<string | null>(null);
  const names = useMemo(() => new Set(catalog.map((c) => c.name)), [catalog]);
  const suggestions = useMemo(() => {
    const q = pick.toLowerCase();
    return q.length < 2 ? [] : catalog.filter((c) => c.name.toLowerCase().includes(q) && !w.items.includes(c.name)).slice(0, 8);
  }, [pick, catalog, w.items]);

  const addItem = (name: string) => {
    if (!name || w.items.includes(name)) return;
    setW({ ...w, items: [...w.items, name], label: w.label || name });
    setPick("");
  };
  const submit = async () => {
    const out = { ...w, match: split(patterns), exclude: split(exclude) };
    if (!out.items.length && !out.match.length) return setErr("Add at least one item or a pattern.");
    const e = await onSave(out);
    if (e) setErr(e);
  };

  return (
    <div className="modal-back" onClick={onCancel}>
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <h3>{initial.label ? `Edit “${initial.label}”` : "Add to watch list"}</h3>
        <div className="form">
          <label>Items</label>
          <div>
            <div className="chips">
              {w.items.map((n) => (
                <span key={n} className="chip">{n}
                  <button onClick={() => setW({ ...w, items: w.items.filter((x) => x !== n) })}>×</button></span>
              ))}
            </div>
            <input autoFocus value={pick} placeholder="Type an item name, e.g. arrow"
              onChange={(e) => setPick(e.target.value)}
              onKeyDown={(e) => { if (e.key === "Enter" && (names.has(pick) || suggestions[0])) addItem(names.has(pick) ? pick : suggestions[0].name); }} />
            {suggestions.length > 0 && (
              <div className="suggest">
                {suggestions.map((s) => <div key={s.name} onClick={() => addItem(s.name)}>{s.name}</div>)}
              </div>
            )}
          </div>
          <label>Or patterns</label>
          <input value={patterns} placeholder="*Health Potion*, *Arrow*" onChange={(e) => setPatterns(e.target.value)} />
          <label>Leave out</label>
          <input value={exclude} placeholder="Eternal *" onChange={(e) => setExclude(e.target.value)} />
          <label>Row name</label>
          <input value={w.label} placeholder="Shown on the card" onChange={(e) => setW({ ...w, label: e.target.value })} />
          <label>Group</label>
          <input value={w.group} list="groups" onChange={(e) => setW({ ...w, group: e.target.value })} />
          <datalist id="groups">{groups.map((g) => <option key={g} value={g} />)}</datalist>
          <label>Keep in stock</label>
          <input type="number" min={0} value={w.min} onChange={(e) => setW({ ...w, min: +e.target.value })} />
          <label>Carry at least</label>
          <input type="number" min={0} value={w.carry} onChange={(e) => setW({ ...w, carry: +e.target.value })} />
        </div>
        <div className="muted small">“Keep in stock” counts what you carry plus every chest. “Carry at least” flags it amber
          when enough exists but it's still in a chest.</div>
        {err && <div className="banner">{err}</div>}
        <div className="modal-actions">
          {onDelete && <button className="danger" onClick={onDelete}>Remove</button>}
          <span style={{ flex: 1 }} />
          <button onClick={onCancel}>Cancel</button>
          <button className="primary" onClick={submit}>Save</button>
        </div>
      </div>
    </div>
  );
}
