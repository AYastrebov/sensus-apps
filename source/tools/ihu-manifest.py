#!/usr/bin/env python3
"""app.conf -> ManifestFile.ini (and store.json) by the start rules in docs/packaging.md: UTF-16 with a byte-order mark,
plain line feeds, no service (the unit would start it at every boot, and a crash then restarts it for ever), AppStatus "Debug", a PackageID in 0x50-0xFF, and only icons and programs that are in the package.

  ihu-manifest.py app.conf package-folder/
"""
import json
import re
import sys
from pathlib import Path

NAMES = '''ARABIC BULGARIAN CHINESE_SIMPLIFIED CHINESE_TRADITIONAL CHINESE_MANDARIN CZECH DANISH DUTCH ENG_AU ENG_UK ENG_US
ESTONIAN FINNISH FLEMISH FRENCH_CA FRENCH_EU GERMAN GREEK HUNGARIAN ITALIAN JAPANESE KOREAN LATVIAN LITHUANIAN NORWEGIAN POLISH
PORT_BR PORT_EU ROMANIAN RUSSIAN SLOVAK SLOVENE SPANISH_EU SPANISH_US SWEDISH THAI TURKISH'''.split()
# misspelt as in the unit's own packages
SPOKEN = '''ARABIC CHINESE_SIMPLIED CHINESE_TRADITIONAL DANISH DUTCH ENG_AU ENG_UK ENG_US FINNISH FLEMMISH FRENCH_CA FRENCH_EU
GERMAN ITALIAN JAPANESE KOREAN PORT_BR PORT_EU RUSSIAN SPANISH_EU SPANISH_US SWEDISH'''.split()

KEYS = set('PackageID PartNumber ApplicationName Category ViewProcess Version VersionName MemoryKB AudioPriority Author Summary IHU'.split())


def main(conf, folder):
    c = {}
    for ln in Path(conf).read_text(encoding='utf-8').splitlines():
        k, eq, v = ln.split(';', 1)[0].partition('=')
        if eq:
            c[k.strip()] = v.strip()
    unknown = c.keys() - KEYS
    if any(k.lower().startswith('service') for k in unknown):
        sys.exit('no services: the unit starts them at every boot, and one that crashes makes it restart again and again')
    if unknown:
        sys.exit(f'{conf}: not known: {", ".join(sorted(unknown))}')
    pid = int(c['PackageID'], 0)
    if not 0x50 <= pid <= 0xFF:
        sys.exit(f'PackageID {pid:#x} is outside 0x50-0xFF')
    if not re.fullmatch(r'\d{8}[A-Z]{2}', c['PartNumber']):
        sys.exit('PartNumber must be 8 digits and 2 letters')
    files = {'ViewProcessName': c['ViewProcess'], 'IconPath': 'app_pane.png', 'IconPathOTA': 'icon.png',
             'IconPathMinimized': 'mini.png', 'AppIcon': 'tile.png'}
    for f in files.values():
        if not (Path(folder) / f).is_file():
            sys.exit(f'{f} is not in {folder}')
    others = [p.name for p in Path(folder).rglob('*') if p.is_file() and p.read_bytes()[:2] == b'MZ' and p != Path(folder) / c['ViewProcess']]
    if others:
        sys.exit(f'{", ".join(others)}: a package holds one program, the one that the build has checked for the processor of the IHU 3.0')
    name = c['ApplicationName']
    q = lambda k, v: f'{k} = "{v}"'
    out = ['[Common]', 'FormatVersion = 4', f'PackageID = 0x{pid:08X}', q('PartNumber', c['PartNumber']),
           q('ApplicationName', name), q('LegacyName', name), 'QtVersionRequirement = 511',
           f'ApplicationCategory = {c.get("Category", 3)}', 'EnableMaximizedTile = 1',
           f'AudioOutputPriority = {c.get("AudioPriority", 1)}', f'ApplicationVersion = {int(c["Version"])}',
           f'UseApplicationMemory = {c.get("MemoryKB", 10240)}']
    out += [q(k, files[k]) for k in ('ViewProcessName', 'IconPath', 'IconPathOTA', 'IconPathMinimized')]
    for lang in NAMES:
        out += ['', f'[ApplicationName{lang}]', q('ApplicationName', name)]
    for lang in SPOKEN:
        out += ['', f'[TTSName{lang}]', q('ApplicationNameTTS', name)]
    out += ['', '[Framework]', q('BuildVersion', 'v' + c['VersionName']), q('IhuGenerations', 'ALL'), q('AppStatus', 'Debug'), q('AppIcon', files['AppIcon']), 'EnableAnalytics = false',
            q('ProjectApplicationName', name), '']
    (Path(folder) / 'ManifestFile.ini').write_bytes(b'\xff\xfe' + '\n'.join(out).encode('utf-16-le'))
    store = {'version': c['VersionName'], 'summary': c['Summary'], 'author': c['Author'], 'ihu': c['IHU'].split()}
    (Path(folder) / 'store.json').write_text(json.dumps(store, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    print(f'manifest: {name}, 0x{pid:08X}, version {c["VersionName"]} ({c["Version"]})')


if __name__ == '__main__':
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(*sys.argv[1:])
