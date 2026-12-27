#!/usr/bin/env python3
"""Is there public source for each package in the store list? The GPL asks for it, and it is easy to forget.

The current version of an app needs a link in README.md to a tag whose app.conf has the same ID and version: a tag v<version> of the app's own
repository (sensus-stopwatch, sensus-files, sensus-nes, ...), or for the showcase and for versions from before 2026-12-27 a tag of sensus-slint.
An older version that Homebrew can go back to must be named in README.md, next to where its source is."""
import json
import re
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
readme, bad = (ROOT / 'README.md').read_text(encoding='utf-8'), []
tags = {("sensus-slint", t): f for t, f in re.findall(r'https://github\.com/AYastrebov/sensus-slint/tree/([\w.-]+)/(apps/[\w-]+)', readme)}
# an app in a repository of its own has its app.conf at the top
tags.update({(r, t): '' for r, t in re.findall(r'https://github\.com/AYastrebov/(sensus-(?!slint\b|apps\b)[\w-]+)/tree/(v[\w.-]+)', readme)})


def conf(repo, tag, folder):
    url = f'https://raw.githubusercontent.com/AYastrebov/{repo}/{tag}/{folder + "/" if folder else ""}app.conf'
    for wait in (5, 15, 45, 0):      # the server is not always there; only 404 means that the file is missing
        try:
            with urllib.request.urlopen(url, timeout=30) as f: text = f.read().decode()
            break
        except OSError as e:
            if getattr(e, 'code', 0) == 404 or not wait: return {'missing': f'{tag} of {repo}: {e}'}
            time.sleep(wait)
    return {k: v.split(';')[0].strip() for k, v in re.findall(r'^(\w+)\s*=\s*(.*)$', text, re.M)}


public = [conf(*k, f) for k, f in tags.items()]
bad += [f'no source under the tag {c["missing"]}' for c in public if 'missing' in c]
for app in json.loads((ROOT / 'spappstore.json').read_text(encoding='utf-8'))['apps']:
    name = f'{app["name"]} {app["version"]}'
    if not any(int(c.get('PackageID', '0'), 0) == int(app['id'], 0) and c.get('VersionName') == app['version'] for c in public): bad.append(f'{name}: README.md links no tag with this ID and version')
    else: print('ok   ', name)
    for old in app.get('versions', []):
        if old['version'].removesuffix('-beta') not in readme: bad.append(f'{app["name"]} {old["version"]} (older): README.md does not say where its source is')
        else: print('ok   ', app['name'], old['version'], '(older)')
for b in bad: print('BAD  ', b)
sys.exit(bool(bad))
