"""Desktop app: the backend runs in-process, the UI shows in a native window
(Edge WebView2 via pywebview), no browser involved."""
from __future__ import annotations

import json
import threading
import time
import urllib.request
from pathlib import Path

from .config import APP_DIR, load_config

STATE = APP_DIR / "window.json"


def _backend_up(port: int) -> bool:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{port}/api/health", timeout=0.5):
            return True
    except Exception:
        return False


def _start_backend(config_path: Path | None) -> int:
    import uvicorn
    from .server import create_app
    from .tracker import Tracker

    tracker = Tracker(config_path)
    port = tracker.cfg.port
    if _backend_up(port):          # already running (second window): just attach
        return port
    tracker.start()
    # Listen on all interfaces so host mode can be switched on without a restart;
    # the server only answers other PCs on /api/share/*, and only in host mode with the key.
    host = "0.0.0.0"
    server = uvicorn.Server(uvicorn.Config(create_app(tracker), host=host, port=port,
                                            log_level="warning", log_config=None))
    threading.Thread(target=server.run, name="backend", daemon=True).start()
    for _ in range(100):
        if _backend_up(port):
            break
        time.sleep(0.05)
    return port


class Api:
    """Functions the UI can call through window.pywebview.api."""

    def __init__(self, cfg_path: Path):
        self.cfg_path = cfg_path
        self.window = None

    def set_on_top(self, on: bool):
        self.window.on_top = bool(on)
        _save_state(self.window, on_top=bool(on))
        return bool(on)

    def open_config(self):
        import os
        os.startfile(str(self.cfg_path))  # type: ignore[attr-defined]  # Windows: opens in the default editor

    def open_config_folder(self):
        import os
        os.startfile(str(self.cfg_path.parent))  # type: ignore[attr-defined]


def _load_state() -> dict:
    try:
        return json.loads(STATE.read_text())
    except Exception:
        return {}


def _save_state(window, **extra) -> None:
    st = _load_state()
    try:
        st.update({"x": window.x, "y": window.y, "width": window.width, "height": window.height})
    except Exception:
        pass
    st.update(extra)
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(st))


def _log_to_file() -> None:
    """A windowed exe has no console: send output and errors to a log file."""
    import logging
    import sys
    if sys.stdout is None or sys.stderr is None:
        APP_DIR.mkdir(parents=True, exist_ok=True)
        f = open(APP_DIR / "shroudstock.log", "a", buffering=1, encoding="utf-8")
        sys.stdout = sys.stdout or f
        sys.stderr = sys.stderr or f
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def run_app(config_path: Path | None = None) -> int:
    import webview

    _log_to_file()
    cfg = load_config(config_path)
    port = _start_backend(config_path)
    st = _load_state()
    api = Api(cfg.path)
    window = webview.create_window(
        "ShroudStock", f"http://127.0.0.1:{port}/", js_api=api,
        width=st.get("width", 480), height=st.get("height", 860), x=st.get("x"), y=st.get("y"),
        min_size=(360, 400), on_top=st.get("on_top", cfg.always_on_top), background_color="#101317",
    )
    api.window = window
    window.events.closing += lambda: _save_state(window)
    webview.start()
    return 0
