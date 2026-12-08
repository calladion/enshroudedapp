"""Run with: SHROUDSTOCK_SAVES=<folder with character1.ksd and world1.ksd> pytest"""
import os
from pathlib import Path

import pytest

from shroudstock.config import Config, Watch, update_share, load_config, DEFAULT_CONFIG
from shroudstock.inventory import Holdings, read_character, read_world, world_to_dict, add_world_dict
from shroudstock.items import ItemDB
from shroudstock.stock import build_snapshot

SAVES = Path(os.environ.get("SHROUDSTOCK_SAVES", "/mnt/user-data/uploads/remote"))
need_saves = pytest.mark.skipif(not (SAVES / "world1.ksd").exists(), reason="sample saves not available")
db = ItemDB()


@need_saves
def test_character_and_world():
    h = Holdings()
    assert read_character(SAVES / "character1.ksd", db, h) == "Drizl"
    read_world(SAVES / "world1.ksd", db, h)
    by_name = {db.name(i): q for i, q in h.on_character.items()}
    assert by_name["Steel Arrow"] == 217
    assert by_name["Stun Arrow"] == 167
    assert by_name["Ultimate Health Potion"] == 2
    assert h.chest_count == 8  # 4 chests, a tiny chest and 3 station/storage inventories
    assert {db.name(i): q for i, q in h.in_chests.items()}["Runes"] == 817


@need_saves
def test_world_roundtrip_matches_local():
    a, b = Holdings(), Holdings()
    read_world(SAVES / "world1.ksd", db, a)
    add_world_dict(world_to_dict(SAVES / "world1.ksd", db), b)
    assert a.in_chests == b.in_chests and a.chest_count == b.chest_count


@need_saves
def test_snapshot_status():
    cfg = Config(save_dir=str(SAVES), character="character1.ksd", world="world1.ksd", watch=[
        Watch(label="arrows", match=["*Arrow*"], exclude=["Eternal *"], min=500, carry=300),
        Watch(label="runes", items=["Runes"], min=100, carry=50),
        Watch(label="soup", items=["Chicken Soup"], min=10),
    ])
    rows = {r["label"]: r for r in build_snapshot(cfg, db)["watch"]}
    assert rows["arrows"]["status"] == "ok"
    assert rows["runes"]["status"] == "grab" and rows["runes"]["grab"] == 50  # all 817 are in a chest
    assert rows["soup"]["status"] == "short" and rows["soup"]["need"] == 6


def test_update_share_keeps_comments(tmp_path):
    p = tmp_path / "config.toml"
    p.write_text(DEFAULT_CONFIG)
    update_share(p, "host", 'k"ey', "")
    text = p.read_text()
    assert "# ShroudStock config." in text
    cfg = load_config(p)
    assert cfg.share_mode == "host" and cfg.share_key == 'k"ey' and len(cfg.watch) == 7


def test_world_finds_chests_with_any_kind_byte():
    """world0-style containers use kind bytes other than 0x03 and unknown container ids."""
    import struct
    from shroudstock.inventory import find_containers
    rev = {v: k for k, v in db.names.items()}
    rec = lambda slot, name, qty: struct.pack("<BIHB", slot, rev[name], qty, 0)
    blob = (b"\x00" * 8 + struct.pack("<I", 0xDEADBEEF) + b"\x07\x02"
            + rec(0, "Steel Arrow", 300) + rec(3, "Chicken Soup", 5) + b"\x00" * 8)
    [(cid, recs, _)] = find_containers(blob, db)
    assert cid == 0xDEADBEEF and [(r.slot, r.qty) for r in recs] == [(0, 300), (3, 5)]


def test_js_api_has_no_public_state():
    """pywebview walks public attributes of js_api; a public window ref froze v0.1.3."""
    from shroudstock.app import Api
    api = Api(Path("x.toml"))
    public = [k for k in vars(api) if not k.startswith("_")]
    assert public == []


def test_write_watchlist_roundtrip(tmp_path):
    from shroudstock.config import write_watchlist
    p = tmp_path / "config.toml"
    p.write_text(DEFAULT_CONFIG)
    update_share(p, "host", "abc", "")
    write_watchlist(p, [Watch(label='Soup "hot"', group="Food", items=["Chicken Soup"], min=8, carry=2),
                        Watch(label="Arrows", match=["*Arrow*"], exclude=["Eternal *"], min=500)])
    cfg = load_config(p)
    assert [w.label for w in cfg.watch] == ['Soup "hot"', "Arrows"]
    assert cfg.watch[0].carry == 2 and cfg.watch[1].exclude == ["Eternal *"]
    assert cfg.share_mode == "host" and "# ShroudStock config." in p.read_text()


def test_categories():
    from shroudstock.items import category_of
    rev = {v: k for k, v in db.names.items()}
    assert category_of(db, rev["Steel Arrow"]) == "arrow"
    assert category_of(db, rev["Chicken Soup"]) == "food"


def test_materials_only():
    from shroudstock.items import ItemDB, is_material
    db = ItemDB()
    by_name = {}
    for i, n in db.names.items():
        by_name.setdefault(n, i)
    for n in ("Iron Ore", "Wood Logs", "Runes", "Ectoplasm", "Chamomile Seedling", "Plant Fiber"):
        assert is_material(db, by_name[n]), n
    for n in ("Steel Arrow", "Ultimate Health Potion", "Boreal Wood Table", "Hunter Boots", "Lockpick",
              "Chicken Soup", "Fell Thunderbrute Trophy"):
        assert not is_material(db, by_name[n]), n


def test_recipe_names_exist():
    from shroudstock.recipes import GROUPS, RECIPES, SEEDBED
    names = set(db.names.values())
    allowed_missing = {"Date"}  # unnamed in the item list
    for r in RECIPES.values():
        for n in [r.output, *r.ingredients]:
            assert n in names or n in GROUPS or n in allowed_missing, n
    for s in SEEDBED.values():
        for n in [s.produce, s.seedling, *s.extra]:
            assert n in names or n in GROUPS or n in allowed_missing, n


def test_expand_uses_stocked_intermediates():
    from shroudstock.recipes import expand
    # 50 steel arrows = 10 twigs, 2 steel bars, 5 feathers; 1 bar and 4 twigs in stock
    need = expand("Steel Arrow", 50, {"Steel Bars": 1, "Twigs": 4, "Feather": 40})
    assert need["Feather"] == 5 and need["Iron Ore"] == 20 and need["Coal"] == 40
    assert need["Wood Logs (any)"] == 2            # 6 twigs still to saw = 2 logs
    assert "Twigs" not in need and "Steel Bars" not in need


def test_blockers_and_farming():
    from shroudstock.recipes import blockers, farming
    stock = {"Forest Beet": 2, "Beet Seedling": 3, "Farm Soil": 10, "Salt": 5, "Raw Bird Meat": 3, "Bell Pepper": 3}
    b = blockers(stock, known={"Chicken Soup", "Vegetable Puree"})
    assert [x["name"] for x in b["blocked"]] == ["Chicken Soup", "Vegetable Puree"]
    beet = next(e for e in b["raw"] if e["name"] == "Forest Beet")
    assert beet["need"] == 5 and beet["blocks"] == ["Chicken Soup", "Vegetable Puree"] and beet["farm"]
    assert all(e["name"] != "Salt" for e in b["raw"])
    row = next(f for f in farming(stock, b) if f["name"] == "Forest Beet")
    assert row["seedlings"] == 3 and row["need"] == 5
    assert {s["name"]: s["have"] for s in row["seedbed"]} == {"Forest Beet": 2, "Farm Soil": 10}
    assert blockers({**stock, "Forest Beet": 9}, known={"Chicken Soup"})["blocked"] == []
    # an ingredient you've never discovered isn't flagged
    nb = blockers(stock, known={"Chicken Soup"}, discovered={"Salt", "Raw Bird Meat", "Bell Pepper"})
    assert nb["blocked"] == [] and nb["raw"] == []


def test_seedbed_is_a_recipe():
    from shroudstock.recipes import blockers
    b = blockers({"Aloe": 3, "Nitrate": 2}, known={"Aloe Seedling"})
    assert [e["name"] for e in b["raw"]] == ["Sand (any)"]


def test_gathered_classification():
    from shroudstock.items import is_gathered_material
    from shroudstock.recipes import is_gathered
    by_name = {}
    for i, n in db.names.items():
        by_name.setdefault(n, i)
    g = lambda n: is_gathered_material(db, by_name[n]) and is_gathered(n)
    for n in ("Iron Ore", "Wood Logs", "Feather", "Resin", "Salt", "Raw Bird Meat", "Sulfur"):
        assert g(n), n
    for n in ("Steel Bars", "Twigs", "Fabric", "Forest Beet", "Beet Seedling", "Steel Arrow", "Spice"):
        assert not g(n), n


def test_parse_knowledge():
    import struct
    from shroudstock.inventory import CRAFTED, parse_knowledge
    body = struct.pack("<II3I3I", 1, 3, 10, 20, 30, 7, 5, 1)
    k = parse_knowledge(body)
    assert k == {10: 7, 20: 5, 30: 1}
    assert [i for i, f in k.items() if f & CRAFTED] == [10]
    assert parse_knowledge(b"\x01\x00\x00\x00\xff\x00\x00\x00") == {}   # truncated


@need_saves
def test_character_knowledge():
    from shroudstock.inventory import CRAFTED
    k = {}
    read_character(SAVES / "character1.ksd", db, Holdings(), k)
    crafted = {db.name(i) for i, f in k.items() if f & CRAFTED}
    assert "Steel Arrow" in crafted and "Iron Ore" not in crafted


def test_labelled_chest_and_big_stacks():
    import struct
    from shroudstock.inventory import find_containers, read_labels
    rev = {v: k for k, v in db.names.items()}
    labels = struct.pack("<I", 1) + struct.pack("<QI", 0x9B0C180237F7FB88, 4) + b"Wood"
    assert read_labels(labels) == {0x9B0C180237F7FB88: "Wood"}
    rec = lambda slot, name, qty: struct.pack("<BIHB", slot, rev[name], qty, 0)
    blob = (b"\x00" * 8 + struct.pack("<Q", 0x9B0C180237F7FB88) + b"\x05\x02"
            + rec(0, "Coconut", 100) + rec(1, "Farm Soil", 283) + b"\x00" * 8)
    [(cid, recs, key)] = find_containers(blob, db)
    assert key == 0x9B0C180237F7FB88 and cid == 0x9B0C1802 and [r.qty for r in recs] == [100, 283]


def test_stray_bytes_are_not_chests():
    """Byte runs that parse as one record of thousands of chairs, or sit behind an odd kind byte."""
    import struct
    from shroudstock.inventory import find_containers
    rev = {v: k for k, v in db.names.items()}
    rec = lambda slot, name, qty: struct.pack("<BIHB", slot, rev[name], qty, 0)
    assert find_containers(b"\x00" * 12 + b"\x07\x01" + rec(0, "Wooden Chair", 4096) + b"\x00" * 8, db) == []
    assert find_containers(b"\x00" * 12 + b"\x5c\x01" + rec(0, "Fine Sand", 10) + b"\x00" * 8, db) == []


def test_crop_products_land_on_farming():
    """Sugar is cooked from Sugar Cane, so a short of sugar shows up as cane to grow, not as something to gather."""
    from shroudstock.recipes import blockers
    b = blockers({"Butter": 3, "Flour": 5, "Eggs": 3, "Salt": 1}, known={"Shortcrust Pastry Base"})
    raw = {e["name"]: e for e in b["raw"]}
    assert "Sugar" not in raw and raw["Sugar Cane"]["farm"] and raw["Sugar Cane"]["need"] == 10
