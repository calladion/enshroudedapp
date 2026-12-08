# ShroudStock

A small Windows companion app for **Enshrouded** that sits on your second monitor and tells you
what to craft (or grab from a chest) before heading out. It reads your character save and your world's
chests, compares them against a watch list with minimum quantities, and updates by itself whenever the game
autosaves.

- **Read-only.** It never writes to your saves.
- **Fast.** Parsing a character and world takes a few milliseconds; updates arrive within ~2 s of an autosave.
- **Partner mode.** A partner on the same home network can run ShroudStock too: the host shares the
  world's chests, and each person sees their own carried items.
- **Scriptable.** `shroudstock-cli.exe check --format json` (or `--format lm` for LogicMonitor
  BatchScript, `--exit-code` for Nagios-style 0/1/2/3).

## Install / upgrade

Download `ShroudStock-Setup.exe` from the [latest release](https://github.com/calladion/enshroudedapp/releases/latest)
and run it, or install/upgrade from PowerShell in one line (stops the app, installs silently, restarts it):

```powershell
irm https://raw.githubusercontent.com/calladion/enshroudedapp/main/packaging/upgrade.ps1 | iex
```

## Watch list

Click **Edit watch list** to add, change or remove rows, or pick any item on the **Everything** grid and
click **+ Watch**. Rows are stored in `%APPDATA%\ShroudStock\config.toml`, which you can also edit by hand.
Each `[[watch]]` is one row:

```toml
[[watch]]
group = "Ammo"
label = "Arrows (any stackable)"
match = ["*Arrow*"]        # glob on in-game names; or items = ["Steel Arrow"]
exclude = ["Eternal *"]
min = 500                  # total wanted, carried + chests
carry = 300                # optional: how many you want on you
```

Row colours: **red / Craft N** = not enough anywhere, **amber / Grab N** = enough exists but it's in a chest,
**green** = stocked. `shroudstock-cli items arrow` lists everything you own matching "arrow", handy for names.

## Gathered and Farming tabs

Every gathered material (ore, coal, feathers, logs...) and every farmable crop or animal product, as icons.
An icon turns red when some recipe can't be made with what you have: ShroudStock works each recipe back
to raw materials (using bars, twigs, spice and other intermediates you already have first), and anything
short for one batch is flagged. Only recipes you've crafted yourself count: the character save's
`player_knowledge` table marks those (station outputs like bars are reached through the recipe tree). Click an icon to see which recipes it's holding up; on Farming you also see
your seedlings, or what the Seedbed needs to make more. Recipe data lives in `backend/shroudstock/recipes.py`.

## Chest respawn timers

The **Chests** tab counts down until a looted world chest can be farmed again. Press **Ctrl+Alt+C**
anywhere (also in game) right after looting a chest, or click **+ Just opened a chest**. The newest
timer is on top; click a name to rename it, pick another respawn time per chest, and press
**Looted again** to restart it. The app chimes when a timer runs out. Default respawn time is 30
minutes (chests only respawn while you are away from that area). The saves don't record which
world chests were looted, so timers are started by hand. Timers live in `timers.json` next to the
config; `shroudstock chests [--start LABEL] [--format json]` lists or starts them from scripts.

## Playing with a partner (same home network)

1. Host (the PC with the world save): Settings → *Host*, Save. Note the address and share key shown.
2. Partner: Settings → *Partner*, paste the address and key, Save.

The installer adds a Windows Firewall rule (private networks only) for port 47120. Other PCs can only reach
the share endpoint, and only with the key.

## How it works

EDCA-style: a Python backend (FastAPI + watchdog file watching + long-poll live updates) with a React UI,
shown in a native window (Edge WebView2 via pywebview), packaged with PyInstaller and Inno Setup.

- `backend/shroudstock/ksd.py`: reader for the 1.0 `SV2C` save container (section table, zstd, XXH3 checks).
- `backend/shroudstock/inventory.py`: item records in the character file and world chests.
- `backend/shroudstock/stock.py`: watch list evaluation.
- `backend/shroudstock/tracker.py`: file watching, host/partner sync.
- `frontend/`: the UI. `packaging/`: exe and installer build. Every merge to `main` builds a release.

Saves are looked for in Steam's `userdata\<id>\1203620\remote` (Steam Cloud) and
`Saved Games\keen games\Enshrouded\default`. The world defaults to `world0.ksd` and the character to the most recently played one; pick
others under Settings → What to track.

## Development

```powershell
cd frontend; npm ci; npm run build      # builds into backend/shroudstock/web
cd ..\backend; pip install -e .[app,dev]
python -m shroudstock                    # app window
python -m shroudstock serve --browser    # backend + browser, for UI work (npm run dev also proxies /api)
pytest                                   # SHROUDSTOCK_SAVES=<folder with sample saves> for parser tests
packaging\build.ps1                      # full local installer build
```

## Credits

Item names and save-format notes: [kbsns/Enshrouded-server-save-edit-tools](https://github.com/kbsns/Enshrouded-server-save-edit-tools) (MIT).
See `THIRD_PARTY.md`.
