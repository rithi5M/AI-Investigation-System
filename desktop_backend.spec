# PyInstaller build configuration
from PyInstaller.utils.hooks import collect_submodules, collect_data_files

hiddenimports = []
for package in ["sqlalchemy", "psycopg", "argon2", "pydantic_settings", "fastapi", "uvicorn"]:
    hiddenimports += collect_submodules(package)

datas = []
for package in ["argon2"]:
    datas += collect_data_files(package)

a = Analysis(
    ["desktop_backend.py"],
    pathex=["."],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["pytest", "httpx"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="AIInvestigationBackend",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name="AIInvestigationBackend",
)
