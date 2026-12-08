"""Recipes and farming data, and the "what raw stuff do I need" planner.

Recipe data is from the game's published recipe lists (Enshrouded 1.0), collected Dec 2026:
workbench/processing/kitchen/seedbed lists on allthings.how and the enshrouded.wiki.gg Ammunition page.
Only recipes that lead to things people track (ammo, potions, bandages, food) and the processing
steps under them are listed. Water is left out: it isn't an inventory item.

Each line:  Output xN = qty Ingredient, qty Ingredient @ Station
"Any" ingredients (e.g. "Wood Logs (any)") are groups defined in GROUPS.
"""
from __future__ import annotations

import fnmatch
import math
from dataclasses import dataclass

_RECIPES = """
# Ammo (Hunter)
Wooden Arrow x10 = 2 Twigs @ Hand
Flint Arrow x50 = 10 Twigs, 10 Flintstone @ Hunter
Copper Arrow x50 = 10 Twigs, 2 Copper Bars @ Hunter
Bronze Arrow x50 = 10 Twigs, 2 Bronze Bars, 5 Feather @ Hunter
Iron Arrow x50 = 10 Twigs, 2 Iron Bars, 5 Feather @ Hunter
Steel Arrow x50 = 10 Twigs, 2 Steel Bars, 5 Feather @ Hunter
Golden Steel Arrow x50 = 10 Twigs, 2 Steel Bars, 5 Feather, 2 Gold Dust @ Hunter
Scrap Arrow x50 = 10 Twigs, 10 Metal Scraps @ Hunter
Fossilized Bone Arrow x50 = 10 Twigs, 5 Fossilized Bone, 5 Feather @ Hunter
Obsidian Arrow x50 = 10 Twigs, 5 Obsidian, 5 Feather @ Hunter
Poisoned Copper Arrow x25 = 25 Copper Arrow, 1 Poison Sack @ Hunter
Poisoned Bronze Arrow x25 = 25 Bronze Arrow, 1 Poison Sack, 2 Amber @ Hunter
Poisoned Iron Arrow x25 = 25 Iron Arrow, 1 Poison Sack, 2 Sulfur @ Hunter
Poisoned Steel Arrow x25 = 25 Steel Arrow, 1 Poison Sack, 2 Wolfsbane @ Hunter
Poisoned Golden Steel Arrow x25 = 25 Golden Steel Arrow, 1 Toxic Sack, 2 Daylily, 5 Venom Stinger @ Hunter
Bone Arrow x50 = 10 Ectoplasm Fragment, 25 Bones @ Collector

# Bandages
Bandage x1 = 1 Torn Cloth, 1 String @ Hand
Cleaned Bandage x1 = 1 String, 1 Antiseptic, 1 Torn Cloth @ Hunter
Improved Bandage x5 = 1 Linen, 1 Wound Ointment, 1 Fabric, 2 Moss @ Hunter

# Potions (Alchemist)
Health Potion x1 = 1 Penny Bun, 1 Purple Berries @ Alchemist
Greater Health Potion x1 = 1 Honey, 1 Purple Berries, 1 Chamomile @ Mortar
Revitalizing Health Potion x1 = 1 Honey, 1 Aloe, 1 Chamomile, 1 Alchemical Base @ Laboratory
Superior Health Potion x1 = 1 Honey, 1 Gentian, 1 Chamomile, 1 Shroud Vapor @ Laboratory
Ultimate Health Potion x1 = 1 Honey, 1 Ginger, 1 Chamomile, 1 Shroud Sludge, 1 Aquamarine Dust @ Laboratory
Mana Potion x1 = 2 Azure Russula @ Mortar
Greater Mana Potion x1 = 4 Azure Russula, 1 Alchemical Base @ Alchemy Station
Superior Mana Potion x1 = 4 Gentian, 1 Shroud Vapor, 1 Moss @ Laboratory
Ultimate Mana Potion x1 = 4 Ginger, 1 Shroud Sludge, 1 Green Vitriol Dust @ Laboratory
Antidote x3 = 1 Poison Sack, 3 Milk, 5 Spider Gland @ Mortar
Greater Antidote x3 = 1 Poison Sack, 3 Shroud Vapor, 1 Wolfsbane, 1 Coal Powder @ Laboratory
Shroud Survival Flask x1 = 1 Fresh Shroud Spore, 20 Active Mycelium, 1 Wood Acid @ Alchemist
Wisp of Light x1 = 3 Bug Dust, 2 Glow Dust, 1 Resin @ Alchemist

# Processing
Steel Bars x20 = 20 Iron Ore, 40 Coal @ Blast Furnace
Iron Bars x20 = 20 Iron Ore, 40 Coal @ Blast Furnace
Copper Bars x20 = 20 Copper Ore, 20 Coal @ Blast Furnace
Tin Bars x20 = 15 Tin Ore, 15 Coal, 4 Wood Acid @ Blast Furnace
Bronze Bars x20 = 10 Copper Bars, 4 Tin Bars, 10 Coal @ Blast Furnace
Silver Bars x20 = 20 Silver Ore, 40 Coal @ Blast Furnace
Gold Bars x20 = 20 Gold Ore, 40 Coal @ Blast Furnace
Gold Dust x1 = 1 Gold Bars @ Mill
Silver Dust x1 = 1 Silver Bars @ Mill
Iron Dust x1 = 1 Iron Bars @ Mill
Aquamarine Dust x1 = 1 Aquamarine @ Mill
Charcoal x10 = 12 Wood Logs (any), 3 Dirt (any) @ Charcoal Kiln
Wood Acid x10 = 15 Wood Logs (any), 3 Dirt (any) @ Charcoal Kiln
Tar x20 = 24 Wood Logs (any), 6 Dirt (any) @ Charcoal Kiln
Twigs x5 = 1 Wood Logs (any) @ Table Saw
Wood Planks x2 = 1 Wood Logs (any) @ Table Saw
Coal Powder x3 = 3 Charcoal @ Grinding Stones
Bonemeal x3 = 2 Bones @ Grinding Stones
Fossilized Bone Dust x3 = 1 Fossilized Bone @ Grinding Stones
Flour x3 = 3 Wheat Grains @ Grinding Stones
String x10 = 10 Plant Fiber @ Spinning Machine
Linen x15 = 10 Flax @ Spinning Machine
Fabric x1 = 2 Linen @ Loom
Antiseptic x1 = 1 Wood Acid, 1 Sage Leaves @ Alchemy Station
Alchemical Base x1 = 2 Shroud Mushroom, 2 Acidic Mycelium, 1 Shroud Particles, 1 Corrosive Blood @ Alchemy Station
Shroud Vapor x5 = 10 Enshrouded Ice, 15 Active Mycelium, 20 Salt @ Laboratory
Shroud Sand x100 = 10 Sandstone, 5 Acidic Mycelium @ Laboratory
Spice x10 = 1 Saffron, 15 Shroud Sand, 1 Chamomile, 1 Rooibos, 1 Kindlewastes Flower @ Laboratory
Wound Ointment x1 = 1 Antiseptic, 2 Chamomile, 2 Gentian, 1 Silver Dust @ Laboratory
Green Vitriol Dust x5 = 2 Iron Dust, 3 Sulfur @ Laboratory
Nitrate x5 = 5 Shroud Sand, 1 Wood Acid, 1 Salt, 5 Sand (any) @ Laboratory
Black Powder x1 = 7 Nitrate, 1 Sulfur, 2 Coal Powder @ Laboratory
Wax x1 = 3 Plant Fiber @ Beehive
Butter x1 = 1 Milk (any) @ Butter Churn
Flat Bread x5 = 2 Salt, 3 Flour @ Oven
Shortcrust Pastry Base x5 = 4 Sugar, 3 Butter, 5 Flour, 3 Eggs, 1 Salt @ Oven
Dried Purple Berry x1 = 1 Purple Berries @ Drying Rack

# Food (Kitchen, 5 portions each)
Chicken Soup x5 = 3 Forest Beet, 1 Salt, 3 Raw Bird Meat, 3 Bell Pepper @ Kitchen
Stir-Fried Vegetables x5 = 5 Corncob, 5 Forest Beet, 5 Tomato, 5 Bell Pepper, 3 Spice @ Kitchen
Spiced Tea x5 = 5 Saffron, 2 Spice @ Kitchen
Vegetable Soup x5 = 3 Forest Beet, 1 Salt, 3 Bell Pepper, 3 Tomato @ Kitchen
Vegetable Puree x5 = 5 Forest Beet, 1 Salt @ Kitchen
Beef Stew x5 = 2 Eggs, 3 Raw Fatty Meat, 4 Tomato, 3 Frizzy Goat Milk @ Kitchen
Meat Wrap x5 = 5 Penny Bun, 3 Raw Dune Armadillo Meat, 5 Flat Bread @ Kitchen
Pumpkin Soup x5 = 5 Pumpkin, 3 Gentian, 3 Frizzy Goat Milk, 3 Salt @ Kitchen
Ginger Tea x5 = 5 Ginger @ Kitchen
Herbal Mountain Tea x5 = 5 Gentian @ Kitchen
Rooibos Tea x5 = 5 Rooibos @ Kitchen
Chamomile Tea x5 = 5 Chamomile @ Kitchen
Candied Ginger x5 = 5 Ginger, 5 Sugar @ Kitchen
Honey Baked Banana x5 = 5 Honey, 5 Banana @ Kitchen
Strawberry Cake x5 = 5 Shortcrust Pastry Base, 10 Strawberry, 5 Saffron @ Kitchen
Purple Berry Cake x5 = 5 Shortcrust Pastry Base, 10 Dried Purple Berry, 5 Gloomberry @ Kitchen
Popcorn x5 = 5 Corncob, 1 Honey @ Kitchen
Strawberry Milkshake x5 = 5 Strawberry, 5 Frizzy Goat Milk, 5 Snow, 5 Sugar @ Kitchen
Fruit Bowl x5 = 4 Date, 4 Strawberry, 4 Purple Berries, 5 Yucca Fruit, 4 Gloomberry, 4 Honey @ Kitchen
Algae Salad x5 = 5 Algae, 4 Ginger, 3 Sugar, 5 Shiitake Mushroom @ Kitchen
Yellow Glow Soup x5 = 5 Chanterelle, 5 Gentian @ Kitchen
Glow Soup x5 = 4 Spice, 10 Azure Russula @ Kitchen
Mushroom Omelette x5 = 10 Penny Bun, 5 Eggs @ Kitchen
Tomato Fish Soup x5 = 5 Tomato, 2 Stripetail @ Kitchen
Fish Chowder x5 = 3 Corncob, 2 Crimsonback, 5 Forest Beet, 5 Milk, 2 Flour @ Kitchen
Shadowbloom Wrap x5 = 2 Yucca Fruit, 3 Shadowbloom, 5 Flat Bread @ Kitchen
Calla Luna Soup x5 = 1 Salt, 3 Calla Luna, 5 Sage Leaves @ Kitchen
Creamy Mushroom Spaetzle x5 = 2 Flour, 5 Eggs, 3 Frizzy Goat Milk, 5 Penny Bun @ Kitchen
Open Sandwich x5 = 5 Saffron, 5 Grilled Wolf Meat, 5 Flat Bread @ Kitchen
Glimmer Gentian Tea x5 = 3 Glimmer Gentian, 3 Stapelia Starflower @ Kitchen
"""

# Ingredients that accept any of several items.
GROUPS: dict[str, list[str]] = {
    "Wood Logs (any)": ["Wood Logs", "Hardwood", "Conifer Logs", "Palm Wood Logs", "Tropical Wood",
                        "Bamboo Logs", "Shroud Wood", "Blackmire Heartwood"],
    "Dirt (any)": ["*Dirt"],
    "Sand (any)": ["Sand", "Fine Sand", "Veilwater Basin Sand"],
    "Milk (any)": ["Milk", "Frizzy Goat Milk"],
}

# Farmable produce -> (seedling, Seedbed ingredients besides the produce and water, seedlings per craft).
# From the Seedbed recipe list; trees and decorative plants left out.
_SEEDBED = """
Forest Beet = Beet Seedling: 1 Farm Soil x5
Bell Pepper = Bell Pepper Seedling: 1 Fossilized Bone Dust x5
Tomato = Tomato Seedling: 1 Farm Soil x5
Corncob = Corn Seedling: 1 Farm Soil x5
Wheat Grains = Wheat Seedling: 1 Fossilized Bone Dust x5
Raw Rice = Rice Seedling: 1 Fertilised Farm Soil x5
Raw Taro = Taro Seedling: 1 Fertilised Farm Soil x5
Ginger = Ginger Seedling: 1 Fertilised Farm Soil x5
Pumpkin = Pumpkin Seedling: 1 Fertilised Farm Soil x5
Strawberry = Strawberry Seedling: 1 Farm Soil x5
Purple Berries = Berry Bush Seedling: 1 Farm Soil x5
Hazelnut = Hazelnut Bush Seedling: 1 Farm Soil x5
Banana = Banana Seedling: 1 Fertilised Farm Soil x5
Coconut = Coconut Palm Seedling: 1 Fertilised Farm Soil x5
Coffee Beans = Coffee Seedling: 1 Fertilised Farm Soil x5
Yucca Fruit = Yucca Palm Seedling: 1 Sand (any) x5
Sugar Cane = Sugar Cane Seedling: 1 Farm Soil x5
Penny Bun = Penny Bun Seedling: 1 Bonemeal x5
Azure Russula = Azure Russula Seedling: 1 Shroud Mushroom, 1 Goo x5
Shiitake Mushroom = Shiitake Seedling: 1 Fertilised Farm Soil x5
Chamomile = Chamomile Seedling: 1 Farm Soil x5
Rooibos = Rooibos Seedling: 1 Fossilized Bone Dust x5
Saffron = Saffron Seedling: 1 Fertilised Farm Soil x5
Gentian = Gentian Seedling: 1 Fertilised Farm Soil x5
Sage Leaves = Sage Seedling: 1 Bonemeal x5
Stinging Nettle = Nettle Seedling: 1 Farm Soil x5
Aureolin Flower = Aureolin Flower Seedling: 1 Bonemeal x5
Kindlewastes Flower = Kindlewastes Flower Seedling: 1 Sand (any) x5
Wolfsbane = Wolfsbane Seedling: 1 Fertilised Farm Soil x5
Daylily = Daylily Seedling: 1 Fertilised Farm Soil x5
Aloe = Aloe Seedling: 1 Nitrate, 1 Sand (any) x10
Grapple Plant = Grapple Plant Seedling: 1 Sand (any) x5
Algae = Algae Seedling: 1 Veilwater Basin Dirt x5
Indigo Plant = Indigo Seedling: 1 Farm Soil x5
Flax = Flax Seedling: 1 Farm Soil x10
Plant Fiber = Shrub Seedling: 1 Farm Soil x5
Paper Reed = Reed Seedling: 1 Farm Soil x5
"""

# Animal products count as farming too: they come from animals kept at the base.
# Value: where it comes from, shown on the Farming tab.
ANIMAL_PRODUCTS = {"Eggs": "From your animals", "Milk": "From your animals", "Frizzy Goat Milk": "From your goats",
                   "Raw Wool": "From your animals", "Honey": "From your beehives"}


@dataclass
class Recipe:
    output: str
    count: int
    ingredients: dict[str, int]
    station: str


@dataclass
class Seedbed:
    produce: str
    seedling: str
    extra: dict[str, int]
    yields: int


def _parse_ings(s: str) -> dict[str, int]:
    out: dict[str, int] = {}
    for part in s.split(","):
        qty, name = part.strip().split(" ", 1)
        out[name.strip()] = int(qty)
    return out


def _load() -> tuple[dict[str, Recipe], dict[str, Seedbed]]:
    recipes: dict[str, Recipe] = {}
    for line in _RECIPES.strip().splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        head, rest = line.split(" = ", 1)
        out, cnt = head.rsplit(" x", 1)
        ings, station = rest.rsplit(" @ ", 1)
        recipes[out] = Recipe(out, int(cnt), _parse_ings(ings), station)
    seeds: dict[str, Seedbed] = {}
    for line in _SEEDBED.strip().splitlines():
        produce, rest = line.split(" = ", 1)
        seedling, rest = rest.split(": ", 1)
        ings, n = rest.rsplit(" x", 1)
        seeds[produce] = Seedbed(produce, seedling, _parse_ings(ings), int(n))
    return recipes, seeds


RECIPES, SEEDBED = _load()


def group_members(group: str, names: list[str]) -> list[str]:
    pats = GROUPS.get(group, [group])
    return [n for n in names if any(fnmatch.fnmatch(n, p) for p in pats)]


def is_farmable(name: str) -> bool:
    return name in SEEDBED or name in ANIMAL_PRODUCTS


def pick_craft(row: dict) -> str | None:
    """Which item to plan for a watch row: the craftable item you hold most of, else the first listed one."""
    for p in row["items"]:              # sorted most-held first
        if p["name"] in RECIPES:
            return p["name"]
    for name in row.get("item_names", []):
        if name in RECIPES:
            return name
    return None


def plan(rows: list[dict], stock: dict[str, int], mode: str) -> dict:
    """Work out the raw materials needed to craft the watch list.

    mode "short": craft only what each row is short of right now.
    mode "full":  be able to craft every row's full minimum again from nothing.
    Intermediates already in stock (bars, twigs, spice...) are used before asking for raw materials.
    """
    pool = dict(stock)                  # intermediates get used up as the plan consumes them
    need: dict[str, int] = {}
    why: dict[str, set[str]] = {}
    crafts: list[dict] = []
    names = list(stock)

    def want(item: str, qty: int, label: str, depth: int) -> None:
        if qty <= 0:
            return
        r = RECIPES.get(item)
        if depth > 0 and r is not None:  # use stocked intermediates, never the top-level item itself
            use = min(pool.get(item, 0), qty)
            pool[item] = pool.get(item, 0) - use
            qty -= use
            if qty <= 0:
                return
        if r is None or depth > 8:
            need[item] = need.get(item, 0) + qty
            why.setdefault(item, set()).add(label)
            return
        batches = math.ceil(qty / r.count)
        if depth > 0:                   # leftovers of a batch serve the next request for the same thing
            pool[item] = pool.get(item, 0) + batches * r.count - qty
        for ing, q in r.ingredients.items():
            want(ing, q * batches, label, depth + 1)

    # Rows that overlap (e.g. "any arrow" and "Steel Arrow") plan the same item: count it once, at the larger amount.
    targets: dict[str, tuple[int, list[str]]] = {}
    for row in rows:
        target = row["need"] if mode == "short" else row["min"]
        craft = pick_craft(row)
        if not craft or target <= 0:
            continue
        qty, labels = targets.get(craft, (0, []))
        targets[craft] = (max(qty, target), labels + [row["label"]])
    for craft, (qty, labels) in targets.items():
        crafts.append({"label": ", ".join(labels), "craft": craft, "qty": qty})
        want(craft, qty, craft, 0)

    raw = []
    for item, qty in need.items():
        have = sum(stock.get(m, 0) for m in group_members(item, names)) if item in GROUPS else stock.get(item, 0)
        raw.append({"name": item, "need": qty, "have": have, "short": max(0, qty - have),
                    "for": sorted(why[item]), "farm": is_farmable(item)})
    raw.sort(key=lambda r: (-(r["short"] > 0), -r["short"], r["name"]))
    return {"crafts": crafts, "raw": raw}


def farming(stock: dict[str, int], plans: dict[str, dict]) -> list[dict]:
    """One row per farmable crop or animal product: stock, seedlings, and what each plan needs."""
    names = list(stock)
    needs = {m: {r["name"]: r for r in p["raw"]} for m, p in plans.items()}
    rows = []
    for produce in list(SEEDBED) + sorted(ANIMAL_PRODUCTS):
        sb = SEEDBED.get(produce)
        row = {"name": produce, "have": stock.get(produce, 0), "animal": sb is None,
               "source": ANIMAL_PRODUCTS.get(produce, ""),
               "need": {m: needs[m].get(produce, {}).get("need", 0) for m in plans},
               "for": sorted({f for m in plans for f in needs[m].get(produce, {}).get("for", [])})}
        if sb:
            row["seedling"] = sb.seedling
            row["seedlings"] = stock.get(sb.seedling, 0)
            row["yields"] = sb.yields
            row["seedbed"] = [{"name": k, "qty": v,
                               "have": sum(stock.get(m, 0) for m in group_members(k, names)) if k in GROUPS
                               else stock.get(k, 0)}
                              for k, v in {produce: 1, **sb.extra}.items()]
        rows.append(row)
    return rows


_SEEDLINGS = {s.seedling for s in SEEDBED.values()}


def is_gathered(name: str) -> bool:
    """Raw materials you collect in the world: not made by a recipe here, not farmed, not a seedling."""
    return (name not in RECIPES and not is_farmable(name) and name not in _SEEDLINGS
            and not name.endswith("Seedling") and "_" not in name)
