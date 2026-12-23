# -*- mode: python ; coding: utf-8 -*-
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

datas = [
    ("styles.qss", "."),
] + collect_data_files("pint") + collect_data_files("matplotlib")

hiddenimports = [
    "ui.modes.calculate_mode",
    "ui.modes.complex_mode",
    "ui.modes.cs_mode",
    "ui.modes.circuits_mode",
    "ui.modes.matrix_mode",
    "ui.modes.vector_mode",
    "ui.modes.solver_mode",
    "ui.modes.stats_mode",
    "ui.modes.table_spreadsheet_mode",
    "ui.modes.graphing_mode",
    "ui.modes.units_constants_mode",
    "ui.modes.formulas_mode",
    "core.formulas",
    "matplotlib.backends.backend_qtagg",
    "matplotlib.backends.backend_agg",
] + collect_submodules("ui.modes") + collect_submodules("core") + collect_submodules("scipy.special")

a = Analysis(
    ["main.py"],
    pathex=["."],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tkinter", "PyQt5", "PyQt6", "PySide2"],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="PyClassWizPro",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
