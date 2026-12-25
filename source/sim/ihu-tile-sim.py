#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.10"
# dependencies = ["unicorn>=2.1", "glfw>=2.7"]
# ///
"""ihu-tile-sim - run a clang-built view program (a Qt host as in apps/slint-showcase) on a PC.

ihu-sim.py with stand-ins for the unit's Qt 5.1 and IVIExtension.dll. The ARM program is the real one. The stand-ins
check what real Qt would trip over: the hand-written meta-object, the vtable slot of timerEvent, connections to slots that
exist, unanswered HMI signals, and OpenGL state that is not put back. QML is not loaded (only its signal is played).
On the open tile the unit takes the touches above the free part, as here. CreateThread gives a second CPU on the same memory;
the two take turns, a few milliseconds each. Qt, OpenGL and the HMI may be called by the first thread only.

  ihu-tile-sim.py app.exe                                   window; F full screen, T tile, H hide
  ihu-tile-sim.py app.exe --out DIR --step full --step 'tap Add' --step 'type 42' --step 'look added'
      one after the other, by the names on the screen; ihu_look.py is the comfortable way to this and explains the steps
  ihu-tile-sim.py app.exe --tap 2,380,600 --drag 4,384,800,384,400 --state 6,2 --shot 3,a.png --exit-after 8
"""
import importlib.util
import json
import os
import select
import socket
import struct
import sys
import threading
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('ihu_sim', HERE / 'ihu-sim.py')
S = importlib.util.module_from_spec(spec)
spec.loader.exec_module(S)
import glfw  # noqa: E402

PLACES = {2: (0, 0, 0, 0, 0, 0, 2), 3: (8, 320, 748, 576, 8, 499, 3), 4: (10, 56, 748, 856, 10, 56, 4)}
UNIT = ('ws2.dll', 'fwpuclnt.dll')
SETTINGS = 'appsettinglib.dll'
QT, IVI, FRAMEWORK = ('qt5core.dll', 'qt5gui.dll', 'qt5quick.dll', 'qt5qml.dll'), 'iviextension.dll', 'qtvictoriaif.dll'
GL_SET = {'viewport': (0xBA2, 4), 'program': (0x8B8D, 1), 'array buffer': (0x8894, 1), 'texture unit': (0x84E0, 1),
          'texture': (0x8069, 1), 'unpack alignment': (0xCF5, 1)}


class StepError(Exception): pass


class TileSim(S.Sim):
    def __init__(self, o):
        self.package = f'\\HDD3\\Qt\\0x{o.id:08X}\\'
        self.todo, self.links, self.beats, self.strings = S.deque(), {}, [], {}
        self.place, self.visible, self.update_wanted = PLACES[2], False, False
        self.waiting, self.problems, self.frames, self.props = [], [], 0, {}
        self.states = sorted(o.state) if o.state else [] if o.step else [(0.3, 3)]
        self.script, self.wake, self.lines = self.ui_steps() if o.step else None, 0.3, None
        self.drags = sorted(o.drag)
        self.signals = sorted(o.signal)
        self.holds = sorted(o.hold)
        self.mods, self.down = {}, False
        self.beat, self.turning, self.nights, self.wide = 0, False, 0, False
        self.asked, self.permits, self.hosts, self.socks, self.wsa, self.fixes = None, set(), {}, {}, 0, None
        self.turn, self.cpus, self.gui = threading.RLock(), [], threading.get_ident()
        super().__init__(o)
        self.next_stub = self.stub('sim', 'qt_next')
        self.args = self.alloc(16)
        self.loop = self.alloc(64)          # ARM: while ((r0 = next())) r0(args[0..3])
        self.wr(self.loop, struct.pack('<12I', 0xE92D4010, 0xE59FC01C, 0xE12FFF3C, 0xE3500000, 0x08BD8010, 0xE1A04000,
                                       0xE59FC00C, 0xE89C000F, 0xE12FFF34, 0xEAFFFFF6, self.next_stub, self.args))

    def problem(self, s):
        self.problems.append(s)
        print('sim: PROBLEM', s)

    # ---- threads ----
    def stub(self, dll, name):
        a = super().stub(dll, name)
        for cpu in self.cpus: cpu.mem_write(a, struct.pack('<I', 0xE12FFF1C))
        return a

    def rest(self, seconds):
        """lets the other threads have their turn"""
        self.turn.release()
        try: time.sleep(seconds)
        finally: self.turn.acquire()

    def pump(self, wait=0):
        if threading.get_ident() != self.gui: return self.rest(wait)
        if self.error: raise S.SimError(self.error)
        if self.exit_code is not None: raise S.GuestExit(self.exit_code)      # a second thread ended the program
        if wait > 0: self.rest(wait)
        super().pump()

    def CreateThread(self, sa, stack, fn, arg, flags, tid, *_):
        if 'thread' in self.o.fail: self.last_error = 8; return 0
        A, size = S.A, 0x40000
        top = self.alloc(size) + size
        u = S.Uc(S.UC_ARCH_ARM, S.UC_MODE_ARM)
        u.ctl_set_cpu_model({'a9': A.UC_CPU_ARM_CORTEX_A9, 'a15': A.UC_CPU_ARM_CORTEX_A15}[self.o.cpu])
        u.mem_map_ptr(S.NULL_TOP, S.MEM - S.NULL_TOP, S.UC_PROT_ALL, self.host + S.NULL_TOP)
        u.mem_map(S.STUBS, 0x10000, S.UC_PROT_READ | S.UC_PROT_EXEC)
        u.mem_write(S.STUBS, struct.pack('<I', 0xE12FFF1C) * len(self.stubs))
        self.cpus.append(u)
        u.reg_write(A.UC_ARM_REG_C1_C0_2, u.reg_read(A.UC_ARM_REG_C1_C0_2) | 0xF << 20)
        u.reg_write(A.UC_ARM_REG_FPEXC, 1 << 30)
        end = self.stub('sim', '__thread_end')
        in_stub = lambda pc: S.STUBS <= pc < S.STUBS + 0x10000
        for reg, v in ((A.UC_ARM_REG_SP, top - 0x100), (A.UC_ARM_REG_LR, end), (A.UC_ARM_REG_R0, arg)): u.reg_write(reg, v)
        u.hook_add(S.UC_HOOK_CODE, lambda uc, *_: uc.emu_stop(), begin=S.STUBS, end=S.STUBS + 0xFFFF)
        u.hook_add(S.UC_HOOK_MEM_INVALID, self.on_fault)
        S.cover(u)
        def go():
            pc = fn
            while pc != end and not self.error and self.exit_code is None:
                with self.turn:
                    try: u.emu_start(pc, end, timeout=4000)
                    except S.UcError as e: self.error = self.error or f'a second thread stopped: {e} at pc {u.reg_read(A.UC_ARM_REG_PC):#x}'
                    pc = u.reg_read(A.UC_ARM_REG_PC)
                    if in_stub(pc) and pc != end:               # a system call, not made yet
                        name = self.stubs[(pc - S.STUBS) // 4][1]
                        if name[:1] == '?' or name[:2] in ('gl', 'eg'): self.error = f'{name} called from a second thread'
                        else: self.on_stub(u, pc, 4, None)
                        pc = u.reg_read(A.UC_ARM_REG_R12)
                    elif pc != end: pc |= u.reg_read(A.UC_ARM_REG_CPSR) >> 5 & 1
                time.sleep(0.0003)                               # or the first thread never gets its turn
        t = threading.Thread(target=go, daemon=True)
        t.start()
        print('sim: a second thread starts')
        t.close = lambda: None
        return self.handle(t)

    def SetThreadPriority(self, h, n, *_):
        print(f'sim: thread priority {n}')
        return 1

    # ---- which stand-in answers ----
    def find(self, dll, name):
        if name == 'qt_next':
            return self.qt_next
        if dll in UNIT: return getattr(self, 'n_' + name, None)
        if dll in QT or dll in (IVI, FRAMEWORK, SETTINGS):
            short = name.split('@@')[0].lstrip('?') if not name.startswith('??') else name[2:].split('@@')[0]
            return getattr(self, 'q_' + short.replace('@', '_'), None)
        return super().find(dll, name)

    def load(self, d):
        super().load(d)
        self.super_meta = self.alloc(32)     # QObject::staticMetaObject is data: its import slot holds an address
        for name, slot in self.slots_of.items():
            if str(name).startswith('?staticMetaObject@'): self.w32(slot, self.super_meta)

    def GetModuleFileNameW(self, mod, out, n, *_):
        s = self.package + 'app\\' + Path(self.o.exe).name
        self.wr(out, (s + '\0').encode('utf-16-le'))
        return len(s)

    def LoadLibraryW(self, name, *_):
        n = self.wstr(name).lower()
        if n in self.o.without:
            self.last_error = 126
            return 0
        self.mods[0x5000 + len(self.mods)] = n
        return 0x5000 + len(self.mods) - 1

    def GetProcAddressW(self, mod, name, *_):
        dll, fn = self.mods[mod], self.wstr(name)
        if not self.find(dll, fn):
            self.problem(f'{dll} stand-in has no {fn}')
            return 0
        return self.stub(dll, fn)

    def FindFirstFileW(self, pattern, fd, *_):
        p = self.wstr(pattern)
        if not p.startswith('\\') or '\\' in p[1:]:
            raise S.SimError(f'FindFirstFileW({p})')
        self.found = sorted(self.root.glob(p[1:]))
        return self.handle(None) if self.FindNextFileW(0, fd) else S.INVALID

    def FindNextFileW(self, h, fd, *_):
        if not self.found:
            return 0
        self.wr(fd + 40, (self.found.pop(0).name + '\0').encode('utf-16-le'))
        return 1

    def FindClose(self, *_): return 1
    def TerminateProcess(self, h, code, *_): raise S.GuestExit(code)

    # ---- the unit's network: WS2.dll, its firewall and the framework that opens it. Behind it is the PC's internet ----
    def GetSystemTime(self, p, *_):
        t = time.gmtime()
        y, m, d = self.o.date or (t.tm_year, t.tm_mon, t.tm_mday)
        self.wr(p, struct.pack('<8H', int(y), int(m), 0, int(d), t.tm_hour, t.tm_min, t.tm_sec, 0))

    def CeGenRandom(self, n, p, *_):
        if 'random' in self.o.fail: return 0
        self.wr(p, S.os.urandom(n)); return 1

    def q_GetInstance_QVICIFStreamCore(self, *_): return 0x7001
    def q_SetOnEventCallback_QVICIFStreamCore(self, this, cb, *_): return 1
    def q_SetOffEventCallback_QVICIFStreamCore(self, *_): return 1
    def q_RequestStreamConnection_QVICIFStreamCore(self, this, url, kind, stream, empty, *_):
        p, n = self.r32(url), self.r32(url + 4)
        s = self.rd(p, n).decode()
        if not (s.startswith('https://') and s.endswith(':443/')) or self.asked: self.problem(f'RequestStreamConnection({s!r}) after {self.asked!r}')
        self.asked = s[8:-5]
        print(f'sim: the way to {self.asked} is asked for')
        return 1
    def q_RequestStreamControl_QVICIFStreamCore(self, this, what, *_):
        if what == 1: print(f'sim: the way to {self.asked} is given back'); self.asked = None
        return 1

    def n_FwpmEngineOpen0(self, server, authn, ident, session, out, *_):
        if self.r32(session + 24) != 1: self.problem('the firewall rules would stay')
        self.w32(out, 0x7100)
        return 0
    def n_FwpmEngineClose0(self, *_): self.permits.clear(); self.wide = False; return 0
    def n_FwpmSubLayerAdd0(self, engine, s, *_):
        if self.rd(s, 16)[-1] != self.o.id: self.problem('the firewall rules do not carry the PackageID of this app: PACKAGE in host/net/net.c')
        return 0
    def n_FwpmFilterAdd0(self, engine, f, *_):
        flags, n, conds, action = (self.r32(f + i) for i in (24, 80, 84, 88))
        c = [self.rd(conds + 28 * i, 28) for i in range(n)]
        if n == 3 and self.o.net in ('wide', 'names', 'half'): return 0
        if n == 3 and struct.unpack_from('<I', c[2], 20)[0] != 12: self.problem('the program in the rule is no blob')
        if n == 2: self.wide = True
        if flags == 8 and action == 0x1002: self.permits.add(tuple(struct.unpack_from('<H', x, 24)[0] for x in c[:2]))
        print(f'sim: a rule for {"one program" if n == 3 else "all programs"}')
        return 0
    def n_FwpmGetAppIdFromFileName0(self, path, out, *_):
        if not self.wstr(path).endswith('.exe'): self.problem(f'a rule for {self.wstr(path)!r}')
        p = self.alloc(16); self.wr(p, struct.pack('<2I4s', 4, p + 8, b'app\0')); self.w32(out, p)
        return 0
    def n_FwpmFreeMemory0(self, pp, *_): self.w32(pp, 0); return 0

    def away(self, f):
        """a system call that waits: the other threads go on"""
        self.turn.release()
        try: return f()
        finally: self.turn.acquire()

    def n_WSAStartup(self, *_): return 0
    def n_WSAGetLastError(self, *_): return self.wsa
    def fail(self, e): self.wsa = e; return -1
    def n_gethostbyname(self, name, *_):
        host = self.cstr(name).decode()
        if self.o.net == 'names' and not self.wide: self.wsa = 11001; return 0
        if self.o.net == 'slow': self.away(lambda: time.sleep(60))
        try: ips = [] if self.o.net == 'offline' else ['192.0.2.1'] if self.o.net in ('blocked', 'silent') else self.away(lambda: socket.gethostbyname_ex('github.com' if self.o.net == 'wrong' else host)[2])
        except OSError: ips = []
        if not ips: self.wsa = 11001; return 0
        if self.o.net == 'half': ips = ['192.0.2.1', *ips[:1]]
        for ip in ips: self.hosts[ip] = host
        p = self.alloc(256)
        at = [p + 128 + 4 * i for i in range(len(ips[:8]))]
        for a, ip in zip(at, ips): self.wr(a, socket.inet_aton(ip))
        self.wr(p, struct.pack('<IIhhI', name, 0, 2, 4, p + 16) + struct.pack(f'<{len(at) + 1}I', *at, 0))
        return p
    def n_socket(self, *_):
        s = socket.socket(); s.setblocking(False); self.parts = 0
        self.socks[s.fileno()] = s
        return s.fileno()
    def n_ioctlsocket(self, *_): return 0
    def n_connect(self, s, a, n, *_):
        port, ip = struct.unpack('>H', self.rd(a + 2, 2))[0], socket.inet_ntoa(self.rd(a + 4, 4))
        if self.o.net == 'half' and not self.wide and ip != '192.0.2.1': return self.fail(10061)      # one refused, one dead
        if self.o.net == 'blocked' or self.asked != self.hosts.get(ip) or (6, port) not in self.permits: return self.fail(10013)
        if self.o.net == 'silent':
            self.deaf = socket.create_server(('127.0.0.1', 0))
            ip, port = self.deaf.getsockname()
        self.socks[s].connect_ex((ip, port))
        return self.fail(10035)
    def n_select(self, _, r, w, x, t, *_a):
        sets = [[self.r32(p + 4 + 4 * i) for i in range(self.r32(p))] if p else [] for p in (r, w, x)]
        got = self.away(lambda: select.select(*sets, self.r32(t)))
        for p, g in zip((r, w, x), got):
            if p: self.wr(p, struct.pack(f'<{len(g) + 1}I', len(g), *g))
        return sum(map(len, got))
    def n_getsockopt(self, s, level, name, out, n, *_): self.w32(out, 10061 if self.socks[s].getsockopt(socket.SOL_SOCKET, socket.SO_ERROR) else 0); return 0
    def n_send(self, s, p, n, *_):
        try: return self.socks[s].send(self.rd(p, n))
        except BlockingIOError: return self.fail(10035)
        except OSError: return self.fail(10054)
    def n_recv(self, s, p, n, *_):
        try: b = self.socks[s].recv(n)
        except BlockingIOError: return self.fail(10035)
        except OSError: return self.fail(10054)
        if self.o.net == 'cut' and n == 5 and b[:1] == b'\x17':          # the head of a TLS record with data
            self.parts += 1
            if self.parts > 1: return self.fail(10054)
        self.wr(p, b)
        return len(b)
    def n_closesocket(self, s, *_): self.socks.pop(s).close(); return 0

    # ---- its position ----
    def q_GetInstance_QVICIFLocation(self, *_): return 0x7002
    def q_Initialize_QVICIFLocation(self, *_): return 0
    def q_SetOnEventCallback_QVICIFLocation(self, this, cb, *_): self.fixes = [cb, self.now() + 1]; return int(self.o.gps_refuses != 'callback')
    def q_SetOffEventCallback_QVICIFLocation(self, *_): self.fixes = None; print('sim: nobody waits for the position'); return 1
    def q_RequestGNSSData_QVICIFLocation(self, this, on, *_): print(f'sim: the position is {"wanted" if on else "not wanted"}'); return int(self.o.gps_refuses != 'request')

    # ---- the rest of the car (host/car of the showcase). It follows what other apps' code expects of a unit, not a unit ----
    listeners, waves = {}, []
    def car(self, what): return what in self.o.car
    def soon(self, who, entry, a=0, b=0):
        cb = self.listeners.get(who)
        if cb: self.todo.append((self.r32(self.r32(cb) + 4 * entry), cb, a, b, 0))
    def q_0APS_UserDataSetting(self, this, *_): self.wr(this, b'\xaa' * 256); return this
    def q_1APS_UserDataSetting(self, *_): return 0
    def q_GetNightMode_APS_UserDataSetting(self, *_):
        self.nights += 1
        if self.car('dies') or self.car('dies-later') and self.nights == 2: print('sim: the night setting ends the app', flush=True); os._exit(0)
        return 0xAB00 | (self.car('night') or self.car('dusk') and self.nights > 1)     # only the low byte counts

    def q_GetInstance_QVICIFHUInfo(self, *_): return 0x7003
    def q_AddEventCallback_QVICIFHUInfo(self, this, cb, *_):
        if self.car('deaf'): return 0xAB00
        self.listeners['drive'] = cb
        self.soon('drive', 5, 1, 1)
        self.soon('drive', 2, 3 if self.car('drives') else 0, 0xAB00 | self.car('drives'))
        return 1
    def q_DeleteEventCallback_QVICIFHUInfo(self, this, cb, *_): print('sim: nobody listens for driving'); return int(self.listeners.pop('drive', 0) == cb)
    def q_RequestGetSystemLanguage_QVICIFHUInfo(self, *_): return 4
    def q_RequestGetSpeechLanguage_QVICIFHUInfo(self, this, system, *_): return system + 10

    def q_GetInstance_QVICIFMedia(self, *_): return 0x7004
    def q_GetWaveDeviceId_QVICIFMedia(self, this, kind, out, *_): self.w32(out, 40 + kind); return 1
    def q_GetInstance_QVICIFResourceStat(self, *_): return 0x7005
    def q_SetOnEventCallback_QVICIFResourceStat(self, this, cb, *_): self.listeners['sound'] = cb; return 1
    def q_SetOffEventCallback_QVICIFResourceStat(self, *_): self.listeners.pop('sound', 0); return 1
    def q_RequestAudioOutputInfotainment_QVICIFResourceStat(self, *_):
        print('sim: the second sound output is asked for')
        if self.car('no-leave'): return 0
        self.soon('sound', 1, int(not self.car('busy')))
        return 1
    def q_ReleaseAudioOutputInfotainment_QVICIFResourceStat(self, *_): print('sim: the second sound output is given back'); return 1

    def waveOutOpen(self, out, device, f, *_):
        form = struct.unpack('<HHIIHHH', self.rd(f, 18))
        if form[0] != 1 or form[3] != form[2] * form[4] or form[4] != form[1] * form[5] // 8: self.problem(f'waveOutOpen with {form}')
        if self.car('no-sound'): return 2
        print(f'sim: sound opens on device {device if device != 0xFFFFFFFF else "any"}')
        self.wave_rate = form[3]
        self.w32(out, 0x7100); return 0
    def waveOutPrepareHeader(self, h, p, n, *_):
        if n != 32: self.problem(f'a wave header of {n} bytes')
        self.w32(p + 16, 2); return 0
    def waveOutWrite(self, h, p, n, *_):
        at, length = self.r32(p), self.r32(p + 4)
        s = struct.unpack(f'<{length // 2}h', self.rd(at, length))
        turns = sum(a < 0 <= b for a, b in zip(s[::2], s[2::2]))
        print(f'sim: sound of {length / self.wave_rate:.2f} s, {turns * self.wave_rate / length:.0f} Hz, the loudest {max(map(abs, s))}')
        if not self.car('stuck'): self.waves.append((self.now() + length / self.wave_rate, p))
        return 0
    def waveOutReset(self, *_): self.waves.clear(); return 0
    def waveOutUnprepareHeader(self, *_): return 0
    def waveOutClose(self, *_): print('sim: sound is closed'); return 0

    def q_GetInstance_QVICIFBuiltInSpeech(self, *_): return 0x7006
    def q_Initialize_QVICIFBuiltInSpeech(self, *_): return 0
    def q_AddEventCallback_QVICIFBuiltInSpeech(self, this, cb, *_): self.listeners['speech'] = cb; return 1
    def q_DeleteEventCallback_QVICIFBuiltInSpeech(self, this, cb, *_): print('sim: nobody listens to speech'); return int(self.listeners.pop('speech', 0) == cb)
    def q_RequestStartTextToSpeech_QVICIFBuiltInSpeech(self, this, language, *_):
        if language != 14: self.problem(f'speech in language {language}')
        if self.car('dumb'): return 0
        self.soon('speech', 1, 1); return 1
    def q_RequestReadTextToSpeech_QVICIFBuiltInSpeech(self, this, i, p, n, *_):
        print(f'sim: speech says {self.rd(p, n)!r}')
        if self.car('no-text'): return 0
        self.soon('speech', 2, i, 0); return 1
    def q_RequestEndTextToSpeech_QVICIFBuiltInSpeech(self, *_): print('sim: speech ends'); return 1

    # ---- Qt5Core ----
    def new_string(self, at, s):
        d = self.alloc(2 * len(s) + 2)
        self.wr(d, s.encode('utf-16-le'))
        self.strings[d] = s
        self.w32(at, d)

    def string(self, at): return self.strings[self.r32(at)]
    def q_fromWCharArray_QString(self, ret, s, n, *_):
        self.new_string(ret, self.rd(s, 2 * n).decode('utf-16-le') if n else '')
        return ret
    def q_1QString(self, *_): return 0
    def q_utf16_QString(self, s, *_): return self.r32(s)
    def q_qInstallMessageHandler(self, f, *_): self.tell = f; return 0
    def LocalAlloc(self, flags, n, *_): return 0 if 'memory' in self.o.fail and self.now() > 2 else super().LocalAlloc(flags, n)
    def CreateFileW(self, name, access, *a):
        n = self.wstr(name)
        if n.startswith(self.package) and n.endswith('.exe') and not access & 0x40000000: return self.handle(open(self.o.exe, 'rb', buffering=0))     # its own program
        if 'disk' in self.o.fail and access & 0x40000000: self.last_error = 112; return S.INVALID
        return super().CreateFileW(name, access, *a)
    def WriteFile(self, h, buf, n, put, *_):
        f = self.handles[h]
        if 'full' in self.o.fail and 'HDD3' in str(getattr(f, 'name', '')) and f.tell() + n > os.fstat(f.fileno()).st_size:
            self.last_error = 112
            if put: self.w32(put, 0)
            return 0
        return super().WriteFile(h, buf, n, put)
    def q_fromLocalFile_QUrl(self, ret, s, *_): self.new_string(ret, self.string(s)); return ret
    def q_1QUrl(self, *_): return 0
    def q_0QObject(self, o, *_): return o
    def q_1QObject(self, *_): return 0
    def q_0QVariant(self, v, n, *_): self.w32(v, n); return v
    def q_1QVariant(self, *_): return 0
    def q_1Connection_QMetaObject(self, *_): return 0

    def q_setProperty_QObject(self, o, name, v, *_):
        self.props[self.cstr(name).decode()] = self.r32(v)
        return 1

    def slots(self, obj):
        """reads the receiver's meta-object as Qt 5.1 does -> ({signature: index}, its metacall)"""
        code = self.r32(self.r32(obj))                              # metaObject() is virtual function 0
        meta = self.find_meta(code)
        sup, strs, data, call = struct.unpack('<4I', self.rd(meta, 16))
        if sup != self.super_meta:
            self.problem('the meta-object has no parent')
        def text(i):
            ref, n, _, off = struct.unpack('<iiIi', self.rd(strs + 16 * i, 16))
            s = self.rd(strs + 16 * i + off, n + 1)
            if ref != -1 or s[-1:] != b'\0' or b'\0' in s[:-1]:
                self.problem(f'string {i} of the meta-object is wrong: {s}')
            return s[:-1].decode()
        u = lambda i: self.r32(data + 4 * i)
        if u(0) != 7:
            self.problem(f'meta-object revision {u(0)}')
        out = {}
        for m in range(u(4)):
            nm, argc, par, _, flags = (u(u(5) + 5 * m + k) for k in range(5))
            out[f'{text(nm)}({",".join({2: "int"}[u(par + 1 + k)] for k in range(argc))})'] = m
        return out, call

    def find_meta(self, fn):
        """metaObject() only returns a constant: read it from its code ([push, mov;] ldr r0, [pc, #n]; return)"""
        a = fn & ~1
        if self.rd(a, 2) == b'\x2d\xe9':
            a += 6
        op = struct.unpack('<H', self.rd(a, 2))[0]
        if op >> 11 != 9:
            raise S.SimError('metaObject() does not look as expected')
        return self.r32(((a + 4) & ~3) + 4 * (op & 0xFF))

    def q_connect_QObject(self, ret, sender, signal, recv, slot, how, *_):
        sig, sl = self.cstr(signal).decode(), self.cstr(slot).decode()
        slots, call = self.slots(recv)
        known = ('2afterRendering()', '2frameSwapped()', '2notifyWillSetWidgetState()', '2notifyDidSetWidgetState()', '2touched(int,int,int)', '2wantsFullScreen()')
        if 'signal' in self.o.fail and sig == '2frameSwapped()': self.w32(ret, 0); return ret
        ok = sig in known and sl[:1] == '1' and sl[1:] in slots
        if not ok:
            self.problem(f'cannot connect {sig} to {sl}; slots: {list(slots)}')
        else:
            self.links[sig[1:].split('(')[0]] = (recv, call, slots[sl[1:]])
        self.w32(ret, int(ok))
        return ret

    def q_startTimer_QObject(self, o, ms, *_):
        self.beats.append([self.now() + ms / 1000, ms / 1000, o])
        return len(self.beats)

    # ---- Qt5Gui, Qt5Quick ----
    def q_0QGuiApplication(self, o, argc, argv, *_):
        a = [self.cstr(self.r32(self.r32(argv) * 0 + argv + 4 * i)).decode() for i in range(self.r32(argc))]
        print('sim: Qt got', a)
        if a[1:3] != self.o.args.split()[:2]:
            self.problem('Qt did not get the launch and package IDs')
        return o

    def q_0QQuickView(self, o, *_): self.view = o; return o
    def q_setResizeMode_QQuickView(self, *_): return 0
    def q_resize_QWindow(self, *_): return 0
    def q_0QColor(self, c, n, *_):
        if n != 19: self.problem('the window is not see-through')
        return c
    def q_setColor_QQuickWindow(self, *_): return 0
    def q_requestActivate_QWindow(self, *_): return 0
    def q_update_QQuickWindow(self, *_): self.update_wanted = True; return 0

    def q_setSource_QQuickView(self, v, url, *_):
        p = self.string(url)
        self.root_item = self.alloc(16) if (Path(self.o.exe).parent / 'qml' / p.rsplit('\\', 1)[-1]).exists() else 0
        print('sim: QML', p, '' if self.root_item else 'NOT FOUND beside the exe')
        return 0

    def q_rootObject_QQuickView(self, *_): return self.root_item

    def q_show_QWindow(self, *_):
        if not self.win:
            self.windows[1] = 0
            self.eglCreateWindowSurface(0, 0, 1)
            glfw.make_context_current(self.win)
            glfw.swap_interval(0)
            glfw.set_mouse_button_callback(self.win, self.on_button)
            glfw.set_cursor_pos_callback(self.win, lambda *_: self.down and self.touch(2, *self.cursor()))
            glfw.set_key_callback(self.win, self.on_key)
        self.visible = self.update_wanted = True
        self.shows += 1
        return 0

    def q_hide_QWindow(self, *_): self.visible = False; return 0
    def q_exec_QGuiApplication(self, *_): self.call_guest(self.loop); return 0

    # ---- IVIExtension ----
    def q_0QIVIBuiltInSystemUI(self, o, *_): self.ui = o; return o

    def q_getWidgetAttribute_QIVIBuiltInSystemUI(self, this, ret, *_):
        if this != self.ui: self.problem('getWidgetAttribute: this and the result are swapped')
        self.wr(ret, struct.pack('<7i', *self.place))
        return ret

    def answered(self, what):
        if what in self.waiting: self.waiting.remove(what)
        else: self.problem(f'{what} was answered without being asked')
        return 0

    def q_reportWillSetWidgetStateCompleted_QIVIBuiltInSystemUI(self, *_): return self.answered('will')
    def q_reportDidSetWidgetStateCompleted_QIVIBuiltInSystemUI(self, *_): return self.answered('did')
    def q_requestFullScreenView_QIVIBuiltInSystemUI(self, *_): self.set_state(4); return 0

    def q_registerAppDescriptions_QIVIBuiltInSystemUI(self, this, name, spoken, icon, *_):
        name, icon = self.string(name), self.string(icon)
        print(f'sim: tile text {name!r}, picture {icon!r}')
        if (self.place[6] == 2) != bool(name): self.problem('tile text given at the wrong time')
        f = icon.rsplit('\\', 1)[-1]
        if icon and not (Path(self.o.exe).parent / f).exists(): self.problem(f'{f} is not beside the exe')
        return 0

    # ---- events ----
    def emit(self, signal, *ints):
        if signal not in self.links:
            return
        recv, call, slot = self.links[signal]
        a = self.alloc(4 + 8 * len(ints) + 4)
        for i, v in enumerate(ints):
            self.w32(a + 4 + 4 * i, a + 4 + 4 * len(ints) + 4 * i)
            self.w32(a + 4 + 4 * len(ints) + 4 * i, v)
        self.todo.append((call, recv, 0, slot, a))

    def set_state(self, n):
        if IVI in self.o.without: return
        if self.turning: self.todo.append(lambda: self.set_state(n)); return      # one after the other, as the HMI does it
        self.turning = True
        def change(): self.place = PLACES[n]; print(f'sim: HMI state {n}'); self.waiting.append('did')
        self.waiting.append('will')
        self.emit('notifyWillSetWidgetState')
        self.todo.append(change)
        self.emit('notifyDidSetWidgetState')
        def over():
            self.turning = False
            if self.waiting: self.problem(f'the HMI got no answer to {self.waiting}')
        self.todo.append(over)

    def touch(self, kind, x, y):
        x, y = int(x), int(y)
        px, py, pw, ph = (self.props.get(k, 0) for k in ('placeX', 'placeY', 'placeWidth', 'placeHeight'))
        if kind == 1:
            self.down = self.visible and px <= x < px + pw and py <= y < py + ph
            if self.down and self.place[6] == 3 and y < self.place[5]:
                self.down = False
                print(f"sim: touch at {x},{y} is in the unit's banner")
            elif not self.down: print(f'sim: touch at {x},{y} is outside the app')
        if self.down: self.emit('touched', kind, x, y)
        if kind == 0: self.down = False

    def on_button(self, win, b, action, mods): self.touch(int(action == glfw.PRESS), *self.cursor())
    def on_key(self, win, key, code, action, mods):
        n = {glfw.KEY_F: 4, glfw.KEY_T: 3, glfw.KEY_H: 2}.get(key)
        if n and action == glfw.PRESS: self.set_state(n)

    def gl_state(self):
        out = {}
        for k, (e, n) in GL_SET.items():
            v = (S.C.c_int * 4)(); self.gl.glGetIntegerv(e, v); out[k] = tuple(v[:n])
        for k, e in (('blend', 0xBE2), ('scissor', 0xC11), ('depth', 0xB71)): out[k] = bool(self.gl.glIsEnabled(e))
        v = S.C.c_int(); self.gl.glGetVertexAttribiv(0, 0x8622, S.C.byref(v)); out['attribute 0'] = v.value
        return out

    def frame_start(self):
        g = self.gl
        if not self.frames:
            b = S.C.c_uint(); g.glGenBuffers(1, S.C.byref(b)); g.glBindBuffer(0x8892, b)
            g.glEnable(0xBE2); g.glEnable(0xC11); g.glPixelStorei(0xCF5, 4); g.glActiveTexture(0x84C1)
        g.glViewport(0, 0, S.W, S.H); g.glScissor(0, 0, S.W, S.H)
        g.glClearColor(*[S.C.c_float(v) for v in (0.05, 0.06, 0.08, 1)]); g.glClear(0x4000)
        self.before = self.gl_state()

    def frame_end(self):
        after = self.gl_state()
        if after != self.before: self.problem(f'OpenGL state not put back: {self.before} -> {after}')
        self.frames += 1
        self.eglSwapBuffers()
        self.emit('frameSwapped')

    def qt_next(self, *_):
        while True:
            self.pump()
            t = self.now()
            if self.o.close_at and t >= self.o.close_at: print('sim: the unit closes the app'); return 0
            if self.script and t >= self.wake: self.wake = t + next(self.script)
            while self.states and self.states[0][0] <= t: self.set_state(int(self.states.pop(0)[1]))
            while self.signals and self.signals[0][0] <= t: self.emit(self.signals.pop(0)[1])
            while self.drags and self.drags[0][0] <= t:
                _, x0, y0, x1, y1 = self.drags.pop(0)
                self.touch(1, x0, y0)
                for i in range(1, 11): self.path_later(t + i * 0.025, x0 + (x1 - x0) * i / 10, y0 + (y1 - y0) * i / 10, i == 10)
            while self.holds and self.holds[0][0] <= t:
                _, x0, y0, x1, y1, s = self.holds.pop(0)
                self.touch(1, x0, y0)
                self.path_later(t + s, x1, y1, False)
                self.path_later(t + s + 0.05, x1, y1, True)
            while self.later and self.later[0][0] <= t:
                _, x, y, last = self.later.pop(0)
                self.touch(2, x, y)
                if last: self.touch(0, x, y)
            if self.todo:
                e = self.todo.popleft()
                if callable(e):
                    e(); continue
                self.wr(self.args, struct.pack('<4I', *e[1:]))
                return e[0]
            while self.waves and self.waves[0][0] <= t: p = self.waves.pop(0)[1]; self.w32(p + 16, self.r32(p + 16) | 1)
            if self.fixes and self.o.gps and t >= self.fixes[1]:
                self.fixes[1] = t + 1
                lat, lon = (round(v * 3600000) & S.U32 for v in self.o.gps)
                self.wr(self.args, struct.pack('<4I', self.fixes[0], lon, lat, 0))
                return self.r32(self.r32(self.fixes[0]) + 4)
            for b in self.beats:
                if t >= b[0]:
                    b[0] = t + b[1]
                    self.beat += 1
                    self.wr(self.args, struct.pack('<4I', b[2], self.args, 0, 0))
                    return self.r32(self.r32(b[2]) + 4 * 6)       # timerEvent: virtual function 6 of QObject
            if 'message' in self.o.fail and self.tell and t > 1:
                a = self.alloc(8); self.new_string(a, 'something of Qt')
                self.todo.append((self.tell, 1, a, a, 0)); self.tell = 0
                continue
            if self.visible and self.update_wanted and not ('paint' in self.o.fail and self.shows < 2):
                self.update_wanted = False
                self.todo.append(self.frame_start)
                self.emit('afterRendering')
                self.todo.append(self.frame_end)
                continue
            self.pump(0.002)

    later, shows, tell = [], 0, 0
    # ---- --step: what a person would do, by the names on the screen (src/shell.rs of the app tells them) ----
    def OutputDebugStringW(self, s, *a):
        if self.wstr(s).startswith('[see]'):
            if self.lines is not None: self.lines.append(self.wstr(s).rstrip()[6:])
        else: super().OutputDebugStringW(s, *a)

    def ui_see(self):
        """the things on the screen, in its 768x1024 pixels"""
        self.lines = []
        self.emit('touched', 9, 0, 0)
        for _ in range(300):
            if self.lines and self.lines[-1] == 'end': break
            yield 0.01
        else: raise StepError('the app does not tell what is on the screen: its src/shell.rs is not the current one, or it hangs')
        things, (dx, dy) = [], self.place[:2]
        for ln in self.lines[1:-1]:
            f = ln.split('|')
            n = [int(v) for v in (*f[:2], *f[3:11], *f[12:15])]
            things.append(dict(id=n[0], within=n[1], kind=f[2], at=[n[2] + dx, n[3] + dy, n[4], n[5]], sight=[n[6] + dx, n[7] + dy, n[8], n[9]],
                               marks=f[11], letters=n[10], needs=n[11:13], name=f[15], value=f[16]))
        self.lines = None
        # what each text and touch area is a part of: the smallest component around its middle, else the touch area under a text
        size = lambda t: t['at'][2] * t['at'][3]
        holds = lambda c, t: (c['at'][0] <= t['at'][0] + t['at'][2] / 2 <= c['at'][0] + c['at'][2] and c['at'][1] <= t['at'][1] + t['at'][3] / 2 <= c['at'][1] + c['at'][3]
                              and all((m in c['marks']) == (m in t['marks']) for m in 'ps'))
        parts, areas = [t for t in things if t['kind'] not in ('text', 'touch', 'scroll', 'dialog')], [t for t in things if t['kind'] == 'touch' and size(t) < 300000]
        for t in things:
            if t['kind'] not in ('text', 'touch'): t['within'] = 0
        for t in things:
            if t['kind'] in ('text', 'touch'):
                c = min((c for c in parts if holds(c, t) and size(t) <= 1.3 * size(c)), key=size, default=None)
                if not c and t['kind'] == 'text': c = min((c for c in areas if holds(c, t)), key=size, default=None)
                t['within'] = c['id'] if c else 0
        for i, t in enumerate(things):                             # a dialog hides what was drawn before it
            if t['kind'] == 'dialog':
                for u in things[:i]: u['marks'] += 'u'
        return things

    @staticmethod
    def ui_named(things, name):
        """the parts called `name` that take touches"""
        name, _, nth = name.partition('#')
        by = {t['id']: t for t in things}
        live = {t['within'] for t in things if t['kind'] == 'touch' and 'd' not in t['marks']} | {t['id'] for t in things if t['kind'] in ('field', 'select', 'slider')}
        hits = []
        for same in (lambda t: name in (t['name'], t['value']), lambda t: name.lower() in t['name'].lower()):
            for t in things:
                if t['kind'] == 'touch' or 'u' in t['marks'] or not same(t): continue
                c = t if t['kind'] != 'text' else by.get(t['within'])
                if c and 'd' not in c['marks'] and (c['kind'] == 'touch' or c['id'] in live) and c not in hits: hits.append(c)
            if hits: break
        return hits[int(nth) - 1:int(nth)] if nth else hits

    def ui_find(self, name):
        """the middle of the thing called `name`, scrolled into sight if need be"""
        for turn in range(12):
            things = yield from self.ui_see()
            hits = self.ui_named(things, name)
            shown = [t for t in hits if min(t['sight'][2:]) >= 0.6 * min(t['at'][2:])]
            if len(shown) > 1: raise StepError(f'{len(shown)} things are called {name!r}: say {name}#1 to {name}#{len(shown)}')
            if shown:
                x, y, w, h = shown[0]['sight']
                return x + w / 2, y + h / 2
            if hits and 's' not in hits[0]['marks']: raise StepError(f'{name!r} is out of sight and nothing scrolls there')
            rolls = self.ui_rolls(things)
            if not rolls or turn == 11: break
            # a row that ListView has not made yet has no place: look below, then above
            way = 400 if turn < 6 else -400
            if hits: way = hits[0]['at'][1] + hits[0]['at'][3] / 2 - (min(t['sight'][1] for t in rolls) + max(t['sight'][1] + t['sight'][3] for t in rolls)) / 2
            yield from self.ui_scroll(way > 0, max(40, abs(way)), rolls)
        raise StepError(f'nothing to tap is called {name!r}. There is: ' + ', '.join(sorted({repr(t["name"] or t["value"]) for t in things if (t['name'] or t['value']) and min(t['sight'][2:]) > 0})))

    @staticmethod
    def ui_rolls(things):
        """the largest thing that scrolls, in a list"""
        return sorted((t for t in things if t['kind'] == 'scroll' and 'u' not in t['marks'] and min(t['sight'][2:]) > 60), key=lambda t: -t['sight'][2] * t['sight'][3])[:1]

    def ui_scroll(self, down, way, rolls):
        top, end = min(t['sight'][1] for t in rolls), max(t['sight'][1] + t['sight'][3] for t in rolls)
        x, mid, half = rolls[0]['sight'][0] + 5, (top + end) / 2, min(way, end - top - 60) / 2 * (1 if down else -1)
        self.touch(1, x, mid + half)
        for i in range(1, 11):
            self.touch(2, x, mid + half - 2 * half * i / 10)
            yield 0.025
        yield 0.15                                                 # held still, so that it does not fly on
        self.touch(0, x, mid - half)
        yield 0.5

    def ui_beats(self, n):
        """waits until the app's own timer has fired n times, 50 a second at most: on a busy PC that takes longer"""
        end = self.beat + n
        for _ in range(3000):
            if self.beat >= end: break
            yield 0.01

    def ui_press(self, x, y, seconds=0.06):
        self.touch(1, x, y)
        yield seconds
        self.touch(0, x, y)

    def ui_key(self, name):
        things = yield from self.ui_see()
        hit = [t for t in things if t['kind'] == 'key' and t['name'] == name]
        if hit: yield from self.ui_press(*(hit[-1]['at'][i] + hit[-1]['at'][i + 2] / 2 for i in (0, 1)))
        if hit: yield 0.12
        return bool(hit)

    def ui_picture(self, name):
        # The list and the picture must be of the same moment, also on a busy PC: what the app lists is the same before and after the picture.
        path = Path(self.o.out) / name
        things = yield from self.ui_see()
        for _ in range(40):
            yield from self.ui_beats(3)
            for _ in range(50):                                    # what was wanted is drawn; something may move all the time, so not for ever
                if not self.update_wanted and not self.todo: break
                yield 0.01
            frame, was = self.frame, things
            things = yield from self.ui_see()
            if things == was: break
        S.write_png(str(path) + '.png', S.W, S.H, frame)
        Path(str(path) + '.json').write_text(json.dumps(dict(place=self.place[:4], banner=self.place[5] - self.place[1] if self.place[6] == 3 else 0, things=things), ensure_ascii=False, indent=1))

    def ui_steps(self):
        for n, step in enumerate(self.o.step, 1):
            do, _, what = step.strip().partition(' ')
            print(f'sim: step {n}: {step}')
            try:
                if do in ('tile', 'full', 'hide'):
                    self.set_state(dict(tile=3, full=4, hide=2)[do])
                    yield from self.ui_beats(38)
                elif do == 'wait': yield float(what)
                elif do == 'tap':
                    x, y = yield from self.ui_find(what)
                    yield from self.ui_press(x, y)
                    yield from self.ui_beats(28)
                elif do == 'hold':
                    seconds, _, what = what.partition(' ')
                    x, y = yield from self.ui_find(what)
                    yield from self.ui_press(x, y, float(seconds))
                    yield from self.ui_beats(28)
                elif do == 'steal':                                # the unit takes the finger away, as for a swipe between its panes
                    x, y = yield from self.ui_find(what)
                    self.touch(1, x, y)
                    yield 0.1
                    self.touch(3, x, y)
                    self.down = False
                    yield from self.ui_beats(28)
                elif do == 'expect-disabled':
                    things = [t for t in (yield from self.ui_see()) if t['name'] == what and t['kind'] not in ('text', 'touch')]
                    if not things or 'd' not in things[0]['marks']: raise StepError(f'{what!r} is {"not disabled" if things else "not there"}')
                elif do in ('expect-on', 'expect-off'):
                    things = [t for t in (yield from self.ui_see()) if t['name'] == what and t['kind'] not in ('text', 'touch')]
                    if not things or ('c' in things[0]['marks']) != (do == 'expect-on'): raise StepError(f'{what!r} is {"not on" if things else "not there"}' if do == 'expect-on' or not things else f'{what!r} is on')
                elif do == 'slide':                                # slide 0.7 Level
                    part, _, what = what.partition(' ')
                    things = yield from self.ui_see()
                    bar = next((t for t in things if t['kind'] == 'slider' and t['name'] == what), None)
                    if not bar: raise StepError(f'no slider is called {what!r}. There are: {[t["name"] for t in things if t["kind"] == "slider"]}')
                    x, y, w, h = bar['at']
                    for i in range(6):
                        self.touch(2 if i else 1, x + 18 + (w - 36) * (0.5 + (float(part) - 0.5) * i / 5), y + h / 2)
                        yield 0.03
                    self.touch(0, x + 18 + (w - 36) * float(part), y + h / 2)
                    yield from self.ui_beats(28)
                elif do == 'type':
                    for c in what:
                        name = 'space' if c == ' ' else c
                        sheet = 'abc' if c.isascii() and c.isalpha() else 'åäö' if c.isalpha() else '123'
                        for _ in range(4):
                            if (yield from self.ui_key(name)): break
                            if not (yield from self.ui_key(sheet)): yield from self.ui_key('Shift')
                        else: raise StepError(f'no key {c!r}: is a field open, and on the number pad?')
                elif do == 'scroll':
                    things = yield from self.ui_see()
                    rolls = self.ui_rolls(things)
                    if not rolls: raise StepError('nothing scrolls here')
                    yield from self.ui_scroll(what != 'up', 500, rolls)
                    if [t['at'] for t in (yield from self.ui_see())] == [t['at'] for t in things]: print('sim: nothing moved: this is the end, or all of it fits')
                elif do in ('expect', 'expect-not'):
                    for _ in range(30 if do == 'expect' else 1):
                        things = yield from self.ui_see()
                        has = [t for t in things if 'u' not in t['marks'] and what in (t['name'] + '\n' + t['value'])]
                        there = any(min(t['sight'][2:]) > 0 for t in has)
                        if there: break
                        yield 0.1
                    if there != (do == 'expect'): raise StepError(f'{what!r} is {"on the screen" if there else "there, but out of sight: scroll first" if has else "not on the screen"}. There is: ' + ', '.join(repr(t['name'] or t['value']) for t in things if (t['name'] or t['value']) and min(t['sight'][2:]) > 0))
                elif do == 'look': yield from self.ui_picture(what or f'step{n}')
                else: raise StepError('steps are tile, full, hide, tap, hold, steal, slide, type, scroll, wait, expect, expect-not, expect-on, expect-off, expect-disabled, look')
            except (StepError, ValueError) as e:
                self.problem(f'step {n}, {step!r}: {e}')
                if self.o.out and self.visible:
                    try: yield from self.ui_picture('failed')
                    except StepError: pass
                break
        yield max(0.9, 2.5 - self.now())                           # what is saved a moment later, and the log's way to the USB stick
        self.o.exit_after = self.o.exit_after or self.now()
        while True: yield 1

    def path_later(self, *a): self.later = sorted(self.later + [a])

    def mouse(self, msg, x, y):                                  # --tap
        self.touch(1 if msg == S.WM_LBUTTONDOWN else 0, x, y)

    def run(self):
        with self.turn: rc = super().run()
        print(f'sim: {self.frames} frames, {len(self.problems)} problems')
        return rc or int(bool(self.problems))


def main():
    import argparse
    nums = lambda n: lambda s: tuple(map(float, s.split(','))) if s.count(',') == n - 1 else 1 / 0
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('exe')
    ap.add_argument('--id', type=lambda s: int(s, 0), default=0xB5)
    ap.add_argument('--tap', action='append', default=[], type=nums(3), metavar='T,X,Y')
    ap.add_argument('--drag', action='append', default=[], type=nums(5), metavar='T,X0,Y0,X1,Y1')
    ap.add_argument('--hold', action='append', default=[], type=nums(6), metavar='T,X0,Y0,X1,Y1,SECONDS', help='press, wait, slide to the second place, release')
    ap.add_argument('--state', action='append', default=[], type=nums(2), metavar='T,2|3|4', help='the HMI collapses the tile, opens it, or gives the full screen')
    ap.add_argument('--shot', action='append', default=[], type=lambda s: (float(s.split(',', 1)[0]), s.split(',', 1)[1]), metavar='T,FILE.png')
    ap.add_argument('--step', action='append', default=[], help='see ihu_look.py; not together with --state')
    ap.add_argument('--out', help='the folder for what the step `look NAME` writes: NAME.png and NAME.json')
    ap.add_argument('--signal', action='append', default=[], type=lambda s: (float(s.split(',')[0]), s.split(',')[1]), metavar='T,NAME', help='a signal without arguments from main.qml')
    ap.add_argument('--without', action='append', default=[], metavar='DLL', help='a DLL that cannot be loaded')
    ap.add_argument('--net', choices=('unit', 'blocked', 'offline', 'wrong', 'silent', 'wide', 'names', 'half', 'slow', 'cut'), default='unit',
                    help='unit: connections pass once the app has asked as the unit wants it. blocked: never. offline: no names. wrong: another server answers. silent: nothing comes back. '
                    'wide: a firewall rule for one program does not count. names: nor for the lookup. half: the first address is refused, the second is dead, until all programs may. slow: names take a minute. cut: the line breaks after the first part of the answer')
    ap.add_argument('--fail', action='append', default=[], choices=('memory', 'disk', 'paint', 'signal', 'message', 'thread', 'random', 'full'),
                    help='memory: none left after 2 s. disk: nothing can be written. paint: Qt draws only after the window was shown a second time. signal: Qt refuses frameSwapped(). '
                    'message: Qt has something to say. thread: there is no second one. random: no random numbers. full: files can be made, but take no more bytes')
    ap.add_argument('--date', type=lambda s: s.split('-'), metavar='YYYY-MM-DD', help="the unit's date")
    ap.add_argument('--gps-refuses', choices=('callback', 'request'), help='the unit takes only the other half of the wish for the position')
    ap.add_argument('--car', action='append', default=[], choices=('drives', 'deaf', 'night', 'dusk', 'dies', 'dies-later', 'no-leave', 'busy', 'no-sound', 'stuck', 'dumb', 'no-text'),
                    help='drives: the car says so. deaf: it takes no listener. night, dusk: from the start, from the second question on. dies, dies-later: the first or second question for the night setting ends the app. no-leave, busy: the second sound output is refused, at once or later. '
                    'no-sound: none opens. stuck: it never ends. dumb: no speech. no-text: speech starts and takes no text')
    ap.add_argument('--gps', type=nums(2), metavar='LAT,LON', help='the position, once a second; without it none ever comes')
    ap.add_argument('--uptime', type=float, default=600, help='seconds the unit has been on when the app starts')
    ap.add_argument('--exit-after', type=float)
    ap.add_argument('--close-at', type=float, help='seconds after which Qt ends the app in good order; --exit-after ends it as a crash would')
    ap.add_argument('--root', default=HERE / 'root')
    ap.add_argument('--sdk', default=HERE.parent / 'OpenIHU/sdk')
    ap.add_argument('--cpu', choices=('a9', 'a15'), default='a9', help='a9 is the IHU 3.0 and the stricter one, a15 the 3.2')
    ap.add_argument('--trace', action='store_true')
    o = ap.parse_args()
    o.screen, o.args = (S.W, S.H), f'0x00000004 0x{o.id:08x} "" "" 0:3:1:0:0x0a:2'
    (Path(o.root) / f'HDD3/Qt/0x{o.id:08X}').mkdir(parents=True, exist_ok=True)
    try:
        sim = TileSim(o)
    except S.SimError as e:
        sys.exit(f'sim: {e}')
    real_alloc = sim.alloc
    def first(n):                                                 # run() asks for the command line first: give it a real one
        sim.alloc = real_alloc
        p = real_alloc(2 * len(o.args) + 2)
        sim.wr(p, o.args.encode('utf-16-le'))
        return p
    sim.alloc = first
    rc = sim.run()
    sys.stdout.flush(); sys.stderr.flush()
    S.os._exit(rc & 0xFF)


if __name__ == '__main__':
    main()
