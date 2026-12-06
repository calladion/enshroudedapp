"""Find the Enshrouded save folder and the character/world files to read."""
from __future__ import annotations

import os
from pathlib import Path

APP_ID = "1203620"


def _steam_roots() -> list[Path]:
    roots = []
    try:
        import winreg  # type: ignore
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Valve\Steam") as k:
            roots.append(Path(winreg.QueryValueEx(k, "SteamPath")[0]))
    except Exception:
        pass
    for env in ("ProgramFiles(x86)", "ProgramFiles"):
        if os.environ.get(env):
            roots.append(Path(os.environ[env]) / "Steam")
    return roots


def candidate_dirs() -> list[Path]:
    dirs = []
    for root in _steam_roots():
        dirs += (root / "userdata").glob(f"*/{APP_ID}/remote")
    dirs.append(Path.home() / "Saved Games" / "keen games" / "Enshrouded" / "default")
    return [d for d in dirs if d.is_dir()]


def _newest(d: Path, pattern: str) -> Path | None:
    files = [f for f in d.glob(pattern) if f.suffix == ".ksd"]
    return max(files, key=lambda f: f.stat().st_mtime) if files else None


def resolve(save_dir: str, character: str, world: str) -> tuple[Path, Path | None, Path | None]:
    if save_dir and save_dir != "auto":
        d = Path(os.path.expandvars(save_dir)).expanduser()
    else:
        dirs = [d for d in candidate_dirs() if _newest(d, "character*.ksd")]
        if not dirs:
            raise FileNotFoundError("No Enshrouded save folder found; set [saves] dir in config.toml")
        d = max(dirs, key=lambda x: _newest(x, "character*.ksd").stat().st_mtime)
    ch = _newest(d, "character*.ksd") if character == "auto" else d / character
    wo = _newest(d, "world*.ksd") if world == "auto" else d / world
    return d, ch, wo


def list_saves(save_dir: str) -> dict:
    """World and character files in the save folder, newest first, for the settings pickers."""
    try:
        d, _, _ = resolve(save_dir, "auto", "auto")
    except FileNotFoundError:
        return {"worlds": [], "characters": []}

    def files(pattern):
        fs = sorted((f for f in d.glob(pattern) if f.suffix == ".ksd"), key=lambda f: -f.stat().st_mtime)
        return [{"file": f.name, "saved_at": f.stat().st_mtime, "size": f.stat().st_size} for f in fs]

    chars = files("character*.ksd")
    for c in chars:
        try:
            from .inventory import character_name
            c["name"] = character_name(d / c["file"])
        except Exception:
            c["name"] = None
    return {"worlds": files("world*.ksd"), "characters": chars}
