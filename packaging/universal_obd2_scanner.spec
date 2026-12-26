# PyInstaller specification for Universal OBD2 Scanner (Linux / Windows / macOS)
# Build command:
#   pyinstaller packaging/universal_obd2_scanner.spec

from pathlib import Path

ROOT = Path(SPECPATH).parent

a = Analysis(
    [str(ROOT / "app.py")],
    pathex=[str(ROOT / "src")],
    binaries=[],
    datas=[
        (str(ROOT / "src" / "obdscanner" / "database" / "migrations"), "obdscanner/database/migrations"),
        (str(ROOT / "src" / "obdscanner" / "obd2" / "data"), "obdscanner/obd2/data"),
    ],
    hiddenimports=[
        "serial.tools.list_ports",
        "pyqtgraph",
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib", "scipy"],
    noarchive=False,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="UniversalOBD2Scanner",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="UniversalOBD2Scanner",
)

