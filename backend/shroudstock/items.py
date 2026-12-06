"""Item id -> name lookup. Item id = FNV-1a 32 of the item's GUID.

Base list: data/items.csv from kbsns/Enshrouded-server-save-edit-tools (MIT).
Users can add or fix names in an overrides CSV (id,name).
"""
from __future__ import annotations

import csv
from importlib import resources
from pathlib import Path


class ItemDB:
    def __init__(self, overrides: Path | None = None):
        self.names: dict[int, str] = {}
        self.internal: dict[int, str] = {}
        self.stack: dict[int, int] = {}
        with resources.files("shroudstock").joinpath("data/items.csv").open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                iid = int(r["id"], 16)
                self.internal[iid] = r.get("internal_name") or ""
                self.names[iid] = r["name"] or r.get("internal_name") or ""
                try:
                    self.stack[iid] = int(r.get("max_stack") or 0)
                except ValueError:
                    pass
        if overrides and Path(overrides).exists():
            with open(overrides, encoding="utf-8") as f:
                for r in csv.DictReader(f):
                    if r.get("id") and r.get("name"):
                        self.names[int(r["id"], 16)] = r["name"].strip()

    def __contains__(self, iid: int) -> bool:
        return iid in self.names

    def name(self, iid: int) -> str:
        return self.names.get(iid) or f"Unknown {iid:08x}"
