#!/usr/bin/env python3
"""THIRD-PARTY.md: what is in the program besides our own code, with the licence texts. Run by make."""
import re
import subprocess
from pathlib import Path

tree = subprocess.run(['cargo', 'tree', '--locked', '-e', 'normal,no-proc-macro', '--prefix', 'none', '-f', '{p}|{l}'],
                      capture_output=True, text=True, check=True).stdout
crates = sorted({ln.replace(' (*)', '') for ln in tree.splitlines() if ln and 'slint-showcase' not in ln})
src = next(Path.home().glob('.cargo/registry/src/*'))
out = ['# Slint Showcase: other people\'s work in it', '',
       'The app as a whole is under the GNU GPL 3.0, see LICENSE. It contains:', '',
       '- Slint, copyright SixtyFPS GmbH, used under the GPL 3.0. https://slint.dev',
       '- parts of the OpenIHU SDK, copyright 2026 X119 and OpenIHU contributors, MIT. https://github.com/x119/OpenIHU',
       *(['- BearSSL, copyright 2016 Thomas Pornin, MIT. https://www.bearssl.org'] if Path('host/net').exists() else []),
       '- letters of the Inter font, copyright The Inter Project Authors, SIL Open Font License 1.1. https://rsms.me/inter',
       '- Rust\'s core and alloc libraries and compiler_builtins, MIT or Apache 2.0. https://github.com/rust-lang/rust',
       '- the Rust crates listed here, each from https://crates.io', '', '| Crate | Licence |', '|---|---|']
texts, bare = {}, []
for c in crates:
    name, lic = c.split('|')
    crate, ver = name.split()[:2]
    out.append(f'| {crate} {ver[1:]} | {lic} |')
    if 'slint' in crate:
        continue
    files = [f for f in sorted((src / f'{crate}-{ver[1:]}').iterdir()) if re.match(r'(?i)(licen[cs]e|copying|copyright|notice)', f.name) and f.is_file()]
    pick = [f for f in files if 'apache' not in f.name.lower()] or files      # where there is a choice: not Apache
    if not pick:
        toml = (src / f'{crate}-{ver[1:]}' / 'Cargo.toml').read_text()
        who = re.search(r'(?s)^authors = \[(.*?)\]', toml, re.M)
        repo = re.search(r'^repository = "(.*?)"', toml, re.M)
        bare.append(f'- {crate}: ' + (', '.join(re.findall(r'"([^"<]+?) *(?:<[^"]*)?"', who[1])) if who else 'its contributors') + (f', {repo[1]}' if repo else ''))
    for f in pick:
        texts.setdefault(f.read_text(errors='replace').strip(), []).append(crate)
sdk = Path(__file__).resolve().parents[2] / 'OpenIHU/sdk/LICENSE'
texts[sdk.read_text().strip()] = ['OpenIHU SDK']
if Path('host/net').exists(): texts[(Path(__file__).resolve().parents[2] / 'third_party/bearssl/LICENSE.txt').read_text().strip()] = ['BearSSL']
texts[Path('ui/fonts/LICENSE.txt').read_text().strip()] = ['Inter']
mit = 'Permission is hereby granted' + sdk.read_text().split('Permission is hereby granted', 1)[1].strip()
out += ['', '## Crates that come without a licence text', '', 'Used under the MIT licence, whose text follows. Copyright their authors:', '', *bare, '', '```', mit, '```']
for t, who in texts.items():
    out += ['', '## ' + ', '.join(who), '', '```', t.replace('```', "'''"), '```']
Path('THIRD-PARTY.md').write_text('\n'.join(out) + '\n')
print(f'licences: {len(crates)} crates, {len(texts)} texts')
