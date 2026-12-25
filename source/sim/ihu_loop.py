#!/usr/bin/env python3
"""Can an app take the unit down again and again? Plays starts that end early, right after the unit's own start.

  ihu_loop.py package-folder/ output-folder/      prints what is wrong; nothing, if nothing is

It shows that the app counts such starts and then stays out of the way (host/guard.h), and that its package has nothing the unit
starts by itself. It cannot show what a real unit does when an app crashes."""
import re
import struct
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SIM = Path(__file__).resolve().parent / 'ihu-tile-sim.py'


def check(pkg, out):
    pkg, out = Path(pkg), Path(out)
    text = (pkg / 'ManifestFile.ini').read_bytes().decode('utf-16')
    pid = int(re.search(r'^PackageID\s*=\s*(\w+)', text, re.M)[1], 0)
    exe = pkg / re.search(r'^ViewProcessName\s*=\s*"([^"]+)"', text, re.M)[1]
    bad = ['the manifest names a service: the unit starts that at every boot'] * bool(re.search(r'^\s*Service', text, re.M | re.I))
    bad += [f'a second program in the package: {p.name}' for p in pkg.rglob('*') if p.is_file() and p.read_bytes()[:2] == b'MZ' and p != exe]

    b = exe.read_bytes()
    this = struct.pack('<I', struct.unpack_from('<I', b, struct.unpack_from('<I', b, 60)[0] + 8)[0] ^ len(b))      # what guard.h calls this build

    def run(where, uptime, end, starts=None, how='--exit-after', more=()):
        root = out / where
        data = root / f'HDD3/Qt/0x{pid:08X}/data'
        data.mkdir(parents=True, exist_ok=True)
        (root / 'UH1').mkdir(exist_ok=True)                        # a USB stick
        if starts is not None: (data / 'starts').write_bytes(starts)
        p = subprocess.run([str(SIM), str(exe), '--id', hex(pid), '--root', str(root), '--uptime', str(uptime), how, str(end), *more], capture_output=True, text=True, timeout=90)
        log = p.stdout + p.stderr
        with (out / f'{where}.txt').open('a') as f: f.write(f'---- {uptime} s after the start of the unit\n{log}')
        left = (data / 'starts').read_bytes() if (data / 'starts').exists() else None
        for ln in log.splitlines():
            if re.search('PROBLEM|ERROR|panick', ln): bad.append(f'{where}: {ln}')
        return '[host] running' in log, 'staying out of the way' in log, left, log

    def loop():
        got = [run('loop', 80, 2)[:3] for _ in range(5)]
        want = [(True, False, b'1' + this), (True, False, b'2' + this), (True, False, b'3' + this), (False, True, b'3' + this), (False, True, b'3' + this)]
        if got != want: bad.append(f'five starts that end early: {got}')
        if not run('loop', 400, 2)[0]: bad.append('opened later by a person, it does not start')

    def well():
        if run('well', 80, 33, b'2' + this)[2] is not None: bad.append('a start that went well does not clear the count')

    def later():
        ran, held, left, _ = run('later', 400, 2)
        if (ran, held, left) != (True, False, None): bad.append('a start by a person is counted')

    def ends():
        ran, held, left, log = run('ends', 297, 20, b'3' + this)
        if not any((out / 'ends/UH1').glob('*-held.log')): bad.append('the stick does not get the reason')
        if ran or not held or '--exit-after reached' in log: bad.append('the app that stays out of the way does not end')

    def closed():
        if run('closed', 80, 2, b'2' + this, '--close-at')[2] is not None: bad.append('a start that the unit ended in good order counts as a failure')

    def update():
        got = run('update', 80, 2, b'3' + bytes(4))[:3]
        if got != (True, False, b'1' + this): bad.append(f'an update of an app that is held back does not start: {got}')
        if not run('update-of-0.1.7', 80, 2, b'3')[0]: bad.append('a count of the older kind keeps the app from starting')

    def full():
        got = [run('full', 80, 2, more=('--fail', 'full'))[:2] for _ in range(2)]
        if got != [(True, False), (False, True)]: bad.append(f'two starts that end early, with a full disk: {got}')
        got = run('full-later', 80, 2, b'1' + this, more=('--fail', 'full'))[2]
        if got != b'2' + this: bad.append(f'a count on a full disk is lost: {got}')

    def junk():
        if not run('junk', 80, 2, b'\xff\xff')[0]: bad.append('a damaged count keeps the app from starting')

    with ThreadPoolExecutor(6) as pool:
        for f in [pool.submit(g) for g in (loop, well, later, ends, closed, update, full, junk)]: f.result()
    return bad


if __name__ == '__main__':
    if len(sys.argv) != 3: sys.exit(__doc__)
    found = check(*sys.argv[1:])
    print(*found, sep='\n')
    sys.exit(bool(found))
