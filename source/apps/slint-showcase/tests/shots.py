#!/usr/bin/env python3
"""Pictures of every page for the README, from the simulator.

  shots.py package-folder/ output-folder/"""
import re
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from PIL import Image

pkg, out = Path(sys.argv[1]), Path(sys.argv[2])
SIM = Path(__file__).resolve().parents[3] / 'sim/ihu-tile-sim.py'
END = '--state 0.3,4 --drag 0.6,380,780,380,80 --drag 1.2,380,780,380,80 '     # the end of the first page
HELLO = ' '.join(f'--tap {3 + 0.3 * i:.1f},{x},{y}' for i, (x, y) in enumerate(((60, 784), (458, 704), (200, 623), (677, 704), (677, 704), (640, 623))))
# the look (mode, colour, corners) -> what to do
RUNS = [
    ('0 0 0', '--state 0.3,3 --shot 1.5,tile --state 1.8,4 --shot 3,controls --tap 3.2,170,860 --tap 4,380,480 --shot 4.6,motion --tap 7,277,860 --shot 8.5,gauges --exit-after 9'),
    ('0 0 0', END + '--tap 2.3,107,378 --shot 2.9,thread --exit-after 3.3'),
    ('0 0 0', END + f'--tap 2.3,380,560 {HELLO} --shot 5.2,keyboard --exit-after 5.5'),
    ('0 0 0', END + '--tap 2.3,380,715 --tap 3,384,624 --tap 3.3,384,543 --shot 4,numbers --exit-after 4.4'),
    ('2 2 0', '--state 0.3,4 --tap 1,491,860 --shot 2.2,theme-night --exit-after 2.6'),
    ('1 1 0', '--state 0.3,4 --tap 1,491,860 --shot 2.2,theme-light --exit-after 2.6'),
    ('0 3 1', '--state 0.3,4 --tap 1,384,860 --tap 1.6,300,380 --shot 2.6,lists --exit-after 3'),
    ('0 0 0', '--state 0.3,4 --tap 1,598,860 --tap 1.6,118,266 --shot 9,car --exit-after 9.4'),
    # a well-known place: the Brandenburg Gate
    ('0 0 0', '--state 0.3,4 --gps 52.51628,13.37771 --tap 1,598,860 --tap 1.6,130,556 --shot 3.4,position --exit-after 3.8'),
    ('0 0 0', '--state 0.3,4 --net blocked --tap 1,598,860 --tap 1.6,118,266 --shot 7.5,blocked --exit-after 8'),
    ('0 0 0', '--state 0.3,4 --car night --tap 0.6,598,860 --drag 1,380,780,380,80 --drag 1.6,380,780,380,80 --drag 2.2,380,780,380,80 --tap 3.2,118,726 --shot 4,unit --exit-after 4.4'),
    ('0 5 2', '--state 0.3,4 --tap 1,277,860 --shot 2.6,theme-square --exit-after 3'),
    ('0 0 0', '--state 0.3,4 --tap 1,705,860 --shot 4,about --exit-after 4.4'),
]


def run(job):
    look, args = job
    with tempfile.TemporaryDirectory() as root:
        data = Path(root) / 'HDD3/Qt/0x000000B5/data'
        data.mkdir(parents=True)
        (data / 'settings.txt').write_text(look)
        args = re.sub(r'(--shot [\d.]+,)([\w-]+)', lambda m: f'{m[1]}{root}/{m[2]}.png', args)
        p = subprocess.run([str(SIM), str(pkg / 'showcase.exe'), '--root', root, *args.split()], capture_output=True, text=True, timeout=60)
        if p.returncode: sys.exit(p.stdout + p.stderr)
        for f in Path(root).glob('*.png'):
            box = (8, 320, 756, 896) if f.stem == 'tile' else (10, 56, 758, 912)
            Image.open(f).convert('RGB').crop(box).save(out / f'showcase-{f.name}', optimize=True)


out.mkdir(parents=True, exist_ok=True)
with ThreadPoolExecutor(4) as pool: list(pool.map(run, RUNS))
print('pictures:', *sorted(f.name for f in out.glob('showcase-*.png')))
