# -*- mode: python ; coding: utf-8 -*-
"""
PyInstaller spec for ULTRAPOS.

Build command:
    pyinstaller ultrapos.spec

Output: dist/ULTRAPOS/ULTRAPOS  (or dist/ULTRAPOS/ULTRAPOS.exe on Windows)
"""

block_cipher = None

a = Analysis(
    ['main.py'],
    pathex=['.'],
    binaries=[],
    datas=[
        # Include any image/icon assets if they exist on disk
        # ('assets/', 'assets/'),
    ],
    hiddenimports=[
        # PyQt6 plugins sometimes need explicit listing
        'PyQt6.QtPrintSupport',
        'PyQt6.sip',
        # reportlab (optional — barcode screen)
        'reportlab',
        'reportlab.graphics.barcode',
        'reportlab.graphics.barcode.code128',
        # pandas (optional — Excel export)
        'pandas',
        'openpyxl',
        # ultrapos package
        'ultrapos',
        'ultrapos.config',
        'ultrapos.core.auth',
        'ultrapos.core.barcode_utils',
        'ultrapos.core.data_utils',
        'ultrapos.db.database',
        'ultrapos.db.migrations',
        'ultrapos.db.network',
        'ultrapos.dialogs.product_dialogs',
        'ultrapos.dialogs.sales_dialogs',
        'ultrapos.hardware.scale',
        'ultrapos.screens.ayar',
        'ultrapos.screens.barkod',
        'ultrapos.screens.customers',
        'ultrapos.screens.kasa',
        'ultrapos.screens.login',
        'ultrapos.screens.market_app',
        'ultrapos.screens.rapor',
        'ultrapos.screens.satis',
        'ultrapos.screens.urun',
        'ultrapos.ui.image_utils',
        'ultrapos.ui.messagebox',
        'ultrapos.ui.table_helpers',
    ],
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
    [],
    exclude_binaries=True,
    name='ULTRAPOS',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,       # no terminal window on Windows
    disable_windowed_traceback=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.zipfiles,
    a.datas,
    strip=False,
    upx=True,
    upx_exclude=[],
    name='ULTRAPOS',
)
