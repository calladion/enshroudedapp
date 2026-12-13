# PyInstaller spec: one folder with two exes sharing the same files.
#   ShroudStock.exe      the desktop app (no console)
#   shroudstock-cli.exe  the command line, for scripts and monitoring
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

a = Analysis(
    ["launch.py"],
    pathex=["../backend"],
    datas=collect_data_files("shroudstock") + collect_data_files("webview"),
    hiddenimports=collect_submodules("uvicorn") + collect_submodules("webview") + ["clr"],
)
pyz = PYZ(a.pure)
app = EXE(pyz, a.scripts, [], exclude_binaries=True, name="ShroudStock", console=False,
          icon="../backend/shroudstock/icon/shroudstock.ico")
cli = EXE(pyz, a.scripts, [], exclude_binaries=True, name="shroudstock-cli", console=True,
          icon="../backend/shroudstock/icon/shroudstock.ico")
COLLECT(app, cli, a.binaries, a.datas, name="ShroudStock")
