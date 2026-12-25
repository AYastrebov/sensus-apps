#!/usr/bin/env python3
"""Makes apps/<folder>, a small Rust + Slint tile app that builds and passes its tests.

  new-app.py "Fuel Log" --id 0xB7 --author NAME [--folder fuel-log] [--summary "What it does"]

The host, build files and fonts are copied from apps/slint-showcase, the app itself comes from ../assets."""
import argparse
import re
import shutil
import subprocess
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
ROOT = SKILL.parents[1]
FROM = ROOT / 'apps/slint-showcase'
# other people's, as of 2026-12-25
TAKEN = {0x7A: 'sensus-sdk', 0x7B: 'sensus-sdk', 0x80: 'FileExport', 0x81: 'Sensus Capture', 0xC1: 'Homebrew',
         0xD0: 'Doom', 0xD1: 'OpenIHU Diagnostics', 0xD2: 'SensusAuto', 0xD3: 'Weather'}

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('name')
ap.add_argument('--id', type=lambda s: int(s, 0), required=True)
ap.add_argument('--author', required=True, help='as people see it in the store')
ap.add_argument('--folder')
ap.add_argument('--summary', default='')
o = ap.parse_args()

for conf in ROOT.glob('apps/*/app.conf'):
    m = re.search(r'^PackageID\s*=\s*(\w+)', conf.read_text(), re.M)
    if m: TAKEN[int(m[1], 0)] = conf.parent.name
if not re.fullmatch(r'[A-Za-z][A-Za-z0-9 ]{1,30}', o.name): sys.exit('the name: letters, digits and spaces, 2 to 31 of them')
if not 0x50 <= o.id <= 0xFF: sys.exit('the ID must be from 0x50 to 0xFF')
if o.id in TAKEN: sys.exit(f'{o.id:#x} is taken by {TAKEN[o.id]}')
folder = o.folder or o.name.lower().replace(' ', '-')
if not re.fullmatch(r'[a-z][a-z0-9-]*', folder): sys.exit('the folder: small letters, digits and -')
app = ROOT / 'apps' / folder
if app.exists(): sys.exit(f'{app} exists')

exe, log, pid = folder.replace('-', ''), o.name.title().replace(' ', ''), f'0x{o.id:08X}'
swap = [('slint-showcase', folder), ('Slint Showcase', o.name), ('SlintShowcase', log), ('0x000000B5', pid), ('showcase', exe),
        ('@NAME@', o.name), ('@ID@', pid), ('@EXE@', exe), ('@LOG@', log)]


def put(src, to):
    s = src.read_text(encoding='utf-8')
    for a, b in swap: s = s.replace(a, b)
    to.parent.mkdir(parents=True, exist_ok=True)
    to.write_text(s, encoding='utf-8')
    shutil.copymode(src, to)


for f in ('Makefile', 'Cargo.toml', 'Cargo.lock', 'build.rs', 'armv7-ihu-ce7.json', 'rust-toolchain.toml', 'rustflags.py', 'licences.py',
          'LICENSE', '.gitignore', '.cargo/config.toml', 'app/qml/main.qml'):
    if f == 'LICENSE': shutil.copy(FROM / f, app / f)
    else: put(FROM / f, app / f)
for f in (f for f in (FROM / 'host').iterdir() if f.is_file()): put(f, app / 'host' / f.name)
shutil.copytree(FROM / 'ui/fonts', app / 'ui/fonts')
for f in ('src/unit.rs', 'ui/keyboard.slint', 'ui/icons/backspace.svg', 'ui/icons/shift.svg'): put(FROM / f, app / f)
for f in (SKILL / 'assets').rglob('*'):
    if f.is_file(): put(f, app / f.relative_to(SKILL / 'assets'))

make = (app / 'Makefile').read_text()       # the pictures of the showcase's pages stay there
make = make.replace('# make shots    build/shots: a picture of every page\n', '').replace(' test shots ', ' test ')
(app / 'Makefile').write_text(re.sub(r'# pictures for the README.*\nshots:.*\n\t.*\n', '', make))
toml = (app / 'Cargo.toml').read_text()
toml = re.sub(r'(?m)^version = .*', 'version = "0.1.0-beta"', toml, count=1)
(app / 'Cargo.toml').write_text(re.sub(r'(?m)^i-slint-core = .*\n', '', toml))
(app / 'app.conf').write_text(f'''; settings for tools/ihu-manifest.py
PackageID       = {pid}     ; the app's identity and its folder on the unit: never change it
PartNumber      = 99{o.id:06d}AA
ApplicationName = {o.name}
Category        = 3
ViewProcess     = {exe}.exe
Version         = 1              ; what units compare: raise it with every release
VersionName     = 0.1.0-beta     ; what people see; keep it like version in Cargo.toml
MemoryKB        = 20480
AudioPriority   = 1
Author          = {o.author}
Summary         = Beta. {o.summary or o.name}
IHU             = 3.2            ; versions with evidence only
''')
(app / 'README.md').write_text(f'''# {o.name}

{o.summary or "What it does."}

An app for the Volvo Sensus centre display (IHU), in Rust with [Slint](https://slint.dev). **It has run in a PC simulator only.**

`make` builds the package, `make run` shows it in the simulator, `make test` runs its tests, `make dist` makes the zips.

[GPL 3.0](LICENSE), because Slint is used under it; files marked `SPDX-License-Identifier: MIT` also under the MIT licence. Everything else
in the program: [THIRD-PARTY.md](THIRD-PARTY.md). Not affiliated with Volvo or SixtyFPS.
''')
(app / 'icons').mkdir()
(app / 'icons/icon.svg').write_text(f'''<svg xmlns="http://www.w3.org/2000/svg" width="176" height="176" viewBox="0 0 176 176">
<rect width="176" height="176" rx="36" fill="#3a3644"/><circle cx="88" cy="88" r="44" fill="none" stroke="#d0bcff" stroke-width="16"/></svg>
''')
subprocess.run([sys.executable, str(SKILL / 'scripts/icons.py'), str(app / 'icons/icon.svg'), str(app / 'icons')], check=True)
left = [f'{f.relative_to(app)}' for f in app.rglob('*') if f.is_file() and f.suffix not in ('.ttf', '.png') and re.search(r'(?i)showcase|@(NAME|ID|EXE|LOG)@', f.read_text(errors='ignore'))]
print(f'made {app.relative_to(ROOT)}: {o.name}, {pid}' + (f'\nstill names the template: {left}' if left else ''))
print(f'next: make -C apps/{folder} test')
