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
    [(cid, recs)] = find_containers(blob, db)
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
