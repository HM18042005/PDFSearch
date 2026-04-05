# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller spec file for PDF Search.

Build command (run from the repo root):
    pyinstaller pdf_search.spec

The resulting executable will be at:
    dist/PDFSearch.exe   (Windows)
    dist/PDFSearch       (macOS / Linux)
"""

block_cipher = None

a = Analysis(
    ["pdf_search.py"],
    pathex=[],
    binaries=[],
    datas=[],
    hiddenimports=["PyPDF2"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    win_no_prefer_redirects=False,
    win_private_assemblies=False,
    cipher=block_cipher,
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data, cipher=block_cipher)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.zipfiles,
    a.datas,
    [],
    name="PDFSearch",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    upx_exclude=[],
    runtime_tmpdir=None,
    console=False,          # windowless GUI application
    disable_windowed_traceback=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,              # replace with "icon.ico" if you add one
)
