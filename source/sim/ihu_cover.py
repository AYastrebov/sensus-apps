#!/usr/bin/env python3
"""Which lines of an app do its tests run? Builds a copy of the app with debug information, runs its `make test`, and compares.

  ihu_cover.py apps/fuel-log      each file's share, and the lines that no test runs

It counts lines of src/ and host/ that the program has code for: a line that the compiler has folded into another is not seen, and one that
runs is not yet one that is checked. Needs llvm-symbolizer."""
import argparse
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path


def lines_of(exe, places):
    """address -> {(file, line)}, with those of functions that were put inline"""
    def part(ps):
        p = subprocess.run(['llvm-symbolizer', f'--obj={exe}', '--output-style=GNU', '--functions=none', '--addresses'], input='\n'.join(map(hex, ps)), capture_output=True, text=True, check=True)
        got, at = {}, None
        for ln in p.stdout.splitlines():
            if re.fullmatch(r'0x[0-9a-f]+', ln): at = got.setdefault(int(ln, 16), set())
            elif m := re.search(r'/((?:src|host)/[\w/]+\.(?:rs|c|cpp|h)):(\d+)', ln):
                if '/crates/' not in ln and '/rust/' not in ln and int(m[2]): at.add((m[1], int(m[2])))
        return got
    n = os.cpu_count() or 4
    size = max(1, len(places) // (n * 2))
    with ThreadPoolExecutor(n) as pool:
        return {k: v for d in pool.map(part, (places[i:i + size] for i in range(0, len(places), size))) for k, v in d.items()}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('app', type=Path)
    o = ap.parse_args()
    app = o.app.resolve()
    copy = app.parent / f'{app.name}-cover'
    if copy.exists(): sys.exit(f'{copy} is there already: another run, or one that was stopped')
    try:
        shutil.copytree(app, copy, ignore=shutil.ignore_patterns('build', 'dist', 'target', '__pycache__'))
        make = (copy / 'Makefile').read_text()
        make = make.replace('/Brepro', '/Brepro /debug /opt:ref /opt:icf /pdb:build/app.pdb').replace('IHU_CFLAGS := $(subst', 'IHU_CFLAGS := -gcodeview -gline-tables-only $(subst')
        (copy / 'Makefile').write_text(make)
        with tempfile.TemporaryDirectory() as seen:
            env = {**os.environ, 'CARGO_PROFILE_RELEASE_DEBUG': 'line-tables-only', 'IHU_COVER': seen}
            p = subprocess.run(['make', '-C', str(copy), 'test'], env=env, capture_output=True, text=True)
            print(*(ln for ln in p.stdout.splitlines() if ln.startswith('FAIL')), sep='\n')
            if not re.search('^PASS', p.stdout, re.M): sys.exit((p.stdout + p.stderr)[-3000:])
            ran = set()
            for f in Path(seen).iterdir():
                for ln in f.read_text().splitlines():
                    if m := re.fullmatch(r'([0-9a-f]+) (\d+)', ln): ran.update(range(int(m[1], 16), int(m[1], 16) + int(m[2]), 2))
        exe = next(f for f in (copy / 'build').glob('*.exe'))
        b = exe.read_bytes()
        pe = struct.unpack_from('<I', b, 60)[0]
        base = struct.unpack_from('<I', b, pe + 52)[0]
        size, start = struct.unpack_from('<II', b, pe + 24 + struct.unpack_from('<H', b, pe + 20)[0] + 8)      # .text is the first section
        where = lines_of(exe, range(base + start, base + start + size, 2))
    finally:
        shutil.rmtree(copy, ignore_errors=True)
    there, hit = defaultdict(set), defaultdict(set)
    for at, places in where.items():
        for f, n in places:
            there[f].add(n)
            if at in ran: hit[f].add(n)
    for f in sorted(f for f in there if (app / f).exists()):          # not those of libraries
        missing = sorted(there[f] - hit[f])
        print(f'{100 * len(hit[f]) // len(there[f]):3} %  {f}  {len(hit[f])} of {len(there[f])}')
        text = (app / f).read_text().splitlines()
        for n in missing: print(f'         {n:4}  {text[n - 1].strip()[:150] if n <= len(text) else ""}')


if __name__ == '__main__': main()
