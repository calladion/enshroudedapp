"""Command line: `shroudstock check` for scripts, `shroudstock serve` for the dashboard."""
from __future__ import annotations

import argparse
import json
import re
import sys
import threading
import webbrowser
from pathlib import Path

from .config import ensure_config, load_config
from .items import ItemDB
from .stock import build_snapshot

EXIT = {"ok": 0, "grab": 1, "short": 2}  # Nagios-style: OK / WARNING / CRITICAL, 3 = UNKNOWN


def _lm_id(label: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "_", label).strip("_")


def cmd_check(args) -> int:
    try:
        cfg = load_config(args.config)
        snap = build_snapshot(cfg, ItemDB(cfg.path.parent / "item_overrides.csv"))
    except Exception as e:
        print(f"UNKNOWN: {e}", file=sys.stderr)
        return 3
    rows = snap["watch"]
    if args.format == "json":
        if not args.inventory:
            snap = {k: v for k, v in snap.items() if k != "inventory"}
        print(json.dumps(snap, indent=2))
    elif args.format == "lm-ad":      # LogicMonitor active discovery: id##name##description
        for r in rows:
            print(f"{_lm_id(r['label'])}##{r['label']}##{r['group']}")
    elif args.format == "lm":         # LogicMonitor BATCHSCRIPT collection: id.datapoint=value
        for r in rows:
            i = _lm_id(r["label"])
            for k in ("total", "carried", "chests", "min", "carry", "need", "grab"):
                print(f"{i}.{k}={r[k]}")
            print(f"{i}.status={EXIT[r['status']]}")
    else:
        width = max((len(r["label"]) for r in rows), default=10)
        print(f"{snap['character']}  |  {snap['chests']} chests  |  parsed in {snap['parse_ms']} ms")
        for r in rows:
            flag = {"ok": "OK   ", "grab": "GRAB ", "short": "SHORT"}[r["status"]]
            extra = f"craft {r['need']}" if r["status"] == "short" else (
                f"take {r['grab']} from chests" if r["status"] == "grab" else "")
            print(f"{flag} {r['label']:<{width}}  {r['total']:5d}/{r['min']:<5d} carried {r['carried']:4d}  {extra}")
    return max((EXIT[r["status"]] for r in rows), default=0) if args.exit_code else 0


def cmd_items(args) -> int:
    cfg = load_config(args.config)
    snap = build_snapshot(cfg, ItemDB(cfg.path.parent / "item_overrides.csv"))
    pat = (args.filter or "").lower()
    for r in snap["inventory"]:
        if pat in r["name"].lower():
            print(f"{r['id']}  {r['carried']:5d} carried  {r['chests']:5d} chests  {r['name']}")
    return 0


def cmd_chests(args) -> int:
    from .timers import Timers
    t = Timers()
    if args.start is not None:
        t.add(args.start, args.minutes)
    st = t.state()
    if args.format == "json":
        print(json.dumps(st, indent=2))
        return 0
    for x in st["timers"]:
        r = int(x["remaining"])
        left = "READY" if r <= 0 else f"{r // 60}:{r % 60:02d} left"
        print(f"{left:>12}  {x['label']}")
    return 0


def cmd_serve(args) -> int:
    import uvicorn
    from .server import create_app
    from .tracker import Tracker
    tracker = Tracker(args.config)
    tracker.start()
    port = args.port or tracker.cfg.port
    host = args.host
    url = f"http://localhost:{port}/"
    if args.browser:
        threading.Timer(1.0, webbrowser.open, (url,)).start()
    print(f"ShroudStock backend at {url}  mode={tracker.cfg.share_mode}  (config: {tracker.cfg.path})")
    uvicorn.run(create_app(tracker), host=host, port=port, log_level="warning")
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="shroudstock", description="Enshrouded stock tracker (read-only).")
    p.add_argument("--config", type=Path, help="config.toml (default: %%APPDATA%%\\ShroudStock\\config.toml)")
    sub = p.add_subparsers(dest="cmd")
    c = sub.add_parser("check", help="print watch list status")
    c.add_argument("--format", choices=["text", "json", "lm", "lm-ad"], default="text")
    c.add_argument("--inventory", action="store_true", help="include full inventory in JSON")
    c.add_argument("--exit-code", action="store_true", help="exit 0 ok / 1 grab / 2 short / 3 error")
    i = sub.add_parser("items", help="list everything you own, to find names for the watch list")
    i.add_argument("filter", nargs="?")
    s = sub.add_parser("serve", help="run the backend only (no window), e.g. for debugging")
    s.add_argument("--port", type=int)
    s.add_argument("--host", default="0.0.0.0")
    s.add_argument("--browser", action="store_true", help="also open the UI in a browser")
    ch = sub.add_parser("chests", help="chest respawn timers (list, or --start to add one)")
    ch.add_argument("--start", nargs="?", const="", metavar="LABEL", help="start a timer for a chest just opened")
    ch.add_argument("--minutes", type=float, help="respawn time for --start (default: the app's setting)")
    ch.add_argument("--format", choices=["text", "json"], default="text")
    sub.add_parser("config", help="print the config path (creates it if missing)")
    args = p.parse_args(argv)
    if args.cmd == "check":
        return cmd_check(args)
    if args.cmd == "items":
        return cmd_items(args)
    if args.cmd == "chests":
        return cmd_chests(args)
    if args.cmd == "config":
        print(ensure_config(args.config) if args.config else ensure_config())
        return 0
    if args.cmd == "serve":
        return cmd_serve(args)
    from .app import run_app      # no subcommand: the desktop app
    return run_app(args.config)

if __name__ == "__main__":
    sys.exit(main())
