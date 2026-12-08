"""FastAPI backend: REST + long-poll, serves the built dashboard."""
from __future__ import annotations

import asyncio
import hmac
from pathlib import Path

import secrets
import socket

from fastapi import Body, FastAPI, Header, HTTPException, Query, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import __version__
from .config import Watch, update_section, update_share, write_watchlist
from .items import category_of
from .locate import list_saves
from .timers import Timers
from .tracker import Tracker


def lan_ip() -> str:
    """This PC's address on the home network (no traffic is sent)."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("192.168.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()

WEB_DIR = Path(__file__).parent / "web"


def create_app(tracker: Tracker, timers: Timers | None = None) -> FastAPI:
    app = FastAPI(title="ShroudStock", version=__version__)
    timers = timers or Timers()

    @app.middleware("http")
    async def local_only(request: Request, call_next):
        # Other machines may only reach the share endpoints, and only in host mode.
        client = request.client.host if request.client else ""
        if client not in ("127.0.0.1", "::1", "localhost") \
                and not request.url.path.startswith("/api/share/"):
            return JSONResponse({"detail": "local access only"}, status_code=403)
        return await call_next(request)

    def check_key(key: str | None):
        cfg = tracker.cfg
        if cfg.share_mode != "host":
            raise HTTPException(404, "sharing is off on this PC")
        if not cfg.share_key or not key or not hmac.compare_digest(key, cfg.share_key):
            raise HTTPException(403, "wrong share key")

    @app.get("/api/share/changes")
    async def share_changes(since: int = Query(0), timeout: float = Query(25.0, le=60),
                            x_shroudstock_key: str | None = Header(None)):
        check_key(x_shroudstock_key)
        await asyncio.to_thread(tracker.wait_for_change, since, timeout)
        if tracker.version <= since:
            return {"changed": False, "version": tracker.version}
        return {"changed": True, "version": tracker.version, "world": tracker.shared_world}

    @app.get("/api/health")
    def health():
        return {"ok": tracker.error is None, "version": tracker.version, "error": tracker.error,
                "app_version": __version__}

    @app.get("/api/stock")
    def stock():
        return tracker.snapshot

    @app.get("/api/changes/longpoll")
    async def longpoll(since: int = Query(0), timeout: float = Query(25.0, le=60)):
        snap = await asyncio.to_thread(tracker.wait_for_change, since, timeout)
        if snap.get("version", 0) <= since:
            return JSONResponse({"changed": False, "version": snap.get("version", 0)})
        return {"changed": True, **snap}

    @app.post("/api/refresh")
    def refresh():
        tracker.refresh()
        return {"version": tracker.version}

    @app.get("/api/watchlist")
    def get_watchlist():
        return [vars(w) for w in tracker.cfg.watch]

    @app.put("/api/watchlist")
    def put_watchlist(body: list[dict] = Body(...)):
        watches = []
        for i, w in enumerate(body):
            label = str(w.get("label") or "").strip()
            items = [str(x).strip() for x in w.get("items") or [] if str(x).strip()]
            match = [str(x).strip() for x in w.get("match") or [] if str(x).strip()]
            if not label:
                label = ", ".join(items + match)
            if not (items or match):
                raise HTTPException(400, f"row {i + 1} ({label or 'untitled'}) needs at least one item or pattern")
            try:
                mn, carry = int(w.get("min") or 0), int(w.get("carry") or 0)
            except (TypeError, ValueError):
                raise HTTPException(400, f"row {i + 1}: min and carry must be numbers")
            watches.append(Watch(label=label, group=str(w.get("group") or "Watch list").strip(),
                                 items=items, match=match,
                                 exclude=[str(x).strip() for x in w.get("exclude") or [] if str(x).strip()],
                                 min=max(0, mn), carry=max(0, carry)))
        write_watchlist(tracker.cfg.path, watches)
        tracker.refresh()
        return [vars(w) for w in tracker.cfg.watch]

    @app.get("/api/catalog")
    def catalog():
        """Every named item, for the watch list editor's picker."""
        db = tracker.db
        seen, out = set(), []
        for iid, name in db.names.items():
            if name and name not in seen and not name.startswith(("Unknown", "Ability_")) and "_" not in name:
                seen.add(name)
                out.append({"name": name, "category": category_of(db, iid)})
        return sorted(out, key=lambda x: x["name"].lower())

    @app.get("/api/settings")
    def get_settings():
        c = tracker.cfg
        saves = list_saves(c.save_dir)
        return {"config_path": str(c.path), "mode": c.share_mode, "key": c.share_key,
                "host_url": c.host_url, "port": c.port, "lan_url": f"http://{lan_ip()}:{c.port}",
                "world": c.world, "character": c.character, **saves}

    @app.put("/api/settings")
    def put_settings(body: dict = Body(...)):
        mode = body.get("mode", "solo")
        if mode not in ("solo", "host", "client"):
            raise HTTPException(400, "mode must be solo, host or client")
        key = str(body.get("key") or "").strip()
        if mode == "host" and not key:
            key = secrets.token_urlsafe(9)
        host_url = str(body.get("host_url") or "").strip().rstrip("/")
        if host_url and not host_url.startswith("http"):
            host_url = "http://" + host_url
        if mode == "client" and host_url.count(":") < 2:
            host_url = f"{host_url}:47120"   # default port
        update_share(tracker.cfg.path, mode, key, host_url)
        saves = {k: str(body[k]) for k in ("world", "character") if body.get(k)}
        if saves:
            update_section(tracker.cfg.path, "saves", saves)
        tracker.refresh()
        return get_settings()

    def _minutes(v) -> float | None:
        if v in (None, ""):
            return None
        try:
            m = float(v)
        except (TypeError, ValueError):
            raise HTTPException(400, "minutes must be a number")
        if not 0 < m <= 24 * 60:
            raise HTTPException(400, "minutes must be between 0 and 1440")
        return m

    @app.get("/api/timers")
    def get_timers():
        return timers.state()

    @app.post("/api/timers")
    def add_timer(body: dict = Body(default={})):
        timers.add(str(body.get("label") or "").strip(), _minutes(body.get("minutes")))
        return timers.state()

    @app.put("/api/timers/default")
    def set_default_minutes(body: dict = Body(...)):
        m = _minutes(body.get("minutes"))
        if m is None:
            raise HTTPException(400, "minutes is required")
        timers.set_default(m)
        return timers.state()

    @app.put("/api/timers/{tid}")
    def update_timer(tid: str, body: dict = Body(...)):
        if not timers.update(tid, body.get("label"), _minutes(body.get("minutes")), bool(body.get("restart"))):
            raise HTTPException(404, "no such timer")
        return timers.state()

    @app.delete("/api/timers/{tid}")
    def delete_timer(tid: str):
        if not timers.remove(tid):
            raise HTTPException(404, "no such timer")
        return timers.state()

    if WEB_DIR.is_dir():
        app.mount("/assets", StaticFiles(directory=WEB_DIR / "assets"), name="assets")

        @app.get("/")
        def index():
            return FileResponse(WEB_DIR / "index.html")

    return app
