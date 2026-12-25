#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pillow", "unicorn>=2.1", "glfw>=2.7"]
# ///
"""ihu_look - use a Rust + Slint app in the simulator by the names on its screen, read the screen as text, and have it checked.

  sim/ihu_look.py apps/fuel-log full 'tap Add' 'type 42.5' 'tap Done' 'expect 42.5' look

It builds the app first and shows only the errors. Without steps it looks at the open tile and the full
screen. Each look prints what is on the screen and the mistakes in it, and leaves a picture to open. Exit code 1: a step failed or a mistake was found.

Steps, one after the other:
  tile | full | hide       the unit opens the tile, gives the full screen, takes the app away
  tap NAME                 a button, tab, row, field or switch; scrolls to it. NAME#2: the second of that name
  hold SECONDS NAME        a long press
  steal NAME               a finger that the unit takes away, as for a swipe between its panes: nothing may happen
  slide 0.7 NAME           a slider, to that part of its length
  type TEXT                on the app's keyboard, after a tap on a field; 'tap Done' closes it
  scroll down | scroll up
  expect TEXT, expect-not TEXT      TEXT is part of something in sight; expect waits up to 3 s, and does not scroll
  expect-on NAME, expect-off NAME   a switch, choice, row or tab
  expect-disabled NAME
  wait SECONDS
  look [NAME]              describe, check, take a picture

Every run starts with empty data. --keep FOLDER keeps the unit's files there between runs.
tests/run.py uses run() and mistakes() from here."""
import argparse
import json
import re
import shutil
import subprocess
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
TOUCH = 60          # pixels: a good 10 mm on this screen
SMALL = 21          # pixels of letter size


def run(app, steps, out, *, keep=None, args=(), timeout=100):
    """Does the steps with the package of the app's folder. Returns (output of the simulator, its exit code); each look is in out."""
    app, out = Path(app).resolve(), Path(out).resolve()
    conf = (app / 'app.conf').read_text(encoding='utf-8')
    get = lambda k: re.search(rf'^{k}\s*=\s*([^\s;]+)', conf, re.M)[1]
    root = Path(keep).resolve() if keep else out / 'root'
    root.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    p = subprocess.run([str(HERE / 'ihu-tile-sim.py'), str(app / 'build/pkg' / get('ViewProcess')), '--id', get('PackageID'), '--root', str(root), '--out', str(out),
                        *map(str, args), *(a for s in steps for a in ('--step', s))], capture_output=True, text=True, timeout=timeout)
    return p.stdout + p.stderr, p.returncode


def letters(app):
    """The characters the app can draw: ASCII and what is written in its .slint files."""
    return set(map(chr, range(32, 127))) | set(''.join(f.read_text(encoding='utf-8') for f in (Path(app) / 'ui').rglob('*.slint')))


def rust(file, exe):
    """Runs the #[test]s of a .rs file on the PC. Returns what is wrong."""
    exe = Path(exe).resolve()
    exe.parent.mkdir(parents=True, exist_ok=True)
    p = subprocess.run(['rustc', '--edition', '2021', '-A', 'dead_code', '--test', str(file), '-o', str(exe)], cwd=Path(file).resolve().parents[1], capture_output=True, text=True)
    p = p if p.returncode else subprocess.run([str(exe), '--test-threads=1'], capture_output=True, text=True)
    return [(p.stdout + p.stderr)[-900:]] if p.returncode or ' 0 passed' in p.stdout else []


def light(c):
    v = [x / 255 / 12.92 if x / 255 <= 0.04045 else ((x / 255 + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * v[0] + 0.7152 * v[1] + 0.0722 * v[2]


def contrast(a, b):
    a, b = sorted((light(a), light(b)))
    return (b + 0.05) / (a + 0.05)


def mistakes(file, app=None):
    """What a person in a car would stumble over on one screen, from NAME.json and NAME.png."""
    from PIL import Image
    file = Path(file)
    s = json.loads(file.with_suffix('.json').read_text(encoding='utf-8'))
    im, bad = Image.open(file.with_suffix('.png')).convert('RGB'), []
    things, by = s['things'], {t['id']: t for t in s['things']}
    if any('p' in t['marks'] for t in things): things = [t for t in things if 'p' in t['marks']]
    px, py, pw, ph = s['place']
    known = letters(app) if app else None
    seen = lambda t: t['sight'][2] > 2 and t['sight'][3] > 2
    if any(t['kind'] == 'dialog' for t in things):
        d = next(t for t in things if t['kind'] == 'dialog')['at']
        things = [t for t in things if 'u' not in t['marks'] and t['at'] != d]      # not what it covers, nor the area that shields that
    for t in things:
        x, y, w, h = t['at']
        if t['kind'] not in ('touch', 'scroll') and t['name'] and (x < px - 3 or x + w > px + pw + 3):
            bad.append(f'wider than the screen: {t["name"][:40]!r} goes from x {x} to {x + w}: something in its page does not get narrower. Long words: Body or `min-width: 0px`. Rows: fewer things side by side')
    texts = [t for t in things if t['kind'] == 'text' and t['name'].strip() and seen(t)]
    areas = [t for t in things if t['kind'] == 'touch' and 'd' not in t['marks'] and seen(t)]
    called = lambda t: t['name'] or t['value']

    for t in texts:
        x, y, w, h = t['at']
        sx, sy, sw, sh = t['sight']
        cut_off = sw < w - 3 or sh < h - 3
        what, part = repr(t['name'][:40]), by.get(t['within'])
        nw, nh = t['needs']
        if 'e' not in t['marks'] and (nw > w + 3 and 'w' not in t['marks'] or nh > h + 4): bad.append(f'text cut: {what} needs {nw}x{nh} pixels and has {w}x{h}: let it wrap (Body, Note), give it room or shorten it')
        if cut_off and 's' not in t['marks']: bad.append(f'out of sight: {what} reaches past the edge of its place, and nothing scrolls: use Page')
        if 0 < t['letters'] < SMALL: bad.append(f'letters too small: {what} has {t["letters"]} pixels, a driver needs {SMALL} (12px) or more')
        if known and (miss := sorted(set(t['name']) - known)): bad.append(f'cannot be drawn: {"".join(miss)!r} in {what}: write the characters in a comment of a .slint file')
        if not cut_off and sw > 8 and sh > 8 and not (part and 'd' in part['marks']):
            colours = Counter(im.crop((sx, sy, sx + sw, sy + sh)).convert('RGB').get_flattened_data())
            back = colours.most_common(1)[0][0]
            best, want = max(contrast(c, back) for c in colours), 3 if t['letters'] >= 32 else 4.5
            if best < 1.2: bad.append(f'not to be seen: {what} is covered, or has the colour of its background')
            elif best < want - 0.3: bad.append(f'hard to read: {what} has a contrast of {best:.1f} to 1, it needs {want}: take the colours from Theme')
    for t in areas:
        x, y, w, h = t['at']
        part = by.get(t['within'])
        if part and part['kind'] == 'key' or w < 30 and h > 200: continue      # a key; the bar of a list, which nobody has to hit
        name = called(part) if part else next((u['name'] for u in texts if u['within'] == t['id']), '')
        if not name:
            if t['within'] == 0 and not any(u['within'] == t['id'] for u in things) and not any(u is not t and x <= u['at'][0] and u['at'][0] + u['at'][2] <= x + w and y <= u['at'][1] and u['at'][1] + u['at'][3] <= y + h for u in things if u['kind'] != 'text'):
                bad.append(f'no name: something at y {y}, x {x}, {w}x{h}, takes touches: use a component of the kit, or put a Tag beside it')
            elif part: bad.append(f'no name: the {part["kind"]} at y {y}, x {x}: set its `name`')
        cut_off = t['sight'][2] < w - 3 or t['sight'][3] < h - 3
        if s['banner'] and t['sight'][1] < py + s['banner'] - 2: bad.append(f"in the unit's banner: {name!r} gets no touches in the top {s['banner']} pixels of the open tile")
        if cut_off and 's' not in t['marks']: bad.append(f'out of sight: {name!r} reaches past the edge of its place, and nothing scrolls: use Page')
        if not part or part['kind'] != 'slider':
            w, h = (part or t)['at'][2:] if part and part['kind'] in ('field', 'select') else (w, h)
            if name and not cut_off and min(w, h) < TOUCH: bad.append(f'too small for a finger: {name!r} is {w}x{h} pixels, it needs {TOUCH} ({TOUCH / 1.75:.0f}px) each way')

    def ink(t):         # where the letters can be, if that is known
        x, y, w, h = t['sight']
        return (x, y, w, h) if 'w' in t['marks'] or (t['needs'][0] > 0.7 * w and t['needs'][1] > 0.7 * h) else None
    boxes = [(t, ink(t)) for t in texts]
    for i, (t, a) in enumerate(boxes):
        for u, b in boxes[i + 1:]:
            if a and b and min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0]) > 6 and min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1]) > 10:
                bad.append(f'on top of each other: {t["name"][:30]!r} and {u["name"][:30]!r}')
    for i, t in enumerate(areas):
        for u in areas[i + 1:]:
            a, b = t['sight'], u['sight']
            over = (min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0]), min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1]))
            if min(over) > 12 and over[0] * over[1] < 0.9 * min(a[2] * a[3], b[2] * b[3]):
                bad.append(f'touch areas overlap at y {max(a[1], b[1])}, x {max(a[0], b[0])}: only the upper one gets the tap')
    return list(dict.fromkeys(bad))


def describe(file):
    """The screen as text: one line for each thing in sight, from top to bottom."""
    s = json.loads(Path(file).with_suffix('.json').read_text(encoding='utf-8'))
    things, by, out, more = s['things'], {t['id']: t for t in s['things']}, [], 0
    if any('p' in t['marks'] for t in things): things = [t for t in things if 'p' in t['marks']]      # an open list
    keys = [t for t in things if t['kind'] == 'key']
    touched = {t['id'] for t in things if t['kind'] == 'touch'}
    for t in things:
        part = by.get(t['within'])
        if t['kind'] in ('touch', 'key') or 'u' in t['marks'] or not (t['name'] or t['value']): continue
        if t['kind'] == 'text' and part and (part['kind'] == 'key' or t['name'] in (part['name'], part['value'])): continue
        if min(t['sight'][2:]) <= 2:
            more += 1
            continue
        kind, marks = t['kind'], t['marks']
        if part and part['id'] in touched and kind == 'text': kind, marks = 'button', part['marks']
        note = ', '.join(v for k, v in (('d', 'disabled'), ('c', 'on')) if k in marks)
        value = f' = {t["value"]!r}' if t['value'] and t['value'] != t['name'] else ''
        x, y, w, h = t['at']
        out.append((t['sight'][1], t['sight'][0], f'  {y:4} {x:4} {w:4}x{h:<4} {kind:<7} {t["name"]!r}{value}{" (" + note + ")" if note else ""}'))
    lines = ['     y    x  size      ', *(ln for _, _, ln in sorted(out))]
    if keys: lines.append(f'  the keyboard, from y {min(k["at"][1] for k in keys)}')
    if more: lines.append(f'  and {more} more to scroll to')
    return '\n'.join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('app')
    ap.add_argument('steps', nargs='*')
    ap.add_argument('--keep', metavar='FOLDER')
    ap.add_argument('--out', help='default: build/look in the app')
    ap.add_argument('--sim', action='append', default=[], metavar='ARGUMENT', help="passed on to ihu-tile-sim.py, as in --sim=--net --sim=blocked")
    o = ap.parse_args()
    p = subprocess.run(['make', '-C', o.app], capture_output=True, text=True)
    if p.returncode:
        lines, show = (p.stdout + p.stderr).splitlines(), 0
        for ln in lines:
            if re.match(r'\s*(error|.*\*\*\*)', ln) and 'custom build command' not in ln: show = 12
            elif re.match(r'(warning|\s*$)', ln): show = 0
            if show > 0: print(ln[:300])
            show -= 1
        sys.exit('the app does not build')
    steps = o.steps or ['tile', 'look tile', 'full', 'look full']
    if not any(s.split()[0] == 'look' for s in steps): steps.append('look')
    out = Path(o.out or Path(o.app) / 'build/look')
    shutil.rmtree(out, ignore_errors=True)
    log, code = run(o.app, steps, out, keep=o.keep, args=o.sim)
    code = int(bool(code))
    names = [s.split(maxsplit=1)[1] if ' ' in s.strip() else f'step{n}' for n, s in enumerate(steps, 1) if s.split()[0] == 'look']
    for name in (*names, 'failed'):
        if not (out / f'{name}.json').exists(): continue
        print(f'== {name}: {out / name}.png')
        print(describe(out / name))
        bad = mistakes(out / name, o.app)
        for b in bad: print('  MISTAKE', b)
        code |= bool(bad)
    for ln in log.splitlines():
        if re.search(r'PROBLEM|ERROR|panick|NOT |Traceback|Error:', ln): print(ln)
    (out / 'log.txt').write_text(log)
    print(f'{"something is wrong" if code else "all good"}; the log is {out / "log.txt"}')
    sys.exit(code)


if __name__ == '__main__': main()
