import { useMemo, useState } from "react";
import { iconFor } from "./icons";
import type { Blockers, Crop, InvRow, Where } from "./types";

// A tile on the Gathered or Farming grid. Red when some recipe can't be made for lack of it.
interface Tile {
  name: string; have: number; category: string; need: number; blocks: string[];
  where: Where[]; crop?: Crop;
  out?: boolean;   // had some before, none now
}

function CropHow({ c }: { c: Crop }) {
  if (c.animal) return <span>{c.source}</span>;
  if ((c.seedlings ?? 0) > 0) return <span>{c.seedlings} {c.seedling}s ready to plant</span>;
  return (
    <span>
      No seedlings. Seedbed makes {c.yields} {c.seedling}s from{" "}
      {c.seedbed!.map((s, i) => (
        <span key={s.name} className={s.have >= s.qty ? "have" : "missing"}>{i > 0 && " + "}{s.qty} {s.name}</span>
      ))} + water
    </span>
  );
}

function TileGrid({ tiles, noun, recipes, knownOnly, verb }: {
  tiles: Tile[]; noun: string; recipes: number; knownOnly: boolean; verb: string;
}) {
  const [q, setQ] = useState("");
  const [onlyLow, setOnlyLow] = useState(false);
  const [selName, setSelName] = useState<string | null>(null);
  const sel = tiles.find((t) => t.name === selName) ?? null;
  const shown = useMemo(() => {
    const needle = q.toLowerCase();
    return tiles.filter((t) => t.name.toLowerCase().includes(needle) && (!onlyLow || t.blocks.length))
      .sort((a, b) => Number(b.blocks.length > 0) - Number(a.blocks.length > 0) || a.name.localeCompare(b.name));
  }, [tiles, q, onlyLow]);
  const lowList = useMemo(() => tiles.filter((t) => t.blocks.length)
    .sort((a, b) => b.blocks.length - a.blocks.length || a.name.localeCompare(b.name)), [tiles]);
  const low = lowList.length;
  const outList = useMemo(() => tiles.filter((t) => t.out && !t.blocks.length)
    .sort((a, b) => a.name.localeCompare(b.name)), [tiles]);

  return (
    <section>
      <div className="grid-tools">
        <input className="search" placeholder={`Search ${tiles.length} ${noun}…`} value={q} onChange={(e) => setQ(e.target.value)} />
        <label className="toggle"><input type="checkbox" checked={onlyLow} onChange={(e) => setOnlyLow(e.target.checked)} /> Only low</label>
        <span className={`badge ${low ? "short" : "ok"}`} title={`Checked against ${recipes} recipes`}>
          {low ? `${low} low` : "Nothing low"}</span>
      </div>
      <div className="todo">
        <h2>{low ? `To ${verb.toLowerCase()} (${low})` : `Nothing to ${verb.toLowerCase()}`}</h2>
        <div className="muted small">
          Checked against {recipes} {knownOnly ? "recipes you've crafted before" : "recipes (no character save found, so all of them)"}:
          {low ? " these are short for at least one batch." : " you can make one batch of each."}
        </div>
        <div className="todo-list">
          {lowList.map((t) => (
            <div key={t.name} className={`todo-item ${sel?.name === t.name ? "sel" : ""}`} onClick={() => setSelName(t.name)}
              title={`Holds up: ${t.blocks.join(", ")}`}>
              <span className="mini-icon" style={{ background: iconFor(t.category)[1] }}>{iconFor(t.category)[0]}</span>
              <span className="todo-name">{t.name}</span>
              <span className="todo-qty"><b>{t.have}</b> / {t.need}</span>
              <span className="muted small">{t.blocks.length} recipe{t.blocks.length > 1 ? "s" : ""}</span>
            </div>
          ))}
        </div>
        {outList.length > 0 && <>
          <h2>None left ({outList.length})</h2>
          <div className="todo-list">
            {outList.map((t) => (
              <div key={t.name} className={`todo-item ${sel?.name === t.name ? "sel" : ""}`} onClick={() => setSelName(t.name)}>
                <span className="mini-icon" style={{ background: iconFor(t.category)[1] }}>{iconFor(t.category)[0]}</span>
                <span className="todo-name">{t.name}</span>
                <span className="todo-qty out"><b>0</b></span>
              </div>
            ))}
          </div>
        </>}
      </div>
      <h2>All {noun}</h2>
      <div className="tiles">
        {shown.map((t) => {
          const [glyph, bg] = iconFor(t.category);
          const low = t.blocks.length > 0;
          return (
            <div key={t.name} className={`tile ${low ? "short" : t.out ? "out" : ""} ${sel?.name === t.name ? "sel" : ""}`}
              onClick={() => setSelName(t.name)}
              title={`${t.name}\n${t.have} in stock${low ? `\nNeed ${t.need} to make ${t.blocks.join(", ")}` : ""}`}>
              <div className="tile-icon" style={{ background: bg }}>
                <span>{glyph}</span>
                <b className="tile-qty">{t.have}</b>
                {low ? <i className="dot short" /> : t.out && <i className="dot out" />}
              </div>
              <div className="tile-name">{t.name}</div>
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
              <div className="muted small">
                {sel.have} in stock{sel.blocks.length > 0 && <span className="missing"> · need {sel.need} for one batch</span>}
              </div>
            </div>
            <button onClick={() => setSelName(null)}>×</button>
          </div>
          {sel.blocks.length > 0
            ? <div className="small" style={{ marginTop: 6 }}>Can't make yet: {sel.blocks.join(", ")}</div>
            : <div className="small muted" style={{ marginTop: 6 }}>Enough for every recipe that uses it.</div>}
          {sel.crop && <div className="small muted" style={{ marginTop: 4 }}><CropHow c={sel.crop} /></div>}
          {sel.where.length > 0 && (
            <div className="where-list">
              {sel.where.map((w) => <div key={w.place}><span>{w.place}</span><b>{w.qty}</b></div>)}
            </div>
          )}
        </div>
      )}
    </section>
  );
}

export function GatheredTab({ blockers, items, out }: {
  blockers: Blockers; items: InvRow[]; out: { name: string; category: string }[];
}) {
  const tiles = useMemo(() => {
    const m = new Map<string, Tile>();
    for (const i of items) if (i.gathered) {
      const t = m.get(i.name) ?? { name: i.name, have: 0, category: i.category, need: 0, blocks: [], where: [] };
      t.have += i.carried + i.chests;
      t.where = [...t.where, ...i.where];
      m.set(i.name, t);
    }
    for (const o of out) if (!m.has(o.name))
      m.set(o.name, { name: o.name, have: 0, category: o.category, need: 0, blocks: [], where: [], out: true });
    for (const r of blockers.raw) if (!r.farm) {
      const t = m.get(r.name) ?? { name: r.name, have: r.have, category: "material", need: 0, blocks: [], where: [] };
      m.set(r.name, { ...t, have: r.have, need: r.need, blocks: r.blocks });
    }
    return [...m.values()];
  }, [blockers, items, out]);
  return <TileGrid tiles={tiles} noun="gathered materials" recipes={blockers.recipes} knownOnly={blockers.known_only} verb="Gather" />;
}

export function FarmingTab({ blockers, crops, items }: { blockers: Blockers; crops: Crop[]; items: InvRow[] }) {
  const tiles = useMemo(() => crops.map((c): Tile => ({
    name: c.name, have: c.have, need: c.need, blocks: c.blocks, crop: c, out: c.had && c.have === 0,
    category: items.find((i) => i.name === c.name)?.category ?? (c.animal ? "animal" : "seed"),
    where: items.filter((i) => i.name === c.name).flatMap((i) => i.where),
  })), [crops, items]);
  return <TileGrid tiles={tiles} noun="crops and animal produce" recipes={blockers.recipes} knownOnly={blockers.known_only} verb="Farm" />;
}
