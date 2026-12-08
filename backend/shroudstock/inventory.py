"""Extract item stacks from character and world saves."""
from __future__ import annotations

import struct
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from .items import ItemDB
from .ksd import read_save

# Record: u8 slot, u32 item id, u16 qty, u8 flags, then optional blocks by flag.
_OPT = ((0x01, 1), (0x02, 8), (0x08, 4), (0x10, 2), (0x20, 5))
_KNOWN = 0x01 | 0x02 | 0x08 | 0x10 | 0x20


@dataclass
class Stack:
    slot: int
    item: int
    qty: int


def _record(d: bytes, p: int):
    if p + 8 > len(d):
        return None, p
    slot = d[p]
    item, qty, flags = struct.unpack_from("<IHB", d, p + 1)
    if flags & ~_KNOWN:
        return None, p
    p += 8
    for bit, size in _OPT:
        if flags & bit:
            p += size
    if p > len(d):
        return None, p
    return Stack(slot, item, qty), p


def scan_runs(d: bytes, items: ItemDB, min_len: int = 1) -> list[list[Stack]]:
    """Find runs of consecutive item records whose ids are all known items."""
    runs, p, n = [], 0, len(d)
    while p < n - 8:
        run, q = [], p
        while True:
            r, q2 = _record(d, q)
            if r is None or r.item not in items or r.qty == 0:
                break
            run.append(r)
            q = q2
        if len(run) >= min_len:
            runs.append(run)
            p = q
        else:
            p += 1
    return runs


def find_containers(d: bytes, items: ItemDB) -> list[tuple[int, list[Stack]]]:
    """Containers in an entity section: <u32 container id> <u8 kind> <u8 count> records.

    The kind byte varies (3 small chests, 4/5/7 others), and newer items are missing from
    the name list, so a container is accepted on structure: `count` valid records with
    increasing slots, most of them known items.
    """
    found, i, n_d = [], 5, len(d)
    known = items.names
    while i < n_d - 9:
        n = d[i]
        # cheap pre-check: the first record must be a known item
        if n == 0 or struct.unpack_from("<I", d, i + 2)[0] not in known:
            i += 1
            continue
        p, recs, last, ok, hits = i + 1, [], -1, True, 0
        for _ in range(n):
            r, p2 = _record(d, p)
            if r is None:
                ok = False
                break
            cap = items.stack.get(r.item) or 9999
            if r is None or r.qty == 0 or r.slot <= last or r.qty > max(cap, 1):
                ok = False
                break
            hits += r.item in known
            recs.append(r)
            last, p = r.slot, p2
        if ok and hits * 2 >= n:
            found.append((struct.unpack_from("<I", d, i - 5)[0], recs))
            i = p
        else:
            i += 1
    return found


@dataclass
class Holdings:
    """Quantities per item id, split by where they are."""
    on_character: Counter = field(default_factory=Counter)
    in_chests: Counter = field(default_factory=Counter)
    locations: dict = field(default_factory=lambda: defaultdict(Counter))  # item -> {location: qty}
    chest_count: int = 0

    def total(self, iid: int) -> int:
        return self.on_character[iid] + self.in_chests[iid]

    def all_items(self) -> set[int]:
        return set(self.on_character) | set(self.in_chests)


def character_name(path: Path) -> str:
    d = read_save(path)["character_data"].body
    n = struct.unpack_from("<I", d, 5)[0]
    return d[9:9 + n].decode("utf-8", "replace") if 0 < n < 64 else path.stem


# player_knowledge flag bits (inferred from Adam's saves, Dec 2026): seen, crafted by you, obtained.
SEEN, CRAFTED, OBTAINED = 0x1, 0x2, 0x4


def parse_knowledge(body: bytes) -> dict[int, int]:
    """player_knowledge / world_knowledge: u32 version, u32 N, N item ids, then N flag words."""
    if len(body) < 8:
        return {}
    n = struct.unpack_from("<I", body, 4)[0]
    if 8 + 8 * n > len(body):
        return {}
    ids = struct.unpack_from(f"<{n}I", body, 8)
    flags = struct.unpack_from(f"<{n}I", body, 8 + 4 * n)
    return dict(zip(ids, flags))


def read_character(path: Path, items: ItemDB, h: Holdings, knowledge: dict | None = None) -> str:
    """Add carried items to h. If knowledge is given, fill it with item id -> knowledge flags."""
    secs = read_save(path)
    if knowledge is not None and "player_knowledge" in secs:
        knowledge.update(parse_knowledge(secs["player_knowledge"].body))
    name = character_name(path)
    for run in scan_runs(secs["player_character"].body, items):
        for s in run:
            h.on_character[s.item] += s.qty
            h.locations[s.item][f"{name} (carried)"] += s.qty
    return name


def read_world(path: Path, items: ItemDB, h: Holdings) -> None:
    secs = read_save(path)
    seen = Counter()
    for sec in secs.values():
        if not sec.name.startswith("entity_chunk"):
            continue
        for cid, recs in find_containers(sec.body, items):
            kind = items.names.get(cid) or "Container"
            seen[kind] += 1
            label = f"{kind} #{seen[kind]}"
            h.chest_count += 1
            for s in recs:
                h.in_chests[s.item] += s.qty
                h.locations[s.item][label] += s.qty


def world_to_dict(path: Path, items: ItemDB) -> dict:
    """World chest contents in a form that can be sent to a partner's app."""
    h = Holdings()
    read_world(path, items, h)
    return {
        "file": path.name, "saved_at": path.stat().st_mtime, "chests": h.chest_count,
        "items": {f"{i:08x}": dict(h.locations[i]) for i in h.in_chests},
    }


def add_world_dict(world: dict, h: Holdings, suffix: str = "") -> None:
    h.chest_count += int(world.get("chests", 0))
    for hexid, places in world.get("items", {}).items():
        iid = int(hexid, 16)
        for place, qty in places.items():
            h.in_chests[iid] += int(qty)
            h.locations[iid][place + suffix] += int(qty)
