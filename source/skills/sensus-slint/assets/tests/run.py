#!/usr/bin/env python3
"""Uses the built package in the simulator, several scenes at a time.

  run.py package-folder/ output-folder/

Every `look` in a scene is also checked for mistakes in the screen (sim/ihu_look.py has the steps and the checks).
This shows that the program works against stand-ins for Qt and the HMI. It does not show that a car accepts it."""
import re
import shutil
import struct
import sys
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

APP, out = Path(__file__).resolve().parents[1], Path(sys.argv[2])
sys.path.insert(0, str(APP.parents[1] / 'sim'))
import ihu_look  # noqa: E402
import ihu_loop  # noqa: E402
import ihu_trouble  # noqa: E402

DATA = 'root/HDD3/Qt/@ID@/data'


def saved(text, number=1):
    """a file as unit::save writes it"""
    b = text.encode()
    return b'IHU1' + struct.pack('<III', number, len(b), zlib.crc32(struct.pack('<II', number, len(b)) + b)) + b


def kept(d, name):
    """what unit::load would find in the scene's folder after the run"""
    files = [f.read_bytes() for f in (d / DATA).glob(name + '.[ab]')]
    return max(files, key=lambda b: struct.unpack('<I', b[4:8]))[16:].decode() if files else None


# ---- the app's own scenes: add one for each thing the app does ----
# name -> steps; then optionally: files before the start, what must be saved after it (None: nothing), arguments for the simulator such as ('--date', '2027-01-31')
SCENES = {
    'tile': (['tile', 'look', 'tap Open', 'expect A name'],),
    'taps': (['full', 'tap Tap', 'tap Tap', 'expect 2', 'look', 'tile', 'expect 2'], {}, {'taps': '2'}),
    'name': (['full', 'tap A name', 'type Åsa 2', 'look', 'tap Done', 'look done'], {}, {'name': 'Åsa 2'}),
    'settings': (['full', 'tap Settings', 'look', 'tap Light', 'look light', 'tap Night', 'tap Orange', 'look night'], {}, {'look': '2 1 0'}),
    'again': (['full', 'expect 41', 'expect Eva', 'look'], {'taps.a': saved('41'), 'name.a': saved('Eva'), 'look.a': saved('1 2 0')}),
    'no-disk': (['full', 'tap Tap', 'wait 1', 'expect 1', 'tap Settings', 'tap Light', 'look'], {}, {'taps': None}, ('--fail', 'disk')),
    # files of an older version, or damaged ones, must not keep the app from starting
    'junk': (['full', 'expect 0', 'look'], {'taps.a': saved('many'), 'name.a': b'IHU1' + b'\xff' * 30, 'look.a': saved('9 9 9')}),
}


# ---- what holds for every app; no need to change it ----
def scene(name, args=(), want=()):
    steps, files, after, args = (SCENES[name] + ({}, {}, ())[len(SCENES[name]) - 1:]) if name in SCENES else (UNIT[name][0], {}, {}, args)
    d = out / name
    (d / DATA).mkdir(parents=True)
    (d / 'root/UH1').mkdir()                                       # a USB stick
    for f, b in {'view.log': 'the run before'.encode('utf-16-le'), **files}.items(): (d / DATA / f).write_bytes(b)
    log, code = ihu_look.run(APP, steps, d, args=args)
    (d / 'log.txt').write_text(log)
    bad = [ln for ln in log.splitlines() if re.search('PROBLEM|ERROR|NOT |panick|Traceback', ln)] + [f'exit code {code}'] * bool(code)
    bad += [f'no {t!r} in the log' for t in want if t not in log]
    bad += [f'{f.stem}: {m}' for f in sorted(d.glob('*.json')) for m in ihu_look.mistakes(f, APP)]
    bad += [f'saved {k} is {kept(d, k)!r}, not {v!r}' for k, v in after.items() if kept(d, k) != v]
    bad += [f'{f} is not on the USB stick' for f in ('@LOG@.log', '@LOG@-before.log') if 'disk' not in args and not (d / 'root/UH1' / f).exists()]
    if name == 'idle' and (fps := [1000 * int(m[1]) / int(m[2]) for m in re.finditer(r'(\d+) frames in (\d+) ms', log)][1:]) and max(fps) > 5:
        bad.append(f'nothing changes on the tile, yet it draws {max(fps):.0f} times a second')
    return bad


# name -> steps, arguments for the simulator, texts that must be in the log
UNIT = {
    'idle': (['tile', 'wait 10.5'], (), ()),
    'a15': (['tile', 'wait 1', 'full', 'hide'], ('--cpu', 'a15'), ('hidden',)),                       # the processor of the IHU 3.2
    'no-hmi': (['wait 2'], ('--without', 'iviextension.dll'), ('IVIExtension.dll: error', 'state 4', 'first frame')),
}

shutil.rmtree(out, ignore_errors=True)
with ThreadPoolExecutor(5) as pool:
    loop = pool.submit(ihu_loop.check, APP / 'build/pkg', out / 'loop')      # starts that fail right after the unit's own
    results = dict(zip((*SCENES, *UNIT), pool.map(lambda n: scene(n, *UNIT.get(n, ((),))[1:]), (*SCENES, *UNIT))))
    results['loop'] = loop.result()
    results['trouble'] = ihu_trouble.check(APP / 'build/pkg', out / 'trouble')        # no memory, no disk and the like
for name, bad in results.items():
    print('PASS' if not bad else 'FAIL', name, *bad, sep='  ')
sys.exit(int(any(results.values())))
