#!/usr/bin/env python3
"""Runs the built package in sim/ihu-tile-sim.py, several scenes at a time, and app/qml/main.qml in the PC's Qt.

  run.py package-folder/ output-folder/

This shows that the program works against stand-ins for Qt and the HMI. It does not show that a car accepts it."""
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
os.environ.setdefault('QT_QUICK_BACKEND', 'software')
pkg, out = Path(sys.argv[1]), Path(sys.argv[2])
SIM = Path(__file__).resolve().parents[3] / 'sim/ihu-tile-sim.py'
FULL = '--state 0.3,4 '
TAB = {'controls': 63, 'motion': 170, 'gauges': 277, 'lists': 384, 'theme': 491, 'car': 598, 'about': 705}
tab = lambda t, name: f'--tap {t},{TAB[name]},860 '

# name -> (simulator arguments, texts that must be in its output, texts that must not)
SCENES = {
    'tile': ('--shot 1.5,a.png --tap 2,540,722 --shot 4,b.png --state 0.3,3 --state 5,3 --state 6,2 --state 7,3 --shot 8,c.png --exit-after 8.5',
             ['asking for full screen', 'state 4', 'hidden', "tile text 'Slint Showcase'"], []),
    'controls': (FULL + '--shot 1.5,a.png --tap 2,150,180 --tap 3,85,560 --shot 4,b.png --drag 4.5,380,760,380,250 --tap 6,300,720 --shot 7,c.png --exit-after 7.5', [], []),
    'motion': (FULL + tab(1, 'motion') + '--tap 2,380,480 --shot 2.7,a.png --shot 4,b.png --tap 4.5,135,670 --shot 6,c.png --exit-after 6.5', ['page 1'], []),
    'gauges': (FULL + tab(1, 'gauges') + '--shot 2.5,a.png --tap 3,620,725 --shot 4.5,b.png --exit-after 5', [], []),
    'lists': (FULL + tab(1, 'lists') + '--tap 2,300,210 --shot 3,a.png --tap 3.5,640,110 --drag 4,380,700,380,300 --shot 6,b.png --exit-after 6.5', [], []),
    'about': (FULL + tab(1, 'about') + '--shot 4,a.png --exit-after 11', [], []),
    # the page keeps what was set, also when another page or the open tile was shown in between
    'kept': (FULL + '--tap 1,150,180 --tap 1.5,520,690 --drag 2,280,325,420,325 --shot 3.5,a.png ' + tab(4, 'motion') + '--state 5,3 --state 6,4 '
             + tab(7, 'controls') + '--shot 8.5,b.png --exit-after 9', [], []),
    'chosen': (FULL + tab(1, 'lists') + '--shot 1.8,z.png --tap 2,300,380 --shot 2.8,a.png --tap 3,150,110 --shot 4,b.png --tap 4.3,600,110 --shot 5.3,c.png '
               '--drag 5.6,380,700,380,250 --shot 6.9,d.png --tap 7.2,150,110 --shot 8.2,e.png --exit-after 8.7', [], []),
    'curves': (FULL + tab(1, 'motion') + '--tap 2,380,480 --shot 2.2,a.png --shot 2.3,b.png --tap 4,380,480 --shot 4.2,c.png --shot 4.3,d.png --tap 6,135,670 '
               '--shot 7,e.png --tap 7.3,135,670 --shot 7.45,f.png --exit-after 8', [], []),
    'bars': (FULL + tab(1, 'gauges') + '--tap 2,620,725 --shot 3.5,a.png --tap 4,130,725 --shot 4.15,b.png --shot 6,c.png --exit-after 6.5', [], []),
    'idle': ('--state 0.3,3 --exit-after 11', [], []),
    'tile-a15': ('--cpu a15 --tap 2,540,722 --shot 4,b.png --exit-after 4.5', ['state 4'], []),
    'gauges-a15': ('--cpu a15 ' + FULL + tab(1, 'gauges') + '--tap 3,620,725 --shot 4.5,b.png --exit-after 5', [], []),
    'no-hmi': ('--without iviextension.dll --shot 1.5,a.png --exit-after 2', ['IVIExtension.dll: error', 'state 4', 'first frame'], []),
    'no-gles': ('--without libglesv2.dll --exit-after 1.5', ['libGLESv2.dll: error'], []),
}


def scene(name):
    args, want, never = SCENES[name]
    d = out / name
    (d / 'root/UH1').mkdir(parents=True)
    args = re.sub(r'(?<=,)(\w+\.png)', lambda m: str(d / m[1]), args)
    p = subprocess.run([str(SIM), str(pkg / 'showcase.exe'), '--root', str(d / 'root'), *args.split()],
                       capture_output=True, text=True, timeout=60)
    log = p.stdout + p.stderr
    (d / 'log.txt').write_text(log)
    bad = [ln for ln in log.splitlines() if 'PROBLEM' in ln or 'ERROR' in ln or 'NOT ' in ln]
    bad += [f'exit code {p.returncode}'] * bool(p.returncode)
    bad += [f'no {t!r} in the log' for t in want if t not in log] + [f'{t!r} in the log' for t in never if t in log]
    shots = re.findall(r'\w+\.png', SCENES[name][0])
    bad += [f'no {s}' for s in shots if not (d / s).exists()]
    if not (d / 'root/UH1/SlintShowcase.log').exists():
        bad.append('the log is not on the USB stick')
    if name in ('idle', 'about'):
        fps = [1000 * int(m[1]) / int(m[2]) for m in re.finditer(r'(\d+) frames in (\d+) ms', log)][-1:]
        if not fps or (fps[0] > 35 if name == 'idle' else fps[0] < 15):
            bad.append(f'draws {fps} times a second')
    return bad


def crash():
    """the log of the run before is on the stick after the next start"""
    root = out / 'crash/root'
    (root / 'UH1').mkdir(parents=True)
    (root / 'HDD3/Qt/0x000000B5/data').mkdir(parents=True)
    (root / 'HDD3/Qt/0x000000B5/data/view.log').write_bytes('[ui] panicked'.encode('utf-16-le'))
    subprocess.run([str(SIM), str(pkg / 'showcase.exe'), '--root', str(root), '--exit-after', '2'], capture_output=True, timeout=60)
    f = root / 'UH1/SlintShowcase-before.log'
    return [] if f.exists() and 'panicked'.encode('utf-16-le') in f.read_bytes() else ['the log of the run before is lost']


def theme():
    """a look that was chosen is there after the next start; a damaged file does no harm"""
    from PIL import Image
    def run(name, *args, settings=None):
        d = out / 'theme' / name
        data = d / 'root/HDD3/Qt/0x000000B5/data'
        data.mkdir(parents=True)
        if settings is not None: (data / 'settings.txt').write_bytes(settings)
        p = subprocess.run([str(SIM), str(pkg / 'showcase.exe'), '--root', str(d / 'root'), *f'{FULL}{" ".join(args)} --shot 3.5,{d}/a.png --exit-after 4'.split()],
                           capture_output=True, text=True, timeout=60)
        (d / 'log.txt').write_text(p.stdout + p.stderr)
        f = data / 'look.a'
        bad = [ln for ln in (p.stdout + p.stderr).splitlines() if 'PROBLEM' in ln or 'ERROR' in ln or 'panick' in ln]
        return Image.open(d / 'a.png').convert('RGB'), f.read_bytes()[16:] if f.exists() else None, bad
    bad = []
    first, saved, b = run('chosen', tab(0.9, 'theme'), '--tap 1.4,610,173 --tap 1.8,330,350 --tap 2.2,610,527')
    bad += b
    if saved != b'2 2 2': bad.append(f'saved {saved}')
    again, kept, b = run('again', tab(1, 'theme'), settings=b'2 2 2')
    bad += b
    c = again.getpixel((TAB['theme'], 822))
    if not c[2] > c[0] + 30: bad.append(f'the mark in the bar is not blue: {c}')
    if again.getpixel((14, 60)) != (0, 0, 0): bad.append('night is not black')
    junk = (None, b'', b'9 9 9', b'1 6 0', b'0 -1 0', b'1 2', b'\xff\xfe\x00' * 40, b'99999999999 0 0')      # the first: no file
    with ThreadPoolExecutor(5) as pool:
        got = list(pool.map(lambda n: run(f'junk{n}', settings=junk[n]), range(len(junk))))
    for text, (im, _, b) in zip(junk, got):
        bad += b
        if im.crop((10, 56, 758, 300)).tobytes() != got[0][0].crop((10, 56, 758, 300)).tobytes(): bad.append(f'{text[:12]} changed the look')
    return bad


END = '--drag 0.6,380,780,380,80 --drag 1.2,380,780,380,80 '       # to the last cards of the first page
NOTE, NUMBER = '--tap {},380,560 ', '--tap {},380,715 '
KEYS = {'h': (458, 704), 'i': (567, 623), 'shift': (60, 784), 'back': (705, 784), 'more': (167, 865), 'done': (684, 865), '5': (384, 624), 'ok': (384, 865)}


def core():
    """keyboards, a note that is kept and survives a power cut in the middle of saving, work on a second thread"""
    import struct
    import zlib
    from PIL import Image, ImageChops
    def record(n, text): return b'IHU1' + struct.pack('<III', n, len(text), zlib.crc32(struct.pack('<II', n, len(text)) + text)) + text
    def text(b): return b[16:] if b[:4] == b'IHU1' and record(struct.unpack('<I', b[4:8])[0], b[16:]) == b else None
    def run(name, args, files={}, end=4.0):
        d = out / 'core' / name
        data = d / 'root/HDD3/Qt/0x000000B5/data'
        data.mkdir(parents=True)
        for f, b in files.items(): (data / f).write_bytes(b)
        args = re.sub(r'(?<=,)(\w+\.png)', lambda m: str(d / m[1]), f'{FULL}{END}{args} --exit-after {end}')
        p = subprocess.run([str(SIM), str(pkg / 'showcase.exe'), '--root', str(d / 'root'), *args.split()], capture_output=True, text=True, timeout=60)
        log = p.stdout + p.stderr
        (d / 'log.txt').write_text(log)
        bad = [f'{name}: {ln}' for ln in log.splitlines() if 'PROBLEM' in ln or 'ERROR' in ln or 'panick' in ln or 'not saved' in ln]
        return {f.name: text(f.read_bytes()) for f in data.glob('note.*')}, log, bad
    def type_(t, *keys): return ' '.join(f'--tap {t + 0.25 * i:.2f},{KEYS[k][0]},{KEYS[k][1]}' for i, k in enumerate(keys)) + ' '
    old, new = record(6, b'older'), record(7, b'newer')
    new_long = record(7, b'Dinner at seven')
    jobs = {
        'type': (NOTE.format(2.3) + '--shot 2.9,a.png ' + type_(3, 'shift', 'h', 'i', 'i', 'back', 'more', 'h') + '--shot 5,b.png ' + type_(5.1, 'done') + '--shot 5.8,c.png', {}, 6.2),
        'number': (NUMBER.format(2.3) + type_(3, '5', '5') + '--shot 3.8,a.png ' + type_(4, 'ok') + '--shot 4.7,b.png', {}, 5),
        'tile': (NOTE.format(2.3) + '--state 3,3 --state 3.8,4 --shot 4.8,a.png', {}, 5),
        'kept': ('--shot 3,a.png', {'note.a': old, 'note.b': new}, 3.3),
        'newer-a': ('--shot 3,a.png', {'note.a': new, 'note.b': old}, 3.3),
        'cut': ('--shot 3,a.png', {'note.a': new, 'note.b': record(8, b'lost by the cut')[:-4]}, 3.3),
        'cut-save': (NOTE.format(2.3) + type_(3, 'h', 'done'), {'note.a': new, 'note.b': record(8, b'lost by the cut')[:-4]}, 4.2),
        'junk': ('--shot 3,a.png', {'note.a': b'IHU1' + b'\xff' * 40, 'note.b': record(3, b'\xff\xfe')}, 3.3),
        'none': ('--shot 3,a.png', {}, 3.3),
        # without Done: to the open tile, and out of sight just before the end
        'left': (NOTE.format(2.3) + type_(3, 'h', 'i') + '--state 3.4,3', {}, 5),
        'gone': (NOTE.format(2.3) + type_(3, 'h', 'i') + '--state 3.4,2', {}, 3.7),
        # a finger that rests in the text and moves a little must not select anything
        'rest': ('--hold 2.3,130,560,133,563,0.4 ' + type_(3.4, 'h', 'done'), {'note.a': new_long}, 5),
        # backspace held, left sideways, then tapped once
        'slide': (NOTE.format(2.3) + f'--hold 3,{KEYS["back"][0]},{KEYS["back"][1]},400,300,0.8 ' + type_(5, 'back'), {'note.a': new_long}, 6.5),
        'twice': ('--tap 2.3,107,378 --tap 2.9,107,378 --tap 2.9,107,378', {}, 4.5),
        'work': ('--tap 2.3,107,378 --shot 2.7,a.png --shot 2.9,b.png', {}, 14),
        'stop': ('--tap 2.3,107,378 --tap 2.9,107,378 --shot 3.8,a.png', {}, 4.2),
        'hidden': ('--tap 2.3,107,378 --state 2.6,2', {}, 14),
    }
    with ThreadPoolExecutor(4) as pool: got = dict(zip(jobs, pool.map(lambda n: run(n, jobs[n][0], jobs[n][1], jobs[n][2]), jobs)))
    bad = [b for g in got.values() for b in g[2]]
    pic = lambda s, *box: Image.open(out / 'core' / s).convert('RGB').crop(box or (10, 56, 758, 912))
    same = lambda a, b, *box: not ImageChops.difference(pic(a, *box), pic(b, *box)).getbbox()
    want = {'type': {'note.a': 'Hió'.encode()}, 'cut-save': {'note.a': b'newer', 'note.b': b'newerh'}}
    for n, w in want.items():
        if got[n][0] != w: bad.append(f'{n}: saved {got[n][0]}')
    last = lambda n: max((b for b in got[n][0].values() if b is not None), key=lambda b: b != b'Dinner at seven', default=None)
    for n in ('left', 'gone'):
        if last(n) != b'hi': bad.append(f'{n}: the note is lost: {got[n][0]}')
    t = last('rest') or b''
    if t.replace(b'h', b'', 1) != b'Dinner at seven': bad.append(f'rest: typing took text away: {t}')
    a, b = sorted(len(x or b'') for x in (*got['slide'][0].values(), b'')[:2])
    if not (0 < b < 15 and b - a == 1): bad.append(f"slide: the tap on backspace is lost: {got['slide'][0]}")
    if got['twice'][1].count('a second thread starts') != 1 or 'second thread: None' not in got['twice'][1]: bad.append('twice: a second tap on Stop starts new work')
    if not same('tile/a.png', 'none/a.png', 10, 800, 758, 912): bad.append('tile: the keyboard stays without a field')
    if not same('type/c.png', 'none/a.png', 10, 800, 758, 912) or not same('type/c.png', 'none/a.png', 10, 56, 758, 460): bad.append('type: the page is not back in its place')
    if same('number/a.png', 'number/b.png'): bad.append('number: the keyboard stays')
    for n in ('newer-a', 'cut'):
        if not same('kept/a.png', f'{n}/a.png'): bad.append(f'{n}: another note than the newer one')
    if not same('junk/a.png', 'none/a.png') or same('kept/a.png', 'none/a.png'): bad.append('a damaged note is shown, or a good one is not')
    for n in ('work', 'hidden'):
        if 'second thread: Some(33860)' not in got[n][1]: bad.append(f'{n}: no result from the second thread')
    if 'second thread: None' not in got['stop'][1]: bad.append('stop: the work goes on')
    if same('work/a.png', 'work/b.png'): bad.append('work: the picture stands still')
    return bad


def car():
    """the Car page against the simulator's firewall, with the real sites behind it: needs the internet"""
    GO, SHOW = '--tap 1.6,118,266 ', '--tap 1.6,130,556 '
    both = lambda t: [f'raw.githubusercontent.com: {t}', f'api.open-meteo.com: {t}']
    twice = GO + '--tap 1.9,118,266 '
    jobs = {      # arguments, seconds, texts in the log, texts not in it
        'online': (twice + '--shot 23.5,a.png', 24, [*both('Works'), 'asked for', 'given back', 'open for this app'], ['all programs']),
        'hidden': (GO + '--state 2,2', 24, both('Works'), []),
        'blocked': (GO + '--net blocked', 8, both('Blocked by the unit (10013)'), []),
        'offline': (GO + '--net offline', 8, both('No connection: the address is not found'), []),
        'wrong': (GO + '--net wrong', 24, ['api.open-meteo.com: Certificate refused (56)'], ['Works']),
        'date': (GO + '--date 2020-01-01', 24, both("Certificate refused: the unit's date is 2020-01-01"), ['Works']),
        'silent': (GO + '--net silent', 26, ['raw.githubusercontent.com: Too slow: stopped after 20 s', 'tries 2'], ['Works']),
        'wide': (GO + '--net wide', 24, [*both('Works'), 'open for all'], []),
        'slow': (GO + '--net slow', 26, both('No connection: the address lookup got no answer in 10 s'), []),
        'cut': (GO + '--net cut', 24, ['raw.githubusercontent.com: The download was cut off'], ['raw.githubusercontent.com: Works']),
        'gps-half1': (SHOW + '--gps-refuses callback --gps 55.6,13', 3, ['is not wanted', 'nobody waits'], ['a position came']),
        'gps-half2': (SHOW + '--gps-refuses request --gps 55.6,13', 3, ['is not wanted', 'nobody waits'], ['a position came']),
        'no-dll': (GO + '--without ws2.dll --without fwpuclnt.dll --without qtvictoriaif.dll', 4, both('The unit has no sockets'), ['Works']),
        'gps': (SHOW + '--gps 55.60512,-13.00073 --shot 3.5,a.png --tap 3.7,130,556', 4.5, ['a position came', 'stopped after'], ['55.6', '13.0007']),
        'gps-hidden': (SHOW + '--gps 55.60512,-13.00073 --state 3.5,3', 4.5, ['a position came', 'is not wanted'], []),
        'gps-page': (SHOW + '--gps 55.60512,-13.00073 ' + tab(3.5, 'about'), 4.5, ['a position came', 'is not wanted'], []),
        'gps-none': (SHOW + '--without qtvictoriaif.dll --shot 2.5,a.png', 3, ['QtVictoriaIF.dll: error'], ['a position came']),
        'gps-junk': (SHOW + '--gps 200,500 --shot 3.5,a.png', 4, ['numbers came that are no position'], []),
    }
    def run(name):
        args, end, want, never = jobs[name]
        d = out / 'car' / name
        (d / 'root').mkdir(parents=True)
        args = re.sub(r'(?<=,)(\w+\.png)', lambda m: str(d / m[1]), args)
        p = subprocess.run([str(SIM), str(pkg / 'showcase.exe'), '--root', str(d / 'root'), *f'{FULL}{tab(1, "car")}{args} --exit-after {end}'.split()], capture_output=True, text=True, timeout=60)
        log = p.stdout + p.stderr
        (d / 'log.txt').write_text(log)
        bad = [ln for ln in log.splitlines() if 'PROBLEM' in ln or 'ERROR' in ln or 'panick' in ln] + [f'no {t!r}' for t in want if t not in log] + [f'{t!r} in the log' for t in never if t in log]
        if 'given back' in log and log.count('given back') != 2 and name != 'silent': bad.append('the way out is not given back once for each site')
        return [f'{name}: {b}' for b in bad]
    with ThreadPoolExecutor(4) as pool: return [b for g in pool.map(run, jobs) for b in g]


def screens():
    """every page by its name, checked for what sim/ihu_look.py knows to be mistakes, in two looks"""
    sys.path.insert(0, str(SIM.parent))
    import ihu_look
    app = Path(__file__).resolve().parents[1]
    jobs = {
        'first': ['tile', 'look tile', 'full', 'look', 'tap Pressed 0', 'expect Pressed 1', 'tap Göteborg', 'look open', 'tap Ghent', 'expect Ghent', 'tap Note', 'type Hej 1', 'look typing', 'tap Done', 'tap A number', 'type 5.5', 'look number', 'tap Done', 'scroll down', 'look end'],
        'rest': ['full', *(s for t in ('Motion', 'Gauges', 'Lists', 'Theme', 'Car', 'About') for s in (f'tap {t}', f'look {t}'))],
        'light': ['full', 'tap Theme', 'tap Light', 'tap Teal', *(s for t in ('Controls', 'Motion', 'Gauges', 'Lists', 'Theme', 'Car', 'About') for s in (f'tap {t}', f'look {t}'))],
    }
    def one(name):
        d = out / 'screens' / name
        log, _ = ihu_look.run(app, jobs[name], d)
        (d / 'log.txt').write_text(log)
        return [f'{name}: {ln}' for ln in log.splitlines() if re.search('PROBLEM|ERROR|panick|Traceback', ln)] + [f'{name}/{f.stem}: {m}' for f in sorted(d.glob('*.json')) for m in ihu_look.mistakes(f, app)]
    with ThreadPoolExecutor(3) as pool: return [b for g in pool.map(one, jobs) for b in g]


def loop():
    """starts that fail right after the unit's own must not go on for ever"""
    sys.path.insert(0, str(SIM.parent))
    import ihu_loop
    return ihu_loop.check(pkg, out / 'loop')


def http():
    """src/http.rs by itself: answers cut at every place"""
    exe = out / 'http-test'
    p = subprocess.run(['rustc', '--edition', '2021', '--test', 'src/http.rs', '-o', str(exe.resolve())], cwd=Path(__file__).resolve().parents[1], capture_output=True, text=True)
    p = p if p.returncode else subprocess.run([str(exe.resolve())], capture_output=True, text=True)
    return [(p.stdout + p.stderr)[-600:]] if p.returncode else []


def pictures():
    from PIL import Image, ImageChops
    px = lambda s, x, y: Image.open(out / s).convert('RGB').getpixel((x, y))
    same = lambda a, b: not ImageChops.difference(Image.open(out / a).convert('RGB'), Image.open(out / b).convert('RGB')).getbbox()
    bare, bad = px('tile/a.png', 2, 2), []
    # nothing outside the place the HMI gave
    for s, (x0, y0, x1, y1) in {'tile/a.png': (8, 320, 756, 896), 'controls/a.png': (10, 56, 758, 912)}.items():
        im = Image.open(out / s).convert('RGB')
        im.paste(bare, (x0, y0, x1, y1))
        if len(im.getcolors(1 << 20)) != 1:
            bad.append(f'{s}: something is drawn outside the place')
    if px('tile/b.png', 300, 70) == bare: bad.append('tile/b.png: full screen is not filled')
    if px('tile/c.png', 300, 900) != bare: bad.append('tile/c.png: remains of the full screen')
    if sum(px('controls/a.png', 20, 65)) > 300 or sum(px('controls/b.png', 20, 65)) < 600: bad.append('the light colours do not come on')
    for a, b in (('controls/b.png', 'controls/c.png'), ('motion/a.png', 'motion/b.png'), ('motion/b.png', 'motion/c.png'),
                 ('gauges/a.png', 'gauges/b.png'), ('lists/a.png', 'lists/b.png')):
        if same(a, b): bad.append(f'{a} and {b} are the same')
    part = lambda s, *box: Image.open(out / s).convert('RGB').crop(box)
    alike = lambda a, b, *box: not ImageChops.difference(part(a, *box), part(b, *box)).getbbox()
    accent = lambda c: c[2] > 220 and c[2] - c[1] > 40
    for box in ((40, 150, 270, 200), (660, 305, 730, 345), (10, 450, 758, 800)):   # the count, the per cent, the choice
        if not alike('kept/a.png', 'kept/b.png', *box): bad.append(f'kept: {box} was reset')
        if alike('controls/a.png', 'kept/a.png', *box): bad.append(f'kept: nothing was set in {box}')
    if not accent(px('chosen/a.png', 600, 374)): bad.append('chosen/a.png: no row is chosen')
    if not accent(px('chosen/b.png', 600, 458)) or accent(px('chosen/b.png', 600, 374)): bad.append('chosen/b.png: another row is chosen now')
    if any(accent(px('chosen/c.png', 600, y)) for y in range(180, 800, 20)): bad.append('chosen/c.png: a row is still chosen')
    # Row 3 is gone: Row 4 is fourth again, as it was before the new row came in at the top
    if not alike('chosen/b.png', 'chosen/c.png', 40, 260, 400, 410) or not alike('chosen/z.png', 'chosen/c.png', 40, 430, 400, 480): bad.append('chosen/c.png: the wrong row was removed')
    # the second new row is at the top, the first one below it
    if ImageChops.difference(part('chosen/c.png', 40, 260, 150, 320), part('chosen/e.png', 40, 344, 150, 404)).getbbox(): bad.append('chosen/e.png: the new row is not at the top')
    if not any(min(px('tile/a.png', x, y)) > 190 for x in range(160, 400) for y in range(395, 440)): bad.append('tile/a.png: no title in the banner')
    light = lambda c: min(c) > 150 and max(c) - min(c) < 25
    if sum(any(light(px('gauges/a.png', x, y)) for x in range(130, 290)) for y in range(200, 360)) < 45: bad.append('gauges/a.png: the number in the dial is too small')
    for s in 'abcd':
        if any(accent(px(f'curves/{s}.png', x, 342)) for x in (*range(20, 160, 4), *range(722, 758, 4))): bad.append(f'curves/{s}.png: elastic leaves its lane')
    grey = lambda c: abs(c[0] - 185) < 12 and abs(c[1] - 177) < 12 and abs(c[2] - 196) < 12
    if any(grey(c) for c in part('curves/f.png', 230, 590, 450, 740).getdata()): bad.append('curves/f.png: dots on the closing card')
    if alike('bars/b.png', 'bars/c.png', 410, 60, 740, 480) or alike('bars/a.png', 'bars/b.png', 410, 60, 740, 480): bad.append('bars: they jump')
    return bad


def qml():
    from PySide6.QtCore import QObject, QPoint, Qt, QUrl, Slot
    from PySide6.QtGui import QGuiApplication
    from PySide6.QtQuick import QQuickView
    from PySide6.QtTest import QTest
    app = QGuiApplication([])
    view, got = QQuickView(), []

    class Take(QObject):
        @Slot(int, int, int)
        def take(self, *a): got.append(a)
    take = Take()
    view.setSource(QUrl.fromLocalFile(str((pkg / 'qml/main.qml').resolve())))
    root = view.rootObject()
    if not root:
        return ['main.qml does not load']
    root.touched.connect(take.take)
    for k, v in (('placeX', 10), ('placeY', 56), ('placeWidth', 748), ('placeHeight', 856)):
        root.setProperty(k, v)
    view.show()
    app.processEvents()
    QTest.mousePress(view, Qt.LeftButton, Qt.NoModifier, QPoint(100, 200))
    QTest.mouseMove(view, QPoint(120, 260))
    QTest.mouseRelease(view, Qt.LeftButton, Qt.NoModifier, QPoint(120, 260))
    QTest.mouseClick(view, Qt.LeftButton, Qt.NoModifier, QPoint(100, 20))      # outside the place
    kinds = [a[0] for a in got]
    if got[:1] != [(1, 100, 200)] or got[-1:] != [(0, 120, 260)] or kinds.count(1) != 1:
        return [f'touches from main.qml: {got}']
    return []


shutil.rmtree(out, ignore_errors=True)
with ThreadPoolExecutor(5) as pool:
    results = dict(zip(SCENES, pool.map(scene, SCENES)))
with ThreadPoolExecutor(5) as pool:
    results |= zip(('crash', 'theme', 'core', 'screens', 'loop'), pool.map(lambda f: f(), (crash, theme, core, screens, loop)))
results['car'] = car()
results['http'] = http()
results['qml'] = qml()
results['pictures'] = pictures() if not any(results.values()) else ['not looked at']
for name, bad in results.items():
    print('PASS' if not bad else 'FAIL', name, *bad, sep='  ')
sys.stdout.flush()
os._exit(int(any(results.values())))
