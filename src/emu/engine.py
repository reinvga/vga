"""engine.py - the Trio64 graphics engine of the emulator (vgaemu.py): the parts a ROM uses to clear
video memory (issue #71, the first part of it).

Sources: T32/64 = the S3 Trio32/Trio64 data book. Section 13.3.3.3 (rectangle fill) and section 18
(the enhanced command registers): CUR_X 86E8h, CUR_Y 82E8h, MAJ_AXIS_PCNT 96E8h, CMD and GP_STAT
9AE8h, BKGD_COLOR A2E8h, FRGD_COLOR A6E8h, WRT_MASK AAE8h, RD_MASK AEE8h, BKGD_MIX B6E8h,
FRGD_MIX BAE8h, BEE8h index 0 (MIN_AXIS_PCNT), 1-4 (the scissors), A (PIX_CNTL), D (MULT_MISC2),
E (MULT_MISC), 42E8h (subsystem control, the reset); CR40 bit 0 (the registers open), CR50 (the
engine's screen width and pixel length), CR31 bit 1 (1024 read as 2048), 4AE8h bits 0 and 2
(T32/64 11.4.2: the engine draws with 4AE8h bit 0 = 1). Chip rules (cleanroom-facts/s3/chip-rules.md):
T64-ENG-1 (9AE8h bit 0 always 1), ENG-1 (BEE8h D and E undefined at power-on on the V+ family),
ENG-3 (the busy flag, 9AE8h bit 9).

What is modelled
  - The registers above, written as words (OUT DX, AX) while CR40 bit 0 = 1; with CR40 bit 0 = 0 a
    write is dropped and 9AE8h reads FFFFh, as an undecoded port.
  - CMD 0010b, the rectangle fill (T32/64 13.3.3.3): MAJ_AXIS_PCNT + 1 pixels wide and MIN_AXIS_PCNT +
    1 lines high from CUR_X, CUR_Y, in the directions of CMD bit 5 (+X) and bit 7 (+Y), clipped to the
    scissors, in 8 or 16 bits a pixel (CR50 bits 5-4), FRGD_MIX (PIX_CNTL bits 7-6 = 00b) with the
    foreground or background colour as its source and any of the 16 mix types, through WRT_MASK.
    A pixel (x, y) is the byte (y x width + x) x pixel bytes of video memory, the width CR50's, so
    a fill reaches past the first MB by its lines (y up to 4095): at 1024 wide, 1024 lines a MB.
    The destination MB fields, MULT_MISC2 bits 2-0 and MULT_MISC bits 1-0 (T32/64 18), are not
    modelled: on both 2 MB cards, the ECS VI-941B (86C764-P) and the ExpertColor DSP-3364P
    (86C764X) (ENGMB, 25 November 2026, the same lines on both), a fill at 0,0 with either set to 1
    landed at offset 0, not in the 2nd MB, while a fill at y = 1024 with both 0 landed at 100000h
    and one 1024 x 2048 fill cleared both MBs. A fill with either field not 0 is an EngineError.
  - GP_STAT: bit 9 (busy) is 1 from a command until the virtual clock has passed its run time;
    stuck = True keeps it 1 for ever and runs no command (a board whose engine hangs, for the
    timeout path). 42E8h bits 15-14 = 10b (reset) ends a command at once.
Model defaults (project design choices, no data book gives them)
  - A command writes video memory at once; only GP_STAT shows the run time: (bytes written) / 128
    PIT counts, at least 4 (1 MB in about 7 ms, within the 5 to 10 ms a MB the plan in issue #72
    estimates for the cards, not measured).
  - While busy, GP_STAT reads every FIFO status bit 1 (no free slot promised) and bit 10 0; idle it
    reads 0400h (all FIFO slots empty). At most 8 register writes may follow a command while it is
    busy (the Trio32's 8 FIFO slots, the smallest of the family); more is an error.
  - The power-on values: MULT_MISC2 D000h and MULT_MISC E000h on the Trio32/Trio64 (T32/64 18);
    every other register, and those two on the Trio64V+ family (ENG-1), unset until written.
Not modelled, an EngineError when used (strict, the default; Machine.engine_strict = False records it
in skipped and drops the command, as the model did before it had an engine): a byte or doubleword
access, a read of any engine port but 9AE8h, the ports 92E8h, 9EE8h, B2E8h, E2E8h, every command but
the rectangle fill, CMD bit 0 = 0 (T64-ENG-1), bits 1, 3 or 8, a command with 4AE8h bit 0 = 0 or bit
2 = 1, 32 bits a pixel, PIX_CNTL bits 7-6 not 00b, CPU data or display memory as the colour source,
the colour compare, external clipping, 32-bit registers (MULT_MISC bits 8, 5, 9), a register used
while unset, a pixel outside video memory, and memory-mapped I/O.
"""
from __future__ import annotations

from typing import Any


class EngineError(RuntimeError):
    """A ROM used the graphics engine in a way the model does not cover (see the module docstring)."""


# the word registers by port (T32/64 18)
REGS = {0x82E8: 'cur_y', 0x86E8: 'cur_x', 0x8AE8: 'desty', 0x8EE8: 'destx', 0x96E8: 'maj',
        0xA2E8: 'bkgd_color', 0xA6E8: 'frgd_color', 0xAAE8: 'wrt_mask', 0xAEE8: 'rd_mask',
        0xB6E8: 'bkgd_mix', 0xBAE8: 'frgd_mix'}
UNMODELLED = {0x92E8: 'ERR_TERM', 0x9EE8: 'SHORT_STROKE', 0xB2E8: 'COLOR_CMP', 0xE2E8: 'PIX_TRANS',
              0xE2EA: 'PIX_TRANS'}
SUBSYS_CTRL = 0x42E8
CMD = 0x9AE8
BEE8 = 0xBEE8
PORTS = frozenset(REGS) | frozenset(UNMODELLED) | {SUBSYS_CTRL, CMD, BEE8}
# the engine's screen width by CR50 bit 0, bits 7-6 (T32/64 CR50; 101b and 111b are reserved)
WIDTHS = {0: 1024, 1: 640, 2: 800, 3: 1280, 4: 1152, 6: 1600}
FIFO_SLOTS = 8                     # the Trio32's FIFO, the smallest of the family (T32/64 9AE8h)
BYTES_PER_COUNT = 128              # the model's engine speed (module docstring)


def mix(kind: int, cur: int, new: int, m: int) -> int:
    """The mix type kind (FRGD_MIX bits 3-0, T32/64 18) of the current and new colour, m the pixel's
    bits."""
    return (~cur & m, 0, m, cur, ~new & m, cur ^ new, ~(cur ^ new) & m, new,
            (~cur | ~new) & m, (cur | ~new) & m, (~cur | new) & m, cur | new,
            cur & new, ~cur & new, cur & ~new & m, ~cur & ~new & m)[kind]


class Engine:
    """The engine's registers and state; Machine (vgaemu.py) passes it the port accesses."""

    def __init__(self, chip: str) -> None:
        self.regs: dict[str, int] = {}
        self.bee8: dict[int, int] = {}          # BEE8h index -> bits 11-0
        if chip in ('trio64', 'trio32'):
            self.bee8 = {0xD: 0x000, 0xE: 0x000}
        self.busy_until = 0                     # the virtual clock (Machine.t) the last command ends at
        self.stuck = False                      # never idle, runs no command (module docstring)
        self.queued = 0                         # register writes since the busy command started
        self.done: list[tuple[str, int]] = []   # the commands run: (name, bytes written)
        self.skipped: list[str] = []            # what Machine.engine_strict = False let pass

    def busy(self, t: int) -> bool:
        return self.stuck or t < self.busy_until

    def read(self, m: Any, port: int, size: int) -> int:
        """IN from an engine port while CR40 bit 0 = 1: only GP_STAT is modelled."""
        if port != CMD or size != 2:
            self.fail(m, 'read of %04Xh (%d bytes): not modelled' % (port, size))
            return 0xFFFF
        if self.busy(m.t):
            return 0xFAFF                       # busy, FIFO status all 1 (module docstring)
        self.queued = 0
        return 0x0400                           # idle, all FIFO slots empty

    def write(self, m: Any, port: int, size: int, val: int) -> None:
        """OUT to an engine port while CR40 bit 0 = 1."""
        if size != 2:
            self.fail(m, 'a %d-byte write to %04Xh: only word writes are modelled' % (size, port))
            return
        if port in UNMODELLED:
            self.fail(m, '%s (%04Xh) is not modelled' % (UNMODELLED[port], port))
            return
        if port == SUBSYS_CTRL:
            if val & 0xC000 == 0x8000:          # bits 15-14 = 10b: reset the engine
                self.busy_until = m.t
                self.stuck = False
            return
        if self.busy(m.t):
            self.queued += 1
            if self.queued > FIFO_SLOTS:
                self.fail(m, 'write %d to the engine while it is busy: more than its %d FIFO slots'
                          % (self.queued, FIFO_SLOTS))
        else:
            self.queued = 0
        if port == BEE8:
            self.bee8[val >> 12] = val & 0xFFF
        elif port == CMD:
            self.command(m, val)
        else:
            self.regs[REGS[port]] = val

    def fail(self, m: Any, what: str) -> None:
        if m.engine_strict:
            raise EngineError('graphics engine: ' + what)
        self.skipped.append(what)

    def reg(self, name: str) -> int:
        """A word register a command uses; EngineError while it is unset."""
        if name not in self.regs:
            raise EngineError('graphics engine: %s used before it was written' % name)
        return self.regs[name]

    def index(self, i: int) -> int:
        """BEE8h index i; EngineError while it is unset (ENG-1 on the V+ family)."""
        if i not in self.bee8:
            raise EngineError('graphics engine: BEE8h index %X used before it was written' % i)
        return self.bee8[i]

    def command(self, m: Any, cmd: int) -> None:
        """A write of CMD (9AE8h)."""
        try:
            self.check(m, cmd)
        except EngineError as e:
            if m.engine_strict:
                raise
            self.skipped.append(str(e))
            return
        if self.stuck:
            return
        n = self.rect_fill(m, cmd)
        self.done.append(('rectangle fill', n))
        self.busy_until = m.t + max(4, n // BYTES_PER_COUNT)

    def check(self, m: Any, cmd: int) -> None:
        """EngineError for a command or a register state the model does not cover."""
        kind = (cmd >> 13) | ((cmd >> 8) & 8)
        why = []
        if kind != 2:
            why.append('command type %Xh (only 2h, the rectangle fill, is modelled)' % kind)
        if not cmd & 1:
            why.append('CMD bit 0 = 0 (T64-ENG-1: always 1)')
        if cmd & 0x010A:
            why.append('CMD bits 8, 3 or 1 (CPU data, radial, across the plane)')
        if not m.advfunc & 1 or m.advfunc & 4:
            why.append('4AE8h = %04Xh: the engine draws with bit 0 = 1, bit 2 (4 bits a pixel) is '
                       'not modelled' % m.advfunc)
        if self.pixel_bytes(m) == 4:
            why.append('32 bits a pixel (CR50 bits 5-4 = 11b)')
        if self.index(0xA) & 0xC0:
            why.append('PIX_CNTL bits 7-6 = %d (only 0, FRGD_MIX always)' % (self.index(0xA) >> 6))
        if self.reg('frgd_mix') & 0x40:
            why.append('FRGD_MIX colour source %d (only the background or foreground colour)'
                       % ((self.reg('frgd_mix') >> 5) & 3))
        if self.index(0xE) & 0x320:
            why.append('MULT_MISC = %03Xh: colour compare, external clipping or 32-bit registers'
                       % self.index(0xE))
        if m.r['crtc'].get(0x53, 0) & 0x10 or m.advfunc & 0x20:
            why.append('memory-mapped I/O on (CR53 bit 4, 4AE8h bit 5)')
        if why:
            raise EngineError('graphics engine: command %04Xh: %s' % (cmd, '; '.join(why)))

    def pixel_bytes(self, m: Any) -> int:
        """Bytes a pixel, from CR50 bits 5-4 (T32/64 CR50; 10b is reserved)."""
        lng = (m.r['crtc'].get(0x50, 0) >> 4) & 3
        if lng == 2:
            raise EngineError('graphics engine: CR50 bits 5-4 = 10b (reserved)')
        return (1, 2, 0, 4)[lng]

    def width(self, m: Any) -> int:
        """The engine's screen width in pixels (CR50 bit 0, bits 7-6; CR31 bit 1 doubles 1024)."""
        cr50 = m.r['crtc'].get(0x50, 0)
        code = ((cr50 & 1) << 2) | (cr50 >> 6)
        if code not in WIDTHS:
            raise EngineError('graphics engine: CR50 width code %d (reserved)' % code)
        if code == 0 and m.r['crtc'].get(0x31, 0) & 2:
            return 2048
        return WIDTHS[code]

    def dest_base(self) -> int:
        """The destination MB fields, MULT_MISC2 bits 2-0 and MULT_MISC bits 1-0: 0, else an EngineError
        (the card ignored them, module docstring)."""
        if self.index(0xD) & 7 or self.index(0xE) & 3:
            raise EngineError('graphics engine: destination MB field set (MULT_MISC2 %03Xh, MULT_MISC '
                              '%03Xh): ignored on the card (ENGMB), not modelled'
                              % (self.index(0xD), self.index(0xE)))
        return 0

    def rect_fill(self, m: Any, cmd: int) -> int:
        """Run a rectangle fill (T32/64 13.3.3.3) into m.vram; returns the bytes written."""
        pb, w = self.pixel_bytes(m), self.width(m)
        x0, y0 = self.reg('cur_x') & 0xFFF, self.reg('cur_y') & 0xFFF
        nx, ny = (self.reg('maj') & 0xFFF) + 1, (self.index(0) & 0xFFF) + 1
        xs = range(x0, x0 + nx) if cmd & 0x20 else range(x0 - nx + 1, x0 + 1)
        ys = range(y0, y0 + ny) if cmd & 0x80 else range(y0 - ny + 1, y0 + 1)
        t, l, b, r = (self.index(i) for i in (1, 2, 3, 4))
        left, right = max(xs.start, l), min(xs.stop - 1, r)
        rows = [y for y in ys if t <= y <= b]
        if left > right or not rows:
            return 0
        if left < 0 or rows[0] < 0:
            raise EngineError('graphics engine: rectangle fill left of or above pixel 0, 0')
        fmix = self.reg('frgd_mix')
        colour = self.reg('frgd_color' if fmix & 0x20 else 'bkgd_color')
        pmask = (1 << (8 * pb)) - 1
        wmask = self.reg('wrt_mask') & pmask
        base = self.dest_base() << 20
        vram = m.vram
        last = base + ((rows[-1] * w + right + 1) * pb)
        if last > len(vram):
            raise EngineError('graphics engine: rectangle fill past the end of video memory '
                              '(%Xh > %Xh)' % (last, len(vram)))
        m.sync()                                # the CPU's writes to a packed window first
        n = right - left + 1
        for y in rows:
            a = base + (y * w + left) * pb
            vram[a:a + n * pb] = self.row(vram[a:a + n * pb], fmix & 0xF, colour & pmask, wmask, pb)
        m.reload_window()
        return n * pb * len(rows)

    @staticmethod
    def row(old: bytearray, kind: int, colour: int, wmask: int, pb: int) -> bytes:
        """One line of a fill: every pixel of old mixed with colour through the write mask."""
        pmask = (1 << (8 * pb)) - 1
        if wmask == pmask and kind in (1, 2, 4, 7):     # the new pixel does not depend on the old one
            v = mix(kind, 0, colour, pmask)
            return v.to_bytes(pb, 'little') * (len(old) // pb)
        out = bytearray(len(old))
        for i in range(0, len(old), pb):
            cur = int.from_bytes(old[i:i + pb], 'little')
            v = (cur & ~wmask) | (mix(kind, cur, colour, pmask) & wmask)
            out[i:i + pb] = v.to_bytes(pb, 'little')
        return bytes(out)
