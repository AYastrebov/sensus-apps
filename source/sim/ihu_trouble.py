#!/usr/bin/env python3
"""What does an app do when something of the unit fails? For every app with the shared host: no memory, no disk, no QML file, a window that is not
drawn, a signal that Qt refuses.

  ihu_trouble.py package-folder/ output-folder/      prints what is wrong; nothing, if nothing is

The app must go on, or end at once with the reason on the USB stick. It must not hang and not crash."""
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SIM = Path(__file__).resolve().parent / 'ihu-tile-sim.py'
# name -> simulator arguments, exit code, texts in the log, texts not in it
JOBS = {
    'disk': ('--fail disk --uptime 80 --state 0.3,3 --state 1,4 --state 2,2 --exit-after 3', 0, ['[host] running', 'state 4', 'hidden'], []),
    'paint': ('--fail paint --state 0.3,3 --exit-after 4', 0, ['showing the window again', 'first frame'], []),
    'signal': ('--fail signal --state 0.3,3 --exit-after 2', 0, ['NOT connected: 2frameSwapped()', '[host] running'], []),
    'message': ('--fail message --exit-after 2', 0, ['[qt 1] something of Qt'], []),
    'no-qml': ('--state 0.3,3 --exit-after 2', 0, ['main.qml did not load', '[host] running'], []),
}
MEMORY = ('--fail memory --state 0.3,3 --state 2.5,4 --exit-after 8', 3, ['[ui] out of memory, or failed twice'], ['--exit-after reached'])


def check(pkg, out):
    pkg, out = Path(pkg), Path(out)
    text = (pkg / 'ManifestFile.ini').read_bytes().decode('utf-16')
    pid = int(re.search(r'^PackageID\s*=\s*(\w+)', text, re.M)[1], 0)
    exe = re.search(r'^ViewProcessName\s*=\s*"([^"]+)"', text, re.M)[1]
    jobs = {**JOBS, 'memory': MEMORY} if b'[ui] ready' in (pkg / exe).read_bytes() else JOBS          # the stopwatch takes no memory after its start

    def run(name):
        args, code, want, never = jobs[name]
        root, app = out / name, pkg
        (root / 'UH1').mkdir(parents=True)
        if name == 'no-qml':
            app = out / 'no-qml-package'
            shutil.copytree(pkg, app, ignore=shutil.ignore_patterns('qml'))
        try: p = subprocess.run([str(SIM), str(app / exe), '--id', hex(pid), '--root', str(root), *args.split()], capture_output=True, text=True, timeout=60)
        except subprocess.TimeoutExpired: return [f'{name}: it hangs']
        log = p.stdout + p.stderr
        (out / f'{name}.txt').write_text(log)
        bad = [ln for ln in log.splitlines() if re.search('PROBLEM|ERROR', ln)]
        bad += [f'exit code {p.returncode}, not {code}'] * (p.returncode != code) + [f'no {t!r} in the log' for t in want if t not in log] + [f'{t!r} in the log' for t in never if t in log]
        if name not in ('disk', 'paint'):                             # paint: that line comes between two copies of the log
            logs = ''.join(f.read_bytes().decode('utf-8', 'replace') for f in (root / 'UH1').glob('*.log'))
            if want[0] not in logs: bad.append('the stick does not get the reason')
        return [f'{name}: {b}' for b in bad]
    with ThreadPoolExecutor(3) as pool: return [b for g in pool.map(run, jobs) for b in g]


if __name__ == '__main__':
    if len(sys.argv) != 3: sys.exit(__doc__)
    found = check(*sys.argv[1:])
    print(*found, sep='\n')
    sys.exit(bool(found))
