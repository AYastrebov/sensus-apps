#!/usr/bin/env python3
"""Fails if a program has instructions that the Cortex-A9 of the IHU 3.0 lacks: divide (sdiv, udiv) and fused multiply-add (vfma, vfms, vfnma,
vfnms). There such a program ends with an illegal instruction.

  ihu-a9-check.py app.exe

It looks at every halfword of the code sections of the linked program, so nothing depends on finding where code and data begin. A constant
that happens to look like one of these instructions is reported too; that has not happened yet."""
import struct
import sys
from pathlib import Path


def code(b):
    """-> address, halfwords of each code section"""
    pe = struct.unpack_from('<I', b, 60)[0]
    if b[:2] != b'MZ' or b[pe:pe + 4] != b'PE\0\0': raise ValueError('not a Windows program')
    n, opt = struct.unpack_from('<H', b, pe + 6)[0], struct.unpack_from('<H', b, pe + 20)[0]
    base = struct.unpack_from('<I', b, pe + 52)[0]
    for s in range(pe + 24 + opt, pe + 24 + opt + 40 * n, 40):
        size, at, raw, start, flags = *struct.unpack_from('<4I', b, s + 8), struct.unpack_from('<I', b, s + 36)[0]
        if flags & 0x20 and min(size, raw): yield base + at, struct.unpack_from(f'<{min(size, raw) // 2}H', b, start)


def found(at, h):
    for k in range(len(h) - 1):
        a, b = h[k], h[k + 1]
        what = 'divide' if a & 0xFFD0 == 0xFB90 and b & 0xF0F0 == 0xF0F0 else 'fused multiply-add' if a & 0xFFB0 in (0xEEA0, 0xEE90) and b & 0x0E10 == 0x0A00 else None
        # the second half of a call (BL) may look like the first half of a divide
        if what and not (k and h[k - 1] & 0xF800 == 0xF000 and a & 0xD000 == 0xD000): yield at + 2 * k, what


def main():
    if len(sys.argv) != 2: sys.exit(__doc__)
    try: parts = list(code(Path(sys.argv[1]).read_bytes()))
    except (OSError, ValueError, struct.error) as e: sys.exit(f'ihu-a9-check: {sys.argv[1]}: {e}')
    if not parts: sys.exit(f'ihu-a9-check: {sys.argv[1]} has no code')
    bad = [f for p in parts for f in found(*p)]
    for a, what in bad[:20]: print(f'{a:#x}: {what}')
    if bad: sys.exit(f'ihu-a9-check: {len(bad)} instructions that a Cortex-A9 (IHU 3.0) lacks. Is a part built for another processor?')
    print(f'ihu-a9-check: OK, {sum(len(h) for _, h in parts) * 2} bytes of code')


if __name__ == '__main__': main()
