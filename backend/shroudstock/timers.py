"""Chest respawn timers. Kept in timers.json next to the config.

The saves don't record which world chests were looted or when (checked Dec 2026), so a timer
starts when Adam presses the button or the global hotkey just after opening a chest.
"""
from __future__ import annotations

import json
import threading
import time
import uuid
from pathlib import Path

from .config import APP_DIR

DEFAULT_MINUTES = 30
_lock = threading.Lock()


class Timers:
    def __init__(self, path: Path | None = None):
        self.path = Path(path) if path else APP_DIR / "timers.json"

    def _load(self) -> dict:
        try:
            d = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            d = {}
        d.setdefault("minutes", DEFAULT_MINUTES)
        d.setdefault("timers", [])
        return d

    def _save(self, d: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(d, indent=1), encoding="utf-8")
        tmp.replace(self.path)

    def state(self) -> dict:
        with _lock:
            d = self._load()
        now = time.time()
        for t in d["timers"]:
            t["ready_at"] = t["started"] + t["minutes"] * 60
            t["remaining"] = max(0.0, t["ready_at"] - now)
        d["now"] = now
        return d

    def add(self, label: str = "", minutes: float | None = None) -> dict:
        with _lock:
            d = self._load()
            mins = float(minutes) if minutes else float(d["minutes"])
            if not label:
                n = 1 + sum(1 for t in d["timers"] if t["label"].startswith("Chest "))
                label = f"Chest {n}"
                while any(t["label"] == label for t in d["timers"]):
                    n += 1
                    label = f"Chest {n}"
            t = {"id": uuid.uuid4().hex[:8], "label": label, "minutes": mins, "started": time.time()}
            d["timers"].insert(0, t)   # newest first: the last chest opened is on top
            self._save(d)
        return t

    def update(self, tid: str, label: str | None = None, minutes: float | None = None,
               restart: bool = False) -> bool:
        with _lock:
            d = self._load()
            for t in d["timers"]:
                if t["id"] == tid:
                    if label is not None and label.strip():
                        t["label"] = label.strip()
                    if minutes:
                        t["minutes"] = float(minutes)
                    if restart:
                        t["started"] = time.time()
                    self._save(d)
                    return True
        return False

    def remove(self, tid: str) -> bool:
        with _lock:
            d = self._load()
            keep = [t for t in d["timers"] if t["id"] != tid]
            if len(keep) == len(d["timers"]):
                return False
            d["timers"] = keep
            self._save(d)
        return True

    def set_default(self, minutes: float) -> None:
        with _lock:
            d = self._load()
            d["minutes"] = float(minutes)
            self._save(d)


def start_hotkey(timers: Timers, log=None) -> None:
    """Windows only: Ctrl+Alt+C anywhere (also in game) starts a timer for the chest just opened."""
    import sys
    if sys.platform != "win32":
        return

    def run():
        import ctypes
        from ctypes import wintypes
        user32 = ctypes.windll.user32  # type: ignore[attr-defined]
        MOD_ALT, MOD_CONTROL, MOD_NOREPEAT, WM_HOTKEY = 0x1, 0x2, 0x4000, 0x0312
        if not user32.RegisterHotKey(None, 1, MOD_ALT | MOD_CONTROL | MOD_NOREPEAT, ord("C")):
            if log:
                log.warning("Ctrl+Alt+C is taken by another program; chest hotkey off")
            return
        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            if msg.message == WM_HOTKEY:
                try:
                    timers.add()
                except Exception as e:  # never let the hotkey thread die
                    if log:
                        log.warning("chest hotkey: %s", e)

    threading.Thread(target=run, name="chest-hotkey", daemon=True).start()
