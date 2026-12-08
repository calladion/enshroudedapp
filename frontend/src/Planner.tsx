import { useMemo, useState } from "react";
import { iconFor } from "./icons";
import type { Crop, InvRow, Plan, PlanMode, RawNeed } from "./types";

export function usePlanMode(): [PlanMode, (m: PlanMode) => void] {
  const [mode, setMode] = useState<PlanMode>(() => (localStorage.getItem("planMode") as PlanMode) || "full");
  return [mode, (m) => { localStorage.setItem("planMode", m); setMode(m); }];
}

function ModeSwitch({ mode, setMode }: { mode: PlanMode; setMode: (m: PlanMode) => void }) {
  return (
    <span className="seg" title="Full: enough to craft every watch-list minimum again from scratch. Short: only what the watch list is missing right now.">
      <button className={mode === "full" ? "on" : ""} onClick={() => setMode("full")}>Full restock</button>
      <button className={mode === "short" ? "on" : ""} onClick={() => setMode("short")}>Only what's short</button>
    </span>
  );
}

function PlanLine({ plan }: { plan: Plan }) {
  if (plan.crafts.length === 0)
    return <div className="muted small plan-line">Nothing on your watch list needs crafting in this mode.</div>;
  return (
    <div className="muted small plan-line">
      Planning for: {plan.crafts.map((c) => `${c.qty} ${c.craft}`).join(" · ")}
    </div>
  );
}

function NeedCard({ r, extra }: { r: RawNeed; extra?: React.ReactNode }) {
  const pct = r.need ? Math.min(100, (r.have / r.need) * 100) : 100;
  const status = r.short > 0 ? "short" : "ok";
  return (
    <div className={`row ${status}`}>
      <div className="row-main">
        <span className="label">{r.name}</span>
        <span className="qty"><b>{r.have}</b> / {r.need}</span>
        <span className={`badge ${status}`}>{r.short > 0 ? `${r.farm ? "Farm" : "Gather"} ${r.short}` : "Stocked"}</span>
      </div>
      <div className="bar"><div className="fill chests" style={{ width: `${pct}%` }} /></div>
      <div className="sub">for {r.for.join(", ")}</div>
      {extra}
    </div>
  );
}

export function GatheredTab({ plans, items }: { plans: Record<PlanMode, Plan>; items: InvRow[] }) {
  const [mode, setMode] = usePlanMode();
  const [q, setQ] = useState("");
  const plan = plans[mode];
  const needs = plan.raw.filter((r) => !r.farm);
  const shortBy = useMemo(() => new Map(needs.filter((r) => r.short > 0).map((r) => [r.name, r.short])), [needs]);
  const gathered = useMemo(() => {
    const needle = q.toLowerCase();
    return items.filter((i) => i.gathered && i.name.toLowerCase().includes(needle))
      .sort((a, b) => Number(shortBy.has(b.name)) - Number(shortBy.has(a.name)) || a.name.localeCompare(b.name));
  }, [items, q, shortBy]);
  const low = needs.filter((r) => r.short > 0).length;

  return (
    <section>
      <div className="toolbar">
        <ModeSwitch mode={mode} setMode={setMode} />
        <span style={{ flex: 1 }} />
        <span className={`badge ${low ? "short" : "ok"}`}>{low ? `${low} to gather` : "All gathered"}</span>
      </div>
      <PlanLine plan={plan} />
      <h2>Needed for your watch list</h2>
      {needs.length === 0 && <div className="muted pad">No gathered materials needed.</div>}
      <div className="cards">{needs.map((r) => <NeedCard key={r.name} r={r} />)}</div>

      <h2>Gathered materials in stock</h2>
      <div className="grid-tools">
        <input className="search" placeholder={`Search ${gathered.length} gathered materials…`} value={q} onChange={(e) => setQ(e.target.value)} />
      </div>
      <div className="tiles">
        {gathered.map((i) => {
          const [glyph, bg] = iconFor(i.category);
          const short = shortBy.get(i.name);
          return (
            <div key={i.id} className={`tile ${short ? "short" : ""}`}
              title={`${i.name}\n${i.carried} carried · ${i.chests} in chests${short ? `\nNeed ${short} more` : ""}`}>
              <div className="tile-icon" style={{ background: bg }}>
                <span>{glyph}</span>
                <b className="tile-qty">{i.carried + i.chests}</b>
                {short && <i className="dot short" />}
              </div>
              <div className="tile-name">{i.name}</div>
            </div>
          );
        })}
      </div>
    </section>
  );
}

function CropCard({ c, mode }: { c: Crop; mode: PlanMode }) {
  const need = c.need[mode];
  const short = Math.max(0, need - c.have);
  const status = short > 0 ? "short" : "ok";
  let how: React.ReactNode;
  if (c.animal) how = <span>{c.source}</span>;
  else if ((c.seedlings ?? 0) > 0) how = <span>{c.seedlings} {c.seedling}s ready to plant</span>;
  else how = (
    <span>
      No seedlings. Seedbed makes {c.yields} from{" "}
      {c.seedbed!.map((s, i) => (
        <span key={s.name} className={s.have >= s.qty ? "have" : "missing"}>
          {i > 0 && " + "}{s.qty} {s.name}
        </span>
      ))} + water
    </span>
  );
  return (
    <div className={`row ${need ? status : ""}`}>
      <div className="row-main">
        <span className="label">{c.name}</span>
        <span className="qty"><b>{c.have}</b>{need ? ` / ${need}` : ""}</span>
        {need > 0 && <span className={`badge ${status}`}>{short ? `Farm ${short}` : "Stocked"}</span>}
      </div>
      {need > 0 && <div className="bar"><div className="fill chests" style={{ width: `${Math.min(100, (c.have / need) * 100)}%` }} /></div>}
      <div className="sub">{how}</div>
      {c.for.length > 0 && <div className="sub">for {c.for.join(", ")}</div>}
    </div>
  );
}

export function FarmingTab({ plans, crops }: { plans: Record<PlanMode, Plan>; crops: Crop[] }) {
  const [mode, setMode] = usePlanMode();
  const [all, setAll] = useState(false);
  const needed = crops.filter((c) => c.need[mode] > 0)
    .sort((a, b) => (b.need[mode] - b.have) - (a.need[mode] - a.have));
  const rest = crops.filter((c) => c.need[mode] === 0 && (all || c.have > 0 || (c.seedlings ?? 0) > 0));
  const low = needed.filter((c) => c.have < c.need[mode]).length;
  const otherFarm = plans[mode].raw.filter((r) => r.farm && !crops.some((c) => c.name === r.name));

  return (
    <section>
      <div className="toolbar">
        <ModeSwitch mode={mode} setMode={setMode} />
        <span style={{ flex: 1 }} />
        <label className="toggle"><input type="checkbox" checked={all} onChange={(e) => setAll(e.target.checked)} /> Show every crop</label>
        <span className={`badge ${low ? "short" : "ok"}`}>{low ? `${low} to farm` : "All farmed"}</span>
      </div>
      <PlanLine plan={plans[mode]} />
      <h2>Needed for your watch list</h2>
      {needed.length === 0 && <div className="muted pad">No crops needed. Add foods or potions to your watch list to plan farming.</div>}
      <div className="cards">
        {needed.map((c) => <CropCard key={c.name} c={c} mode={mode} />)}
        {otherFarm.map((r) => <NeedCard key={r.name} r={r} />)}
      </div>
      {rest.length > 0 && <>
        <h2>{all ? "Other crops" : "Other crops you have"}</h2>
        <div className="cards">{rest.map((c) => <CropCard key={c.name} c={c} mode={mode} />)}</div>
      </>}
    </section>
  );
}
