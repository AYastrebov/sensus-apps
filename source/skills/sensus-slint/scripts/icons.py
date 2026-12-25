#!/usr/bin/env python3
"""icon.svg (or a png) -> the four pictures a package needs, with the margins the unit's menu leaves no room without.

  icons.py picture.svg icons-folder/      needs ImageMagick; a picture that already has margins is trimmed first
"""
import subprocess
import sys
from pathlib import Path

SIZES = {'app_pane': (62, 84), 'icon': (62, 84), 'mini': (60, 80), 'tile': (126, 176)}

if len(sys.argv) != 3:
    sys.exit(__doc__)
for name, (inner, outer) in SIZES.items():
    subprocess.run(['magick', '-background', 'none', '-density', '300', sys.argv[1], '-trim', '+repage', '-resize', f'{inner}x{inner}',
                    '-gravity', 'center', '-extent', f'{outer}x{outer}', '-strip', str(Path(sys.argv[2]) / f'{name}.png')], check=True)
print('icons:', ', '.join(f'{n} {o}x{o}' for n, (_, o) in SIZES.items()))
