"""Turn save contents + watch list into a snapshot (plain dict, JSON-ready)."""
from __future__ import annotations

import fnmatch
import time
from pathlib import Path

from .config import Config, Watch
from .inventory import CRAFTED, OBTAINED, Holdings, add_world_dict, read_character, read_world
from .items import ItemDB, category_of, is_gathered_material, is_material
from .recipes import blockers, farming, is_farmable, is_gathered
from .locate import resolve


def _matches(name: str, w: Watch) -> bool:
    low = name.lower()
    hit = low in (i.lower() for i in w.items) or any(fnmatch.fnmatch(low, m.lower()) for m in w.match)
    return hit and not any(fnmatch.fnmatch(low, x.lower()) for x in w.exclude)


def evaluate(w: Watch, h: Holdings, db: ItemDB) -> dict:
    carried = chests = 0
    parts = []
    for iid in h.all_items():
        name = db.name(iid)
        if not _matches(name, w):
            continue
        c, s = h.on_character[iid], h.in_chests[iid]
        carried, chests = carried + c, chests + s
        parts.append({"name": name, "carried": c, "chests": s,
                      "where": [{"place": k, "qty": v} for k, v in sorted(h.locations[iid].items())]})
    total = carried + chests
    if total < w.min:
        status = "short"        # craft more
    elif carried < w.carry:
        status = "grab"         # enough exists, but it's in a chest
    else:
        status = "ok"
    return {
        "label": w.label, "group": w.group, "min": w.min, "carry": w.carry,
        "carried": carried, "chests": chests, "total": total,
        "need": max(0, w.min - total), "grab": max(0, w.carry - carried), "status": status,
        "items": sorted(parts, key=lambda p: -(p["carried"] + p["chests"])),
    }


def build_snapshot(cfg: Config, db: ItemDB, remote_world: dict | None = None) -> dict:
    """remote_world: chests shared by the host (client mode) instead of a local world file."""
    t0 = time.perf_counter()
    save_dir, ch_path, wo_path = resolve(cfg.save_dir, cfg.character, cfg.world)
    h = Holdings()
    knowledge: dict[int, int] = {}
    character = read_character(ch_path, db, h, knowledge) if ch_path and ch_path.exists() else None
    # Recipes you've crafted yourself. Station outputs (bars, planks) never get the bit; they're reached
    # through the recipe tree. No knowledge read (no character save) means check every recipe.
    known = {db.name(i) for i, f in knowledge.items() if f & CRAFTED} if knowledge else None
    world_info = None
    if cfg.share_mode == "client":
        if remote_world:
            add_world_dict(remote_world, h)
            world_info = {"file": f"{remote_world['file']} (host)", "saved_at": remote_world["saved_at"]}
    elif wo_path and wo_path.exists():
        read_world(wo_path, db, h)
        world_info = {"file": wo_path.name, "saved_at": wo_path.stat().st_mtime}
    rows = [evaluate(w, h, db) for w in cfg.watch]
    stock: dict[str, int] = {}
    for i in h.all_items():
        stock[db.name(i)] = stock.get(db.name(i), 0) + h.on_character[i] + h.in_chests[i]
    discovered = {db.name(i) for i, f in knowledge.items() if f} if knowledge else None
    block = blockers(stock, known, discovered)
    # Gathered things you've had before but have none of now (they never show up in chests at zero).
    gone = {db.name(i): i for i, f in knowledge.items()
            if f & OBTAINED and not stock.get(db.name(i)) and is_gathered_material(db, i) and is_gathered(db.name(i))}
    ever = {db.name(i) for i, f in knowledge.items() if f & OBTAINED}

    def info(p: Path | None):
        return {"file": p.name, "saved_at": p.stat().st_mtime} if p and p.exists() else None

    return {
        "character": character,
        "save_dir": str(save_dir),
        "files": {"character": info(ch_path), "world": world_info},
        "share_mode": cfg.share_mode,
        "chests": h.chest_count,
        "summary": {s: sum(r["status"] == s for r in rows) for s in ("short", "grab", "ok")},
        "watch": rows,
        "inventory": sorted(
            ({"id": f"{i:08x}", "name": db.name(i), "carried": h.on_character[i], "chests": h.in_chests[i],
              "category": category_of(db, i), "max_stack": db.stack.get(i, 0), "material": is_material(db, i),
              "gathered": is_gathered_material(db, i) and is_gathered(db.name(i)), "farm": is_farmable(db.name(i)),
              "where": [{"place": k, "qty": v} for k, v in sorted(h.locations[i].items())]}
             for i in h.all_items()), key=lambda r: r["name"].lower()),
        "blockers": block,
        "farming": [dict(c, had=c["name"] in ever) for c in farming(stock, block)],
        "gathered_out": [{"name": n, "category": category_of(db, i)} for n, i in sorted(gone.items())],
        "parse_ms": round((time.perf_counter() - t0) * 1000, 1),
        "built_at": time.time(),
    }
