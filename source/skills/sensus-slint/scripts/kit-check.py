#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["pillow"]
# ///
"""Builds every example of KIT.md into one app, uses it in the simulator, and has each screen checked, in all looks. Then the
same with a screen full of mistakes, which must all be found. For whoever changes ui/kit, KIT.md or sim/ihu_look.py; about a minute.

  kit-check.py [--pictures FOLDER]"""
import argparse
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
ROOT = SKILL.parents[1]
APP = ROOT / 'apps/kit-check'
sys.path.insert(0, str(ROOT / 'sim'))

ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument('--pictures')
ap.add_argument('--keep', action='store_true', help='leave apps/kit-check there')
o = ap.parse_args()

BAD = '''
export component Bad inherits Rectangle {
    Text { x: 10px; y: 10px; width: 60px; text: "This does not fit in"; color: Theme.text; }
    Text { x: 10px; y: 50px; text: "Tiny"; color: Theme.text; font-size: 8px; }
    Text { x: 10px; y: 80px; text: "Pale words"; color: #3a3a3a; }
    Text { x: 10px; y: 110px; text: "Hidden words"; color: Theme.page; }
    Text { x: 10px; y: 140px; text: "Lower one"; color: Theme.text; }
    Text { x: 30px; y: 144px; text: "Upper one"; color: Theme.text; }
    Text { x: 10px; y: 170px; text: State.foreign; color: Theme.text; }
    Rectangle { x: 10px; y: 200px; width: 25px; height: 25px; background: Theme.accent; TouchArea { } Tag { kind: "button"; name: "Small"; } }
    Rectangle { x: 100px; y: 200px; width: 60px; height: 60px; background: Theme.accent; TouchArea { } }
    Rectangle { x: 200px; y: 200px; width: 80px; height: 60px; background: Theme.track; TouchArea { } Tag { kind: "button"; name: "Under"; } }
    Rectangle { x: 250px; y: 200px; width: 80px; height: 60px; background: Theme.accent; TouchArea { } Tag { kind: "button"; name: "Over"; } }
    Text { x: 300px; y: 10px; text: "It goes on and on over the right edge"; color: Theme.text; }
    Rectangle { x: 380px; y: 280px; width: 90px; height: 60px; background: Theme.accent; TouchArea { } Tag { kind: "button"; name: "Outside"; } }
}
'''
# what an app may bring by accident, and the kit must bear: words of any length, and a value divided by nothing
ODD = '''
export component Odd inherits Page {
    Card { Dial { width: 130px; value: State.taps / State.taps; unit: "none"; } }
    Card {
        title: "%s";
        Field { title: "%s"; name: "Long"; }
        Fact { name: "%s"; value: "%s"; }
        Status { name: "%s"; text: "Fine"; state: 1; }
        HorizontalLayout { Stat { name: "%s"; value: "7"; } }
    }
}
'''.replace('%s', 'A title that goes on for much longer than any screen of this unit is wide and then some')
FOUND = ("text cut: 'This does not", "too small: 'Tiny'", "read: 'Pale words'", "seen: 'Hidden words'", "each other: 'Lower one' and 'Upper one'", "be drawn: 'Ж'",
         "finger: 'Small'", 'no name: something', 'touch areas overlap', "out of sight: 'Outside'", "wider than the screen: 'It goes")

text = (SKILL / 'KIT.md').read_text(encoding='utf-8')
examples = dict(re.findall(r'```slint (\S+)\n(.*?)```', text, re.S))
state = examples.pop('state')
names = sorted({n for m in re.findall(r'export \{([^}]*)\}', (ROOT / 'apps/slint-showcase/ui/kit/kit.slint').read_text()) for n in re.split(r'[,\s]+', m) if n})
gone = [n for n in names if n not in ('Keyboard', 'Keys', 'Look', 'Tab') and not re.search(rf'\b{n}\b', text)]
if gone: sys.exit(f'KIT.md does not mention {gone}')

shutil.rmtree(APP, ignore_errors=True)
subprocess.run([sys.executable, str(SKILL / 'scripts/new-app.py'), 'Kit Check', '--id', '0xFE', '--author', 'nobody'], check=True, stdout=subprocess.DEVNULL)
pages = [*examples, 'odd', 'bad']
roots = [re.findall(r'export component (\w+)', examples[n])[-1] for n in examples] + ['Odd', 'Bad']
uses = lambda s: ', '.join(n for n in names if re.search(rf'\b{n}\b', s) and n != 'AppWindow')
body = '\n'.join(examples.values()) + ODD + BAD
state = state.replace('export global State {', 'export global State {\n    in-out property <string> foreign;\n    in-out property <int> taps;')
(APP / 'ui/state.slint').write_text(state)
(APP / 'ui/examples.slint').write_text(f'import {{ Button, ListView, ProgressIndicator }} from "std-widgets.slint";\nimport {{ {uses(body)} }} from "kit/kit.slint";\nimport {{ State }} from "state.slint";\n{body}')
main = (APP / 'ui/main.slint').read_text()
main = main.replace('import { HomePage } from "home.slint";\nimport { SettingsPage } from "settings.slint";', f'import {{ {", ".join(roots)} }} from "examples.slint";')
main = re.sub(r'    tabs: \[.*?\];\n', '    tabs: [' + ', '.join(f'{{ name: "{n.title()}", icon: @image-url("kit/icons/star.svg") }}' for n in pages) + '];\n', main, flags=re.S)
main = re.sub(r'    if App.full && App.page == 0.*?\n    if App.full && App.page == 1.*?\n', ''.join(f'    if App.full && App.page == {i}: {r} {{ width: 100%; height: 100%; }}\n' for i, r in enumerate(roots)), main, flags=re.S)
(APP / 'ui/main.slint').write_text(main)
lib = (APP / 'src/lib.rs').read_text()
lib = lib[:lib.index('        // check what comes back')] + '        s.set_foreign("\\u{416}".into());\n    }\n}\n'
(APP / 'src/lib.rs').write_text(lib.replace('use alloc::{format, string::String};\n', ''))
for n in ('home', 'settings'): (APP / f'ui/{n}.slint').unlink()
p = subprocess.run(['make', '-C', str(APP)], capture_output=True, text=True)
if p.returncode: sys.exit('\n'.join(ln for ln in (p.stdout + p.stderr).splitlines() if re.search(r'error|-->|\|', ln))[-4000:])

import ihu_look  # noqa: E402  (it is there without pillow until here)
EXTRA = {'odd': ['expect 0', 'expect-not 100', 'scroll down', 'look odd-end'], 'values': ['tap Add a stop', 'expect 43'], 'input': ['tap More litres', 'expect 43', 'tap Diesel', 'slide 0.9 Volume', 'tap Place', 'look input-typing', 'tap Done', 'tap Date', 'type 24.12.2026', 'expect 24.12.2026', 'tap Price', 'type 12.5', 'tap Save', 'expect-not Backspace', 'scroll up', 'tap City', 'look input-list', 'tap Ghent', 'expect Ghent'],
         'list': ['tap Tuesday', 'look list-chosen'], 'confirm': ['tap Tuesday', 'tap Delete', 'look confirm-asked', 'tap Cancel', 'expect-not cannot be brought']}


def one(job):
    mode, name = job
    d = APP / 'build/check' / f'{name}-{mode}'
    (d / 'root/HDD3/Qt/0x000000FE/data').mkdir(parents=True)
    (d / 'root/HDD3/Qt/0x000000FE/data/settings.txt').write_text(f'{mode} {(0, 5, 1)[mode]} {mode}')
    steps = ['full', f'tap {name.title()}', f'look {name}', *(EXTRA.get(name, []) if mode == 0 else [])]
    if name in ('values', 'input'): steps += ['scroll down', f'look {name}-end']
    log, code = ihu_look.run(APP, steps, d)
    bad = [ln for ln in log.splitlines() if re.search('PROBLEM|ERROR|panick|Traceback|Error:', ln)]
    found = [f'{f.stem}: {m}' for f in sorted(d.glob('*.json')) for m in ihu_look.mistakes(f, APP)]
    if name == 'bad': return bad + [f'not found: {w}' for w in FOUND if not any(w in m for m in found)]
    if o.pictures and mode == 0:
        Path(o.pictures).mkdir(parents=True, exist_ok=True)
        from PIL import Image
        for f in d.glob('*.png'): Image.open(f).convert('RGB').crop((10, 56, 758, 912)).save(Path(o.pictures) / f'kit-{f.name}', optimize=True)
    return bad + found


jobs = [(m, n) for n in pages for m in ((0,) if n in ('odd', 'bad') else (0, 1, 2))]
with ThreadPoolExecutor(5) as pool: results = dict(zip(jobs, pool.map(one, jobs)))
for (mode, name), bad in results.items(): print('PASS' if not bad else 'FAIL', name, ('dark', 'light', 'night')[mode], *bad, sep='  ')
if not o.keep and not any(results.values()): shutil.rmtree(APP)
sys.exit(int(any(results.values())))
