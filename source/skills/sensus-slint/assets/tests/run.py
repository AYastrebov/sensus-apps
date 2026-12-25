#!/usr/bin/env python3
"""Runs the built package in sim/ihu-tile-sim.py, several scenes at a time.

  run.py package-folder/ output-folder/

This shows that the program works against stand-ins for Qt and the HMI. It does not show that a car accepts it."""
import re
import shutil
import struct
import subprocess
import sys
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

pkg, out = Path(sys.argv[1]), Path(sys.argv[2])
SIM = Path(__file__).resolve().parents[3] / 'sim/ihu-tile-sim.py'
FULL = '--state 0.3,4 '

# name -> (simulator arguments, texts that must be in its output, the saved count before the start)
SCENES = {
    'tile': ('--state 0.3,3 --shot 1.5,a.png --tap 2,380,755 --shot 3.5,b.png --state 4,3 --state 4.6,2 --exit-after 5.2',
             ['asking for full screen', 'state 4', 'hidden', "tile text '@NAME@'"], None),
    'tap': (FULL + '--shot 1.2,a.png --tap 1.6,655,165 --shot 2.6,b.png --exit-after 3', [], None),
    'kept': (FULL + '--shot 1.5,a.png --exit-after 2', [], b'IHU1' + struct.pack('<III', 1, 1, zlib.crc32(struct.pack('<II', 1, 1) + b'1')) + b'1'),
    'junk': (FULL + '--shot 1.5,a.png --exit-after 2', [], b'IHU1' + b'\xff' * 30),
    # five quick taps, and the tile is closed at once: all count, and the disk is used once
    'quick': (FULL + ' '.join(f'--tap {1.5 + i / 10},655,165' for i in range(5)) + ' --state 2.1,2 --exit-after 2.5', [], None),
    'type': (FULL + '--tap 1.2,380,380 --shot 2,a.png --tap 2.2,458,704 --tap 2.5,567,623 --tap 2.8,684,865 --shot 3.5,b.png --exit-after 4', [], None),
    'a15': ('--cpu a15 --tap 1.5,380,755 --exit-after 3', ['state 4'], None),
    'no-hmi': ('--without iviextension.dll --exit-after 2', ['IVIExtension.dll: error', 'state 4', 'first frame'], None),
    'idle': ('--state 0.3,3 --exit-after 11', [], None),
}


def scene(name):
    args, want, settings = SCENES[name]
    d = out / name
    data = d / 'root/HDD3/Qt/@ID@/data'
    data.mkdir(parents=True)
    (d / 'root/UH1').mkdir()
    (data / 'view.log').write_bytes('the run before'.encode('utf-16-le'))
    if settings is not None:
        (data / 'taps.a').write_bytes(settings)
    args = re.sub(r'(?<=,)(\w+\.png)', lambda m: str(d / m[1]), args)
    p = subprocess.run([str(SIM), str(pkg / '@EXE@.exe'), '--id', '@ID@', '--root', str(d / 'root'), *args.split()],
                       capture_output=True, text=True, timeout=60)
    log = p.stdout + p.stderr
    (d / 'log.txt').write_text(log)
    bad = [ln for ln in log.splitlines() if re.search('PROBLEM|ERROR|NOT |panick', ln)] + [f'exit code {p.returncode}'] * bool(p.returncode)
    bad += [f'no {t!r} in the log' for t in want if t not in log]
    bad += [f'no {s}' for s in re.findall(r'\w+\.png', SCENES[name][0]) if not (d / s).exists()]
    bad += [f'{f} is not on the USB stick' for f in ('@LOG@.log', '@LOG@-before.log') if not (d / 'root/UH1' / f).exists()]
    if name == 'quick':
        got = [f.read_bytes() for f in data.iterdir() if f.stem in ('taps', 'name')]
        if len(got) != 1 or got[0][16:] != b'5' or got[0][4] != 1: bad.append(f'five taps were saved as {got}')
    if name == 'type' and not any(f.read_bytes()[16:] == b'hi' for f in data.glob('name.*')): bad.append('the typed name is not saved')
    if name == 'idle':
        fps = [1000 * int(m[1]) / int(m[2]) for m in re.finditer(r'(\d+) frames in (\d+) ms', log)][1:]
        if fps and max(fps) > 5: bad.append(f'nothing moves on the tile, yet it draws {max(fps):.0f} times a second')
    return bad


def pictures():
    bad = []
    pic = lambda s: Image.open(out / s).convert('RGB')
    tile = pic('tile/a.png')
    if not any(min(tile.getpixel((x, y))) > 190 for x in range(160, 400) for y in range(400, 450)): bad.append('no title in the banner')
    bare = tile.getpixel((2, 2))
    tile.paste(bare, (8, 320, 756, 896))
    if len(tile.getcolors(1 << 20)) != 1: bad.append('something is drawn outside the tile')
    number = lambda s: pic(s).crop((40, 110, 300, 210)).tobytes()
    if number('tap/a.png') == number('tap/b.png'): bad.append('a tap does not count')
    if number('kept/a.png') != number('tap/b.png'): bad.append('the count is not kept')
    if number('junk/a.png') != number('tap/a.png'): bad.append('a damaged settings file is taken')
    return bad


shutil.rmtree(out, ignore_errors=True)
with ThreadPoolExecutor(5) as pool:
    results = dict(zip(SCENES, pool.map(scene, SCENES)))
results['pictures'] = pictures() if not any(results.values()) else ['not looked at']
for name, bad in results.items():
    print('PASS' if not bad else 'FAIL', name, *bad, sep='  ')
sys.exit(int(any(results.values())))
