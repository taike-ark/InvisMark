# -*- mode: python ; coding: utf-8 -*-
"""InvisMark CLI（onedir；给桌面端做 onefile 后端时加 --onefile 亦可）。

在**仓库根目录**执行::

    python -m PyInstaller --noconfirm --clean --distpath dist/app --workpath dist/_work packaging/InvisMarkCLI.spec

Pillow 是必需依赖：没有它 JPEG/WebP/HEIC 输入会直接报 undecodable。
打包机器上先 `pip install numpy pillow pyinstaller`。
"""
import os

from PyInstaller.utils.hooks import collect_submodules

# SPECPATH 由 PyInstaller 注入（spec 文件所在目录），这样与当前工作目录无关
ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
hiddenimports = collect_submodules("invismark")

a = Analysis(
    [os.path.join(SPECPATH, "entry_cli.py")],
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
    name="InvisMarkCLI",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=True,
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
    name="InvisMarkCLI",
)
