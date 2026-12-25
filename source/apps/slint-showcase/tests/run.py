#!/usr/bin/env python3
"""Runs the built package in sim/ihu-tile-sim.py, several scenes at a time, app/qml/main.qml in the PC's Qt, and the logic by itself on the PC.

  run.py package-folder/ output-folder/ [NAME ...]      NAME: only the tests whose name starts so, such as car

USE has what a person does, by the names on the screen (sim/ihu_look.py has the steps), and every `look` in it is checked for mistakes. DRAWN has
what only the pixels tell, TIMED what must happen at a certain moment. Put a new test into the first of them that can hold it.
This shows that the program works against stand-ins for Qt and the HMI. It does not show that a car accepts it."""
import json
import os
import re
import shutil
import struct
import subprocess
import sys
import time
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
os.environ.setdefault('QT_QUICK_BACKEND', 'software')
pkg, out, only = Path(sys.argv[1]), Path(sys.argv[2]), tuple(sys.argv[3:])
APP = Path(__file__).resolve().parents[1]
SIM = APP.parents[1] / 'sim/ihu-tile-sim.py'
sys.path.insert(0, str(SIM.parent))
import ihu_look  # noqa: E402
import ihu_loop  # noqa: E402
import ihu_trouble  # noqa: E402

DATA = 'HDD3/Qt/0x000000B5/data'
PAGES = ('Controls', 'Motion', 'Gauges', 'Lists', 'Theme', 'Car', 'About')
WRONG = re.compile('PROBLEM|ERROR|NOT |panick|Traceback')


def record(n, text): return b'IHU1' + struct.pack('<III', n, len(text), zlib.crc32(struct.pack('<II', n, len(text)) + text)) + text
def text(b): return b[16:] if b[:4] == b'IHU1' and record(struct.unpack('<I', b[4:8])[0], b[16:]) == b else None
def saved(d, name): return {f.name: text(f.read_bytes()) for f in (d / 'root' / DATA).glob(name + '.[ab]')}
def newest_of(d, name): return max(((struct.unpack('<I', f.read_bytes()[4:8])[0], text(f.read_bytes())) for f in (d / 'root' / DATA).glob(name + '.[ab]')), default=(0, None))[1]
def app_log(d):
    """what a tester would pass on: without the lines that tell the simulator what is on the screen"""
    return '\n'.join(ln for ln in (d / 'root' / DATA / 'view.log').read_text(errors='replace').splitlines() if '[see]' not in ln)
def value(d, look, name): return next(t['value'] for t in json.loads((d / f'{look}.json').read_text())['things'] if t['name'] == name and t['kind'] not in ('text', 'touch'))
def place(d, look, name): return next(t['at'] for t in json.loads((d / f'{look}.json').read_text())['things'] if t['name'] == name)


def picture(f, *box):
    from PIL import Image
    im = Image.open(f).convert('RGB')
    return im.crop(box) if box else im


def alike(a, b, *box):
    from PIL import ImageChops
    return not ImageChops.difference(picture(a, *box), picture(b, *box)).getbbox()


def folder(name, files={}):
    d = out / name.replace(': ', '/').replace(' ', '-').replace(',', '')
    (d / 'root' / DATA).mkdir(parents=True)
    (d / 'root/UH1').mkdir()                                       # a USB stick
    for f, b in files.items(): (d / 'root' / DATA / f).write_bytes(b)
    return d


# ---- what a person does ----
# name -> steps; then optionally: files before the start, simulator arguments, a check of the folder that returns True or what it found
OLD, NEW = record(6, b'older'), record(7, b'newer')
note = lambda want: lambda d: value(d, 'note', 'Note') == want or f"the note is {value(d, 'note', 'Note')!r}"
SHOW_NOTE = ['full', 'tap Note', 'look note']
FAR = record(1, b'2 2 2')
DOWN = ['scroll down', 'scroll down', 'scroll down']
USE = {
    'tile': (['tile', 'look tile', 'tap Open full screen', 'expect Pressed 0', 'tile', 'expect Open full screen'],),
    'buttons': (['full', 'look', 'tap Pressed 0', 'tap Pressed 1', 'expect Pressed 2'],),
    'finger taken away': (['full', 'steal Pressed 0', 'expect Pressed 0', 'tap Pressed 0', 'expect Pressed 1'],),
    'slider': (['full', 'expect 40%', 'slide 0 Level', 'expect 0%', 'expect-not 40%', 'slide 1 Level', 'expect 100%'],),
    'choice from a list': (['full', 'tap Göteborg', 'look open', 'tap Ghent', 'expect Ghent', 'expect-not Torslanda'],),
    'stepper': (['full', *['tap More degrees'] * 7, 'expect 28', 'expect-disabled More degrees', *['tap Less degrees'] * 2, 'expect 26'],),
    'keyboard': (['full', 'tap Note', 'expect Backspace', 'look typing', 'type Hió 1', 'tap Backspace', 'tap Done', 'expect Hió', 'expect-not Backspace'], {}, (),
                 lambda d: newest_of(d, 'note') == 'Hió '.encode() or saved(d, 'note')),
    'number pad': (['full', 'tap A number', 'look number', 'type 5.5', 'tap Done', 'expect 5.5', 'expect-not Backspace', 'look end'],),
    # the page makes room for the keyboard, and is back in its place after it
    'keyboard gives the page back': (['full', 'scroll down', 'scroll down', 'look before', 'tap A number', 'look during', 'tap Done', 'look after'], {}, (),
                                    lambda d: place(d, 'before', 'Note') == place(d, 'after', 'Note') != place(d, 'during', 'Note') or [place(d, n, 'Note') for n in ('before', 'during', 'after')]),
    'keyboard closes with the page': (['full', 'tap Note', 'expect Backspace', 'tile', 'expect-not Backspace', 'full', 'expect-not Backspace'],),
    'curves run and the card opens': (['full', 'tap Motion', 'look', 'tap Tap', 'expect Tap to close', 'look open', 'tap Tap to close', 'expect-not Tap to close'],),
    'gauges': (['full', 'tap Gauges', 'expect 62', 'look', 'tap High', 'expect 95', 'tap Low', 'expect 10', 'expect-not 95'],),
    'rows': (['full', 'tap Lists', 'look', 'tap Row 3', 'expect-on Row 3', 'tap Row 3', 'expect-off Row 3', 'tap Row 3', 'tap Add a row', 'expect Row 41, new', 'expect-on Row 3', 'expect-off Row 2', 'look chosen',
              'tap Remove', 'expect-not Row 3', 'expect Row 2', 'expect Row 4', 'expect-off Row 4', 'scroll down', 'expect-not Row 41', 'tap Add a row', 'expect Row 42, new', 'expect Row 41, new'],),
    'theme': (['full', 'tap Theme', 'look', 'tap Night', 'tap Blue', 'expect Colour: Blue', 'tap Square', 'look blue'], {}, (), lambda d: b'2 2 2' in saved(d, 'look').values() or saved(d, 'look')),
    'theme after a start': (['full', 'tap Theme', 'expect Colour: Blue', 'expect-on Blue', 'look'], {'look.a': FAR}, (), lambda d: picture(d / 'step5.png').getpixel((14, 60)) == (0, 0, 0) or 'night is not black'),
    'theme of version 0.1.3': (['full', 'tap Theme', 'expect Colour: Blue'], {'settings.txt': b'2 2 2'}),
    'car page at rest': (['full', 'tap Car', 'expect Not asked for', 'look'],),
    'about': (['full', 'tap About', 'look', 'wait 2', 'expect  fps, ', 'expect 748 x 856 at 10, 56'],),
    'light': (['full', 'tap Theme', 'tap Light', 'tap Teal', *(s for t in PAGES for s in (f'tap {t}', f'look {t}'))],),
    'every page on an A15': (['tile', 'full', *(f'tap {t}' for t in PAGES), 'expect  fps, ', 'hide', 'tile', 'expect Open full screen'], {}, ('--cpu', 'a15')),
    # notes
    'note: none': (SHOW_NOTE, {}, (), note('')),
    'note: newer in b': (SHOW_NOTE, {'note.a': OLD, 'note.b': NEW}, (), note('newer')),
    'note: newer in a': (SHOW_NOTE, {'note.a': NEW, 'note.b': OLD}, (), note('newer')),
    'note: a save was cut': ([*SHOW_NOTE, 'type h', 'tap Done'], {'note.a': NEW, 'note.b': record(8, b'lost by the cut')[:-4]}, (),
                             lambda d: note('newer')(d) is True and saved(d, 'note') == {'note.a': b'newer', 'note.b': b'newerh'} or saved(d, 'note')),
    'note: damaged': (SHOW_NOTE, {'note.a': b'IHU1' + b'\xff' * 40, 'note.b': record(3, b'\xff\xfe')}, (), note('')),
    'note: without Done': (['full', 'tap Note', 'type hi', 'tile'], {}, (), lambda d: saved(d, 'note') == {'note.a': b'hi'} or saved(d, 'note')),
    'note: a full disk': (['full', 'tap Note', 'type hi', 'tap Done', 'wait 1', 'expect hi', 'tap Gauges', 'expect 62'], {}, ('--fail', 'disk'), lambda d: saved(d, 'note') == {} or saved(d, 'note')),
    # the second thread
    'thread: result': (['full', 'tap Start', 'expect Counting primes', 'look a', 'wait 0.5', 'look b', 'wait 9', 'expect 33860 primes', 'expect Start'], {}, (),
                       lambda d: not alike(d / 'a.png', d / 'b.png') or 'the picture stands still during the work'),
    'thread: stop': (['full', 'tap Start', 'tap Stop', 'expect Stopped', 'expect Start', 'tap Start', 'expect Counting primes'],),
    'thread: hidden': (['full', 'tap Start', 'hide', 'wait 9', 'full', 'expect 33860 primes'],),
    'thread: none to be had': (['full', 'tap Start', 'expect No thread', 'expect Start', 'tap Car', 'tap Start', 'expect GitHub', 'expect Open-Meteo', 'expect No thread', 'tap Start', 'expect No thread'], {}, ('--fail', 'thread')),
    # the position; the log goes to other people, so never there
    'gps: shown': (['full', 'tap Car', 'tap Show', 'expect 55.60512° N, 13.00073° W', 'wait 0.5', 'look', 'tap Stop', 'expect Show'], {}, ('--gps', '55.60512,-13.00073'),
                   lambda d: 'a position came' in app_log(d) and not re.search(r'55\.6|13\.0', app_log(d)) or 'the log has the position, or no word of one'),
    'gps: south and east': (['full', 'tap Car', 'tap Show', 'expect 33.00005° S, 0.50000° E'], {}, ('--gps', '-33.00005,0.5')),
    'gps: junk': (['full', 'tap Car', 'tap Show', 'expect The numbers are no position'], {}, ('--gps', '200,500')),
    'gps: not there': (['full', 'tap Car', 'tap Show', 'expect This unit does not give it', 'expect Show'], {}, ('--without', 'qtvictoriaif.dll')),
    **{f'gps: {half} refused': (['full', 'tap Car', 'tap Show', 'expect This unit does not give it', 'wait 1.5', 'expect-not 55.6'], {}, ('--gps', '55.6,13', '--gps-refuses', half)) for half in ('callback', 'request')},
    'gps: ends with the page': (['full', 'tap Car', 'tap Show', 'expect 55.6', 'tap About', 'tap Car', 'expect Show'], {}, ('--gps', '55.6,13')),
    'gps: ends when the app is hidden': (['full', 'tap Car', 'tap Show', 'expect 55.6', 'hide', 'wait 1'], {}, ('--gps', '55.6,13')),
    'night: like the car': (['full', 'tap Theme', 'tap Day and night like the car', 'expect The car says: day', 'expect-not Dark', 'look day', 'hide', 'full', 'expect The car says: night', 'look night', 'tap Day and night like the car', 'expect Dark', 'look own'],
                            {}, ('--car', 'dusk'), lambda d: [picture(d / f'{n}.png').getpixel((14, 60))[0] for n in ('day', 'night', 'own')] == [239, 0, 41] or [picture(d / f'{n}.png').getpixel((14, 60)) for n in ('day', 'night', 'own')]),
    'night: kept, with the own look': (['full', 'tap Theme', 'expect The car says: night', 'tap Day and night like the car', 'expect Light'], {'follow.a': record(1, b'1 1'), 'look.a': record(1, b'2 0 0')}, ('--car', 'night'),
                                       lambda d: b'0 1' in saved(d, 'follow').values() and b'1 0 0' in saved(d, 'look').values() or (saved(d, 'follow'), saved(d, 'look'))),
    'night: saved once it works': (['full', 'tap Theme', 'tap Day and night like the car', 'wait 1.2', 'expect-on Day and night like the car'], {}, (), lambda d: saved(d, 'follow') == {'follow.a': b'1 0'} or saved(d, 'follow')),
    'night: the user\'s own look is what gets saved': (['full', 'tap Theme', 'expect The car says: night', 'tap Blue', 'wait 1', 'tap Controls', 'expect-disabled Dark colours'], {'follow.a': record(1, b'1 1'), 'look.a': record(1, b'1 0 0')}, ('--car', 'night'),
                                                     lambda d: newest_of(d, 'look') == b'1 2 0' or saved(d, 'look')),
    'night: the mark goes when all is well': (['full', 'tap Theme', 'wait 6', 'expect-on Day and night like the car'], {'follow.a': record(1, b'1 0')}, (), lambda d: newest_of(d, 'asking') == b'0' or saved(d, 'asking')),
    'night: the mark goes when the app is hidden': (['full', 'hide', 'wait 0.3'], {'follow.a': record(1, b'1 0')}, (), lambda d: newest_of(d, 'asking') == b'0' or saved(d, 'asking')),
    'night: a full disk': (['full', 'tap Theme', 'tap Day and night like the car', 'expect The disk is full', 'expect-off Day and night like the car'], {}, ('--fail', 'disk'), lambda d: 'asks for the night setting' not in (d / 'log.txt').read_text() or 'it asked without a mark'),
    'night: not there': (['full', 'tap Theme', 'tap Day and night like the car', 'expect This unit does not tell', 'expect-off Day and night like the car', 'expect Dark', 'look', 'wait 1'], {}, ('--without', 'appsettinglib.dll'),
                         lambda d: saved(d, 'follow') == {} or saved(d, 'follow')),
    'night: a damaged choice': (['full', 'tap Theme', 'expect-off Day and night like the car', 'expect Dark'], {'follow.a': record(1, b'1 7')}),
    'gps: ends with the full screen': (['full', 'tap Car', 'tap Show', 'expect 55.6', 'tile', 'full', 'tap Car', 'expect Show'], {}, ('--gps', '55.6,13')),
    # src/car.rs
    'driving: locks the other pages': (['full', 'tap Note', 'tap Done', 'tap Car', *DOWN, 'tap Listen', 'expect Restricted: the car drives (speed level 3)', 'look', 'tap Controls', 'expect Not while driving', 'expect-not Pressed 0', 'look locked',
                                        'tap Car', *DOWN, 'tap Stop listening', 'expect Listen', 'tap Controls', 'expect A number'], {}, ('--car', 'drives')),
    'driving: free': (['full', 'tap Car', *DOWN, 'tap Listen', 'expect Free to use everything (speed level 0)', 'tap Controls', 'expect Pressed 0'],),
    'driving: ends when the app is hidden': (['full', 'tap Car', *DOWN, 'tap Listen', 'expect Restricted: the car drives (speed level 3)', 'hide', 'wait 1', 'full', 'tap Controls', 'expect Pressed 0', 'tap Car', *DOWN, 'expect Listen'], {}, ('--car', 'drives')),
    **{f'driving: {n}': (['full', 'tap Car', *DOWN, 'tap Listen', 'expect This unit does not tell', 'tap Controls', 'expect Pressed 0'], {}, args) for n, args in {'refused': ('--car', 'deaf'), 'not there': ('--without', 'qtvictoriaif.dll')}.items()},
    'unit: read': (['full', 'tap Car', *DOWN, 'expect Not asked for', 'tap Read', 'expect Night', 'expect Number 4', 'look'], {}, ('--car', 'night')),
    'unit: day': (['full', 'tap Car', *DOWN, 'tap Read', 'expect Day', 'expect Number 4'],),
    'unit: does not tell': (['full', 'tap Car', *DOWN, 'tap Read', 'expect This unit does not tell', 'expect-not Number', 'look'], {}, ('--without', 'appsettinglib.dll', '--without', 'qtvictoriaif.dll')),
}
# what the simulator must have heard
HEARD = {'driving: ends when the app is hidden': ['nobody listens for driving'], 'night: a full disk': ['not written: error 112'], 'driving: locks the other pages': ['nobody listens for driving'],
         'gps: shown': ['nobody waits', 'is not wanted'], 'gps: callback refused': ['nobody waits', 'is not wanted'], 'gps: request refused': ['nobody waits', 'is not wanted'],
         'gps: ends with the page': ['nobody waits', 'is not wanted'], 'gps: ends with the full screen': ['nobody waits', 'is not wanted'], 'gps: ends when the app is hidden': ['nobody waits', 'is not wanted'],
         'note: a full disk': ['not written: error 112'],
         'tile': ["tile text 'Slint Showcase'"], 'every page on an A15': ['[host] hidden'], 'thread: stop': ['second thread: None']}


def use(name):
    steps, files, args, check = USE[name] + ({}, (), None)[len(USE[name]) - 1:]
    d = folder(name, files)
    log, code = ihu_look.run(APP, steps, d, args=args)
    (d / 'log.txt').write_text(log)
    bad = [ln for ln in log.splitlines() if WRONG.search(ln)] + [f'exit code {code}'] * bool(code) + [f'no {t!r} in the log' for t in HEARD.get(name, []) if t not in log]
    bad += [f'{f.stem}: {m}' for f in sorted(d.glob('*.json')) for m in ihu_look.mistakes(f, APP)]
    if not bad and check and (found := check(d)) is not True: bad.append(str(found))
    return bad


# ---- what only the pixels, or the log, tell ----
FULL = '--state 0.3,4 '
TAB = dict(zip(map(str.lower, PAGES), range(63, 706, 107)))
tab = lambda t, name: f'--tap {t},{TAB[name]},860 '
accent = lambda c: c[2] > 220 and c[2] - c[1] > 40


def check_place(d):
    bad, bare = [], picture(d / 'a.png').getpixel((2, 2))
    for s, box in {'a.png': (8, 320, 756, 896), 'b.png': (10, 56, 758, 912)}.items():
        im = picture(d / s)
        if im.getpixel((300, box[1] + 14)) == bare: bad.append(f'{s}: the place is not filled')
        im.paste(bare, box)
        if len(im.getcolors(1 << 20)) != 1: bad.append(f'{s}: something is drawn outside the place')
    if picture(d / 'c.png').getpixel((300, 900)) != bare: bad.append('remains of the full screen')
    return bad


def check_title(d):
    im = picture(d / 'a.png')
    return [] if any(min(im.getpixel((x, y))) > 190 for x in range(160, 400) for y in range(395, 440)) else ['no title in the banner']


def check_kept(d):
    bad = []
    for what, box in {'the count': (40, 150, 270, 200), 'the per cent': (660, 305, 730, 345), 'the choices': (10, 450, 758, 800)}.items():
        if alike(d / 'z.png', d / 'a.png', *box): bad.append(f'{what}: nothing was set')
        if not alike(d / 'a.png', d / 'b.png', *box): bad.append(f'{what}: it was reset')
    return bad


def check_colours(d):
    return [] if sum(picture(d / 'a.png').getpixel((20, 65))) < 300 and sum(picture(d / 'b.png').getpixel((20, 65))) > 600 else ['the light colours do not come on']


def check_curves(d):
    bad = [f'{s}.png: elastic leaves its lane' for s in 'abcd' if any(accent(picture(d / f'{s}.png').getpixel((x, 342))) for x in (*range(20, 160, 4), *range(722, 758, 4)))]
    grey = lambda c: abs(c[0] - 185) < 12 and abs(c[1] - 177) < 12 and abs(c[2] - 196) < 12
    if any(grey(c) for c in picture(d / 'f.png', 230, 590, 450, 740).get_flattened_data()): bad.append('dots on the closing card')
    if alike(d / 'a.png', d / 'b.png', 160, 130, 722, 400): bad.append('the curves stand still')
    return bad


def check_dial(d):
    im, light = picture(d / 'z.png'), lambda c: min(c) > 150 and max(c) - min(c) < 25
    bad = ['the number in the dial is too small'] * (sum(any(light(im.getpixel((x, y))) for x in range(130, 290)) for y in range(200, 360)) < 45)
    bars = (410, 60, 740, 480)
    return bad + ['the bars jump'] * (alike(d / 'b.png', d / 'c.png', *bars) or alike(d / 'a.png', d / 'b.png', *bars))


def check_idle(d):
    # the dial moves for a part of the time only. A slow PC draws less, never more, so this does not depend on its speed.
    n = [1000 * int(m[1]) / int(m[2]) for m in re.finditer(r'(\d+) frames in (\d+) ms', app_log(d))][-1:]
    return [] if n and 0 < n[0] < 35 else [f'draws {n} times a second']


# name -> simulator arguments, texts that must be in its output, check of the folder
DRAWN = {
    'drawn in its place': ('--state 0.3,3 --shot 1.5,a.png --state 2,4 --shot 3.5,b.png --state 4,3 --state 5,2 --state 6,3 --shot 7,c.png --exit-after 7.5', ['hidden'], check_place),
    'title in the banner': ('--shot 1.5,a.png --exit-after 2', [], check_title),
    # also when another page or the open tile was shown in between
    'settings stay': (FULL + '--shot 0.9,z.png --tap 1,150,180 --tap 1.5,520,690 --drag 2,280,325,420,325 --shot 3.5,a.png ' + tab(4, 'motion') + '--state 5,3 --state 6,4 ' + tab(7, 'controls') + '--shot 8.5,b.png --exit-after 9', [], check_kept),
    'dark and light': (FULL + '--shot 1.5,a.png --tap 3,85,560 --shot 4,b.png --exit-after 4.5', [], check_colours),
    'curves stay in their lanes': (FULL + tab(1, 'motion') + '--tap 2,380,480 --shot 2.2,a.png --shot 2.3,b.png --tap 4,380,480 --shot 4.2,c.png --shot 4.3,d.png --tap 6,135,670 --shot 7,e.png --tap 7.3,135,670 --shot 7.45,f.png --exit-after 8', [], check_curves),
    'dial and bars': (FULL + tab(1, 'gauges') + '--shot 1.8,z.png --tap 2,620,725 --shot 3.5,a.png --tap 4,130,725 --shot 4.15,b.png --shot 6,c.png --exit-after 6.5', [], check_dial),
    'the tile rests': ('--state 0.3,3 --exit-after 11', [], check_idle),
    'no hmi': ('--without iviextension.dll --shot 1.5,a.png --exit-after 2', ['IVIExtension.dll: error', 'state 4', 'first frame'], None),
    'no gles': ('--without libglesv2.dll --exit-after 1.5', ['libGLESv2.dll: error'], None),
}


def simulate(d, args):
    args = re.sub(r'(?<=,)(\w+\.png)', lambda m: str(d / m[1]), args)
    p = subprocess.run([str(SIM), str(pkg / 'showcase.exe'), '--root', str(d / 'root'), *args.split()], capture_output=True, text=True, timeout=90)
    log = p.stdout + p.stderr
    (d / 'log.txt').write_text(log)
    return log, [ln for ln in log.splitlines() if WRONG.search(ln)] + [f'exit code {p.returncode}'] * bool(p.returncode)


def drawn(name):
    args, want, check = DRAWN[name]
    d = folder(name, {'view.log': '[ui] panicked'.encode()})
    log, bad = simulate(d, args)
    bad += [f'no {t!r} in the log' for t in want if t not in log]
    if not (d / 'root/UH1/SlintShowcase.log').exists(): bad.append('the log is not on the USB stick')
    f = d / 'root/UH1/SlintShowcase-before.log'
    if not f.exists() or f.read_bytes() != b'[ui] panicked': bad.append('the log of the run before is not on the USB stick')
    return bad or (check(d) if check else [])


# ---- what must happen at a certain moment ----
END = FULL + '--drag 0.6,380,780,380,80 --drag 1.2,380,780,380,80 '       # to the last cards of the first page
NOTE = '--tap 2.3,380,560 '
KEYS = {'h': (458, 704), 'i': (567, 623), 'back': (705, 784), 'done': (684, 865)}
type_ = lambda t, *keys: ' '.join(f'--tap {t + 0.25 * i:.2f},{KEYS[k][0]},{KEYS[k][1]}' for i, k in enumerate(keys)) + ' '
LONG = b'Dinner at seven'
newest = lambda d: (sorted((struct.unpack('<I', f.read_bytes()[4:8])[0], text(f.read_bytes())) for f in (d / 'root' / DATA).glob('note.[ab]')) or [(0, b'')])[-1][1]
TIMED = {
    # out of sight 0.15 s after the last key, and the end before the 0.7 s after which it would be saved anyway
    'note: saved when the app is hidden': (END + NOTE + type_(3, 'h', 'i') + '--state 3.4,2 --exit-after 3.7', {}, lambda d, log: newest(d) == b'hi' or newest(d)),
    'a resting finger selects nothing': (END + '--hold 2.3,130,560,133,563,0.4 ' + type_(3.4, 'h', 'done') + '--exit-after 5', {'note.a': record(7, LONG)},
                                         lambda d, log: len(newest(d)) == 16 and newest(d).replace(b'h', b'', 1) == LONG or newest(d)),
    'backspace after a slide off it': (END + NOTE + f'--hold 3,{KEYS["back"][0]},{KEYS["back"][1]},400,300,0.8 --exit-after 6.5', {'note.a': record(7, LONG)}, lambda d, log: 0 < len(newest(d)) < 15 or newest(d)),
    'backspace after a slide off it, and a tap': (END + NOTE + f'--hold 3,{KEYS["back"][0]},{KEYS["back"][1]},400,300,0.8 --exit-after 6.5 ' + type_(5, 'back'), {'note.a': record(7, LONG)},
                                                  lambda d, log: (lambda a, b: 0 < b < 15 and b - a == 1 or (a, b))(*sorted(map(len, saved(d, 'note').values())))),
    'two quick taps on Stop': (END + '--tap 2.3,107,378 --tap 2.9,107,378 --tap 2.9,107,378 --exit-after 4.5', {},
                               lambda d, log: log.count('a second thread starts') == 1 and 'second thread: None' in log or 'new work was started, or the old goes on'),
}


def timed(name):
    args, files, check = TIMED[name]
    d = folder(name, files)
    log, bad = simulate(d, args)
    if not bad and (found := check(d, log)) is not True: bad.append(str(found))
    return bad


def damaged():
    """a look that makes no sense leaves the app as it is without one"""
    looks = {'none': {}, 'empty': b'', 'out of range': b'9 9 9', 'no such colour': b'1 6 0', 'negative': b'0 -1 0', 'too short': b'1 2', 'no text': b'\xff\xfe\x00' * 40, 'too great': b'99999999999 0 0'}
    def one(name):
        d = folder(f'damaged look: {name}', {'look.a': record(1, looks[name])} if name != 'none' else {})
        return d, simulate(d, FULL + '--shot 1.5,a.png --exit-after 2')[1]
    with ThreadPoolExecutor(3) as pool: got = dict(zip(looks, pool.map(one, looks)))
    top = (10, 56, 758, 300)
    return [f'{n}: {b}' for n, g in got.items() for b in g[1]] or [f'{n}: it changed the look' for n, g in got.items() if not alike(g[0] / 'a.png', got['none'][0] / 'a.png', *top)]


# ---- the internet: the simulator's firewall, with the real sites behind it ----
GO = FULL + tab(1, 'car') + '--tap 1.6,118,266 '
both = lambda t: [f'raw.githubusercontent.com: {t}', f'api.open-meteo.com: {t}']
CAR = {      # simulator arguments, seconds, texts in the log, texts not in it
    'online, with two taps on Start': (GO + '--tap 1.9,118,266', 24, [*both('Works'), 'asked for', 'given back', 'open for this app'], ['all programs']),
    'hidden': (GO + '--state 2,2', 24, both('Works'), []),
    'blocked': (GO + '--net blocked', 8, both('Blocked by the unit (10013)'), []),
    'offline': (GO + '--net offline', 8, both('No connection: the address is not found'), []),
    'wrong server': (GO + '--net wrong', 24, ['api.open-meteo.com: Certificate refused (56)'], ['Works']),
    'wrong date': (GO + '--date 2020-01-01', 24, both("Certificate refused: the unit's date is 2020-01-01"), ['Works']),
    'silent': (GO + '--net silent', 26, ['raw.githubusercontent.com: Too slow: stopped after 20 s', 'tries 2'], ['Works']),
    'rule for one program does not count': (GO + '--net wide', 24, [*both('Works'), 'open for all'], []),
    'the lookup needs the rule for all': (GO + '--net names', 24, [*both('Works'), 'open for all'], []),
    'one address refused, one dead': (GO + '--net half', 24, [*both('Works'), 'open for all'], []),
    'slow lookup': (GO + '--net slow', 46, both('No connection: the address lookup got no answer in 10 s'), []),
    'cut off': (GO + '--net cut', 24, ['raw.githubusercontent.com: The download was cut off'], ['raw.githubusercontent.com: Works']),
    'no sockets': (GO + '--without ws2.dll --without fwpuclnt.dll --without qtvictoriaif.dll', 4, both('The unit has no sockets'), ['Works']),
    'no random numbers': (GO + '--fail random', 24, both('The unit gives no random numbers'), ['Works']),
}


def deadly():
    """a night setting that ends the app must not do so at every start"""
    d = folder('deadly night', {'follow.a': record(1, b'1 1'), 'look.a': record(1, b'1 0 0')})
    run = lambda n, steps, *args: ihu_look.run(APP, steps, d / n, keep=d / 'root', args=args)[0]
    first = run('first', ['full', 'tap Theme', 'look'], '--car', 'dies')
    again = run('again', ['full', 'tap Theme', 'expect-off Day and night like the car', 'expect Turned off: the app ended', 'expect Light', 'look', 'wait 1'], '--car', 'dies')
    later = run('later', ['full', 'tap Theme', 'expect-off Day and night like the car', 'expect-not Turned off', 'tap Day and night like the car', 'expect The car says: day'])
    bad = ['the simulator did not end the app'] * ('ends the app' not in first) + ['it asks again at the next start'] * ('ends the app' in again)
    bad += [f'the look afterwards: {m}' for f in (d / 'again').glob('*.json') for m in ihu_look.mistakes(f, APP)]
    return bad + [f'{n}: {ln}' for n, log in (('again', again), ('later', later)) for ln in log.splitlines() if WRONG.search(ln)]


def deadly_later():
    """the same for a question that is not the first of its run"""
    d = folder('deadly later', {'follow.a': record(1, b'1 0')})
    run = lambda n, steps, *args: ihu_look.run(APP, steps, d / n, keep=d / 'root', args=args)[0]
    first = run('first', ['full', 'hide', 'full', 'wait 3'], '--car', 'dies-later')
    again = run('again', ['full', 'tap Theme', 'expect-off Day and night like the car', 'expect Turned off: the app ended'], '--car', 'dies-later')
    return ['the simulator did not end the app'] * ('ends the app' not in first) + [ln for ln in again.splitlines() if WRONG.search(ln)]


def short_runs():
    """one run that ends soon after the question may be the ignition; two in a row are taken for the question's fault"""
    d = folder('short runs', {'follow.a': record(1, b'1 0')})
    run = lambda n, steps: ihu_look.run(APP, steps, d / n, keep=d / 'root')[0]
    logs = [run('one', ['full']), run('two', ['full', 'tap Theme', 'expect-on Day and night like the car']), run('three', ['full', 'tap Theme', 'expect-off Day and night like the car', 'expect Turned off'])]
    return [ln for log in logs for ln in log.splitlines() if WRONG.search(ln)]


def late_stick():
    """a USB stick that comes while the app runs gets the log, and gets it again only when there is more in it"""
    d = folder('late stick')
    (d / 'root/UH1').rmdir()
    p = subprocess.Popen([str(SIM), str(pkg / 'showcase.exe'), '--root', str(d / 'root'), '--state', '0.3,3', '--state', '13,2', '--exit-after', '35'], stdout=subprocess.DEVNULL, stderr=subprocess.STDOUT)
    f, seen = d / 'root/UH1/SlintShowcase.log', []
    time.sleep(4); (d / 'root/UH1').mkdir()
    while p.poll() is None:
        t = f.stat().st_mtime_ns if f.exists() else 0
        if t and t not in seen: seen.append(t)
        time.sleep(0.05)
    whole = lambda x: (d / 'root' / DATA / 'view.log').read_bytes().startswith(x) and b'hidden' in x
    bad = ['the stick has no log, or not the last of it'] * (not f.exists() or not whole(f.read_bytes()))
    return bad + [f'the log was written {len(seen)} times'] * (len(seen) != 2)


def letters():
    """Only characters written in a .slint file are in the app: any other that the Rust side shows is a gap on the screen."""
    here = Path(__file__).resolve().parents[1]
    there = {c for f in (here / 'ui').rglob('*.slint') for c in f.read_text()}
    code = '\n'.join(re.sub(r'^\s*//.*|\s// .*', '', ln) for f in (here / 'src').glob('*.rs') for ln in f.read_text().splitlines())
    return [f'{c!r} is in no .slint file' for c in sorted(set(code) - there) if ord(c) > 126]


def online(name):
    args, end, want, never = CAR[name]
    log, bad = simulate(folder(f'online: {name}'), f'{args} --exit-after {end}')
    bad += [f'no {t!r}' for t in want if t not in log] + [f'{t!r} in the log' for t in never if t in log]
    if 'given back' in log and log.count('given back') != 2 and name != 'silent': bad.append('the way out is not given back once for each site')
    return bad


def division():
    """host/rt64.c, which the compiler calls for 64-bit numbers"""
    exe = out / 'rt64'
    p = subprocess.run(['clang', '-w', '-O1', str(APP / 'tests/rt64.c'), '-o', str(exe)], capture_output=True, text=True)
    p = p if p.returncode else subprocess.run([str(exe)], capture_output=True, text=True)
    return [(p.stdout + p.stderr)[-600:]] if p.returncode else []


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
out.mkdir(parents=True)
JOBS = {**{n: lambda n=n: use(n) for n in USE}, **{n: lambda n=n: drawn(n) for n in DRAWN}, **{n: lambda n=n: timed(n) for n in TIMED},
        'damaged look': damaged, 'night: a question that ends the app': deadly, 'night: a later question that ends the app': deadly_later, 'night: runs that end early': short_runs, 'late stick': late_stick, 'trouble': lambda: ihu_trouble.check(pkg, out / 'trouble'), 'loop': lambda: ihu_loop.check(pkg, out / 'loop'),
        'files and threads by themselves': lambda: ihu_look.rust(APP / 'tests/unit.rs', out / 'unit-test'), 'web answers by themselves': lambda: ihu_look.rust(APP / 'src/http.rs', out / 'http-test'),
        'division by itself': division}
def tried(f):
    try: return f()
    except Exception as e: return [f'the test itself failed: {type(e).__name__}: {e}']
results = {}
# TIMED counts on moments, so not much runs beside it; and the sites get few connections at once
for some, n in (([j for j in JOBS if j not in TIMED], 6), (list(TIMED), 3), ([f'online: {n}' for n in CAR], 4)):
    some = [j for j in some if not only or j.startswith(only)]
    with ThreadPoolExecutor(n) as pool: results |= zip(some, pool.map(lambda j: tried(JOBS[j] if j in JOBS else lambda: online(j[8:])), some))
if not only or 'qml'.startswith(only): results['qml'] = tried(qml)
if not only or 'letters'.startswith(only): results['letters'] = tried(letters)
for name, bad in results.items():
    print('PASS' if not bad else 'FAIL', name, *bad, sep='  ')
print(f'{sum(not b for b in results.values())} of {len(results)} passed')
sys.stdout.flush()
os._exit(int(any(results.values()) or not results))
