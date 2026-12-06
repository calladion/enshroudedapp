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
        self.category: dict[int, str] = {}
        with resources.files("shroudstock").joinpath("data/items.csv").open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                iid = int(r["id"], 16)
                self.internal[iid] = r.get("internal_name") or ""
                self.names[iid] = r["name"] or r.get("internal_name") or ""
                self.category[iid] = r.get("category") or ""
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


_KEYWORDS = [
    ("arrow", ("arrow",)),
    ("potion", ("potion", "flask", "elixir", "antidote")),
    ("bandage", ("bandage",)),
    ("food", ("soup", "stew", "tea", "pie", "bread", "grilled", "roasted", "fried", "cooked", "salad",
              "juice", "jam", "cake", "porridge", "steak", "meat", "fish", "berr", "mushroom", "fruit",
              "honey", "milk", "cheese", "egg", "omelette", "skewer", "smoothie", "wrap", "noodle")),
    ("spell", ("bolt", "fireball", "lightning", "spell", "heal", "wisp")),
    ("seed", ("seed", "seedling", "spore")),
    ("ore", ("ore", "ingot", "bar", "metal", "copper", "iron", "bronze", "nails", "scrap")),
    ("stone", ("stone", "rock", "clay", "dirt", "soil", "sand", "rubble", "salt", "flint")),
    ("wood", ("wood", "log", "plank", "twig", "bark", "resin")),
    ("cloth", ("fur", "cloth", "fiber", "fibre", "string", "leather", "wool", "linen", "fabric", "padding")),
    ("tool", ("pickaxe", "axe", "hook", "glider", "torch", "lantern", "backpack")),
    ("ring", ("ring", "amulet")),
    ("rune", ("rune",)),
]
_FROM_CSV = {"arrow": "arrow", "food": "food", "spell": "spell", "ring": "ring", "tool": "tool",
             "weapon": "weapon", "armor": "armor", "shield": "weapon", "material": None,
             "consumable": None, "decoration": "decor", "prop": "decor", "block": "block",
             "cosmetic": "armor", "animal": "animal"}


def category_of(db: ItemDB, iid: int) -> str:
    """Coarse category used to pick a tile icon in the UI."""
    csv_cat = db.category.get(iid, "")
    mapped = _FROM_CSV.get(csv_cat, None)
    if mapped:
        return mapped
    name = (db.names.get(iid) or "").lower() + " " + (db.internal.get(iid) or "").lower()
    for cat, words in _KEYWORDS:
        if any(w in name for w in words):
            return cat
    return csv_cat or "item"
