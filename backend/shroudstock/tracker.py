"""Keeps the latest snapshot and rebuilds it when a save or the config changes.

Like EDCA: watchdog file events (debounced) plus a slow mtime poll as a safety net.
Long-poll clients wait on `version`.
"""
from __future__ import annotations

import logging
import threading
import time
from pathlib import Path

from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer

import json
import urllib.error
import urllib.request

from .config import load_config
from .inventory import world_to_dict
from .items import ItemDB
from .locate import resolve
from .stock import build_snapshot

log = logging.getLogger("shroudstock")


class Tracker:
    def __init__(self, config_path: Path | None = None, debounce: float = 1.5, poll: float = 5.0):
        self.config_path = config_path
        self.cfg = load_config(config_path)
        self.db = ItemDB(self.cfg.path.parent / "item_overrides.csv")
        self.debounce, self.poll = debounce, poll
        self.version = 0
        self.snapshot: dict = {}
        self.error: str | None = None
        self._cond = threading.Condition()
        self._dirty = threading.Event()
        self._stop = threading.Event()
        self._observer: Observer | None = None
        self._watched: set[str] = set()
        self._stamp: tuple = ()
        self.shared_world: dict | None = None     # host mode: what partners receive
        self.remote_world: dict | None = None     # client mode: what the host sent
        self.remote_status: dict = {"ok": False, "error": "not connected yet"}

    # -- state ---------------------------------------------------------------
    def _stamps(self) -> tuple:
        out = [self.cfg.path]
        files = self.snapshot.get("files", {}) if self.snapshot else {}
        d = Path(self.snapshot.get("save_dir", ".")) if self.snapshot else None
        for f in files.values():
            if f and d:
                out.append(d / f["file"])
        if d and d.is_dir():
            out += sorted(d.glob("*.ksd"))
        return tuple((str(p), p.stat().st_mtime_ns) for p in out if p.exists())

    def refresh(self) -> None:
        try:
            self.cfg = load_config(self.cfg.path)
            snap = build_snapshot(self.cfg, self.db, self.remote_world)
            if self.cfg.share_mode == "host":
                _, _, wo = resolve(self.cfg.save_dir, self.cfg.character, self.cfg.world)
                self.shared_world = world_to_dict(wo, self.db) if wo and wo.exists() else None
            self.error = None
        except Exception as e:  # keep the last good snapshot visible
            log.exception("refresh failed")
            self.error = str(e)
            snap = dict(self.snapshot)
        snap["error"] = self.error
        if self.cfg.share_mode == "client":
            snap["remote"] = {**self.remote_status, "host": self.cfg.host_url}
        with self._cond:
            self.version += 1
            snap["version"] = self.version
            self.snapshot = snap
            self._cond.notify_all()
        self._stamp = self._stamps()
        self._watch_dirs()

    def wait_for_change(self, since: int, timeout: float) -> dict:
        with self._cond:
            self._cond.wait_for(lambda: self.version > since, timeout=timeout)
            return self.snapshot

    # -- watching ------------------------------------------------------------
    def _watch_dirs(self) -> None:
        dirs = {str(self.cfg.path.parent)}
        if self.snapshot.get("save_dir"):
            dirs.add(self.snapshot["save_dir"])
        if self._observer is None or dirs == self._watched:
            return
        tracker = self

        class Handler(FileSystemEventHandler):
            def on_any_event(self, event):
                # ignore opened/closed events, which our own reads trigger
                if event.event_type not in ("modified", "created", "moved", "deleted"):
                    return
                p = str(getattr(event, "dest_path", "") or event.src_path)
                if p.endswith((".ksd", ".toml", ".csv")):
                    tracker._dirty.set()

        for d in dirs - self._watched:
            try:
                self._observer.schedule(Handler(), d, recursive=False)
                self._watched.add(d)
            except OSError:
                log.warning("cannot watch %s", d)

    def _loop(self) -> None:
        last_poll = time.monotonic()
        while not self._stop.is_set():
            if self._dirty.wait(timeout=1.0):
                time.sleep(self.debounce)       # let the game finish writing all files
                self._dirty.clear()
                self.refresh()
                last_poll = time.monotonic()
            elif time.monotonic() - last_poll > self.poll:
                last_poll = time.monotonic()
                if self._stamps() != self._stamp:
                    self.refresh()

    # -- client mode: follow the host's world ------------------------------------
    def _follow_host(self) -> None:
        since = 0
        while not self._stop.is_set():
            if self.cfg.share_mode != "client" or not self.cfg.host_url:
                time.sleep(2)
                continue
            url = f"{self.cfg.host_url}/api/share/changes?since={since}&timeout=25"
            req = urllib.request.Request(url, headers={"X-ShroudStock-Key": self.cfg.share_key})
            try:
                with urllib.request.urlopen(req, timeout=35) as r:
                    body = json.load(r)
                was_ok = self.remote_status.get("ok")
                self.remote_status = {"ok": True, "error": None}
                if body.get("changed"):
                    since = body["version"]
                    self.remote_world = body["world"]
                    self._dirty.set()
                elif not was_ok:
                    self._dirty.set()
            except urllib.error.HTTPError as e:
                self.remote_status = {"ok": False, "error": "wrong share key" if e.code == 403 else f"HTTP {e.code}"}
                self._dirty.set()
                time.sleep(5)
            except Exception as e:
                if self.remote_status.get("ok") or self.remote_status.get("error") != "host unreachable":
                    self.remote_status = {"ok": False, "error": "host unreachable"}
                    self._dirty.set()
                log.debug("host poll failed: %s", e)
                time.sleep(5)

    def start(self) -> None:
        self._observer = Observer()
        self._observer.daemon = True
        self._observer.start()
        self.refresh()
        threading.Thread(target=self._loop, name="tracker", daemon=True).start()
        threading.Thread(target=self._follow_host, name="follow-host", daemon=True).start()

    def stop(self) -> None:
        self._stop.set()
        if self._observer:
            self._observer.stop()
