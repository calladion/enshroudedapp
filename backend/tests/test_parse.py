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
    assert h.chest_count == 4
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
