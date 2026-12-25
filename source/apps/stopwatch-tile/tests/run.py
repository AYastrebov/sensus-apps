#!/usr/bin/env python3
"""Runs the built program in sim/ihu-tile-sim.py, and qml/ in the PC's Qt 6 with a stand-in for the host.

  run.py package-folder/ output-folder/

It does not show that a car accepts the app, or that Qt 5.1 loads the QML."""
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

for k in ('QT_SCALE_FACTOR', 'QT_SCREEN_SCALE_FACTORS', 'QT_FONT_DPI'):
    os.environ.pop(k, None)                               # the desktop's own scaling
os.environ['QT_ENABLE_HIGHDPI_SCALING'] = '0'
os.environ['QT_QPA_PLATFORM'] = 'offscreen'
os.environ.setdefault('QT_QUICK_BACKEND', 'software')
pkg, out = Path(sys.argv[1]), Path(sys.argv[2])
SIM = Path(__file__).resolve().parents[3] / 'sim/ihu-tile-sim.py'
sys.path.insert(0, str(SIM.parent))
import ihu_loop  # noqa: E402
import ihu_trouble  # noqa: E402
LIFE = '--state 0.3,3 --signal 1,wantsFullScreen --state 2,3 --state 3,2 --state 4,3 --exit-after 6 '
SEEN = ['place 8,320 748 x 576, free from 8,499, state 3', 'asking for full screen', 'state 4', 'hidden', 'first frame', "tile text 'Stopwatch'"]
SCENES = {
    'a9': (LIFE + '--cpu a9', SEEN),
    'a15': (LIFE + '--cpu a15', SEEN),
    'no-hmi': ('--without iviextension.dll --exit-after 3', ['IVIExtension.dll: error', 'state 4', 'first frame']),
}


def scene(name):
    args, want = SCENES[name]
    root = out / name / 'root'
    (root / 'UH1').mkdir(parents=True)
    (root / 'HDD3/Qt/0x000000B6/data').mkdir(parents=True)
    (root / 'HDD3/Qt/0x000000B6/data/view.log').write_bytes('the run before'.encode('utf-16-le'))
    p = subprocess.run([str(SIM), str(pkg / 'stopwatch.exe'), '--id', '0xB6', '--root', str(root), *args.split()],
                       capture_output=True, text=True, timeout=60)
    log = p.stdout + p.stderr
    (out / name / 'log.txt').write_text(log)
    bad = [ln for ln in log.splitlines() if re.search('PROBLEM|ERROR|NOT ', ln)] + [f'exit code {p.returncode}'] * bool(p.returncode)
    bad += [f'no {t!r} in the log' for t in want if t not in log]
    if not (root / 'UH1/Stopwatch.log').exists():
        bad.append('the log is not on the USB stick')
    f = root / 'UH1/Stopwatch-before.log'
    if not f.exists() or f.read_bytes() != 'the run before'.encode('utf-16-le'):
        bad.append('the log of the run before is lost')
    return bad


def qml():
    from PySide6.QtCore import QObject, QPoint, Qt, QUrl, qInstallMessageHandler
    from PySide6.QtGui import QColor, QGuiApplication
    from PySide6.QtQuick import QQuickView
    from PySide6.QtTest import QTest
    said, asked, bad = [], [], []
    qInstallMessageHandler(lambda kind, _, text: said.append(text))
    app = QGuiApplication([])
    view = QQuickView()
    view.setResizeMode(QQuickView.SizeRootObjectToView)
    view.resize(768, 1024)
    view.setColor(QColor('#4060a0'))                      # what is behind the window
    view.setSource(QUrl.fromLocalFile(str((pkg / 'qml/main.qml').resolve())))
    root = view.rootObject()
    if not root:
        return ['main.qml does not load', *said]
    root.wantsFullScreen.connect(lambda: asked.append(1))
    now = [2 ** 31 - 3000]                                # the host's clock wraps around during the test

    def wait(ms, step=20):
        for _ in range(ms // step):
            now[0] += step
            root.setProperty('tick', (now[0] + 2 ** 31) % 2 ** 32 - 2 ** 31)
        app.processEvents()

    def place(x, y, w, h, full):
        for k, v in zip(('placeX', 'placeY', 'placeWidth', 'placeHeight', 'full', 'banner'), (x, y, w, h, full, 0 if full else 179)):
            root.setProperty(k, v)
        app.processEvents()

    def tap(name):
        b = root.findChild(QObject, name)
        c = b.mapToScene(b.boundingRect().center())
        QTest.mouseClick(view, Qt.LeftButton, Qt.NoModifier, QPoint(int(c.x()), int(c.y())))

    def expect(what, got, want):
        if got != want: bad.append(f'{what}: {got}, not {want}')

    def shot(name):
        im = view.grabWindow()
        im.save(str(out / f'{name}.png'))
        return im

    wait(100)
    place(8, 499, 748, 397, 0)
    view.show()
    wait(100)
    expect('at first', root.property('clockText'), '00:00.00')
    im = shot('tile-idle')
    expect('picture size', (im.width(), im.height()), (768, 1024))
    expect('inside the tile', im.pixelColor(12, 890).name(), '#181818')
    expect('the banner', im.pixelColor(12, 325).name(), '#181818')
    if not any(im.pixelColor(x, 430).lightness() > 200 for x in range(150, 400)): bad.append('no title in the banner')
    for x, y in ((4, 600), (300, 315), (300, 900)):
        expect(f'outside the tile at {x},{y}', im.pixelColor(x, y).name(), '#4060a0')
    tap('fullScreen')
    expect('asked for full screen', len(asked), 1)
    tap('startStop'); wait(2000); tap('lapReset'); wait(3240); tap('lapReset')
    expect('running over the wrap', root.property('clockText'), '00:05.24')
    shot('tile-running')
    now[0] += 60000; wait(20)                             # hidden for a minute: the host sends no ticks
    expect('after a hidden minute', root.property('clockText'), '01:05.26')
    place(10, 56, 748, 856, 1)
    tap('lapReset')
    expect('laps', root.property('lapCount'), 3)
    tap('startStop'); wait(5000)
    expect('stopped', root.property('clockText'), '01:05.26')
    shot('full-stopped')
    tap('startStop'); wait(1000)
    expect('going on', root.property('clockText'), '01:06.26')
    now[0] += 3600000; wait(20)
    expect('over an hour', root.property('clockText'), '1:01:06.28')
    shot('full-hour')
    tap('startStop'); tap('lapReset')
    expect('Reset asks first', (root.property('asking'), root.property('lapCount')), (True, 3))
    shot('full-sure')
    wait(200); tap('lapReset')
    expect('a double tap wipes nothing', root.property('lapCount'), 3)
    wait(3200); expect('the question goes', root.property('asking'), False)
    tap('lapReset'); tap('startStop'); tap('startStop')
    expect('Start takes the question back', (root.property('asking'), root.property('lapCount')), (False, 3))
    tap('lapReset'); wait(600); tap('lapReset')
    expect('reset', (root.property('clockText'), root.property('lapCount')), ('00:00.00', 0))
    return bad + said


shutil.rmtree(out, ignore_errors=True)
with ThreadPoolExecutor(4) as pool:
    more = pool.submit(ihu_loop.check, pkg, out / 'loop')
    results = dict(zip(SCENES, pool.map(scene, SCENES)))
    results['loop'] = more.result()
results['trouble'] = ihu_trouble.check(pkg, out / 'trouble')
results['qml'] = qml()
for name, bad in results.items():
    print('PASS' if not bad else 'FAIL', name, *bad, sep='  ')
sys.stdout.flush()
os._exit(int(any(results.values())))
