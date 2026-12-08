"""Item id -> name lookup. Item id = FNV-1a 32 of the item's GUID.

Base list: data/items.csv from kbsns/Enshrouded-server-save-edit-tools (MIT).
Users can add or fix names in an overrides CSV (id,name).
"""
from __future__ import annotations

import csv
import re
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
              "juice", "jam", "cake", "porridge", "steak", "omelette", "skewer", "smoothie", "wrap", "noodle",
              "chowder", "tarte", "slurp")),
    ("ingredient", ("meat", "fish", "berr", "mushroom", "fruit", "honey", "milk", "cheese", "egg",
                    "flour", "butter", "wheat", "corn", "rice", "bean", "ginger", "banana", "coconut",
                    "pepper", "beet", "carrot", "cabbage", "salt", "yucca", "herb", "thyme", "chamomile")),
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


# Crafted things that shouldn't show on the materials grid.
_CRAFTED_CSV = {"weapon", "armor", "ring", "shield", "cosmetic", "decoration", "prop", "block", "food",
                "consumable", "spell", "arrow", "tool", "animal"}
_CRAFTED_CAT = {"weapon", "armor", "ring", "tool", "decor", "block", "food", "spell", "arrow", "potion",
                "bandage", "consumable", "animal"}


# Name words that mark placeable/crafted things even when the csv calls them "material".
_NOT_MATERIAL_WORDS = ("table", "chair", "bench", "bed", "fence", "pot", "road block", "helmet", "trophy",
                       "urn", "hanging", "wreath", "scroll", "lockpick", "banner", "lamp", "shelf", "chest",
                       "cabinet", "statue", "painting", "rug", "carpet", "door", "window", "stairs", "beam",
                       "pillar", "wall", "roof", "floor", "workbench", "altar", "candle", "vase", "crate",
                       "barrel", "basket", "sign", "key", "map", "letter", "note", "recipe", "crown", "relief",
                       "shower", "sofa", "armchair", "mirror", "sink", "stool", "sideboard", "divider",
                       "boardwalk", "barricade", "ladder", "lounger", "passage", "portcullis", "gnome", "snowpal",
                       "throne", "light", "books", "tome", "jar", "pan", "ladle", "mug", "vessel", "trap", "bells",
                       "holder", "stand", "press", "mortar", "vials", "grate", "pillow", "support", "decorated",
                       "farmbed", "seedbed", "head", "skull", "torso", "pelvis", "arm", "leg")
# Name words that always mean "used in crafting", even if the csv or stack size says otherwise.
_MATERIAL_WORDS = ("seedling", "ectoplasm", "flower", "fern", "dreams", "sawblade", "tooth", "spore",
                   "seed")


def is_material(db: ItemDB, iid: int) -> bool:
    """True for things used in crafting (materials, ingredients, seeds, runes), not crafted gear or food."""
    if not (db.names.get(iid) or "").strip() or db.names[iid] == db.internal.get(iid) and not db.category.get(iid):
        return False
    name = db.names[iid].lower()
    words = set(re.findall(r"[a-z]+", name))
    if any((w in words) if " " not in w else (w in name) for w in _NOT_MATERIAL_WORDS):
        return False
    if any(w in name for w in _MATERIAL_WORDS):
        return True
    if db.category.get(iid, "") in _CRAFTED_CSV:
        return False
    if db.stack.get(iid, 0) == 1:          # unique, upgradeable items are gear
        return False
    return category_of(db, iid) not in _CRAFTED_CAT


# Made at a station even though the item list has no recipe marker for them.
_PROCESSED = {"Leather", "Reptile Leather", "Water Reptile Leather", "Hardened Leather", "Glass", "Metal Sheets",
              "Paper", "Fired Brick", "Dried Fur", "Padding", "Warm Padding", "Wool", "Linen", "String", "Fabric",
              "Mauveine", "Enshrouded Oil", "Flammable Goo", "Purified Slime", "Mother-Of-Pearl", "Obsidian Dust",
              "Chitin Powder", "Gleam Root Dust", "Piscine Ivory Dust", "Ground Coffee Beans", "Roasted Coffee Beans",
              "Ectoplasm", "Greater Ectoplasm", "Excellent Ectoplasm", "Exceptional Ectoplasm", "Butter", "Tar",
              "Shortcrust Pastry Base", "Spice", "Nitrate", "Black Powder", "Wax", "Charcoal", "Coal Powder",
              "Wood Acid", "Wood Planks", "Twigs", "Nails", "Polished Stone", "Fertilised Farm Soil",
              "Shroud Infused Farm Soil", "Farm Soil", "Flower Soil", "Fossilized Bone Dust", "Bonemeal"}


_NOT_GATHERED_WORDS = {"soup", "almanac", "block", "book", "totem", "crawler", "fireworks", "ball", "wand",
                       "greatsword", "skill", "web", "baordwalk", "pheromones"}


def is_gathered_material(db: ItemDB, iid: int) -> bool:
    """A raw material picked up in the world (ore, logs, plants, creature drops), not processed."""
    if not is_material(db, iid):
        return False
    name = db.names[iid]
    if name in _PROCESSED or name.endswith((" Bars", " Fabric", " Dust")) and name not in ("Bug Dust", "Glow Dust"):
        return False
    if set(re.findall(r"[a-z]+", name.lower())) & _NOT_GATHERED_WORDS:
        return False
    internal = db.internal.get(iid) or ""
    return "_Factory_" not in internal and "_Coloring_" not in internal and "_" not in name
