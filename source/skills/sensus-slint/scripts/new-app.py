#!/usr/bin/env python3
"""Makes apps/<folder>, a small Rust + Slint tile app that builds and passes its tests.

  new-app.py "Fuel Log" --id 0xB7 --author NAME [--folder fuel-log] [--summary "What it does"]
  new-app.py --update fuel-log      brings the shared files of an app there up to date: ui/kit, shell.rs, unit.rs, host, Makefile, build files
  new-app.py --update fuel-log --add net     the internet and the position as well: host/net, src/net.rs, src/http.rs; `car`: host/car, src/car.rs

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
ap.add_argument('name', nargs='?')
ap.add_argument('--id', type=lambda s: int(s, 0))
ap.add_argument('--author', help='as people see it in the store')
ap.add_argument('--folder')
ap.add_argument('--summary', default='')
ap.add_argument('--update', metavar='FOLDER')
ap.add_argument('--add', action='append', default=[], choices=('net', 'car'))
o = ap.parse_args()

if o.add and not o.update: sys.exit('--add goes with --update')
if o.update:
    app = ROOT / 'apps' / Path(o.update).name
    if app == FROM or not (app / 'src/shell.rs').exists(): sys.exit(f'{app} was not made by this script')
    conf = lambda k: re.search(rf'^{k}\s*=\s*(.*?)\s*(;.*)?$', (app / 'app.conf').read_text(), re.M)[1]
    o.name, o.id, folder = conf('ApplicationName'), int(conf('PackageID'), 0), app.name
    if o.id == 0xB5: sys.exit(f'{app} was not made by this script: it has the PackageID of the showcase')
else:
    if not (o.name and o.id and o.author): sys.exit('needed: a name, --id and --author')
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
if o.update:                                                 # its names as they are: the app or its folder may have a new one
    exe = conf('ViewProcess').removesuffix('.exe')
    log = re.search(r'%s\\\\(\w+)\.log"', (app / 'host/host.cpp').read_text(encoding='utf-8').replace('\\\\%s', '%s'))[1]
swap = [('slint-showcase', folder), ('Slint Showcase', o.name), ('SlintShowcase', log), ('0x000000B5', pid), ('showcase', exe),
        ('@NAME@', o.name), ('@ID@', pid), ('@EXE@', exe), ('@LOG@', log)]


def put(src, to):
    s = src.read_text(encoding='utf-8')
    for a, b in swap: s = s.replace(a, b)
    to.parent.mkdir(parents=True, exist_ok=True)
    to.write_text(s, encoding='utf-8')
    shutil.copymode(src, to)


OWN = ('Cargo.toml', 'Cargo.lock', 'licences.py', 'LICENSE', '.gitignore')          # an app may have changed these
for f in ('Makefile', 'build.rs', 'armv7-ihu-ce7.json', 'rust-toolchain.toml', 'rustflags.py', '.cargo/config.toml', 'app/qml/main.qml', 'src/unit.rs', 'src/shell.rs', *(() if o.update else OWN)):
    if f == 'LICENSE': shutil.copy(FROM / f, app / f)
    else: put(FROM / f, app / f)
for f in (f for f in (FROM / 'host').iterdir() if f.is_file()): put(f, app / 'host' / f.name)
own = []
for part, mine in (('net', ('net.rs', 'http.rs')), ('car', ('car.rs',))):
    if not (app / 'host' / part).exists() and part not in o.add: continue
    for f in (FROM / 'host' / part).rglob('*'):
        if f.is_file(): put(f, app / f.relative_to(FROM))
    for f in mine:                                           # the app's own from the day it was copied
        if not (app / 'src' / f).exists(): put(FROM / 'src' / f, app / 'src' / f)
        else: own.append(f'src/{f}')
shutil.rmtree(app / 'ui/kit', ignore_errors=True)
shutil.copytree(FROM / 'ui/kit', app / 'ui/kit')
make = (app / 'Makefile').read_text()       # the pictures of the showcase's pages stay there
make = make.replace('# make shots    build/shots: a picture of every page\n', '').replace(' test shots ', ' test ')
(app / 'Makefile').write_text(re.sub(r'# pictures for the README.*\nshots:.*\n\t.*\n', '', make))
if o.update:
    print(f'updated the shared files of {app.relative_to(ROOT)}; next: make -C apps/{folder} test')
    if own: print(f'left as they are, because they are the app\'s own: {", ".join(own)}. Compare them with those of apps/slint-showcase for fixes')
    sys.exit()
shutil.copytree(FROM / 'ui/fonts', app / 'ui/fonts')
for f in (SKILL / 'assets').rglob('*'):
    if f.is_file() and '__pycache__' not in f.parts: put(f, app / f.relative_to(SKILL / 'assets'))

toml = (app / 'Cargo.toml').read_text()
(app / 'Cargo.toml').write_text(re.sub(r'(?m)^version = .*', 'version = "0.1.0-beta"', toml, count=1))
lock = (app / 'Cargo.lock').read_text()
(app / 'Cargo.lock').write_text(re.sub(rf'(name = "{re.escape(re.search(r"(?m)^name = .([^\"]+)", toml)[1])}"\nversion = )"[^"]+"', r'\1"0.1.0-beta"', lock))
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
print(f'next: make -C apps/{folder} test, and make -C apps/{folder} look')
