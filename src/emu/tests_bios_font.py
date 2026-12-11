"""tests_bios_font.py - bios.font: fonts (AH=11h, INT 1Fh/43h).

Character generator calls and the font tables. The font a mode set loads is bios.mode.

tests.py runs these tests (its header: every group, the options, how CI splits them).

Tests
  bios.font.ah11
      in mode 03h, AH=11h: AX=1130h returns the INT 1Fh/43h vectors
      and the ROM fonts (BH=06h is the 8x16 font in plane 2, 04h is
      03h + 1024), CX = height, DL = rows - 1, BH=08h as given;
      AX=1100h puts a user table into the slots of block BL (0, 2,
      5: at 0, 32 KB, 24 KB), the rest of each slot and the text
      kept, then the mode's plane access, SR03, the height and the
      index registers as before; AX=1103h sets SR03; AX=1111h,
      1112h, 1114h load the ROM font and recalculate (0040:0084h,
      0085h, 004Ch, CR09, CR12/CR07, CR0A/0B; CR11 bit 7 kept);
      AX=1110h BH=0 does nothing; AX=1120h-1124h set INT 1Fh/43h,
      0040:0085h and the rows of BL (or DL); undefined AL change
      nothing
  bios.font.tables
      INT 1Fh after POST = AX=1130h BH=04h; the 9x14 and 9x16 alternate tables
      (BH=05h, 07h: code, glyph, ..., 00h) loaded by the mode set in 03h, 07h at
      400 lines and 07h at 350, not 03h at 350; INT 43h after 04h-06h, 0Dh-13h
      (B00-16); AH=09h AL=80h in 06h (INT 1Fh) and 13h (INT 43h)
"""
from __future__ import annotations
import functools, struct

from testkit import Recorder, RomCtx, RomTest, TestFn, check, font_call, fonts


def t_int10_fonts(c: RomCtx) -> None:
    """In mode 03h, AH=11h: AX=1130h returns the INT 1Fh/43h vectors and the ROM fonts (BH=06h is
    the 8x16 font in plane 2, 04h is 03h + 1024), CX = height, DL = rows - 1, BH=08h as given;
    AX=1100h puts a user table into the slots of block BL (0, 2, 5: at 0, 32 KB, 24 KB), the rest
    of each slot and the text kept, then the mode's plane access, SR03, the height and the index
    registers as before; AX=1103h sets SR03; AX=1111h, 1112h, 1114h load the ROM font and
    recalculate (0040:0084h, 0085h, 004Ch, CR09, CR12/CR07, CR0A/0B; CR11 bit 7 kept); AX=1110h
    BH=0 does nothing; AX=1120h-1124h set INT 1Fh/43h, 0040:0085h and the rows of BL (or DL);
    undefined AL change nothing."""
    m, _ = c.hooked()
    vectors = m.mem(0x7C, 4), m.mem(0x10C, 4)    # INT 1Fh and INT 43h as POST left them
    try:
        fonts(m)
    finally:
        m.mu.mem_write(0x7C, vectors[0])
        m.mu.mem_write(0x10C, vectors[1])
        m.far_call(b'\xB8\x03\x00\xCD\x10\xF4')   # mode 03h again: font, rows and CRTC as POST left them


def alt_table(m: Recorder, seg: int, off: int, h: int) -> dict[int, bytes]:
    """The 9-dot alternate table at seg:off (TAB-10): a code byte, h glyph bytes, ..., 00h at the
    end; -> {code: glyph}. Fails on a code twice or no end within 256 entries."""
    out: dict[int, bytes] = {}
    a = seg * 16 + off
    for _ in range(256):
        code = m.mem(a, 1)[0]
        if code == 0:
            return out
        check(code not in out, 'alternate table %04X:%04X: code %02Xh twice' % (seg, off, code))
        out[code] = m.mem(a + 1, h)
        a += 1 + h
    raise AssertionError('alternate table %04X:%04X: no 00h end in 256 entries' % (seg, off))


def _fonttabs_high(m: Recorder, f8: bytes) -> None:
    """t_int10_fonttabs: AH=09h AL=80h in 06h with INT 1Fh at a user table (AX=1120h), and in 13h
    from the 8x8 font."""
    glyph = bytes([0x81, 0x42, 0x24, 0x18, 0xF0, 0x0F, 0xAA, 0x55])
    m.int10(0x0006)
    m.mu.mem_write(0x6000, glyph + bytes(1016))
    font_call(m, 0x1120, es=0x0000, bp=0x6000)
    m.int10(0x0980, bx=0x0001, cx=1)
    got = bytes(m.mem(0xB8000 + (y >> 1) * 80 + (y & 1) * 0x2000, 1)[0] for y in range(8))
    check(got == glyph, 'mode 06h AH=09h AL=80h: %s, expected the INT 1Fh glyph %s' % (got.hex(), glyph.hex()))
    m.int10(0x0013)
    m.int10(0x0980, bx=0x000F, cx=1)
    m.sync()
    got = bytes(sum(0x80 >> x for x in range(8) if m.mem(0xA0000 + y * 320 + x, 1)[0] == 0x0F) for y in range(8))
    check(got == f8[0x80 * 8:0x81 * 8], 'mode 13h AH=09h AL=80h: %s, expected the 8x8 font\'s %s'
          % (got.hex(), f8[0x80 * 8:0x81 * 8].hex()))
    m.int10(0x0003)


def t_int10_fonttabs(c: RomCtx) -> None:
    """The font tables and vectors past their pointers. INT 1Fh after POST = AX=1130h BH=04h, the
    8x8 glyphs of 80h-FFh (TAB-28). AX=1130h BH=05h and 07h: the 9x14 and 9x16 alternate tables
    (TAB-10: code, glyph, ..., 00h), each at least one entry; the mode set loads them over the 8-dot
    glyphs in plane 2 in 03h and 07h at 400 lines (9x16) and 07h at 350 lines (9x14), not in 03h at
    350 lines (8 dots; B00-14). INT 43h after the mode set: 8x8 in 04h-06h, 0Dh, 0Eh, 13h, 8x14 in
    0Fh, 10h, 8x16 in 11h, 12h (B00-16). Codes 80h-FFh in a graphics mode: AH=09h AL=80h draws INT
    1Fh's glyph in 06h (AX=1120h set it) and the 8x8 font's in 13h (INT 43h)."""
    m, _ = c.hooked()
    call = functools.partial(font_call, m)

    def vector(n: int) -> tuple[int, int]:
        off, seg = struct.unpack('<HH', m.mem(n * 4, 4))
        return seg, off
    ptr = {bh: (es, bp) for bh in range(8) for _, _, _, _, bp, es in [call(0x1130, bx=bh << 8)]}
    check(vector(0x1F) == ptr[4], 'INT 1Fh after POST %04X:%04X, AX=1130h BH=04h %04X:%04X (TAB-28)'
          % (vector(0x1F) + ptr[4]))
    fonts = {h: m.mem(ptr[bh][0] * 16 + ptr[bh][1], 256 * h) for bh, h in ((3, 8), (2, 14), (6, 16))}
    alts = {14: alt_table(m, *ptr[5], 14), 16: alt_table(m, *ptr[7], 16)}
    check(alts[14] and alts[16], 'alternate tables: %d entries (9x14), %d (9x16)' % (len(alts[14]), len(alts[16])))
    vga = m.mem(0x489, 1)[0]
    try:
        for lines, mode, h, nine in ((400, 0x03, 16, True), (400, 0x07, 16, True), (350, 0x07, 14, True),
                                     (350, 0x03, 14, False)):
            m.mu.mem_write(0x489, bytes([vga & 0x6F | (0x10 if lines == 400 else 0)]))
            m.int10(mode)
            p2 = bytes(m.planes[2][0:256 * 32])
            want = {code: fonts[h][code * h:code * h + h] for code in range(256)}
            if nine:
                want.update(alts[h])
            bad = [code for code in range(256) if p2[code * 32:code * 32 + h] != want[code]]
            check(not bad, 'mode %02Xh at %d lines: plane 2 glyphs %s not the %s font (B00-14)'
                  % (mode, lines, ' '.join('%02X' % b for b in bad[:8]), '9-dot' if nine else '8-dot'))
    finally:
        m.mu.mem_write(0x489, bytes([vga]))
    for mode, bh in ((0x04, 3), (0x05, 3), (0x06, 3), (0x0D, 3), (0x0E, 3), (0x13, 3), (0x0F, 2), (0x10, 2),
                     (0x11, 6), (0x12, 6)):
        m.int10(mode)
        check(vector(0x43) == ptr[bh], 'INT 43h after mode %02Xh: %04X:%04X, expected AX=1130h BH=%02Xh %04X:%04X '
              '(B00-16)' % ((mode,) + vector(0x43) + (bh,) + ptr[bh]))
    _fonttabs_high(m, fonts[8])


# the tests of this module: name, test, categories (tests.py TAGS)
TESTS: list[tuple[str, TestFn, str]] = [
    ('bios.font.ah11', RomTest(t_int10_fonts), 'rom emu cleanroom clean'),
    ('bios.font.tables', RomTest(t_int10_fonttabs), 'rom emu cleanroom clean'),
]
