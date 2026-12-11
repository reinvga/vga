"""tests_app.py - app: the calls of real programs, in their order.

The INT 10h call sequences of the milestone programs (milestone-calls.md), replayed.

tests.py runs these tests (its header: every group, the options, how CI splits them).

Tests
  app.superscape_3d_bench
      the milestone 3 calls in order (Superscape 3D Bench, milestone-calls.md OBS-M3):
      AX=0013h erases the screen, five AX=1012h BX=0 CX=0100h load all 256 DAC entries
      (table and registers kept), AX=0003h gives the registers and EGA colours of a fresh
      mode 03h
  app.chris_3d_benchmark
      the milestone 4 calls in order (Chris's 3D Benchmark, milestone-calls.md OBS-M4-320 and
      OBS-M4-640): AX=1A00h, AH=12h BL=34h, mode 13h; 3 x 4F00h, 4F01h 100h and 101h (D0 = 1),
      4F02h 101h with CR6A, CR35, CR51 bits 3-2 at bank 0 and CR31 bits 0, 3 set, AH=0Fh = 40h,
      the program's own CR35 banking reaching bank 4; each run back to a fresh mode 03h, the
      S3 registers and SR included (MODE-144)
"""
from __future__ import annotations

from unicorn.x86_const import (UC_X86_REG_AX, UC_X86_REG_CS, UC_X86_REG_DX, UC_X86_REG_EFLAGS, UC_X86_REG_SP,
                               UC_X86_REG_SS)
from vgaemu import Machine, REGNAMES
from testkit import Ctx, TestFn, bda, check, ega64


def t_int10_m3_calls(c: Ctx) -> str:
    """The calls of milestone 3 (milestone-calls.md, Superscape 3D Bench 1.0c, OBS-M3) in their order:
    AX=0013h erases the screen (B00-5), five AX=1012h BX=0 CX=0100h load all 256 DAC entries from
    ES:DX and change neither the table nor BX, CX, DX, ES (B1012-1), and AX=0003h sets every standard
    register and the EGA colours as a mode 03h set from power-on does (B00-7, B00-11, B00-22)."""
    ref = c.machine()
    ref.int10(0x0003)
    want03 = ref.snapshot()
    m = c.machine()
    m.int10(0x0013)
    m.mu.mem_write(0xA0000, b'\x5A' * 0x10000)          # what an earlier program left in mode 13h
    m.int10(0x0003)
    m.int10(0x0013)
    ax = m.int10(0x0F00)['ax']
    check(ax & 0x7F == 0x13 and ax >> 8 == 40, 'AX=0013h: AH=0Fh gives mode %02Xh, %d columns' % (ax & 0x7F, ax >> 8))
    left = sum(b != 0 for b in m.mem(0xA0000, 64000))
    check(not left, 'AX=0013h: %d of the 64000 screen bytes not erased' % left)
    for n in range(5):
        table = bytes((i * 7 + n * 11) & 0x3F for i in range(768))  # 6-bit values, another set each time
        m.mu.mem_write(0x6000 + n * 0x400, table)
        dx = n * 0x400
        r = m.int10(0x1012, bx=0, cx=0x0100, es=0x0600, dx=dx)
        check((r['ax'], r['bx'], r['cx'], r['dx'], r['es']) == (0x1012, 0, 0x0100, dx, 0x0600),
              'load %d: AX %04X BX %04X CX %04X DX %04X ES %04X, expected as given' % (
                  n + 1, r['ax'], r['bx'], r['cx'], r['dx'], r['es']))
        bad = [i for i in range(256) if m.dac_bytes()[3 * i:3 * i + 3] != table[3 * i:3 * i + 3]]
        check(not bad, 'load %d: %d DAC entries differ from the table, first %02Xh' % (n + 1, len(bad), bad[0] if bad else 0))
        check(m.mem(0x6000 + dx, 768) == table, 'load %d: the table at ES:DX was changed' % (n + 1))
    m.int10(0x0003)
    ax = m.int10(0x0F00)['ax']
    check(ax & 0x7F == 3 and ax >> 8 == 80, 'AX=0003h: AH=0Fh gives mode %02Xh, %d columns' % (ax & 0x7F, ax >> 8))
    got = m.snapshot()
    badr = ['%s %02X (%02X)' % (REGNAMES[i], g, w) for i, (g, w) in enumerate(zip(got, want03)) if g != w]
    check(not badr, 'AX=0003h after mode 13h: %d registers differ from a fresh mode 03h: %s' % (len(badr), ', '.join(badr[:6])))
    bade = ['%02X' % i for i in range(64) if list(m.dac[i]) != ega64(i)]
    check(not bade, 'AX=0003h: %d of the 64 EGA colours not loaded, first %s' % (len(bade), bade[0] if bade else ''))
    return 'mode 13h erased, 5 x 256 DAC entries, mode 03h as from power-on'


def outw(m: Machine, port: int, val: int) -> None:
    """A program's own 16-bit OUT, from a stub at 0000:7D70 (the model sees it as the card would)."""
    mu = m.mu
    mu.mem_write(0x7D70, bytes([0xEF, 0xF4]))
    mu.reg_write(UC_X86_REG_DX, port)
    mu.reg_write(UC_X86_REG_AX, val)
    for reg, v in ((UC_X86_REG_CS, 0), (UC_X86_REG_SS, 0), (UC_X86_REG_SP, 0x7000), (UC_X86_REG_EFLAGS, 0x202)):
        mu.reg_write(reg, v)
    mu.emu_start(0x7D70, 0x7D71, count=10)


def t_int10_m4_calls(c: Ctx) -> str:
    """The calls of milestone 4 (milestone-calls.md, Chris's 3D Benchmark, OBS-M4-320 and OBS-M4-640)
    in their order, with the outputs the contract names: AX=1A00h BL=08h; AH=12h BL=34h AL=12h;
    3 x 4F00h, 2 x 4F01h 100h and 101h, 4F02h 101h, AH=0Fh AL=40h; after the drawing through CR35
    (the program banks by hand: CR6A = 0, CR35 bits 3-0, CR51 bits 3-2 = 0 and CR31 bits 0 and 3 =
    1 after 4F02h), AH=00h AL=03h gives a fresh mode 03h (MODE-144)."""
    ref = c.machine()
    ref.int10(0x0003)
    want03 = ref.snapshot()
    want_s3 = {k: v for k, v in ref.r['crtc'].items() if k >= 0x30}
    want_sr = dict(ref.r['seq'])
    m = c.machine()
    for run in ('320', '640'):
        r = m.int10(0x1A00)
        check(r['ax'] & 0xFF == 0x1A and r['bx'] & 0xFF == 0x08, '%s: AX=1A00h AX %04X BX %04X' % (run, r['ax'], r['bx']))
        m.int10(0x0003)
        r = m.int10(0x1200, bx=0x34)
        check(r['ax'] & 0xFF == 0x12, '%s: AH=12h BL=34h AL %02X' % (run, r['ax'] & 0xFF))
        if run == '320':
            m.int10(0x0013)
            check(bda(m, 0x49) == 0x13, '320: mode 13h not set')
        else:
            check(m.int10(0x0F00)['ax'] & 0x7F == 3, '640: AH=0Fh not mode 03h')
            for _ in range(3):
                check(m.int10(0x4F00, es=0x0800, di=0)['ax'] == 0x004F, '640: 4F00h failed')
            for cx in (0x100, 0x100, 0x101, 0x101):
                r = m.int10(0x4F01, cx=cx, es=0x0900, di=0)
                check(r['ax'] == 0x004F, '640: 4F01h %04X failed' % cx)
                # D0 = 1 for both: 100h is settable since the owner's decision of 24 November 2026
                # (every VBE 1.2 mode), which replaced Q100's D0 = 0
                check(m.mem(0x9000, 1)[0] & 1, '640: 4F01h %04X D0 0' % cx)
            check(m.int10(0x4F02, bx=0x0101)['ax'] == 0x004F, '640: 4F02h 101h failed')
            cr = m.r['crtc']
            check(cr.get(0x6A, 0) == 0 and not cr.get(0x51, 0) & 0x0C and not cr.get(0x35, 0) & 0x0F and cr.get(0x31, 0) & 0x09 == 0x09,
                  '640: after 4F02h CR6A %02X CR51 %02X CR35 %02X CR31 %02X' % (cr.get(0x6A, 0), cr.get(0x51, 0), cr.get(0x35, 0), cr.get(0x31, 0)))
            check(m.int10(0x0F00)['ax'] & 0xFF == 0x40, '640: AH=0Fh after 101h not 40h')
            # the program draws: CR35 banking by hand (the keys open, as the program leaves them)
            outw(m, 0x3D4, 0x4838)
            for bank in range(5):
                outw(m, 0x3D4, ((m.r['crtc'].get(0x35, 0) & 0xF0) | bank) << 8 | 0x35)
                m.mu.mem_write(0xA0000, bytes([bank + 1]) * 0x10000)
            m.sync()
            check(m.vram[4 * 0x10000] == 5 and m.vram[0] == 1, '640: CR35 banking did not reach bank 4')
            outw(m, 0x3D4, 0x0038)
        for _ in range(2):
            m.int10(0x0003)
        m.int10(0x1200, bx=0x34)
        r = m.int10(0x0F00)
        check(r['ax'] == 0x5003, '%s: back to text: AH=0Fh AX %04X' % (run, r['ax']))
        got = m.snapshot()
        bad = ['%s %02X (%02X)' % (REGNAMES[i], g, w) for i, (g, w) in enumerate(zip(got, want03)) if g != w]
        check(not bad, '%s: AX=0003h: registers differ from a fresh mode 03h: %s' % (run, ', '.join(bad[:6])))
        s3 = {k: v for k, v in m.r['crtc'].items() if k >= 0x30}
        bad = ['CR%02X %02X (%02X)' % (k, s3.get(k, 0), want_s3.get(k, 0)) for k in sorted(set(s3) | set(want_s3))
               if s3.get(k, 0) != want_s3.get(k, 0) and k != 0x3B]
        bad += ['SR%02X %02X (%02X)' % (k, m.r['seq'].get(k, 0), v) for k, v in want_sr.items() if m.r['seq'].get(k, 0) != v]
        check(not bad, '%s: MODE-144: S3 registers differ from a fresh mode 03h: %s' % (run, ', '.join(bad[:8])))
    return 'both runs: 320x200 (13h) and 640x480 (4F02h 101h, CR35 banking), back to 03h as fresh'


# the tests of this module: name, test, categories (tests.py TAGS)
TESTS: list[tuple[str, TestFn, str]] = [
    ('app.superscape_3d_bench', t_int10_m3_calls, 'vga emu cleanroom clean'),
    ('app.chris_3d_benchmark', t_int10_m4_calls, 'vbe emu vram cleanroom clean'),
]
