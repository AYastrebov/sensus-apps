#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["unicorn>=2.1", "glfw>=2.7"]
# ///
"""ihu-sim - run a native IHU app (WinCE 7 ARM .exe built with the OpenIHU SDK) on a PC.

The real ARM code runs on an emulated Cortex-A15, or with --cpu a9 the IHU 3.0's Cortex-A9 (Unicorn). Its DLL calls are answered here:
COREDLL by small Python versions, OpenGL ES 2.0 by the PC's own driver, EGL by a 768x1024 window.
Mouse clicks are touches. \\SD2, \\Temp ... live under --root.

It is NOT the car: no HMI, no CE kernel or loader, no threads, other GPU and much other timing.
An import with no implementation stops the run with its name.

  ihu-sim.py app.exe
  ihu-sim.py app.exe --tap 1,200,480 --shot 2,out.png --exit-after 3     (scripted, times in seconds)
"""
import argparse, ctypes as C, mmap, os, re, struct, sys, time, zlib
from collections import deque
from pathlib import Path

import glfw
from unicorn import Uc, UcError, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE, UC_HOOK_EDGE_GENERATED, UC_HOOK_MEM_INVALID, UC_PROT_ALL, UC_PROT_READ, UC_PROT_EXEC
from unicorn import arm_const as A



def cover(u):
    """For sim/ihu_cover.py: with IHU_COVER=FOLDER, writes the place and size of each piece of code the first time it runs"""
    if not os.environ.get('IHU_COVER'): return
    f = open(Path(os.environ['IHU_COVER']) / f'{os.getpid()}-{id(u)}.txt', 'w', buffering=1)
    u.hook_add(UC_HOOK_EDGE_GENERATED, lambda _, new, old, __: f.write(f'{new.pc:x} {new.size}\n'))


MEM = 64 << 20                      # guest 0..64 MB is one host buffer, so guest pointers map directly
NULL_TOP = 0x10000                  # not mapped in the guest: null pointers fault
STACK_TOP, STACK = MEM, 1 << 20
HEAP_END = MEM - STACK - 0x10000    # gap: stack overflow is caught by guest fault only past the gap
STUBS = 0x70000000                  # one "bx r12" per import; the hook sets r12
W, H = 768, 1024
U32 = 0xFFFFFFFF
WM_CREATE, WM_DESTROY, WM_PAINT, WM_CLOSE, WM_QUIT, WM_TIMER = 1, 2, 0xF, 0x10, 0x12, 0x113
WM_MOUSEMOVE, WM_LBUTTONDOWN, WM_LBUTTONUP = 0x200, 0x201, 0x202
INVALID = U32


class SimError(Exception):
    pass


class GuestExit(Exception):
    pass


def parse_spec(path):
    """name -> (returns, [arg types]) from an SDK .spec file; types are 'f', 'p' or 'i'."""
    kind = lambda t: 'p' if '*' in t else 'f' if re.search(r'\bGLfloat\b', t) else 'i'
    out = {}
    for ln in path.read_text().splitlines():
        m = re.match(r'(.+?)\b(\w+)\s*\((.*)\)\s*;$', ln.strip())
        if m and not ln.startswith(('#', '@')):
            args = [] if m[3].strip() in ('', 'void') else m[3].split(',')
            out[m[2]] = ('v' if m[1].strip() == 'void' else kind(m[1]), [kind(a) for a in args])
    return out


def write_png(path, w, h, rgba):
    rows = b''.join(b'\0' + rgba[y * w * 4:(y + 1) * w * 4] for y in range(h - 1, -1, -1))   # GL is bottom-up
    chunk = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d))
    Path(path).write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 6, 0, 0, 0)) +
                           chunk(b'IDAT', zlib.compress(rows)) + chunk(b'IEND', b''))


class Sim:
    def __init__(self, o):
        self.o = o
        self.root = Path(o.root).resolve()
        self.t0 = time.monotonic()
        self.buf = mmap.mmap(-1, MEM)
        self.host = C.addressof(C.c_char.from_buffer(self.buf))
        self.uc = Uc(UC_ARCH_ARM, UC_MODE_ARM)
        self.uc.ctl_set_cpu_model({'a9': A.UC_CPU_ARM_CORTEX_A9, 'a15': A.UC_CPU_ARM_CORTEX_A15}[o.cpu])
        self.uc.mem_map_ptr(NULL_TOP, MEM - NULL_TOP, UC_PROT_ALL, self.host + NULL_TOP)
        self.uc.mem_map(STUBS, 0x10000, UC_PROT_READ | UC_PROT_EXEC)
        self.error = self.exit_code = None
        self.stubs, self.stub_of, self.blocks, self.free = [], {}, {}, {}
        self.handles, self.next_handle = {}, 0x100
        self.classes, self.windows, self.timers = {}, {}, {}
        self.queue, self.quit, self.invalid, self.conts = deque(), None, set(), []
        self.win = self.frame = None
        self.last_error = 0
        self.gl = C.CDLL('libGLESv2.so.2')
        self.glspec = parse_spec(Path(o.sdk) / 'spec/gles2.spec')
        self.glfn = {}
        self.taps = sorted(o.tap)
        self.shots = sorted(o.shot)
        self.slots_of = {}
        self.cont_stub = self.stub('sim', '__cont')
        self.exit_stub = self.stub('sim', '__exit')
        self.load(Path(o.exe).read_bytes())

    # ---- guest memory ----
    def check(self, p, n):
        if not (NULL_TOP <= p and p + n <= MEM):
            raise SimError(f'bad guest pointer {p:#x} (+{n})')
        return p

    def rd(self, p, n): self.check(p, n); return self.buf[p:p + n]
    def wr(self, p, d): self.check(p, len(d)); self.buf[p:p + len(d)] = bytes(d)
    def r32(self, p): return struct.unpack('<I', self.rd(p, 4))[0]
    def w32(self, p, v): self.wr(p, struct.pack('<I', v & U32))
    def cstr(self, p): self.check(p, 1); return self.buf[p:self.buf.find(b'\0', p)]

    def wstr(self, p):
        if not p:
            return ''
        e = p
        while self.rd(e, 2) != b'\0\0':
            e += 2
        return self.rd(p, e - p).decode('utf-16-le', 'replace')

    def ptr(self, p):
        return C.c_void_p(self.host + self.check(p, 1)) if p else C.c_void_p(None)

    def alloc(self, n):
        n = max(8, (n + 7) & ~7)
        if self.free.get(n):
            p = self.free[n].pop()
        else:
            p, self.brk = self.brk, self.brk + n
            if self.brk > HEAP_END:
                raise SimError('guest heap is full')
        self.blocks[p] = n
        self.wr(p, bytes(n))
        return p

    # ---- loading ----
    def stub(self, dll, name):
        a = STUBS + 4 * len(self.stubs)
        self.stubs.append((dll.lower(), name))
        self.uc.mem_write(a, struct.pack('<I', 0xE12FFF1C))      # bx r12
        return a

    def load(self, d):
        """The PE checks repeat what the SDK's toolchain notes say the CE7 loader needs."""
        pe = struct.unpack_from('<I', d, 0x3C)[0]
        if d[pe:pe + 4] != b'PE\0\0':
            raise SimError('not a PE file')
        mach, nsec = struct.unpack_from('<HH', d, pe + 4)
        opt, optsz = pe + 24, struct.unpack_from('<H', d, pe + 20)[0]
        entry, base = struct.unpack_from('<I', d, opt + 16)[0], struct.unpack_from('<I', d, opt + 28)[0]
        size, subsys = struct.unpack_from('<I', d, opt + 56)[0], struct.unpack_from('<H', d, opt + 68)[0]
        if mach != 0x1C2 or subsys != 9:
            raise SimError(f'not a Windows CE Thumb exe (machine {mach:#x}, subsystem {subsys})')
        if entry & 1:
            raise SimError('Thumb entry point: CE starts the main thread in ARM state')
        self.wr(base, d[:struct.unpack_from('<I', d, opt + 60)[0]])
        for i in range(nsec):
            vs, va, rs, ro = struct.unpack_from('<IIII', d, opt + optsz + 40 * i + 8)
            self.wr(base + va, d[ro:ro + min(rs, vs)])
        imp = struct.unpack_from('<I', d, opt + 96 + 8)[0]
        while imp and self.r32(base + imp + 12):
            ilt, _, _, name, iat = struct.unpack('<5I', self.rd(base + imp, 20))
            dll = self.cstr(base + name).decode()
            for k in range(0, 1 << 16, 4):
                t = self.r32(base + (ilt or iat) + k)
                if not t:
                    break
                fn = f'#{t & 0xFFFF}' if t >> 31 else self.cstr(base + t + 2).decode()
                self.w32(base + iat + k, self.stub(dll, fn))
                self.slots_of[fn] = base + iat + k
            imp += 20
        missing = [f'{dl}!{n}' for dl, n in self.stubs if dl != 'sim' and not self.find(dl, n)]
        if missing:
            print('sim: not implemented (stops if called):', ', '.join(missing))
        self.base, self.entry = base, base + entry
        self.brk = (base + size + 0xFFFF) & ~0xFFFF

    def find(self, dll, name):
        if dll == 'libglesv2.dll' and name in self.glspec and name != 'glGetVertexAttribPointerv':
            return getattr(self, name, None) or (lambda *a: self.gl_call(name, a))
        return getattr(self, name, None) if dll in ('coredll.dll', 'libegl.dll') else None

    # ---- running ----
    def run(self):
        u = self.uc
        u.reg_write(A.UC_ARM_REG_C1_C0_2, u.reg_read(A.UC_ARM_REG_C1_C0_2) | 0xF << 20)   # FPU on
        u.reg_write(A.UC_ARM_REG_FPEXC, 1 << 30)
        u.reg_write(A.UC_ARM_REG_SP, STACK_TOP - 0x100)
        u.reg_write(A.UC_ARM_REG_LR, self.exit_stub)
        u.reg_write(A.UC_ARM_REG_R0, self.base)
        u.reg_write(A.UC_ARM_REG_R2, self.alloc(2))
        u.hook_add(UC_HOOK_CODE, self.on_stub, begin=STUBS, end=STUBS + 0xFFFF)
        u.hook_add(UC_HOOK_MEM_INVALID, self.on_fault)
        cover(u)
        try:
            u.emu_start(self.entry, U32 & ~1)
        except UcError as e:
            if not self.error and self.exit_code is None:
                self.error = f'CPU stopped: {e} at pc {u.reg_read(A.UC_ARM_REG_PC):#x}'
        if self.error:
            print(f'sim: ERROR {self.error}', file=sys.stderr)
            return 1
        print(f'sim: app exited with code {self.exit_code}')
        return self.exit_code or 0

    def on_fault(self, uc, access, addr, size, value, _):
        self.error = f'access violation at {addr:#x}, pc {uc.reg_read(A.UC_ARM_REG_PC):#x}'
        return False

    def on_stub(self, uc, addr, size, _):
        dll, name = self.stubs[(addr - STUBS) // 4]
        r = [uc.reg_read(x) for x in (A.UC_ARM_REG_R0, A.UC_ARM_REG_R1, A.UC_ARM_REG_R2, A.UC_ARM_REG_R3)]
        sp, lr = uc.reg_read(A.UC_ARM_REG_SP), uc.reg_read(A.UC_ARM_REG_LR)
        self.jump = None
        try:
            if name == '__exit':
                raise GuestExit(r[0])
            if name == '__cont':                                # a guest window procedure returned
                lr, ret = self.conts.pop()
                uc.reg_write(A.UC_ARM_REG_LR, lr)
            else:
                fn = self.find(dll, name)
                if not fn:
                    raise SimError(f'{dll}!{name} is not implemented in the simulator')
                n = len(self.glspec[name][1]) if name in self.glspec else 12
                args = r + [self.r32(sp + 4 * i) if sp + 4 * i + 4 <= MEM else 0 for i in range(max(0, n - 4))]
                ret = fn(*args[:n])
                if self.o.trace:
                    print(f'sim: {name}({", ".join(f"{a:x}" for a in args[:4])}) = {ret}')
            if self.jump:                                       # call guest code, then come back via __cont
                target, a = self.jump
                self.conts.append((lr, ret))
                for reg, v in zip((A.UC_ARM_REG_R0, A.UC_ARM_REG_R1, A.UC_ARM_REG_R2, A.UC_ARM_REG_R3), a):
                    uc.reg_write(reg, v & U32)
                uc.reg_write(A.UC_ARM_REG_LR, self.cont_stub)
                lr = target
            elif ret is not None:
                uc.reg_write(A.UC_ARM_REG_R0, int(ret) & U32)
            uc.reg_write(A.UC_ARM_REG_R12, lr)
        except GuestExit as e:
            self.exit_code = e.args[0]
            uc.emu_stop()
        except Exception as e:
            self.error = f'{name}: {type(e).__name__}: {e} (called from {lr:#x})'
            uc.emu_stop()

    def call_guest(self, fn, *a):
        self.jump = (fn, a)

    # ---- host events and scripting ----
    def now(self): return time.monotonic() - self.t0

    def pump(self, wait=0):
        if self.win:
            glfw.wait_events_timeout(wait) if wait > 0 else glfw.poll_events()
            if glfw.window_should_close(self.win):
                raise GuestExit(0)
        elif wait > 0:
            time.sleep(wait)
        t = self.now()
        while self.taps and self.taps[0][0] <= t:
            _, x, y = self.taps.pop(0)
            self.mouse(WM_LBUTTONDOWN, x, y); self.mouse(WM_LBUTTONUP, x, y)
        while self.shots and self.shots[0][0] <= t and self.frame:
            _, path = self.shots.pop(0)
            write_png(path, W, H, self.frame)
            print(f'sim: screenshot {path}')
        if self.o.exit_after and t >= self.o.exit_after:
            print('sim: --exit-after reached')
            raise GuestExit(0)

    def mouse(self, msg, x, y):
        """x, y are surface pixels; the app sees GWES screen pixels."""
        sw, sh = self.o.screen
        if sw > sh:                                   # portrait frame scaled to the height, left aligned
            x, y = x * sh / H, y * sh / H
        else:
            x, y = x * sw / W, y * sh / H
        top = next(reversed(self.windows), None)
        if top and 0 <= x < sw and 0 <= y < sh:
            self.queue.append((top, msg, int(msg != WM_LBUTTONUP), int(y) << 16 | int(x)))

    # ---- COREDLL: debug, time, memory ----
    def OutputDebugStringW(self, s, *_): print(f'{self.now():8.3f} {self.wstr(s).rstrip()}', flush=True)
    def GetTickCount(self, *_): return int((self.now() + getattr(self.o, 'uptime', 0)) * 1000)
    def GetLastError(self, *_): return self.last_error
    def SetLastError(self, e, *_): self.last_error = e

    def Sleep(self, ms, *_):
        end = self.now() + ms / 1000
        while True:
            self.pump(min(0.05, max(0, end - self.now())))
            if self.now() >= end:
                return

    def LocalAlloc(self, flags, n, *_): return self.alloc(n)

    def LocalFree(self, p, *_):
        if p:
            if p not in self.blocks:
                raise SimError(f'free of {p:#x}, which is not allocated')
            self.free.setdefault(self.blocks[p], []).append(p); del self.blocks[p]
        return 0

    def GetModuleFileNameW(self, mod, out, n, *_):
        s = ('\\SD2\\APL\\OpenIHU\\' + Path(self.o.exe).name)[:n - 1]
        self.wr(out, (s + '\0').encode('utf-16-le'))
        return len(s)

    def wsprintfW(self, out, fmt, *a):
        a = iter(a)
        def one(m):
            c = m[2]
            if c == '%': return '%'
            v = next(a)
            if c == 's': return format(self.wstr(v), m[1].replace('-', '<') if '-' in m[1] else '>' + m[1] if m[1] else '')
            if c == 'c': return chr(v)
            if c in 'di' and v >> 31: v -= 1 << 32
            return ('%' + m[1] + ('d' if c in 'diu' else c)) % v
        s = re.sub(r'%([-0]?\d*)l?([diuxXsc%])', one, self.wstr(fmt))
        self.wr(out, (s + '\0').encode('utf-16-le'))
        return len(s)

    # ---- COREDLL: files (under --root) ----
    def path(self, p):
        parts = [x for x in self.wstr(p).replace('/', '\\').split('\\') if x not in ('', '.')]
        if '..' in parts:
            raise SimError('".." in a path (CE has no relative paths)')
        q = self.root.joinpath(*parts)
        if not q.resolve().is_relative_to(self.root):
            raise SimError(f'path leaves the simulator root: {q}')
        return q

    def handle(self, obj):
        self.next_handle += 4
        self.handles[self.next_handle] = obj
        return self.next_handle

    def CreateFileW(self, name, access, share, sa, disp, *_):
        p = self.path(name)
        try:
            if disp == 1 and p.exists(): raise FileExistsError
            if disp in (3, 5) and not p.is_file(): raise FileNotFoundError
            new = disp in (1, 2, 5) or not p.exists()
            return self.handle(open(p, 'w+b' if new else 'r+b' if access & 0x40000000 else 'rb', buffering=0))
        except OSError as e:
            self.last_error = {FileNotFoundError: 2, FileExistsError: 80}.get(type(e), 5)
            return INVALID

    def ReadFile(self, h, buf, n, got, *_):
        d = self.handles[h].read(n); self.wr(buf, d)
        if got: self.w32(got, len(d))
        return 1

    def WriteFile(self, h, buf, n, put, *_):
        k = self.handles[h].write(self.rd(buf, n))
        if put: self.w32(put, k)
        return 1

    def SetFilePointer(self, h, dist, hi, method, *_):
        return self.handles[h].seek(dist - (1 << 32) if dist >> 31 else dist, method)

    def GetFileSize(self, h, hi, *_):
        if hi: self.w32(hi, 0)
        return os.fstat(self.handles[h].fileno()).st_size

    def FlushFileBuffers(self, h, *_): return 1

    def CloseHandle(self, h, *_):
        f = self.handles.pop(h, None)
        if f: f.close()
        return int(f is not None)

    def GetFileAttributesW(self, name, *_):
        p = self.path(name)
        return 0x10 if p.is_dir() else 0x80 if p.exists() else INVALID

    def CreateDirectoryW(self, name, *_):
        try: self.path(name).mkdir(); return 1
        except OSError: return 0

    def DeleteFileW(self, name, *_):
        try: self.path(name).unlink(); return 1
        except OSError: return 0

    def CreateProcessW(self, image, *_):
        print(f'sim: CreateProcessW({self.wstr(image)}) refused: one process only')
        return 0

    # ---- COREDLL: windows and messages ----
    def GetSystemMetrics(self, i, *_): return self.o.screen[i] if i < 2 else 0
    def SetCursor(self, *_): return 0
    def SetForegroundWindow(self, *_): return 1
    def ShowWindow(self, *_): return 1
    def UpdateWindow(self, *_): return 1
    def SetWindowPos(self, *_): return 1
    def TranslateMessage(self, *_): return 0
    def GetDC(self, w, *_): return w
    def ReleaseDC(self, *_): return 1

    def RegisterClassW(self, wc, *_):
        self.classes[self.wstr(self.r32(wc + 36))] = self.r32(wc + 4)
        return 0xC000 + len(self.classes)

    def CreateWindowExW(self, ex, cls, *_):
        proc = self.classes.get(self.wstr(cls))
        if not proc:
            self.last_error = 1407
            return 0
        w = 0xFE070002 + 0x10 * len(self.windows)
        self.windows[w] = proc
        self.invalid.add(w)
        self.call_guest(proc, w, WM_CREATE, 0, 0)
        return w

    def DestroyWindow(self, w, *_):
        proc = self.windows.pop(w, None)
        if not proc:
            return 0
        self.invalid.discard(w)
        self.timers = {k: v for k, v in self.timers.items() if k[0] != w}
        self.call_guest(proc, w, WM_DESTROY, 0, 0)
        return 1

    def DefWindowProcW(self, w, m, *_): return self.DestroyWindow(w) and 0 if m == WM_CLOSE else 0

    def InvalidateRect(self, w, *_): self.invalid.add(w); return 1

    def BeginPaint(self, w, ps, *_):
        self.invalid.discard(w)
        self.wr(ps, struct.pack('<IIiiii', w, 0, 0, 0, *self.o.screen) + bytes(40))
        return w

    def EndPaint(self, *_): return 1

    def SetTimer(self, w, i, ms, fn, *_):
        if fn: raise SimError('SetTimer with a callback is not supported')
        self.timers[w, i] = [self.now() + ms / 1000, ms / 1000]
        return i or 1

    def KillTimer(self, w, i, *_): return int(self.timers.pop((w, i), None) is not None)
    def PostMessageW(self, w, m, wp, lp, *_): self.queue.append((w, m, wp, lp)); return 1
    def PostQuitMessage(self, code, *_): self.quit = code

    def next_msg(self, remove):
        if self.queue:
            return self.queue.popleft() if remove else self.queue[0]
        if self.quit is not None:
            m = (0, WM_QUIT, self.quit, 0)
            if remove: self.quit = None
            return m
        for w in self.invalid:
            return w, WM_PAINT, 0, 0
        for (w, i), t in self.timers.items():
            if self.now() >= t[0]:
                if remove: t[0] = self.now() + t[1]
                return w, WM_TIMER, i, 0

    def filters(self, w, lo, hi):
        if w or lo or hi: raise SimError('message filters are not supported')

    def PeekMessageW(self, m, w, lo, hi, remove, *_):
        self.filters(w, lo, hi)
        self.pump()
        g = self.next_msg(remove & 1)
        if g: self.wr(m, struct.pack('<7I', *g, self.GetTickCount(), 0, 0))
        return int(g is not None)

    def GetMessageW(self, m, w, lo, hi, *_):
        self.filters(w, lo, hi)
        self.pump()
        while not (g := self.next_msg(True)):
            self.pump(0.02)
        self.wr(m, struct.pack('<7I', *g, self.GetTickCount(), 0, 0))
        return int(g[1] != WM_QUIT)

    def DispatchMessageW(self, m, *_):
        w, msg, wp, lp = struct.unpack('<4I', self.rd(m, 16))
        if w in self.windows:
            self.call_guest(self.windows[w], w, msg, wp, lp)
        return 0

    # ---- EGL: one window ----
    def eglGetDisplay(self, *_): return 1
    def eglBindAPI(self, api, *_): return int(api == 0x30A0)
    def eglGetError(self, *_): return 0x3000
    def eglSwapInterval(self, d, n, *_): glfw.swap_interval(n); return 1
    def eglCreateContext(self, *_): return 3
    def eglDestroyContext(self, *_): return 1
    def eglDestroySurface(self, *_): return 1
    def eglTerminate(self, *_): return 1

    def eglInitialize(self, d, maj, mnr, *_):
        if maj: self.w32(maj, 1)
        if mnr: self.w32(mnr, 4)
        return 1

    def eglChooseConfig(self, d, attrs, cfgs, n, num, *_):
        if cfgs and n: self.w32(cfgs, 1)
        self.w32(num, 1)
        return 1

    def eglCreateWindowSurface(self, d, cfg, w, *_):
        if w not in self.windows: raise SimError(f'bad window {w:#x}')
        if self.win: raise SimError('only one EGL surface is supported')
        if not glfw.init(): raise SimError('GLFW could not start (no display?)')
        for k, v in ((glfw.CLIENT_API, glfw.OPENGL_ES_API), (glfw.CONTEXT_CREATION_API, glfw.EGL_CONTEXT_API),
                     (glfw.CONTEXT_VERSION_MAJOR, 2), (glfw.CONTEXT_VERSION_MINOR, 0), (glfw.RESIZABLE, False),
                     (glfw.ALPHA_BITS, 0), (glfw.SCALE_FRAMEBUFFER, False)):
            glfw.window_hint(k, v)
        self.win = glfw.create_window(W, H, f'IHU simulator - {Path(self.o.exe).name}', None, None)
        if not self.win: raise SimError(f'no GLES2 window: {glfw.get_error()}')
        def button(win, b, action, mods):
            if b == glfw.MOUSE_BUTTON_LEFT:
                self.mouse(WM_LBUTTONDOWN if action == glfw.PRESS else WM_LBUTTONUP, *self.cursor())
        def move(win, x, y):
            if glfw.get_mouse_button(win, glfw.MOUSE_BUTTON_LEFT): self.mouse(WM_MOUSEMOVE, *self.cursor())
        self.callbacks = button, move
        glfw.set_mouse_button_callback(self.win, button)
        glfw.set_cursor_pos_callback(self.win, move)
        return 2

    def cursor(self):
        x, y = glfw.get_cursor_pos(self.win); w, h = glfw.get_window_size(self.win)
        return x * W / w, y * H / h

    def eglMakeCurrent(self, d, draw, *_):
        glfw.make_context_current(self.win if draw else None)
        if draw: glfw.swap_interval(1)
        return 1

    def eglQuerySurface(self, d, s, attr, out, *_):
        v = {0x3057: W, 0x3056: H}.get(attr)
        if v is None: raise SimError(f'eglQuerySurface attribute {attr:#x}')
        self.w32(out, v)
        return 1

    def eglSwapBuffers(self, *_):
        e = self.gl.glGetError()
        if e: print(f'sim: OpenGL error {e:#x} in this frame')
        if self.shots or getattr(self.o, 'step', None):
            px = C.create_string_buffer(W * H * 4)
            self.gl.glReadPixels(0, 0, W, H, 0x1908, 0x1401, px)
            self.frame = px.raw
        glfw.swap_buffers(self.win)
        self.pump()
        return 1

    # ---- OpenGL ES: passed to the PC's driver ----
    def gl_call(self, name, args):
        ret, kinds = self.glspec[name]
        fn = self.glfn.get(name)
        if not fn:
            fn = self.glfn[name] = getattr(self.gl, name)
            fn.restype = {'v': None, 'i': C.c_uint32, 'p': C.c_void_p}[ret]
            fn.argtypes = [{'f': C.c_float, 'i': C.c_uint32 if 'ptr' not in name else C.c_ssize_t, 'p': C.c_void_p}[k] for k in kinds]
            if name in ('glBufferData', 'glBufferSubData'):
                fn.argtypes = [C.c_ssize_t if k == 'i' else C.c_void_p for k in kinds]
        # floats arrive as raw bits in core registers (softfp), as on the unit
        return fn(*[struct.unpack('<f', struct.pack('<I', a))[0] if k == 'f' else self.ptr(a) if k == 'p' else a
                    for a, k in zip(args, kinds)])

    def offset_or_ptr(self, p, binding):
        """With a buffer object bound, the last argument is an offset and not a pointer."""
        v = C.c_int(); self.gl.glGetIntegerv(binding, C.byref(v))
        return C.c_void_p(p) if v.value else self.ptr(p)

    def glVertexAttribPointer(self, i, n, t, norm, stride, p):
        self.gl.glVertexAttribPointer(i, n, t, norm, stride, self.offset_or_ptr(p, 0x8894))

    def glDrawElements(self, mode, n, t, p):
        self.gl.glDrawElements(mode, n, t, self.offset_or_ptr(p, 0x8895))

    def glShaderSource(self, s, n, strs, lens):
        src = (C.c_void_p * n)(*[self.ptr(self.r32(strs + 4 * i)).value for i in range(n)])
        self.gl.glShaderSource(s, n, src, self.ptr(lens))

    def glGetString(self, name):
        self.gl.glGetString.restype = C.c_char_p
        s = (self.gl.glGetString(name) or b'') + b'\0'
        p = self.alloc(len(s)); self.wr(p, s)
        return p


def main():
    here = Path(__file__).resolve().parent
    nums = lambda n: lambda s: tuple(map(float, s.split(','))) if s.count(',') == n - 1 else 1 / 0
    def shot(s): t, p = s.split(',', 1); return float(t), p
    def screen(s): w, h = s.split('x'); return int(w), int(h)
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('exe')
    ap.add_argument('--tap', action='append', default=[], type=nums(3), metavar='T,X,Y', help='touch at surface pixel X,Y')
    ap.add_argument('--shot', action='append', default=[], type=shot, metavar='T,FILE.png')
    ap.add_argument('--exit-after', type=float, metavar='T')
    ap.add_argument('--screen', default=(W, H), type=screen, metavar='WxH', help='size GWES reports (OpenIHU emulator: 1024x600)')
    ap.add_argument('--root', default=here / 'root', help='folder that holds the unit\'s \\SD2, \\Temp ...')
    ap.add_argument('--sdk', default=here.parent / 'OpenIHU/sdk')
    ap.add_argument('--cpu', choices=('a9', 'a15'), default='a15', help='a9 is the IHU 3.0, a15 the 3.2')
    ap.add_argument('--trace', action='store_true', help='print every DLL call')
    o = ap.parse_args()
    for d in ('SD2/APL/OpenIHU', 'Temp'):
        (Path(o.root) / d).mkdir(parents=True, exist_ok=True)
    try:
        sim = Sim(o)
    except SimError as e:
        sys.exit(f'sim: {e}')
    rc = sim.run()
    sys.stdout.flush(); sys.stderr.flush()
    os._exit(rc & 0xFF)      # the guest memory is still shared with Unicorn: skip teardown


if __name__ == '__main__':
    main()
