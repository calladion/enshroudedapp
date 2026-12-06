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
    """Containers in an entity section: <u32 container id> 03 <u8 count> records."""
    found, i = [], d.find(b"\x03", 4)
    while i >= 0 and i + 2 < len(d):
        cid = struct.unpack_from("<I", d, i - 4)[0]
        n = d[i + 1]
        if n and cid in items:
            p, recs, last, ok = i + 2, [], -1, True
            for _ in range(n):
                r, p2 = _record(d, p)
                if r is None or r.item not in items or r.slot <= last or r.qty == 0:
                    ok = False
                    break
                recs.append(r)
                last, p = r.slot, p2
            if ok:
                found.append((cid, recs))
        i = d.find(b"\x03", i + 1)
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


def read_character(path: Path, items: ItemDB, h: Holdings) -> str:
    secs = read_save(path)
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
            seen[cid] += 1
            label = f"{items.name(cid)} #{seen[cid]}"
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
