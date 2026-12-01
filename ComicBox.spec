# PyInstaller spec for the ComicBox Windows application.
a = Analysis(
    ['run.py'],
    pathex=[],
    binaries=[],
    datas=[('assets/comicbox.png', 'assets'), ('assets/comicbox.ico', 'assets'), ('assets/toolbar', 'assets/toolbar'), ('assets/sidebar', 'assets/sidebar')],
    hiddenimports=["PySide6.QtNetwork"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, a.binaries, a.datas, [],
    name='ComicBox',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon='assets/comicbox.ico',
)
