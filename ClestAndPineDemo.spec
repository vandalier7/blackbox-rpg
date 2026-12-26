# -*- mode: python ; coding: utf-8 -*-
# demo.py (the game in its own window) as an exe. _build_demo_exe.bat runs this.
# main.py (the terminal game) has its own: ClestAndPine.spec.
import os

from PyInstaller.utils.hooks import collect_submodules

# These are loaded by name while the game runs, so PyInstaller can't find them all
hiddenimports = ['enchanting']
for package in ('testcontent', 'window', 'tui', 'items', 'enemies', 'quests', 'effects'):
    hiddenimports += collect_submodules(package, filter=lambda name: '.test_' not in name)

# Whole folders: new pictures and sounds are picked up by themselves
datas = [(folder, folder) for folder in ('images', 'music', 'ambience', 'sounds')]
# what the item editor saved, if it was ever used
if os.path.exists('items/item_edits.json'):
    datas.append(('items/item_edits.json', 'items'))
# and the quest editor
if os.path.exists('quests/quest_edits.json'):
    datas.append(('quests/quest_edits.json', 'quests'))
# quests that came with the game, made with it
datas.append(('quests/quest_adds.json', 'quests'))


a = Analysis(
    ['demo.py'],
    pathex=[],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=['tools/demo_exe_errors.py'],
    excludes=['numpy', 'tkinter'],      # pygame would bring numpy; the game doesn't use it
    noarchive=False,
    optimize=0,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name='ClestAndPineDemo',
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,                      # the game has its own window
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
    upx=False,
    upx_exclude=[],
    name='ClestAndPineDemo',
)
