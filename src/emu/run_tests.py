#!/usr/bin/env python3
"""run_tests.py - the full emulator suite for the VBIOS, PCI option ROM (needs python3 and unicorn).

    python3 src/emu/run_tests.py --rom build/video/rein/86c764p.vbi [--chip 764p] [-j N|max]
        [--tools tools-<version>-<sha>.tgz | --tools ../tools/build] [--vgatest PATH]
        [--logs DIR] [-t TAG] [-k PATTERN] [--coverage FILE] [--list] [-v]

The DOS tools are not built here. They come from, in this order: --tools (reinvga/tools' CI
artifact tools-<version>-<sha>.tgz as it is, or a folder of built tools); a reinvga/tools checkout
next to this one, ../tools/build, when its tools are built (no network); the newest artifact of
reinvga/tools' main branch, downloaded with the gh CLI into build/ (once per artifact; GH_TOKEN or
gh's login must be able to read that repository's Actions; --no-fetch turns this off). Without
any of them the tool tests SKIP.

src/emu/rom_test.py (make vbios-86c764-test) holds the tests of what the ROM does now; this suite
also runs what it does not do yet, so the result lines show how far the ROM is:

  rom.*           every test of rom_test.py, on a machine of its own
  post            the PCIR IDs are S3's (vendor 5333h) and the --chip model's device; POST returns
                  and hooks INT 10h into C000h
  mode.00h-13h    INT 10h AH=00h for each standard mode: AH=0Fh, the BIOS data area (0040:0049h,
                  4Ah, 84h, 85h), text or graphics and the buffer address (GR06, AR10), the
                  resolution the CRTC, sequencer and attribute registers give, and the refresh
                  rate of the IBM VGA modes (70 Hz; 60 Hz for the 480-line modes 11h and 12h)
  dac.mode03      the 64 EGA colours a mode 03h set loads (each of rgbRGB adds 15h or 2Ah)
  dac.mode13      the 16 CGA colours and the 16 greys of the mode 13h default palette
  int10.palette   AH=10h: palette registers, overscan, DAC entries and blocks, blink/intensity
  int10.font      AH=11h: AX=1130h font pointers, and the 8x8, 8x14 and 8x16 text fonts
  int10.state     AH=1Bh: the state block in mode 03h (Ralf Brown's list, table 00040)
  int10.pixel     AH=0Ch/0Dh: write and read pixels in modes 04h, 0Dh, 12h and 13h
  vbe             VBE 4F00h-4F03h: controller information, mode 101h information, set and get
  tool.*          the DOS tools of reinvga/tools in the emulator (--tools): DACDUMP,
                  VGAREGS, VGAREGSW (Win32), VGASHOW, VBESHOW and VGALOG
  validate        VALIDATE /S /Q runs to its summary; validate.<category>.<check> is one result
                  per VALIDATE check (PASS, FAIL, WARN as PASS, SKIP; INFO lines are not results)
  vgatest.01-18   the 18 tests of PC Tech Journal's VGATEST (VGATEST2.ZIP, --vgatest), one run each

Tags (-t, repeatable: tests with any of them): clean (no files from other repositories),
rom, mode, int10, tools, validate, vgatest. A test tagged with a chip code (775, 765, 764, ...)
runs on that chip's model only and SKIPs on the others.

Result lines: "<name> <PASS|FAIL|SKIP|XFAIL|XPASS> <detail> <seconds>s". EXPECTED_FAIL names the
tests (fnmatch patterns) that need more than the ROM has now: their failures report XFAIL with
the reason; one that passes reports XPASS (remove its entry). The exit code is 1 when a test
FAILs or XPASSes, so only a new failure fails the build.

Every test starts from one POST snapshot per process (Machine.post_snapshot), so -j runs the tests
in parallel processes. --logs DIR keeps a folder per test with the tools' output and the files
they wrote. --coverage FILE writes the ROM bytes the tests executed, for src/emu/codemap.py.
"""
from __future__ import annotations

import argparse
import fnmatch
import glob
import multiprocessing
import os
import re
import shutil
import struct
import subprocess
import sys
import tarfile
import tempfile
import time
import traceback
import zipfile
from typing import Any, Callable

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from vgaemu import Machine, CHIP_CODES, CHIPS    # noqa: E402
import rom_test                                  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PIT_HZ = 1193182
ENTER, ESC, DOWN = 0x1C0D, 0x011B, 0x5000

# The tests that fail on purpose: the ROM carries out the milestone 1 text set (modes 00h-03h
# and 07h, AH=00h-0Ah, 0Eh, 0Fh, 12h, 13h, 1Ah) and mode 12h with its text output (AH=06h-0Ah,
# 0Eh, 13h). fnmatch pattern -> what the test needs.
EXPECTED_FAIL: dict[str, str] = {
    'mode.0[4-6]h': 'the CGA graphics modes (past milestone 1)',
    'mode.0[D-F]h': 'the EGA graphics modes (past milestone 1)',
    'mode.1[013]h': 'the EGA/VGA graphics modes but 12h (past milestone 1)',
    'dac.mode13': 'mode 13h (past milestone 1)',
    'int10.palette': 'AH=10h (past milestone 1)',
    'int10.font': 'AH=11h (past milestone 1)',
    'int10.state': 'AH=1Bh (past milestone 1)',
    'int10.pixel': 'AH=0Ch/0Dh and the graphics modes (past milestone 1)',
    'vbe': 'VBE (past milestone 1)',
    'tool.vgashow.gfx': 'the graphics modes (past milestone 1)',
    'tool.vgashow.robot': 'the graphics modes (past milestone 1)',
    'tool.vbeshow': 'VBE (past milestone 1)',
    'vgatest.01': 'the graphics modes (past milestone 1)',
    'vgatest.06': 'AH=09h/08h in the graphics modes (past milestone 1)',
    'vgatest.07': 'AH=0Ch/0Dh and the graphics modes (past milestone 1)',
    'vgatest.08': 'AH=10h (past milestone 1)',
    'vgatest.12': 'AH=1Bh and the graphics modes (past milestone 1)',
    'vgatest.13': 'the graphics modes; 3C2h reads 10h without a monitor model (Machine.monitor)',
    'vgatest.14': 'mode 13h and AH=10h (past milestone 1)',
    'vgatest.16': 'the graphics modes (past milestone 1)',
    # VALIDATE's checks (validate/VALIDATE.LOG in the logs has the details)
    'validate.*.mode_[0-9a-f][0-9a-f]h': 'the graphics modes, and the AH=1Bh state block (DS+) of every mode',
    'validate.vga.mode_[xy]_*': 'the unchained 256-colour modes (past milestone 1)',
    'validate.vga.mode_13h_scroll_*': 'mode 13h (past milestone 1)',
    'validate.vga.vga_mode_set_clear_*': 'modes 12h and 13h (past milestone 1)',
    'validate.s3.planar_scroll_s3_6ah_*': 'S3 mode 6Ah (past milestone 1)',
    'validate.cga.ah_05_pages_*': 'mode 0Dh (past milestone 1)',
    'validate.*.ah_0c_0d_pixels_*': 'AH=0Ch/0Dh and the graphics modes (past milestone 1)',
    'validate.cga.ah_06_07_cga_graphics_scroll_*': 'the CGA graphics modes (past milestone 1)',
    'validate.cga.ah_09_0a_graphics_glyph_*': 'the graphics modes (past milestone 1)',
    'validate.cga.ah_0b_*': 'AH=0Bh (past milestone 1)',
    'validate.*.ax_10[0-9a-f][0-9a-f]_*': 'AH=10h (past milestone 1)',
    'validate.ega.ax_1130_bh_[36]_*': 'AH=11h (past milestone 1)',
    'validate.ega.ax_111[12]_font_load_*': 'AH=11h (past milestone 1)',
    'validate.ega.ax_1100_1104_1110_*': 'AH=11h (past milestone 1)',
    'validate.ega.ax_1120_1124_*': 'AH=11h (past milestone 1)',
    'validate.ega.font_load_*': 'AH=11h (past milestone 1)',
    'validate.vga.text_80x50_ax_1112': 'AH=11h (past milestone 1)',
    'validate.vga.ah_12_bl_31_*': 'past milestone 1 (DAC checks with AH=10h)',
    'validate.vga.ah_12_bl_33_*': 'past milestone 1 (DAC checks with AH=10h)',
    'validate.vga.ah_1a_*': 'past milestone 1 (AH=1Ah beyond AL=00h)',
    'validate.vga.ah_1b_*': 'AH=1Bh (past milestone 1)',
    'validate.vga.ah_1c_*': 'AH=1Ch (past milestone 1)',
    'validate.ega.video_save_pointer_table_*': 'the save pointer table at 0040:00A8h (past milestone 1)',
    'validate.vbe.*': 'VBE (past milestone 1)',
}


class Skip(Exception):
    """The test cannot run here: a file or a chip model it needs is not there."""


def check(cond: Any, msg: str) -> None:
    if not cond:
        raise AssertionError(msg)


# ---------------------------------------------------------------------------- the registry
class Test:
    def __init__(self, name: str, fn: Callable[['T'], Any], tags: set[str], doc: str) -> None:
        self.name, self.fn, self.tags, self.doc = name, fn, tags, doc


TESTS: dict[str, Test] = {}


def register(name: str, fn: Callable[['T'], Any], tags: tuple[str, ...], doc: str = '') -> None:
    assert name not in TESTS, name
    TESTS[name] = Test(name, fn, set(tags), doc or (fn.__doc__ or '').strip().split('\n')[0])


def test(name: str, *tags: str) -> Callable[[Callable[['T'], Any]], Callable[['T'], Any]]:
    def deco(fn: Callable[['T'], Any]) -> Callable[['T'], Any]:
        register(name, fn, tags)
        return fn
    return deco


# ---------------------------------------------------------------------------- per process
class Env:
    """What every test in a process shares: the ROM, the POST snapshot, the tools, VGATEST."""

    def __init__(self, a: argparse.Namespace, tools: dict[str, str], vgatest: dict[str, bytes] | None) -> None:
        self.a = a
        with open(a.rom, 'rb') as f:
            self.data = f.read()
        size = self.data[2] * 512 if self.data[:2] == b'\x55\xAA' and self.data[2] else 0x10000
        self.image = self.data[:size]               # what the system BIOS copies to C0000h
        self.tools = tools                          # tool file name -> path
        self.vgatest = vgatest                      # VGATEST2.ZIP's files, None without it
        self.snap: dict[str, Any] | None = None
        self.post_error: str | None = None

    def snapshot(self) -> dict[str, Any]:
        """The POST snapshot, made the first time a test asks for it."""
        if self.snap is None and self.post_error is None:
            m = Machine(self.image)
            try:
                m.post()
                self.snap = m.post_snapshot()
            except RuntimeError as e:
                self.post_error = str(e)
        if self.snap is None:
            raise AssertionError(self.post_error)
        return self.snap


ENV: Env | None = None
COV: list[tuple[bytearray, bytearray]] = []       # the coverage arrays of every machine made here


def _cov_init(self: Machine, *args: Any, **kw: Any) -> None:
    _machine_init(self, *args, **kw)
    COV.append(self.track_coverage())


_machine_init = Machine.__init__


def setup(a: argparse.Namespace, tools: dict[str, str], vgatest: dict[str, bytes] | None) -> None:
    """Set a process up for the tests: the chip model, the budgets, coverage, the shared Env."""
    global ENV
    Machine.chip = CHIP_CODES[a.chip]
    Machine.vram = a.vram
    if a.call_limit:
        Machine.call_limit = a.call_limit
    if a.coverage:
        Machine.__init__ = _cov_init              # type: ignore[method-assign]
    ENV = Env(a, tools, vgatest)


class T:
    """One test run: its machines, notes, sub-results and log folder."""

    def __init__(self, test: Test, env: Env) -> None:
        self.test, self.env = test, env
        self.notes: list[str] = []
        self.subs: list[tuple[str, str, str]] = []      # (name, status, detail) of a group test
        self.logdir = os.path.join(env.a.logs, test.name) if env.a.logs else None

    def note(self, msg: str) -> None:
        self.notes.append(msg)

    def sub(self, name: str, status: str, detail: str = '') -> None:
        self.subs.append((name, status, detail))

    def log(self, name: str, data: bytes | str) -> None:
        """Keep a file in the test's log folder (with --logs)."""
        if not self.logdir:
            return
        os.makedirs(self.logdir, exist_ok=True)
        with open(os.path.join(self.logdir, name), 'wb') as f:
            f.write(data.encode('latin1', 'replace') if isinstance(data, str) else bytes(data))

    def machine(self, keys: list[int] | None = None) -> Machine:
        """A machine that has run POST (from the snapshot), with keys in its queue."""
        m = Machine(self.env.image, keys=keys)
        m.load_post_snapshot(self.env.snapshot())
        return m

    def tool(self, name: str) -> bytes:
        path = self.env.tools.get(name)
        if not path:
            raise Skip('needs %s from reinvga/tools (--tools)' % name)
        with open(path, 'rb') as f:
            return f.read()

    def run(self, m: Machine, name: str, tail: str = '', ok: tuple[str, ...] = ('exit',),
            codes: tuple[int, ...] = (0,), tag: str = '', **kw: Any) -> Any:
        """Run a DOS tool (.COM, .EXE) or VGAREGSW (Win32) on m; keep its output and files in the
        log; fail unless it ended the way ok/codes say."""
        prog = self.tool(name)
        if name.endswith('W.EXE'):
            r = m.run_pe32(prog, ('%s %s' % (name.split('.')[0], tail)).strip())
        elif name.endswith('.EXE'):
            r = m.run_exe(prog, tail, name=name, **kw)
        else:
            r = m.run_com(prog, tail, name=name, **kw)
        stem = tag or name.split('.')[0]
        self.log(stem + '.out', bytes(r.stdout) + bytes(r.stderr))
        for fname, data in r.files.items():
            self.log('%s.%s' % (stem, fname) if tag else fname, bytes(data))
        out = bytes(r.stdout).decode('latin1')
        check(r.exit and r.exit[0] in ok and (r.exit[0] != 'exit' or r.exit[1] in codes),
              '%s %s ended with %s: %s' % (name, tail, r.exit, out.strip().split('\n')[-1][:100] if out.strip() else ''))
        r.text = out
        return r


def bda(m: Machine, off: int, n: int = 1) -> int:
    """The byte (n=1) or word (n=2) at 0040:off."""
    return int.from_bytes(m.mem(0x400 + off, n), 'little')


# ---------------------------------------------------------------------------- rom_test.py
def _rom_test(fn: Callable[[Any], None]) -> Callable[[T], None]:
    def run(t: T) -> None:
        c = rom_test.Ctx(t.env.data)
        try:
            fn(c)
        except rom_test.Skip as e:
            raise Skip(str(e))
        t.notes.extend(c.notes)
    return run


for _name, _fn in rom_test.TESTS:
    register('rom.' + _name, _rom_test(_fn), ('rom', 'clean'),
             'rom_test.py %s (a machine of its own)' % _name)


# ---------------------------------------------------------------------------- POST
@test('post', 'clean')
def t_post(t: T) -> None:
    """The PCIR IDs are S3's vendor and the chip model's device; POST returns and hooks INT 10h."""
    img = t.env.image
    p = struct.unpack_from('<H', img, 0x18)[0]
    check(img[p:p + 4] == b'PCIR', 'no PCIR structure at %04Xh' % p)
    vendor, device = struct.unpack_from('<HH', img, p + 4)
    check(vendor == 0x5333, 'PCIR vendor %04Xh, not S3 (5333h)' % vendor)
    want = CHIPS[Machine.chip]['dev']
    check(device == want, 'PCIR device %04Xh, but the %s model is %04Xh: a PCI POST skips the image'
          % (device, CHIPS[Machine.chip]['name'], want))
    entry = t.env.snapshot()['entry']
    check(entry and entry[0] == 0xC000, 'INT 10h vector %04X:%04X after POST, not in C000h' % tuple(entry or (0, 0)))
    t.note('%04X:%04X, INT 10h at %04X:%04X' % (vendor, device, *entry))


# ---------------------------------------------------------------------------- the standard modes
# mode: text or graphics, columns, rows, character height, width, height, buffer, refresh (Hz);
# IBM VGA BIOS (the PS/2 modes; 200-line modes double scanned to 400 lines at 70 Hz)
MODES: dict[int, tuple[str, int, int, int, int, int, int, int]] = {
    0x00: ('text', 40, 25, 16, 360, 400, 0xB8000, 70),
    0x01: ('text', 40, 25, 16, 360, 400, 0xB8000, 70),
    0x02: ('text', 80, 25, 16, 720, 400, 0xB8000, 70),
    0x03: ('text', 80, 25, 16, 720, 400, 0xB8000, 70),
    0x04: ('gfx', 40, 25, 8, 320, 200, 0xB8000, 70),
    0x05: ('gfx', 40, 25, 8, 320, 200, 0xB8000, 70),
    0x06: ('gfx', 80, 25, 8, 640, 200, 0xB8000, 70),
    0x07: ('text', 80, 25, 16, 720, 400, 0xB0000, 70),
    0x0D: ('gfx', 40, 25, 8, 320, 200, 0xA0000, 70),
    0x0E: ('gfx', 80, 25, 8, 640, 200, 0xA0000, 70),
    0x0F: ('gfx', 80, 25, 14, 640, 350, 0xA0000, 70),
    0x10: ('gfx', 80, 25, 14, 640, 350, 0xA0000, 70),
    0x11: ('gfx', 80, 30, 16, 640, 480, 0xA0000, 60),
    0x12: ('gfx', 80, 30, 16, 640, 480, 0xA0000, 60),
    0x13: ('gfx', 40, 25, 8, 320, 200, 0xA0000, 70),
}
GR06_BUF = {0: 0xA0000, 1: 0xA0000, 2: 0xB0000, 3: 0xB8000}   # GR06 bits 3-2, the memory map


def geometry(m: Machine) -> tuple[int, int]:
    """The displayed width and height in pixels (text: character cells x dots) the registers give."""
    cr, sr, ar, gr = m.r['crtc'], m.r['seq'], m.r['atc'], m.r['gc']
    gfx = gr.get(6, 0) & 1
    dots = 8 if gfx or sr.get(1, 0) & 1 else 9
    width = (cr.get(1, 0) + 1) * dots // (2 if gfx and ar.get(0x10, 0) & 0x40 else 1)
    ov = cr.get(7, 0)
    vdisp = cr.get(0x12, 0) + ((ov >> 1) & 1) * 256 + ((ov >> 6) & 1) * 512 + 1
    if not gfx:
        return width, vdisp
    msl = cr.get(9, 0)
    rows = vdisp // (2 if msl & 0x80 else 1)
    if cr.get(0x17, 0) & 1:                     # no CGA interleave: every scan line of a row repeats
        rows //= (msl & 0x1F) + 1
    return width, rows


def _mode_test(mode: int) -> Callable[[T], None]:
    def run(t: T) -> None:
        kind, cols, rows, ch, width, height, buf, hz = MODES[mode]
        m = t.machine()
        m.int10(mode)
        ax = m.int10(0x0F00)['ax']
        check(ax & 0x7F == mode and ax >> 8 & 0xFF == cols,
              'AH=0Fh: AL %02Xh AH %d, expected mode %02Xh, %d columns' % (ax & 0xFF, ax >> 8 & 0xFF, mode, cols))
        got = (bda(m, 0x49), bda(m, 0x4A, 2), bda(m, 0x84) + 1, bda(m, 0x85, 2))
        check(got == (mode, cols, rows, ch), 'BIOS data: mode %02Xh, %d columns, %d rows, %d scan lines '
              '(expected %02Xh, %d, %d, %d)' % (*got, mode, cols, rows, ch))
        gr6, ar10 = m.r['gc'].get(6, 0), m.r['atc'].get(0x10, 0)
        check(gr6 & 1 == (kind == 'gfx') and ar10 & 1 == (kind == 'gfx'),
              'GR06 %02Xh, AR10 %02Xh: not a %s mode' % (gr6, ar10, kind))
        check(GR06_BUF[gr6 >> 2 & 3] == buf, 'GR06 %02Xh maps %05Xh, expected %05Xh' % (gr6, GR06_BUF[gr6 >> 2 & 3], buf))
        g = geometry(m)
        check(g == (width, height), 'the registers give %dx%d, expected %dx%d' % (*g, width, height))
        f = m.frame()
        check(f[0] is not None and abs(f[0] - hz) < 1.0, 'refresh %s Hz, expected about %d'
              % ('unknown' if f[0] is None else '%.2f' % f[0], hz))
        t.note('%dx%d %s, %.2f Hz' % (width, height, kind, f[0]))
    return run


for _mode in MODES:
    register('mode.%02Xh' % _mode, _mode_test(_mode), ('mode', 'clean'),
             'AH=00h mode %02Xh: AH=0Fh, BIOS data, memory map, resolution, refresh' % _mode)


# ---------------------------------------------------------------------------- DAC
def ega64(i: int) -> list[int]:
    """The EGA colour i (bits rgbRGB): primary bits add 2Ah, secondary bits 15h."""
    return [(i >> b & 1) * 0x2A + (i >> (b + 3) & 1) * 0x15 for b in (2, 1, 0)]


CGA16 = [ega64(i) for i in (0, 1, 2, 3, 4, 5, 0x14, 7, 0x38, 0x39, 0x3A, 0x3B, 0x3C, 0x3D, 0x3E, 0x3F)]
GREYS = [0x00, 0x05, 0x08, 0x0B, 0x0E, 0x11, 0x14, 0x18, 0x1C, 0x20, 0x24, 0x28, 0x2D, 0x32, 0x38, 0x3F]


@test('dac.mode03', 'clean')
def t_dac_mode03(t: T) -> None:
    """A mode 03h set loads the 64 EGA colours into DAC entries 00h-3Fh."""
    m = t.machine()
    m.int10(0x0003)
    bad = ['%02X: %s' % (i, bytes(m.dac[i]).hex()) for i in range(64) if m.dac[i] != ega64(i)]
    check(not bad, '%d entries differ: %s' % (len(bad), ', '.join(bad[:4])))


@test('dac.mode13', 'clean')
def t_dac_mode13(t: T) -> None:
    """A mode 13h set loads the 16 CGA colours (00h-0Fh) and 16 greys (10h-1Fh)."""
    m = t.machine()
    m.int10(0x0013)
    want = CGA16 + [[g, g, g] for g in GREYS]
    bad = ['%02X: %s' % (i, bytes(m.dac[i]).hex()) for i in range(32) if m.dac[i] != want[i]]
    check(not bad, '%d entries differ: %s' % (len(bad), ', '.join(bad[:4])))


# ---------------------------------------------------------------------------- INT 10h past milestone 1
@test('int10.palette', 'int10', 'clean')
def t_int10_palette(t: T) -> None:
    """AH=10h: palette registers, overscan, DAC entries and blocks, blink and intensity."""
    m = t.machine()
    ar = m.r['atc']
    m.int10(0x1000, bx=0x2A01)
    check(ar.get(1) == 0x2A, 'AX=1000h BL=01h BH=2Ah: AR01 %s' % ar.get(1))
    check(m.int10(0x1007, bx=0x0001)['bx'] >> 8 == 0x2A, 'AX=1007h did not read AR01 back')
    m.int10(0x1001, bx=0x0500)
    check(ar.get(0x11) == 5 and m.int10(0x1008)['bx'] >> 8 == 5, 'AX=1001h/1008h: overscan AR11 %s' % ar.get(0x11))
    m.int10(0x1010, bx=0x20, cx=0x2233, dx=0x1100)
    check(m.dac[0x20] == [0x11, 0x22, 0x33], 'AX=1010h: DAC 20h %s' % m.dac[0x20])
    r = m.int10(0x1015, bx=0x20)
    check((r['dx'] >> 8, r['cx'] >> 8, r['cx'] & 0xFF) == (0x11, 0x22, 0x33), 'AX=1015h: %s' % r)
    m.mu.mem_write(0x6000, bytes([1, 2, 3, 4, 5, 6]))
    m.int10(0x1012, bx=0x30, cx=2, es=0x0600, dx=0)
    check(m.dac[0x30] == [1, 2, 3] and m.dac[0x31] == [4, 5, 6], 'AX=1012h: DAC 30h %s, 31h %s' % (m.dac[0x30], m.dac[0x31]))
    m.int10(0x1017, bx=0x30, cx=2, es=0x0700, dx=0)
    check(m.mem(0x7000, 6) == bytes([1, 2, 3, 4, 5, 6]), 'AX=1017h read %s' % m.mem(0x7000, 6).hex())
    m.int10(0x1003, bx=0)
    check(not ar.get(0x10, 0) & 8, 'AX=1003h BL=0: AR10 %02Xh, blink still on' % ar.get(0x10, 0))
    m.int10(0x1003, bx=1)
    check(ar.get(0x10, 0) & 8, 'AX=1003h BL=1: AR10 %02Xh, blink off' % ar.get(0x10, 0))


@test('int10.font', 'int10', 'clean')
def t_int10_font(t: T) -> None:
    """AH=11h: AX=1130h pointers to the ROM fonts; AX=1111h, 1112h, 1114h load the text fonts."""
    m = t.machine()
    m.int10(0x0003)
    for bh, h in ((6, 16), (2, 14), (3, 8)):
        r = m.int10(0x1130, bx=bh << 8)
        check(r['cx'] == 16 and r['dx'] & 0xFF == 24, 'AX=1130h BH=%02Xh: CX %04X DL %02X, expected 16, 24'
              % (bh, r['cx'], r['dx'] & 0xFF))
        check(r['es'] == 0xC000, 'AX=1130h BH=%02Xh: ES:BP %04X:%04X is not in the ROM' % (bh, r['es'], r['bp']))
        glyph = m.mem(r['es'] * 16 + r['bp'] + 0x41 * h, h)
        check(any(glyph), "AX=1130h BH=%02Xh: glyph 41h ('A') of the %d-line font is empty" % (bh, h))
    for ax, rows, h in ((0x1112, 50, 8), (0x1111, 28, 14), (0x1114, 25, 16)):
        m.int10(ax, bx=0)
        check(bda(m, 0x84) + 1 == rows and bda(m, 0x85, 2) == h, 'AX=%04Xh: %d rows of %d lines, expected %d of %d'
              % (ax, bda(m, 0x84) + 1, bda(m, 0x85, 2), rows, h))


@test('int10.state', 'int10', 'clean')
def t_int10_state(t: T) -> None:
    """AH=1Bh in mode 03h: AL = 1Bh and the state block (RBIL table 00040)."""
    m = t.machine()
    m.int10(0x0003)
    r = m.int10(0x1B00, bx=0, es=0x0800, di=0)
    check(r['ax'] & 0xFF == 0x1B, 'AH=1Bh: AL %02Xh, not supported' % (r['ax'] & 0xFF))
    b = m.mem(0x8000, 64)
    got = {'mode': b[4], 'columns': struct.unpack_from('<H', b, 5)[0], 'rows-1': b[0x22],
           'char height': struct.unpack_from('<H', b, 0x23)[0], 'DCC': b[0x25],
           'colours': struct.unpack_from('<H', b, 0x27)[0], 'pages': b[0x29], 'scan lines code': b[0x2A]}
    want = {'mode': 3, 'columns': 80, 'rows-1': 24, 'char height': 16, 'DCC': 8, 'colours': 16,
            'pages': 8, 'scan lines code': 2}
    bad = ['%s %d (expected %d)' % (k, got[k], v) for k, v in want.items() if got[k] != v]
    check(not bad, 'state block: ' + ', '.join(bad))
    off, seg = struct.unpack_from('<HH', b, 0)
    check(m.mem(seg * 16 + off, 1)[0] & 0x08, 'static functionality table %04X:%04X: mode 03h not listed' % (seg, off))


@test('int10.pixel', 'int10', 'clean')
def t_int10_pixel(t: T) -> None:
    """AH=0Ch writes and AH=0Dh reads pixels in modes 04h, 0Dh, 12h and 13h."""
    m = t.machine()
    for mode, top in ((0x04, 3), (0x0D, 15), (0x12, 15), (0x13, 255)):
        _, _, _, _, w, h, _, _ = MODES[mode]
        m.int10(mode)
        check(bda(m, 0x49) == mode, 'mode %02Xh was not set' % mode)
        for x, y, c in ((0, 0, 1), (w // 2 + 1, h // 3, top), (w - 1, h - 1, 2)):
            m.int10(0x0C00 | c, cx=x, dx=y)
            got = m.int10(0x0D00, cx=x, dx=y)['ax'] & 0xFF
            check(got == c, 'mode %02Xh pixel %d,%d: wrote %d, read %d' % (mode, x, y, c, got))


@test('vbe', 'int10', 'clean')
def t_vbe(t: T) -> None:
    """VBE: 4F00h controller information, 4F01h mode 101h (640x480x8), 4F02h and 4F03h."""
    m = t.machine()
    r = m.int10(0x4F00, es=0x0800, di=0)
    check(r['ax'] & 0xFFFF == 0x004F, 'AX=4F00h returned AX %04X' % (r['ax'] & 0xFFFF))
    b = m.mem(0x8000, 512)
    check(b[:4] == b'VESA' and struct.unpack_from('<H', b, 4)[0] >= 0x0102,
          '4F00h block %r version %04X' % (b[:4], struct.unpack_from('<H', b, 4)[0]))
    off, seg = struct.unpack_from('<HH', b, 0x0E)
    modes = []
    while len(modes) < 256:
        mode = struct.unpack('<H', m.mem(seg * 16 + off + 2 * len(modes), 2))[0]
        if mode == 0xFFFF:
            break
        modes.append(mode)
    check(0x101 in modes, '4F00h mode list %s has no 101h' % ' '.join('%X' % x for x in modes[:12]))
    r = m.int10(0x4F01, cx=0x101, es=0x0800, di=0)
    i = m.mem(0x8000, 256)
    check(r['ax'] & 0xFFFF == 0x004F and i[0] & 1, '4F01h 101h: AX %04X attributes %02Xh' % (r['ax'] & 0xFFFF, i[0]))
    x, y = struct.unpack_from('<HH', i, 0x12)
    check((x, y, i[0x19]) == (640, 480, 8), '4F01h 101h: %dx%dx%d' % (x, y, i[0x19]))
    check(m.int10(0x4F02, bx=0x101)['ax'] & 0xFFFF == 0x004F, '4F02h 101h failed')
    r = m.int10(0x4F03)
    check(r['ax'] & 0xFFFF == 0x004F and r['bx'] & 0x3FFF == 0x101, '4F03h: AX %04X BX %04X' % (r['ax'] & 0xFFFF, r['bx']))


# ---------------------------------------------------------------------------- the DOS tools
@test('tool.dacdump', 'tools')
def t_dacdump(t: T) -> None:
    """DACDUMP prints MISC as 3CCh and the 256 DAC entries the model holds after POST."""
    m = t.machine()
    r = t.run(m, 'DACDUMP.COM')
    mm = re.search(r'3C2h=([0-9A-F]{2}) 3CCh=([0-9A-F]{2})', r.text)
    check(mm and int(mm.group(2), 16) == m.r['misc'], 'status line %r, MISC is %02Xh' % (mm and mm.group(0), m.r['misc']))
    entries = {int(a, 16): [int(x, 16) for x in rgb.split()] for a, rgb in
               re.findall(r'^([0-9A-F]{2}): ([0-9A-F]{2} [0-9A-F]{2} [0-9A-F]{2})\s*$', r.text, re.M)}
    check(len(entries) == 256, '%d DAC lines, expected 256' % len(entries))
    bad = ['%02X' % i for i in range(256) if entries[i] != m.dac[i]]
    check(not bad, 'entries %s differ from the DAC' % ' '.join(bad[:8]))


def regs_file(text: str) -> dict[str, list[str]]:
    """The lines of one VGAREGS snapshot: key (MISC, SR00, CR10, GR00, PCI00, ...) -> fields."""
    out = {}
    for line in text.replace('\r', '').split('\n'):
        k, _, rest = line.partition(':')
        if re.fullmatch(r'(SR|CR|GR|PCI)[0-9A-F]{2}', k):
            out[k] = rest.split()
        elif line.startswith('MISC='):
            out['MISC'] = line.split()
    return out


def check_regs(m: Machine, snap: dict[str, list[str]], what: str) -> None:
    """The standard registers in a VGAREGS snapshot are the model's, the PCI IDs the chip's."""
    cr, gr = m.r['crtc'], m.r['gc']
    misc = dict(f.split('=') for f in snap.get('MISC', []))
    check(int(misc.get('MISC', '-1'), 16) == m.r['misc'], '%s: MISC=%s, the model %02Xh' % (what, misc.get('MISC'), m.r['misc']))
    crs = snap.get('CR00', []) + snap.get('CR10', [])
    bad = ['CR%02X=%s(%02X)' % (i, crs[i], cr.get(i, 0)) for i in range(0x19)
           if i < len(crs) and crs[i] != '--' and int(crs[i], 16) != cr.get(i, 0)]
    grs = snap.get('GR00', [])
    bad += ['GR%02X=%s(%02X)' % (i, grs[i], gr.get(i, 0)) for i in range(min(9, len(grs))) if int(grs[i], 16) != gr.get(i, 0)]
    check(len(crs) >= 0x19 and len(grs) == 9 and not bad, '%s: %s' % (what, ' '.join(bad[:8]) or 'CR or GR lines missing'))
    ids = '%04X5333' % CHIPS[Machine.chip]['dev']
    check(snap.get('PCI00', ['n/a'])[0] == ids, '%s: PCI00 %s, expected %s' % (what, snap.get('PCI00', ['n/a'])[0], ids))


@test('tool.vgaregs', 'tools')
def t_vgaregs(t: T) -> None:
    """VGAREGS appends a DOS snapshot to VGAREGS.TXT with the registers and mode POST left."""
    m = t.machine()
    r = t.run(m, 'VGAREGS.COM', 'post')
    text = bytes(r.files.get('VGAREGS.TXT', b'')).decode('latin1')
    check(re.match(r'VGAREGS \S+ \[post\] DOS\r?\n', text), 'VGAREGS.TXT starts %r' % text[:40])
    snap = regs_file(text)
    fields = dict(f.split('=') for f in snap.get('MISC', []))
    check(fields.get('MODE') == '%02X' % bda(m, 0x49), 'MODE=%s, the BIOS mode is %02Xh' % (fields.get('MODE'), bda(m, 0x49)))
    check_regs(m, snap, 'VGAREGS.TXT')


@test('tool.vgaregsw', 'tools')
def t_vgaregsw(t: T) -> None:
    """VGAREGSW (Win32) writes the same snapshot with a Win32 header."""
    m = t.machine()
    r = t.run(m, 'VGAREGSW.EXE', 'post')
    text = bytes(r.files.get('VGAREGS.TXT', b'')).decode('latin1')
    check(re.match(r'VGAREGSW \S+ \[post\] Win32\r?\n', text), 'VGAREGS.TXT starts %r' % text[:40])
    check_regs(m, regs_file(text), 'VGAREGSW')


# VGASHOW's result line: refresh, line frequency and total lines of the IBM timings
VGASHOW_LINE = re.compile(r'Mode ([0-9A-F]{2})h\s+(\d+)x(\d+)x(\d+) (text|graphics), ([\d.]+) Hz\s+([\d.]+) kHz\s+(\d+) lines total')


def vgashow_timing(mode: int, line: re.Match[str]) -> str:
    """'' when the VGASHOW result line has the IBM timing of the mode, else what differs."""
    hz, khz, total = float(line.group(6)), float(line.group(7)), int(line.group(8))
    want = (60.0, 525) if MODES[mode][7] == 60 else (70.1, 449)
    if abs(hz - want[0]) > 0.3 or abs(khz - 31.47) > 0.2 or total != want[1]:
        return 'mode %02Xh: %.1f Hz %.1f kHz %d lines, expected %.1f Hz 31.5 kHz %d' % (mode, hz, khz, total, *want)
    return ''


@test('tool.vgashow.list', 'tools')
def t_vgashow_list(t: T) -> None:
    """VGASHOW lists the 15 standard modes with their IBM resolutions."""
    r = t.run(t.machine(), 'VGASHOW.COM')
    got = {int(a, 16): (int(w), int(h)) for a, w, h in re.findall(r'^Mode ([0-9A-F]{2})h\s+(\d+)x(\d+)x', r.text, re.M)}
    want = {mode: (v[4], v[5]) for mode, v in MODES.items()}
    check(got == want, 'listed %s' % ' '.join('%02X:%dx%d' % (k, *v) for k, v in sorted(got.items())))


def _vgashow_modes(t: T, modes: list[int]) -> None:
    """VGASHOW mm /S /V for each mode: the ROM set the mode (the BIOS mode in the /V log's BDA
    record) and the result line has the mode's IBM timing."""
    bad = []
    for mode in modes:
        r = t.run(t.machine(), 'VGASHOW.COM', '%02X /S /V' % mode, tag='VGASHOW-%02X' % mode)
        dbg = bytes(r.files.get('VGASHOW.DBG', b'')).decode('latin1')
        set_ = re.search(r'^D:REG BDA49: ([0-9A-F]{2})', dbg, re.M)
        line = VGASHOW_LINE.search(r.text)
        if not set_ or int(set_.group(1), 16) != mode:
            bad.append('mode %02Xh: the BIOS mode was %s' % (mode, set_.group(1) + 'h' if set_ else 'not logged'))
        elif not line:
            bad.append('mode %02Xh: no result line' % mode)
        elif vgashow_timing(mode, line):
            bad.append(vgashow_timing(mode, line))
    check(not bad, '; '.join(bad[:3]) + (' (+%d more)' % (len(bad) - 3) if len(bad) > 3 else ''))


@test('tool.vgashow.text', 'tools')
def t_vgashow_text(t: T) -> None:
    """VGASHOW shows the text modes 00h-03h and 07h with the IBM timing (70 Hz, 449 lines)."""
    _vgashow_modes(t, [0x00, 0x01, 0x02, 0x03, 0x07])


@test('tool.vgashow.gfx', 'tools')
def t_vgashow_gfx(t: T) -> None:
    """VGASHOW shows the graphics modes 04h-06h, 0Dh-13h with the IBM timing."""
    _vgashow_modes(t, [mode for mode, v in MODES.items() if v[0] == 'gfx'])


@test('tool.vgashow.robot', 'tools')
def t_vgashow_robot(t: T) -> None:
    """VGASHOW /R /S runs through the 15 modes without keys; every result has the IBM timing."""
    r = t.run(t.machine(), 'VGASHOW.COM', '/R /S', max_insn=2_000_000_000)
    check('/R results:' in r.text, 'no "/R results:" summary')
    lines = {int(mm.group(1), 16): mm for mm in VGASHOW_LINE.finditer(r.text.split('/R results:')[1])}
    check(sorted(lines) == sorted(MODES), 'results for %s' % ' '.join('%02X' % k for k in sorted(lines)))
    bad = [e for e in (vgashow_timing(mode, mm) for mode, mm in sorted(lines.items())) if e]
    check(not bad, '; '.join(bad[:3]) + (' (+%d more)' % (len(bad) - 3) if len(bad) > 3 else ''))


@test('tool.vgashow.interactive', 'tools')
def t_vgashow_interactive(t: T) -> None:
    """VGASHOW /I /S /V with Down, Enter, Esc, Esc shows mode 01h and quits with exit code 0."""
    r = t.run(t.machine(keys=[DOWN, ENTER, ESC, ESC]), 'VGASHOW.COM', '/I /S /V')
    dbg = bytes(r.files.get('VGASHOW.DBG', b'')).decode('latin1')
    shown = re.findall(r'^D:TEST mode ([0-9A-F]{4})', dbg, re.M)
    check(shown == ['0001'], 'modes shown: %s, expected 0001' % (shown or 'none'))


@test('tool.vbeshow', 'tools')
def t_vbeshow(t: T) -> None:
    """VBESHOW lists the VESA modes the BIOS reports (exit code 0)."""
    t.run(t.machine(), 'VBESHOW.COM')


@test('tool.vgalog', 'tools')
def t_vgalog(t: T) -> None:
    """VGALOG /M stays resident over the ROM's INT 10h, logs a mode set, writes VGALOG.BIN with /D
    and gives INT 10h back to the ROM with /U."""
    m = t.machine()
    entry = t.env.snapshot()['entry']
    t.run(m, 'VGALOG.COM', '/M', ok=('tsr',), tag='install')
    vec = struct.unpack('<HH', m.mem(0x40, 4))[::-1]
    check(vec != tuple(entry), 'VGALOG /M did not hook INT 10h')
    seg = (m.res_end + 0x20 + 0xFF) & ~0xFF        # the next programs above the resident part
    t.run(m, 'VGASHOW.COM', '03 /S', seg=seg)
    r = t.run(m, 'VGALOG.COM', '/D', seg=seg, tag='dump')
    log = bytes(r.files.get('VGALOG.BIN', b''))
    check(log.startswith(b'VGALOG') and b'VGALOGC1' in log, 'VGALOG.BIN (%d bytes) without its parts' % len(log))
    t.run(m, 'VGALOG.COM', '/U', seg=seg, tag='unload')
    vec = struct.unpack('<HH', m.mem(0x40, 4))[::-1]
    check(vec == tuple(entry), 'after /U INT 10h is %04X:%04X, not the ROM\'s %04X:%04X' % (*vec, *entry))
    t.note('VGALOG.BIN %d bytes' % len(log))


# ---------------------------------------------------------------------------- VALIDATE
VALIDATE_HEAD = re.compile(r'^(ROM|MDA|CGA|EGA|VGA|VBE|S3) +(\S.*)$')
VALIDATE_STATUS = re.compile(r'\s(PASS|FAIL(?: [0-9A-F]+)?|WARN(?: \S+)?|INFO)\s*$')


def validate_results(text: str) -> list[tuple[str, str, str, str]]:
    """VALIDATE's result lines: (category, check, status, detail). The status ends the line, or
    the last of its continuation lines (6 spaces); INFO lines are left out, and so is the count
    per category after the "Passed:" summary."""
    items: list[list[str]] = []                  # category, the line, its continuation lines
    for line in text.replace('\r', '').split('\n'):
        if line.startswith('Passed:'):
            break
        mm = VALIDATE_HEAD.match(line)
        if mm:
            items.append([mm.group(1), mm.group(2).rstrip(), ''])
        elif line.startswith('      ') and items:
            items[-1][2] += ' ' + line.strip()
    out = []
    for cat, head, more in items:
        name = re.split(r' \.{2,}| {2,}| = ', head)[0].strip()
        skip = re.search(r'\bSKIP: (.*)$', head)
        st = VALIDATE_STATUS.search(head) or VALIDATE_STATUS.search(more)
        if skip:
            out.append((cat, name, 'SKIP', skip.group(1)))
        elif st and st.group(1) != 'INFO':
            rest = head[len(name):st.start()] if st.string == head else head[len(name):]
            status = st.group(1).split()[0]
            detail = ' '.join(rest.strip(' .').split())
            if status != 'PASS':
                detail = ('%s %s%s' % (st.group(1), detail, more if status == 'FAIL' else '')).strip()
            out.append((cat, name, 'PASS' if status == 'WARN' else status, detail))
    return out


def slug(s: str) -> str:
    return re.sub(r'[^a-z0-9]+', '_', s.lower()).strip('_')


@test('validate', 'tools', 'validate')
def t_validate(t: T) -> None:
    """VALIDATE /S /Q (reinvga/tools) runs to its summary; one validate.* result per check."""
    m = t.machine()
    r = t.run(m, 'VALIDATE.COM', '/S /Q', codes=(0, 1), max_insn=2_000_000_000)
    t.log('VALIDATE.LOG', r.text)
    summ = re.search(r'Passed: (\d+)\s+Failed: (\d+)\s+Warnings: (\d+).*Skipped: (\d+)', r.text)
    check(summ, 'no summary line: VALIDATE stopped early')
    seen: dict[str, int] = {}
    for cat, name, status, detail in validate_results(r.text):
        key = 'validate.%s.%s' % (cat.lower(), slug(name))
        seen[key] = seen.get(key, 0) + 1
        t.sub(key if seen[key] == 1 else '%s.%d' % (key, seen[key]), status, detail)
    t.note('passed %s, failed %s, warnings %s, skipped %s' % summ.groups())


# ---------------------------------------------------------------------------- VGATEST
VGATEST_NAMES = ['Mode Support', 'Cursor Operation', 'Light Pen Support', 'Multiple Pages', 'Screen Scrolling',
                 'Text Input/Output', 'Graphics Input/Output', 'Palette/DAC', 'Save/Restore Video State',
                 'Character Generator', 'Alternate Select', 'Data Area Compatibility', 'General Registers',
                 'DAC Registers', 'Sequencer Registers', 'CRTC Registers', 'Graphics Registers',
                 'Attribute Registers']


def _vgatest(n: int) -> Callable[[T], None]:
    def run(t: T) -> None:
        files = t.env.vgatest
        if not files:
            raise Skip('needs VGATEST2.ZIP (--vgatest, or ../docs/standards/ from reinvga/docs)')
        m = t.machine(keys=[ENTER] + [ESC] * 64)    # Enter at the title, Esc at "read them now"
        r = m.run_exe(files['VGATEST.EXE'], 'ERR.TXT -t%d -f' % n, name='VGATEST.EXE', files=files,
                      max_insn=2_000_000_000)
        t.log('VGATEST.out', bytes(r.stdout))
        err = bytes(r.files.get('ERR.TXT', b'')).decode('latin1')
        t.log('ERR.TXT', err)
        lines = [ln.strip() for ln in err.replace('\r', '').split('\n') if ln.startswith('  ')]
        check(r.exit == ('exit', 0) and not lines, '%s; %d errors%s' % (r.exit, len(lines), ', first: ' + lines[0] if lines else ''))
    return run


for _n, _title in enumerate(VGATEST_NAMES, 1):
    register('vgatest.%02d' % _n, _vgatest(_n), ('vgatest',), 'VGATEST -t%d -f: %s' % (_n, _title))


# ---------------------------------------------------------------------------- running
def run_one(name: str) -> tuple[str, list[tuple[str, str, str]], float, bytes | None]:
    """Run one test in this process: (name, results, seconds, coverage)."""
    assert ENV is not None
    test = TESTS[name]
    t = T(test, ENV)
    t0 = time.time()
    chips = {tag for tag in test.tags if tag in CHIP_CODES}
    try:
        if chips and CHIP_CODES[ENV.a.chip] not in {CHIP_CODES[c] for c in chips}:
            raise Skip('runs on the %s model only (--chip)' % '/'.join(sorted(chips)))
        test.fn(t)
        res = [(name, 'PASS', '; '.join(t.notes))]
    except Skip as e:
        res = [(name, 'SKIP', str(e))]
    except Exception as e:                       # an assertion, a POST or a budget that failed
        res = [(name, 'FAIL', str(e) or type(e).__name__)]
        t.log('traceback.txt', traceback.format_exc())
        if ENV.a.v:
            traceback.print_exc()
    res += t.subs
    cov = None
    if ENV.a.coverage:
        code, data = bytearray(0x8000), bytearray(0x8000)
        for c, d in COV:
            for i in range(0x8000):
                code[i] |= c[i]
                data[i] |= d[i]
        COV.clear()                              # the machines of this test are done
        cov = bytes(code + data)
    return name, res, time.time() - t0, cov


def expected(name: str) -> str | None:
    for pat, why in EXPECTED_FAIL.items():
        if fnmatch.fnmatchcase(name, pat):
            return why
    return None


TOOL_NAMES = ('VALIDATE.COM', 'VBESHOW.COM', 'VGASHOW.COM', 'DACDUMP.COM', 'VGALOG.COM', 'VGAREGS.COM',
              'VGAREGSW.EXE')


TOOLS_REPO = 'reinvga/tools'


def fetch_tools() -> str | None:
    """The newest unexpired tools-<version>-<sha>.tgz artifact of reinvga/tools' main branch, through
    the gh CLI (GH_TOKEN, or gh's login, needs read access to the repository's Actions), kept in
    build/ so a second run does not download it again. None when it cannot be had."""
    if not shutil.which('gh'):
        cached = sorted(glob.glob(os.path.join(ROOT, 'build', 'tools-*.tgz')), key=os.path.getmtime)
        return cached[-1] if cached else None
    q = subprocess.run(['gh', 'api', 'repos/%s/actions/artifacts?per_page=50' % TOOLS_REPO, '--jq',
                        '[.artifacts[] | select(.name | startswith("tools-")) | select(.expired | not)'
                        ' | select(.workflow_run.head_branch == "main")][0] | "\\(.id) \\(.name)"'],
                       capture_output=True, text=True)
    if q.returncode or len(q.stdout.split()) != 2:
        cached = sorted(glob.glob(os.path.join(ROOT, 'build', 'tools-*.tgz')), key=os.path.getmtime)
        print('run_tests.py: no tools artifact from %s (%s)%s' % (TOOLS_REPO, (q.stderr or q.stdout).strip()[:160],
              ', using the one in build/' if cached else ''), file=sys.stderr)
        return cached[-1] if cached else None
    aid, name = q.stdout.split()
    path = os.path.join(ROOT, 'build', name)
    if not os.path.isfile(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path + '.part', 'wb') as f:
            d = subprocess.run(['gh', 'api', 'repos/%s/actions/artifacts/%s/zip' % (TOOLS_REPO, aid)], stdout=f)
        if d.returncode:
            os.remove(path + '.part')
            return None
        os.replace(path + '.part', path)
    return path


def default_tools(a: argparse.Namespace) -> str | None:
    """--tools, else a reinvga/tools checkout next to this one that has built its tools (no
    network), else the newest artifact from GitHub (unless --no-fetch)."""
    if a.tools:
        return a.tools
    local = os.path.join(ROOT, '..', 'tools', 'build')
    if all(os.path.isfile(os.path.join(local, n)) for n in TOOL_NAMES):
        return os.path.normpath(local)
    if os.path.isdir(os.path.join(ROOT, '..', 'tools')):
        print('run_tests.py: ../tools has no built tools (make -C ../tools tools)', file=sys.stderr)
    return None if a.no_fetch else fetch_tools()


def find_tools(path: str | None, tmp: str) -> tuple[dict[str, str], str]:
    """The built tools of reinvga/tools: its CI artifact tools-<version>-<sha>.tgz (unpacked into
    tmp) or a folder (its build/, or the artifact unpacked). Returns name -> path, and what was used."""
    if not path:
        return {}, 'none'
    given = path
    if os.path.isfile(path):
        with tarfile.open(path) as tar:
            members = [mb for mb in tar.getmembers() if mb.isfile() and os.path.basename(mb.name).upper() in TOOL_NAMES]
            for mb in members:
                mb.name = os.path.basename(mb.name).upper()
            tar.extractall(tmp, members=members, filter='data')
        path = tmp
    if not os.path.isdir(path):
        sys.exit('run_tests.py: --tools %s is neither a tools-*.tgz nor a folder' % path)
    subs = [os.path.join(path, d) for d in os.listdir(path) if os.path.isdir(os.path.join(path, d))]
    if not any(os.path.isfile(os.path.join(path, n)) for n in TOOL_NAMES) and len(subs) == 1:
        path = subs[0]                           # the artifact's top-level folder, unpacked
    out = {n: os.path.join(path, n) for n in TOOL_NAMES if os.path.isfile(os.path.join(path, n))}
    return out, given


def load_vgatest(path: str | None) -> dict[str, bytes] | None:
    if not path or not os.path.isfile(path):
        return None
    with zipfile.ZipFile(path) as z:
        return {i.filename.upper(): z.read(i) for i in z.infolist()}


def main() -> int:
    ap = argparse.ArgumentParser(description='the full emulator suite for the VBIOS, PCI option ROM')
    ap.add_argument('--rom', default=os.path.join(ROOT, 'build/video/rein/86c764p.vbi'), help='ROM file')
    ap.add_argument('--chip', choices=sorted(CHIP_CODES), default='764p',
                    help='the chip model (default 764p: the 86C764P, a Trio64, which this ROM is for)')
    ap.add_argument('--vram', type=int, choices=(1, 2, 4), default=2, help='MB of video memory (default 2)')
    ap.add_argument('--tools', help="reinvga/tools' CI artifact tools-<version>-<sha>.tgz, or a folder with "
                    'the built tools (default: ../tools/build when built, else the newest artifact)')
    ap.add_argument('--no-fetch', action='store_true', help='never download the tools artifact from GitHub')
    default_vgatest = os.path.join(ROOT, '..', 'docs', 'standards', 'VGATEST2.ZIP')
    ap.add_argument('--vgatest', default=default_vgatest if os.path.isfile(default_vgatest) else None,
                    help='VGATEST2.ZIP (default: ../docs/standards/VGATEST2.ZIP when there)')
    ap.add_argument('--logs', default=os.path.join(ROOT, 'src/emu/logs'), help='a folder per test (default src/emu/logs)')
    ap.add_argument('-j', default='1', help='parallel processes, or max (default 1)')
    ap.add_argument('-t', action='append', help='run the tests with this tag (repeatable)')
    ap.add_argument('-k', action='append', help='run the tests whose names match this pattern (repeatable)')
    ap.add_argument('--call-limit', type=int, help='instructions an INT 10h call may take (Machine.call_limit)')
    ap.add_argument('--coverage', help='write the executed ROM bytes to this file (src/emu/codemap.py --cover)')
    ap.add_argument('--list', action='store_true', help='list the tests and their tags')
    ap.add_argument('-v', action='store_true', help='print the traceback of a failure')
    a = ap.parse_args()

    names = [n for n, tst in TESTS.items() if (not a.t or tst.tags & set(a.t))
             and (not a.k or any(fnmatch.fnmatchcase(n, p) for p in a.k))]
    if a.list:
        for n in names:
            print('%-28s %-24s %s' % (n, ','.join(sorted(TESTS[n].tags)), TESTS[n].doc))
        return 0
    if not names:
        ap.error('no test matches -t/-k')
    if not os.path.isfile(a.rom):
        ap.error('no ROM file %s (make vbios-86c764)' % a.rom)
    if a.logs:
        for n in names:                          # a fresh folder per test that runs
            shutil.rmtree(os.path.join(a.logs, n), ignore_errors=True)
    jobs = (os.cpu_count() or 1) if a.j == 'max' else max(1, int(a.j))
    tmp = tempfile.mkdtemp(prefix='run_tests-')
    try:
        tools, where = find_tools(default_tools(a), tmp)
        vgatest = load_vgatest(a.vgatest)
        print('run_tests.py: %s, chip %s, %d tests, %d processes; tools: %s (%d); VGATEST: %s'
              % (a.rom, a.chip, len(names), jobs, where, len(tools), a.vgatest if vgatest else 'none'))
        if jobs == 1:
            setup(a, tools, vgatest)
            results = map(run_one, names)
        else:
            pool = multiprocessing.get_context('fork').Pool(jobs, setup, (a, tools, vgatest))
            results = pool.imap(run_one, names)
        counts = dict.fromkeys(('PASS', 'FAIL', 'SKIP', 'XFAIL', 'XPASS'), 0)
        cov = bytearray(0x10000) if a.coverage else None
        for name, res, secs, c in results:
            for i, (rname, status, detail) in enumerate(res):
                why = expected(rname)
                if why and status == 'FAIL':
                    status, detail = 'XFAIL', '%s: %s' % (why, detail)
                elif why and status == 'PASS':
                    status, detail = 'XPASS', 'passes now, remove its EXPECTED_FAIL entry (%s)' % why
                counts[status] += 1
                detail = ' '.join(detail.split())
                print('%-40s %-5s %s %ds' % (rname, status, detail, round(secs) if i == 0 else 0), flush=True)
            if cov is not None and c:
                for i in range(0x10000):
                    cov[i] |= c[i]
        if jobs > 1:
            pool.close()
            pool.join()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    if cov is not None:
        with open(a.coverage, 'wb') as f:
            f.write(cov)
    print('%d passed, %d failed, %d expected failures, %d unexpected passes, %d skipped'
          % (counts['PASS'], counts['FAIL'], counts['XFAIL'], counts['XPASS'], counts['SKIP']))
    return 1 if counts['FAIL'] or counts['XPASS'] else 0


if __name__ == '__main__':
    sys.exit(main())
