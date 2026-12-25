#!/usr/bin/env python3
"""Tests the tools that make packages and new apps: a few seconds, no build. Works on a copy and leaves nothing in apps/.

  tools/test.py"""
import json
import re
import shutil
import subprocess
import struct
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
GOOD = dict(PackageID='0xBF', PartNumber='99000191AA', ApplicationName='Fuel Log', ViewProcess='fuel.exe', Version='7', VersionName='0.1.0-beta', Author='Someone', Summary='Beta. Fünf', IHU='3.1 3.2')
bad, tmp = {}, Path(tempfile.mkdtemp())


def check(name, ok, why=''):
    print('PASS' if ok else 'FAIL', name, *([str(why)[-600:]] * (not ok)), sep='  ')
    if not ok: bad[name] = why


def tool(*a):
    p = subprocess.run([sys.executable, *map(str, a)], capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


def package(name, conf={}, files={}, without=()):
    """-> folder, exit code, output of ihu-manifest.py"""
    d = tmp / name
    (d / 'qml').mkdir(parents=True)
    for f, b in {'fuel.exe': b'MZ', 'app_pane.png': b'p', 'icon.png': b'p', 'mini.png': b'p', 'tile.png': b'p', 'qml/main.qml': b'q', **files}.items():
        if f not in without: (d / f).write_bytes(b)
    (tmp / f'{name}.conf').write_text('; a remark\n' + ''.join(f'{k} = {v}   ; why\n' for k, v in {**GOOD, **conf}.items()), encoding='utf-8')
    return d, *tool(ROOT / 'tools/ihu-manifest.py', tmp / f'{name}.conf', d)


def manifests():
    d, code, said = package('good')
    raw = (d / 'ManifestFile.ini').read_bytes() if code == 0 else b''
    check('manifest: a good one', code == 0, said)
    t = raw.decode('utf-16') if raw else ''
    want = ['PackageID = 0x000000BF', 'PartNumber = "99000191AA"', 'ViewProcessName = "fuel.exe"', 'ApplicationVersion = 7', 'AppStatus = "Debug"', 'AppIcon = "tile.png"', 'BuildVersion = "v0.1.0-beta"']
    check('manifest: the start rules', raw[:2] == b'\xff\xfe' and '\r' not in t and 'service' not in t.lower() and all(w + '\n' in t for w in want), t[:900])
    store = json.loads((d / 'store.json').read_text(encoding='utf-8'))
    check('manifest: the store entry', store == {'version': '0.1.0-beta', 'summary': 'Beta. Fünf', 'author': 'Someone', 'ihu': ['3.1', '3.2']}, store)
    for name, said, args in [
        ('a service', 'no services', dict(conf={'ServiceProcessName1': 'fuel.exe'})), ('a service in small letters', 'no services', dict(conf={'serviceprocessname': 'fuel.exe'})),
        ('an unknown key', 'not known: Verson', dict(conf={'Verson': '8'})), ('an ID too low', 'outside', dict(conf={'PackageID': '0x4F'})), ('an ID too high', 'outside', dict(conf={'PackageID': '0x100'})),
        ('a bad part number', 'PartNumber', dict(conf={'PartNumber': '99000191A'})), ('no icon', 'mini.png is not in', dict(without=('mini.png',))), ('no program', 'fuel.exe is not in', dict(without=('fuel.exe',))),
        ('a second program', 'helper.bin: a package holds one', dict(files={'qml/helper.bin': b'MZ\x90'}))]:
        d, code, out = package(name.replace(' ', '-'), **args)
        check(f'manifest refuses {name}', code and said in out and not (d / 'ManifestFile.ini').exists(), out)


def a9():
    """ihu-a9-check.py on programs of a few instructions"""
    def exe(*halfwords):
        code = struct.pack(f'<{len(halfwords)}H', *halfwords)
        head = bytearray(b'MZ' + bytes(58) + struct.pack('<I', 64) + b'PE\0\0' + struct.pack('<HHIIIHH', 0x1C4, 1, 0, 0, 0, 224, 0) + bytes(224))
        struct.pack_into('<I', head, 64 + 52, 0x10000)
        f = tmp / 'a9.exe'
        f.write_bytes(head + b'.text\0\0\0' + struct.pack('<4I', len(code), 0x1000, len(code), len(head) + 40) + bytes(12) + struct.pack('<I', 0x60000020) + code)
        return tool(ROOT / 'tools/ihu-a9-check.py', f)
    POOL = (0x4801, 0x4770, 0xBF00, 0xBF00, 0x1234, 0x5678)      # ldr r0, [pc, #4]; bx lr; two nops; a constant
    for name, words in {'sdiv behind a constant': (*POOL, 0xFB90, 0xF0F1), 'sdivne': (0xBF18, 0xFB90, 0xF0F1), 'udiv': (0xFBB0, 0xF0F1), 'vfma': (0xEEA0, 0x0A81), 'vfmaeq': (0xBF08, 0xEEA0, 0x0A81), 'vfnms': (0xEE90, 0x0A81)}.items():
        code, out = exe(*words)
        check(f'a9 check refuses {name}', code and 'lacks' in out, out)
    code, out = exe(*POOL, 0xF000, 0xFB9A, 0xF7FF, 0xFFFE)       # two calls, one after the other
    check('a9 check: a good one', code == 0 and 'OK' in out, out)
    code, out = tool(ROOT / 'tools/ihu-a9-check.py', tmp / 'nothing.exe')
    check('a9 check refuses a file that is not there', code and 'nothing.exe' in out, out)
    # a program that failed a check must be gone, or the next make takes it for good
    for m in ROOT.glob('apps/*/Makefile'):
        s = m.read_text()
        if 'ihu-check.py' in s and m.parent.name not in ('stopwatch', 'stopwatch-qml', 'slint-spike'): check(f'{m.parent.name}: a refused program is deleted', '.DELETE_ON_ERROR:' in s and 'ihu-a9-check.py' in s)


def usb():
    if not (ROOT / 'reference/vbf-usb-pack').exists() or not (ROOT / 'tools/ihu-usb-pack.py').exists(): return print('SKIP  usb: the packer is not here')
    pack = lambda d, *a: tool(ROOT / 'tools/ihu-usb-pack.py', d, tmp / 'out.vbf', '--version', 'AB', *a)
    d = package('usb')[0]
    code, out = pack(d)
    check('usb: a good one', code == 0 and re.search(r'HDD3\\Qt\\0x000000BF\\app\\qml\\main.qml', out) and b'AB' in (tmp / 'out.vbf').read_bytes()[:600], out)
    m = d / 'ManifestFile.ini'
    raw = m.read_bytes()
    (tmp / 'out.vbf').unlink()
    for name, said, change in [('a service', 'names a service', lambda: m.write_bytes(raw + 'ServiceProcessName1 = "x.exe"\n'.encode('utf-16-le'))),
                               ('a manifest in UTF-8', 'must be UTF-16LE', lambda: m.write_bytes(raw.decode('utf-16').encode())),
                               ('a name the unit may not take', 'unsupported characters', lambda: (d / 'a b.png').write_bytes(b'x')), ('no program', 'is not in', lambda: (d / 'fuel.exe').unlink())]:
        change()
        code, out = pack(d)
        check(f'usb refuses {name}', code and said in out and not (tmp / 'out.vbf').exists(), out)
        m.write_bytes(raw); (d / 'a b.png').unlink(missing_ok=True)


def new_app():
    root = tmp / 'root'
    leave = shutil.ignore_patterns('build', 'target', 'dist', '__pycache__')
    shutil.copytree(ROOT / 'skills/sensus-slint', root / 'skills/sensus-slint', ignore=leave)
    shutil.copytree(ROOT / 'apps/slint-showcase', root / 'apps/slint-showcase', ignore=leave)
    make = lambda *a: tool(root / 'skills/sensus-slint/scripts/new-app.py', *a)
    apps = lambda: sorted(p.name for p in (root / 'apps').iterdir())
    for name, said, args in [('no author', 'needed', ('Fuel Log', '--id', '0xBF')), ("another app's ID", 'taken by Homebrew', ('Fuel Log', '--id', '0xC1', '--author', 'A')),
                             ("this workspace's ID", 'taken by slint-showcase', ('Fuel Log', '--id', '0xB5', '--author', 'A')), ('an ID out of range', '0x50 to 0xFF', ('Fuel Log', '--id', '0x4F', '--author', 'A')),
                             ('a name with signs', 'the name', ('Fuel/Log', '--id', '0xBF', '--author', 'A')), ('a folder with signs', 'the folder', ('Fuel', '--id', '0xBF', '--author', 'A', '--folder', '../x')),
                             ('to update the showcase', 'was not made by', ('--update', 'slint-showcase')), ('to update what is not there', 'was not made by', ('--update', 'nothing'))]:
        code, out = make(*args)
        check(f'new-app refuses {name}', code and said in out and apps() == ['slint-showcase'], out)
    code, out = make('Fuel Log', '--id', '0xBF', '--author', 'Someone', '--summary', 'Counts litres')
    check('new-app: makes one', code == 0 and 'still names' not in out, out)
    if code: return
    app, read = root / 'apps/fuel-log', lambda f: (root / 'apps/fuel-log' / f).read_text(encoding='utf-8')
    check('new-app: its names', all(t in read(f) for f, t in [('app.conf', 'ViewProcess     = fuellog.exe'), ('app.conf', '0x000000BF'), ('app.conf', 'Someone'), ('host/host.cpp', 'FuelLog.log'), ('tests/run.py', '0x000000BF')]), read('app.conf'))
    for f in ('app_pane', 'icon', 'mini', 'tile'):
        size = subprocess.run(['magick', str(app / f'icons/{f}.png'), '-format', '%w %h %@', 'info:'], capture_output=True, text=True).stdout
        w, h, iw, ih = map(int, re.match(r'(\d+) (\d+) (\d+)x(\d+)', size).groups())
        want = {'app_pane': (84, 62), 'icon': (84, 62), 'mini': (80, 60), 'tile': (176, 126)}[f]
        check(f'icons: {f} has its margin', (w, h) == (want[0],) * 2 and max(iw, ih) == want[1], size)
    code, out = make('Fuel Log', '--id', '0xBE', '--author', 'A')
    check('new-app refuses a folder that is there', code and 'exists' in out, out)
    shared, own = ('src/shell.rs', 'src/unit.rs', 'host/guard.h', 'host/host.cpp', 'ui/kit/kit.slint', 'Makefile', 'app/qml/main.qml'), ('src/lib.rs', 'ui/main.slint', 'app.conf', 'tests/run.py', 'Cargo.toml', 'README.md', 'icons/icon.svg')
    before = {f: read(f) for f in shared + own}
    for f in before: (app / f).write_text(before[f] + '\n// changed\n')
    (app / 'ui/kit/old.slint').write_text('// no longer in the kit')
    (app / 'app.conf').write_text(before['app.conf'] + '; changed\n')
    mine = {f: read(f) for f in own}
    code, out = make('--update', 'fuel-log')
    check('new-app --update: the shared files are the new ones', code == 0 and all(read(f) == before[f] for f in shared) and not (app / 'ui/kit/old.slint').exists(), [out, *(f for f in shared if read(f) != before[f])])
    lock = re.search(r'name = "fuellog"\nversion = "([^"]+)"|name = "fuel-log"\nversion = "([^"]+)"', before.get('Cargo.lock') or read('Cargo.lock'))
    check('new-app: Cargo.lock has its version', lock and '0.1.0-beta' in lock.groups(), lock)
    check("new-app --update: the app's own files stay", all(read(f) == mine[f] for f in own), [f for f in own if read(f) != mine[f]])

    code, out = make('--update', 'fuel-log', '--add', 'net')
    net = 'host/net/net.c'
    check('new-app --add net: with its own names', code == 0 and 'PACKAGE = 0x000000BF' in read(net) and 'Fuel Log' in read(net) and 'howcase' not in read(net) and (app / 'src/net.rs').exists() and (app / 'src/http.rs').exists(), out)
    was = read(net)
    for f in (net, 'src/net.rs'): (app / f).write_text(read(f) + '// changed')
    code, out = make('--update', 'fuel-log')
    check('new-app --update: host/net too, but not src/net.rs, and it says so', code == 0 and read(net) == was and read('src/net.rs').endswith('// changed') and 'src/net.rs' in out, out)
    (app / 'app.conf').write_text(read('app.conf').replace('= Fuel Log', '= Fuel Book'))
    app.rename(root / 'apps/other')
    code, out = make('--update', 'other')
    now = lambda f: (root / 'apps/other' / f).read_text(encoding='utf-8')
    check('new-app --update: program and log keep their names in an app that got new ones', code == 0 and 'FuelLog.log' in now('host/host.cpp') and 'fuellog.lib' in now('Makefile'), out)
    shutil.copytree(root / 'apps/slint-showcase', root / 'apps/lab')
    code, out = make('--update', 'lab')
    check('new-app refuses to update a copy of the showcase', code and 'was not made by' in out, out)


try: manifests(); a9(); usb(); new_app()
finally: shutil.rmtree(tmp, ignore_errors=True)
sys.exit(bool(bad))
