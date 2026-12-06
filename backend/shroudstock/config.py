"""Config and watch list (TOML). Created with ranger defaults on first run."""
from __future__ import annotations

import os
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

APP_DIR = Path(os.environ.get("SHROUDSTOCK_HOME") or Path(os.environ.get("APPDATA", Path.home())) / "ShroudStock")
CONFIG_PATH = APP_DIR / "config.toml"

DEFAULT_CONFIG = '''# ShroudStock config. Saved changes are picked up automatically.
# Item names are the in-game English names. Globs: * matches anything.

[saves]
dir = "auto"         # or e.g. 'C:\\Program Files (x86)\\Steam\\userdata\\<id>\\1203620\\remote'
character = "auto"   # newest characterN.ksd, or a file name such as "character1.ksd"
world = "world0.ksd" # which world to track, or "auto" for the most recently saved one

[server]
port = 47120

# Sharing your world with a playing partner.
#   mode = "solo"   just this PC
#   mode = "host"   read the world here and share its chests with your partner's app
#   mode = "client" take the chests from the host's app, and your own character from this PC
# Both sides must use the same key. The host's firewall must allow the port.
[share]
mode = "solo"
key = ""
host_url = ""        # client only, e.g. "http://100.101.102.103:47120"

# Each [[watch]] entry is one row on the dashboard.
#   items   = exact names that count toward this row
#   match   = glob patterns that count toward this row
#   exclude = glob patterns to leave out
#   min     = total wanted (carried + every chest)
#   carry   = optional: how many you want on you before heading out
#   group   = heading the row is shown under

[[watch]]
group = "Ammo"
label = "Arrows (any stackable)"
match = ["*Arrow*"]
exclude = ["Eternal *"]
min = 500
carry = 300

[[watch]]
group = "Ammo"
label = "Steel Arrow"
items = ["Steel Arrow"]
min = 300

[[watch]]
group = "Healing"
label = "Health potions (any)"
match = ["*Health Potion*"]
min = 10
carry = 5

[[watch]]
group = "Healing"
label = "Bandages"
match = ["*Bandage*"]
min = 20
carry = 10

[[watch]]
group = "Food"
label = "Chicken Soup"
items = ["Chicken Soup"]
min = 6
carry = 3

[[watch]]
group = "Food"
label = "Stir-Fried Vegetables"
items = ["Stir-Fried Vegetables"]
min = 6
carry = 3

[[watch]]
group = "Food"
label = "Spiced Tea"
items = ["Spiced Tea"]
min = 6
carry = 3
'''


@dataclass
class Watch:
    label: str
    group: str = "Watch list"
    items: list[str] = field(default_factory=list)
    match: list[str] = field(default_factory=list)
    exclude: list[str] = field(default_factory=list)
    min: int = 0
    carry: int = 0


@dataclass
class Config:
    save_dir: str = "auto"
    character: str = "auto"
    world: str = "auto"
    port: int = 47120
    share_mode: str = "solo"
    share_key: str = ""
    host_url: str = ""
    watch: list[Watch] = field(default_factory=list)
    path: Path = CONFIG_PATH


def ensure_config(path: Path = CONFIG_PATH) -> Path:
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(DEFAULT_CONFIG, encoding="utf-8")
    return path


def load_config(path: Path | None = None) -> Config:
    path = Path(path) if path else ensure_config()
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    saves, server = data.get("saves", {}), data.get("server", {})
    share = data.get("share", {})
    watches = []
    for w in data.get("watch", []):
        watches.append(Watch(
            label=str(w.get("label") or ", ".join(w.get("items", []) + w.get("match", []))),
            group=str(w.get("group", "Watch list")),
            items=list(w.get("items", [])), match=list(w.get("match", [])),
            exclude=list(w.get("exclude", [])),
            min=int(w.get("min", 0)), carry=int(w.get("carry", 0)),
        ))
    return Config(
        save_dir=str(saves.get("dir", "auto")), character=str(saves.get("character", "auto")),
        world=str(saves.get("world", "auto")), port=int(server.get("port", 47120)),
        share_mode=str(share.get("mode", "solo")).lower(), share_key=str(share.get("key", "")),
        host_url=str(share.get("host_url", "")).rstrip("/"), watch=watches, path=path,
    )


def _toml_str(v: str) -> str:
    return '"' + v.replace("\\", "\\\\").replace('"', '\\"') + '"'


def update_share(path: Path, mode: str, key: str, host_url: str) -> None:
    update_section(path, "share", {"mode": mode, "key": key, "host_url": host_url})


def update_section(path: Path, section: str, vals: dict[str, str]) -> None:
    """Rewrite string values of one [section] in place, keeping the rest of the file and its comments."""
    import re
    text = path.read_text(encoding="utf-8")
    m = re.search(rf"(?ms)^\[{section}\]\s*$(.*?)(?=^\[|\Z)", text)
    if not m:
        text = text.rstrip() + f"\n\n[{section}]\n" + "".join(f"{k} = {_toml_str(v)}\n" for k, v in vals.items())
    else:
        body = m.group(1)
        for k, v in vals.items():
            line = re.compile(rf"(?m)^{k}\s*=\s*(\"(?:[^\"\\\\]|\\\\.)*\"|'[^']*')")
            if line.search(body):
                body = line.sub(lambda _m, v=v, k=k: f"{k} = {_toml_str(v)}", body, count=1)
            else:
                body = f"\n{k} = {_toml_str(v)}" + body
        text = text[:m.start(1)] + body + text[m.end(1):]
    tomllib.loads(text)  # never write a broken file
    path.write_text(text, encoding="utf-8")


def watch_to_toml(w: Watch) -> str:
    out = ["[[watch]]", f"group = {_toml_str(w.group)}", f"label = {_toml_str(w.label)}"]
    for key in ("items", "match", "exclude"):
        vals = getattr(w, key)
        if vals:
            out.append(f"{key} = [" + ", ".join(_toml_str(v) for v in vals) + "]")
    out.append(f"min = {int(w.min)}")
    if w.carry:
        out.append(f"carry = {int(w.carry)}")
    return "\n".join(out) + "\n"


def write_watchlist(path: Path, watches: list[Watch]) -> None:
    """Replace every [[watch]] entry, keeping everything above the first one (settings, comments)."""
    import re
    text = path.read_text(encoding="utf-8")
    m = re.search(r"(?m)^\[\[watch\]\]", text)
    head = text[:m.start()] if m else text.rstrip() + "\n\n"
    # any non-watch tables that followed the watch entries are kept after them
    tail = ""
    if m:
        rest = text[m.start():]
        other = re.search(r"(?m)^\[(?!\[watch\]\])[^\[]", rest)
        if other:
            tail = "\n" + rest[other.start():]
    new = head + "\n".join(watch_to_toml(w) for w in watches) + tail
    tomllib.loads(new)  # never write a broken file
    path.write_text(new, encoding="utf-8")
