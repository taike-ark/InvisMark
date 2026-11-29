# -*- mode: python ; coding: utf-8 -*-
"""InvisMark 桌面 GUI（Tkinter，本地离线，无控制台窗口）。

在**仓库根目录**执行::

    python -m PyInstaller --noconfirm --clean --distpath dist/app --workpath dist/_work packaging/InvisMark.spec
"""
import os

from PyInstaller.utils.hooks import collect_submodules

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
hiddenimports = collect_submodules("invismark")

a = Analysis(
    [os.path.join(SPECPATH, "entry_gui.py")],
    pathex=[ROOT],
    binaries=[],
    datas=[],
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="InvisMark",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name="InvisMark",
)
