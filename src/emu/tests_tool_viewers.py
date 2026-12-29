"""tests_tool_viewers.py - tool.vbeshow, tool.vgashow, tool.egashow, tool.cgashow, tool.stdshow: the mode viewers.

VBESHOW, VGASHOW, EGASHOW and CGASHOW: what they draw, measure and print.

tests.py runs these tests (its header: every group, the options, how CI splits them).

Tests
  tool.vbeshow.run
      VBESHOW 101 runs; with /V the output is the same and VBESHOW.DBG is well formed; the
      monitor note is in the /H and /? help of VBESHOW, VALIDATE (75 kHz) and S3TESTS
      (91 kHz, the 4F14h rates), shown once before the VBESHOW /I list, and VALIDATE,
      S3TESTS and VBESHOW (a mode, /A) print it on
      stderr with a key prompt, where Esc cancels (/S prints nothing); /R /S runs through
      every mode of the 4F00h list (up to its 200 entries, also those 4F01h refuses or marks
      unsupported), its results list has one line per listing of a mode, with a
      parsed timing or the reason the mode was skipped, and every measured line (Hz, kHz,
      lines total) must match the model's frame() for that mode; /O CR54 and SR18 show
      in the register dump, and /O CR03=83 too, with CR11 bit 7 back (issue #52); '+'
      sets bits and keeps the others (CR31+04 = CR31 without /O, bit 2 set), '-' clears
      them (SR15-FF = 00h), '+' on an AR register is refused (exit code 1; issue #282)
  tool.vbeshow.text_modes
      VBESHOW in each VESA text mode 108h-10Ch, one check each (tool.vbeshow.text_modes.<mode>h): exit
      code 0, the result line (columns x rows x 4 text, the rate within 0.5 % of VBE12_MODES,
      the total lines), three D:INF lines and, while VBESHOW waits for its key, the white
      frame, the row numbers, every attribute byte as its hex digits, the column ruler, the cursor in its brackets
      in the mode set's shape, blinking on and the info box in the text buffer
  tool.vbeshow.text_refused
      VBESHOW 109 with a changed 4F01h block: under 80x25, another memory model and a window that
      is not writable are refused with the reason (exit code 1); with no window at all the
      picture is at B800h (VBE 1.2 6.3); /L draws the line pattern with the cursor hidden
  tool.vbeshow.tty_line
      VBESHOW's AH=0Eh line (issues #74, #77): in direct colour mode 111h and packed mode 101h it prints
      'INT 10h AH=0Eh text' through INT 10h AH=0Eh with BX=000Fh, from the row (YRes / 2 + 32) / cell
      rounded up and the column (columns - 19) / 2, and at its next INT 10h call every cell holds the
      glyph in colour 0Fh (tty_cell).
  tool.vbeshow.picture
      VBESHOW's picture in 101h, 111h, 112h and 102h, with and without /L: the frame, the
      16 bars and the checkers, or the 1-pixel lines (issue #331)
  tool.vbeshow.list
      VBESHOW with no argument: every mode of 4F00h's list with its resolution
  tool.vgashow.run
      VGASHOW lists its modes (00h-03h and 07h at 400 lines, 11h-13h) and runs them (/A, /R) with measured
      refresh and line frequency (every mode at its IBM timing, stdshow_check); "VGASHOW 13" prints the result line (mode, resolution,
      Hz, kHz, lines) and draws the same info centred on the screen (text modes on the
      text screen, graphics modes as a black box with white 8x16 text); /V log
      VGASHOW.DBG with D:TEST mode, D:INF info-box lines, D:REG and D:FRM records; all
      PASS on the current ROMs (mono modes 07h/0Fh measured at 3B4h/3BAh)
  tool.egashow.run
      EGASHOW /R /S /V: 00h-03h and 07h at 350 lines (AL=01h, 8x14 and 9x14 cells) and
      0Dh-10h, each at 70 Hz and 449 lines, as tool.cgashow.run
  tool.cgashow.run
      CGASHOW /R /S /V: the CGA modes 00h-06h, the text modes at 200 lines (AH=12h BL=30h
      AL=00h before every mode set, 8x8 cells), each at 70 Hz and 449 lines, the IBM
      resolutions, 0040:0088h-0089h as before the run, a mode of another tool refused
  tool.stdshow.charts
      The attribute charts read while shown, one sub-check per mode: VGASHOW and EGASHOW 02h, 03h and 07h,
      CGASHOW 02h and 03h, each with and without /B: the white frame and the row numbers, every attribute (02h, 03h) or the seven samples with
      bit 7 clear and set (07h), the ninth dot runs in the 720 pixel modes and nothing there in the
      others, the cursor in its brackets in the mode set's shape, AR10 bit 3 (0 with /B), the info box;
      and 00h and 01h: the frame, the row numbers, the checker and the info box
  tool.stdshow.picture
      CGASHOW, EGASHOW and VGASHOW in each graphics mode drawn by gfxfill, 04h-06h and 0Dh-12h
      (issues #164, #167, #246): the bars are in the mode's frame (B8000h in 04h-06h, its odd lines
      from BA000h, all four planes at A0000h in 0Dh-12h, one byte = the bar's colour for each of its
      pixels), the CGA info box is centred in black and white, and the tool leaves SR02, GR05, GR06
      and GR08 as the mode set did, after drawing the info box pixel by pixel (stdshow_gfx_errors);
      one sub-check per mode. Mode 0Fh has four bars, its pixel values 0, 1, 4 and 5 (MODE-4).
"""
from __future__ import annotations
import re, struct

from vgaemu import Machine
from testkit import (Ctx, TestFn, VBE12_LISTED, VBE12_MODES, bda, check, check_dbg, has_verbose, no_time,
                     tty_cell, tty_pixel, vbe_fixture, vendor_checks, vesa_listed)


def t_vbeshow(c: Ctx) -> None:
    """VBESHOW: mode 101h runs and prints the monitor warning on stderr with a key prompt, the same
    output with and without /V (VBESHOW.DBG well formed: D:TEST, D:REG, D:FRM); the monitor note in
    the /H and /? help of VBESHOW and VALIDATE and once before the /I list, Esc at the warning
    cancels; /R /S runs every mode of the 4F00h list without keys, one results line per listing
    (a parsed timing or the reason it was skipped), each measured line equal to the model's frame()
    within 1 Hz and 1 kHz; /O CR54=1F SR18=40 show in the register dump, and /O CR03=83 with CR11
    bit 7 lifted for the write and put back (issue #52); /O CR31+04 sets bit 2 and keeps the others
    (CR31 without /O, bit 2 set), /O SR15-FF clears them (00h), '+' on an AR register is refused
    (exit code 1; issue #282)."""
    com = c.tool('VBESHOW.COM')
    v = ' /V' if has_verbose() else ''
    r1 = c.machine().run_com(com, '101' + v)
    c.save('VBESHOW', r1)
    check(r1.exit and r1.exit[0] == 'exit' and r1.exit[1] == 0, 'VBESHOW 101 ended with %s' % (r1.exit,))
    check(b'75 kHz' in bytes(r1.stderr or b'') and b'Press any key to continue' in bytes(r1.stderr or b''),
          'VBESHOW 101: no monitor warning with a key prompt on stderr')
    rh = c.machine().run_com(com, '/H')
    check(b'VBESHOW' in rh.stdout and b'/L' in rh.stdout, '/H shows no parameter list')
    # the monitor note: in the /H help of VBESHOW and VALIDATE, and once before the /I list
    for tool, k in (('VBESHOW.COM', 75), ('VALIDATE.COM', 75), ('S3TESTS.COM', 91)):
        for sw in ('/H', '/?'):
            r = rh if (tool, sw) == ('VBESHOW.COM', '/H') else c.machine().run_com(c.tool(tool), sw)
            helpout = r.stdout.replace(b'\r\n', b' ')
            check(r.exit == ('exit', 0) and b'%d kHz' % k in helpout and b'CRT can be damaged' in helpout,
                  '%s %s: no monitor note in the help' % (tool, sw))
    for tool, k, arg in (('VALIDATE.COM', 75, ''), ('S3TESTS.COM', 91, ''), ('VBESHOW.COM', 75, '101')):
        r = c.machine(keys=[0x011B]).run_com(c.tool(tool), arg)
        err = bytes(r.stderr or b'').replace(b'\r\n', b' ')
        check(r.exit == ('exit', 0) and b'%d kHz' % k in err and b'Press any key to continue' in err
              and b'PASS' not in bytes(r.stdout), '%s: the monitor warning, then Esc does not cancel' % tool)
    rr = c.machine(keys=[]).run_com(com, '/R /S', max_insn=6_000_000_000)   # robot: no keys at all
    out = rr.stdout.decode('latin1')
    # every entry of the 4F00h list, as far as VBESHOW walks it (200 entries), also the modes 4F01h
    # refuses or marks unsupported: VBESHOW writes a line for each (the set was once the first
    # 120 entries that 4F01h marks supported)
    want = vesa_listed(c.machine(), 200)
    miss = [v for v in want if 'Mode %04X' % v not in out]
    check(rr.exit == ('exit', 0) and 'stopped' not in out and '/R results:' in out and want and not miss,
          'VBESHOW /R /S did not run through the modes without keys: %s, missing %s' % (rr.exit, miss))
    # the results list: every listed mode has one line per listing, with a parsed timing or a stated reason
    res = out.split('/R results:', 1)[1].split('\r\n')
    nores = []
    for mode in sorted(set(want)):
        hit = [l for l in res if re.match(r'Mode %04X  \S+(?: text)?, [\d.]+ Hz\s+[\d.]+ kHz\s+\d+ lines total' % mode, l)
               or re.match(r'Mode %04X: \S.*, skipped$' % mode, l)]
        if len(hit) != want.count(mode):
            nores.append('%04X x%d' % (mode, len(hit)))
    check(not nores, 'VBESHOW /R results: modes without exactly one timing or reason line: %s' % nores)
    # every measured line of the /R run must match the model's frame() (the same rules as VALIDATE's
    # predict) for the mode set again here: the tool measures what the hardware does, on any ROM -
    # the rates against VESA DMT are VALIDATE's checks. Hz and kHz within 1, a project
    # test choice (the tool
    # prints one decimal), the line total exactly
    mb = c.machine()
    bad = []
    for l in out.split('\r\n'):
        mm = re.match(r'Mode ([0-9A-F]{4})  \S+(?: text)?, ([\d.]+) Hz\s+([\d.]+) kHz\s+(\d+) lines total', l)
        if not mm:
            continue                        # a skipped mode: its line carries the reason, no measurement
        mode, hz, khz, nlines = int(mm.group(1), 16), float(mm.group(2)), float(mm.group(3)), int(mm.group(4))
        rs = mb.int10(0x4F02, bx=mode)
        f = mb.frame()
        if rs['ax'] != 0x004F or f[0] is None:
            continue                        # not set here (memory) or no clock source: nothing to compare
        if abs(hz - f[0]) > 1 or abs(khz - f[0] * f[3] / 1000) > 1 or nlines != f[3]:
            bad.append('%03X: %r vs the model %.2f Hz, %.1f kHz, %d lines'
                       % (mode, l, f[0], f[0] * f[3] / 1000, f[3]))
    check(not bad, 'VBESHOW /R lines that do not match the model: %s' % bad[:6])
    # the test's name before 11 December 2026: the dirty side's vendor_checks knows it by that name
    vendor_checks(c, 'vbeshow', out=out)
    ri = c.machine(keys=[0x011B]).run_com(com, '/I')
    check(ri.exit == ('exit', 0) and b'75 kHz' in ri.stdout and b'Esc to cancel' in ri.stdout,
          'VBESHOW /I: no monitor note before the list (Esc there quits)')
    r2 = c.machine(keys=[0x1C0D, 0x011B]).run_com(com, '/I')
    check(r2.stdout.count(b'75 kHz') == 1, 'VBESHOW /I: the monitor note is not shown exactly once')
    # /O: the register overrides of the bench observations, applied after the mode set
    ro = c.machine().run_com(com, '101 /O CR54=1F /O SR18=40 /S /V')
    check(ro.exit == ('exit', 0) and b'override CR54=1F SR18=40' in ro.stdout,
          'VBESHOW /O: no override line on stdout')
    lo = check_dbg(ro.files.get('VBESHOW.DBG'), 'VBESHOW.DBG /O')
    l54 = [l for l in lo if l.startswith('D:REG CR50:')]
    check(l54 and l54[-1].split()[6] == '1F', 'VBESHOW /O: CR54 not overridden in the register dump')
    l18 = [l for l in lo if l.startswith('D:REG SR00:')]
    check(l18 and l18[-1].split()[26] == '40', 'VBESHOW /O: SR18 not overridden in the register dump')
    # /O on CR00-CR07: CR11 bit 7 (set by 101h) is lifted for the write and CR11 put back (issue #52);
    # 83h, as 101h sets 82h
    rp = c.machine().run_com(com, '101 /O CR03=83 /S /V')
    lp = check_dbg(rp.files.get('VBESHOW.DBG'), 'VBESHOW.DBG /O CR03')
    l00 = [l.split() for l in lp if l.startswith('D:REG CR00:')]
    check(rp.exit == ('exit', 0) and l00 and l00[-1][5] == '83',
          'VBESHOW /O CR03=83: CR03 not overridden in the register dump (CR11 bit 7 not lifted)')
    check(l00 and int(l00[-1][2 + 0x11], 16) & 0x80, 'VBESHOW /O CR03=83: CR11 bit 7 not put back')
    # '+' sets bits and keeps the others, '-' clears them (issue #282: CR31 bit 2 on any ROM's CR31);
    # '+' on an AR register is refused (reading AR needs the palette address source bit cleared)
    rpm = c.machine().run_com(com, '101 /O CR31+04 /O SR15-FF /S /V')
    rq = c.machine().run_com(com, '101 /S /V')
    lpm = check_dbg(rpm.files.get('VBESHOW.DBG'), 'VBESHOW.DBG /O +-')
    lq = check_dbg(rq.files.get('VBESHOW.DBG'), 'VBESHOW.DBG')

    def reg(lpm: list[str], row: str, i: int) -> int:
        return int([l for l in lpm if l.startswith('D:REG %s:' % row)][-1].split()[2 + i], 16)
    check(rpm.exit == ('exit', 0) and b'override CR31+04 SR15-FF' in rpm.stdout,
          'VBESHOW /O +-: no override line %r' % bytes(rpm.stdout)[:80])
    check(reg(lpm, 'CR30', 1) == reg(lq, 'CR30', 1) | 0x04 and reg(lpm, 'SR00', 0x15) == 0,
          'VBESHOW /O +-: CR31 %02X (without /O %02X), SR15 %02X'
          % (reg(lpm, 'CR30', 1), reg(lq, 'CR30', 1), reg(lpm, 'SR00', 0x15)))
    check(c.machine().run_com(com, '101 /O AR10+01 /S').exit == ('exit', 1), "VBESHOW /O AR10+01: '+' on AR not refused")
    if v:
        r0 = c.machine().run_com(com, '101 /S')
        check(no_time(r1.stdout) == no_time(r0.stdout), 'output differs without /V')
        check(b'kHz' not in bytes(r0.stderr or b''), 'VBESHOW /S: the monitor warning is still printed')
        lines = check_dbg(r1.files.get('VBESHOW.DBG'), 'VBESHOW.DBG')
        check('D:TEST mode 0101' in lines, 'no D:TEST mode 0101')
        check(any(l.startswith('D:REG CR00:') for l in lines), 'no register dump')
        check(any(l.startswith('D:FRM n=31') for l in lines), 'no frame timing')


ATTR_SAMPLES = (0x07, 0x0F, 0x01, 0x09, 0x70, 0x00, 0x08)     # VGASHOW 07: the attributes of its chart


def cursor_shape(c: Ctx, ax: int, bx: int = 0, lines: int | None = None) -> tuple[int, int]:
    """CR0A and CR0B as the mode set INT 10h AX, BX leaves them, without a tool; lines: AL of AH=12h BL=30h
    before it."""
    m = c.machine()
    if lines is not None:
        m.int10(0x1200 | lines, bx=0x0030)
    m.int10(ax, bx=bx)
    return m.r['crtc'].get(0x0A, 0), m.r['crtc'].get(0x0B, 0)


def frame_errors(text: bytes, cols: int, rows: int, skip: tuple[int, ...] = ()) -> list[str]:
    """The edge of a text picture: white full blocks (DBh, 0Fh) on every edge cell and, inside both ends of
    each row, its number as two digits, in 07h, in the first and last row in 70h. skip: rows whose
    number something else covers."""
    def cells(row: int, col: int, n: int) -> bytes:
        return text[(row * cols + col) * 2:(row * cols + col + n) * 2]
    bad = []
    for y in range(rows):
        edge = y in (0, rows - 1)
        num = b''.join(bytes((ord(d), 0x70 if edge else 0x07)) for d in '%02d' % y)
        if y not in skip and not cells(y, 1, 2) == cells(y, cols - 3, 2) == num:
            bad.append('row %d is numbered %s and %s' % (y, cells(y, 1, 2).hex(), cells(y, cols - 3, 2).hex()))
        if cells(y, 0, 1) != b'\xDB\x0F' or cells(y, cols - 1, 1) != b'\xDB\x0F':
            bad.append('row %d: no frame at an end' % y)
        if edge and cells(y, 3, cols - 6) != b'\xDB\x0F' * (cols - 6):
            bad.append('row %d is not a full edge' % y)
    return ['frame: %s' % bad[:4]] if bad else []


def attribute_errors(text: bytes, cols: int, row: int) -> list[str]:
    """The attribute blocks of VBESHOW and VGASHOW: every value 00h-FFh as its two hex digits in that
    attribute, 8 rows of 16 from row on, at column 5 (bit 7 = 0) and at column 42 (bit 7 = 1)."""
    bad = []
    for a in range(256):
        o = ((row + (a >> 4 & 7)) * cols + (42 if a & 0x80 else 5) + 2 * (a & 15)) * 2
        if text[o:o + 4] != bytes((ord('%X' % (a >> 4)), a, ord('%X' % (a & 15)), a)):
            bad.append('%02Xh is %s' % (a, text[o:o + 4].hex()))
    return ['%d attribute cells: %s' % (len(bad), bad[:4])] if bad else []


def cursor_errors(m: Machine, text: bytes, cols: int, blink: bool, shape: tuple[int, int]) -> list[str]:
    """The cursor of a text picture on m, as it waits for a key: at the BIOS's position (0040:0050h) and in
    CR0E/CR0F, between two brackets, in the shape (CR0A, CR0B) of the mode set; AR10 bit 3 (blinking)."""
    crtc = m.r['crtc']
    pos = struct.unpack('<H', m.mem(0x450, 2))[0]
    at = (pos >> 8) * cols + (pos & 0xFF)
    err = []
    if crtc.get(0x0E, 0) << 8 | crtc.get(0x0F, 0) != at or text[at * 2 - 2:at * 2 - 1] + text[at * 2 + 2:at * 2 + 3] != b'[]':
        err.append('the cursor (%04Xh) is not between its brackets' % pos)
    if (crtc.get(0x0A, 0), crtc.get(0x0B, 0)) != shape:
        err.append('cursor shape %02X %02X, the mode set gives %02X %02X' % (crtc.get(0x0A, 0), crtc.get(0x0B, 0), *shape))
    if bool(m.r['atc'].get(0x10, 0) & 8) != blink:
        err.append('AR10 = %02Xh' % m.r['atc'].get(0x10, 0))
    return err


VBESHOW_TEXT = (0x108, 0x109, 0x10A, 0x10B, 0x10C)


def vbeshow_text_errors(c: Ctx, com: bytes, mode: int) -> list[str]:
    """What is wrong with "VBESHOW <mode> /S /V" in a VESA text mode: the run (exit code 0), the result
    line (the mode, columns x rows x 4 text, the rate within 0.5 % of the VBE12_MODES timing, its
    total lines), the three D:INF lines and the picture in the text buffer while VBESHOW waits for its
    key: the white frame and the row numbers (frame_errors), the attribute blocks from row 3, the ruler on
    row 15 (the tens digit at every tenth column), the cursor (cursor_errors) and the info lines."""
    cols, rows, _, _, tim, _ = VBE12_MODES[mode]
    m = c.machine()
    shape = cursor_shape(c, 0x4F02, mode)
    snap: list[bytes] = []
    cur: list[str] = []

    def look() -> None:
        snap.append(m.mem(0xB8000, cols * rows * 2))
        cur.extend(cursor_errors(m, snap[-1], cols, True, shape))
    m.on_key = look
    r = m.run_com(com, '%X /S /V' % mode)
    c.save('VBESHOW-%X' % mode, r)
    out = bytes(r.stdout).decode('latin1')
    if r.exit != ('exit', 0):
        return ['ended with %s: %s' % (r.exit, out.strip()[-120:])]
    err = []
    mm = re.search(r'Mode %04X  %dx%dx4 text, ([\d.]+) Hz\s+([\d.]+) kHz\s+(\d+) lines total' % (mode, cols, rows), out)
    want = tim[0] * 1e6 / (tim[1] * tim[2])
    if not mm:
        err.append('no result line: %r' % out.strip()[-120:])
    elif abs(float(mm.group(1)) - want) > want * 0.005 or int(mm.group(3)) != tim[2]:
        err.append('%s Hz %s lines, expected %.2f Hz %d lines' % (mm.group(1), mm.group(3), want, tim[2]))
    inf = [l[6:] for l in check_dbg(r.files.get('VBESHOW.DBG'), 'VBESHOW.DBG %X' % mode) if l.startswith('D:INF ')]
    if len(inf) != 3 or inf[0] != 'Mode %04X  %dx%dx4 text' % (mode, cols, rows):
        err.append('D:INF lines %s' % inf)
    if not snap:
        return err + ['no key read while the picture was up']
    s = snap[0]

    def cell(y: int, x: int) -> int:
        return int(s[2 * (y * cols + x)]) | int(s[2 * (y * cols + x) + 1]) << 8
    err += frame_errors(s, cols, rows, (15,))           # the ruler takes row 15
    err += attribute_errors(s, cols, 3) + cur
    ruler = bytes(cell(15, x) & 0xFF for x in range(1, cols - 1)).decode('latin1')
    if ruler != ''.join('.' if x % 10 else str(x // 10 % 10) for x in range(1, cols - 1)):
        err.append('ruler %r' % ruler)
    for n, text in enumerate(inf):
        row = bytes(s[2 * ((rows - 3) // 2 + n) * cols::2][:cols]).decode('latin1')
        if ' %s ' % text not in row:
            err.append('info line %d not on the screen: %r' % (n, row.strip()))
    return err


def t_vbeshow_text(c: Ctx) -> str:
    """VBESHOW in every VESA text mode, 108h-10Ch, one check each (tool.vbeshow.text_modes.<mode>h, see
    vbeshow_text_errors)."""
    com = c.tool('VBESHOW.COM')
    for mode in VBESHOW_TEXT:
        err = vbeshow_text_errors(c, com, mode)
        c.sub('tool.vbeshow.text_modes.%xh' % mode, 'FAIL' if err else 'PASS', '; '.join(err))
    return '%d text modes' % len(VBESHOW_TEXT)


# VBESHOW 109 with a changed 4F01h block (tool.vbeshow.text_refused): the bytes to change, by offset,
# and the reason VBESHOW gives ('' = it shows the mode). Offsets: 02h WinAAttributes, 08h WinASegment,
# 12h/14h columns and rows, 1Bh the memory model (VBE 1.2 6.3).
VBESHOW_ACCEPT: tuple[tuple[dict[int, bytes], str], ...] = (
    ({0x02: b'\x03'}, 'no writable window'), ({0x12: b'\x28\x00'}, 'text mode smaller than 80x25'),
    ({0x14: b'\x18\x00'}, 'text mode smaller than 80x25'), ({0x1B: b'\x01'}, 'memory model'),
    ({0x02: b'\x00\x00', 0x08: bytes(4)}, ''))


def t_vbeshow_refused(c: Ctx) -> str:
    """VBESHOW 109 /S with each 4F01h block of VBESHOW_ACCEPT: refused with its reason and exit code 1
    before any mode set, or shown (no window: the buffer is at its standard address B800h). Then /L: the
    line pattern inside the frame, the cursor hidden (CR0A bit 5, or its start past its end)."""
    com = c.tool('VBESHOW.COM')
    cols = VBE12_MODES[0x109][0]
    for change, why in VBESHOW_ACCEPT:
        m = c.machine()
        m.int10(0x4F01, cx=0x109, es=0x3000, di=0)
        block = bytearray(m.mem(0x30000, 256))
        for o, b in change.items():
            block[o:o + len(b)] = b
        sets: list[int] = []

        def hook(mm: Machine, regs: dict[str, int], block: bytes = bytes(block),
                 sets: list[int] = sets) -> dict[str, int] | None:
            if regs['ax'] == 0x4F01:
                mm.mu.mem_write(regs['es'] * 16 + regs['di'], block)
                return {'ax': 0x004F}
            if regs['ax'] == 0x4F02:
                sets.append(regs['bx'])
            return None
        vbe_fixture(m, hook)
        snap: list[bytes] = []
        m.on_key = lambda m=m, snap=snap: snap.append(m.mem(0xB8000, cols * 25 * 2))
        r = m.run_com(com, '109 /S')
        out = bytes(r.stdout).decode('latin1')
        if why:
            check(r.exit == ('exit', 1) and why in out and not sets,
                  '4F01h with %s: exit %s, %d mode sets, %r' % (change, r.exit, len(sets), out[-120:]))
        else:
            check(r.exit == ('exit', 0) and snap and not attribute_errors(snap[0], cols, 3),
                  '4F01h with %s: exit %s, no picture at B800h: %r' % (change, r.exit, out[-120:]))
    m = c.machine()
    seen: list[tuple[bytes, int, int]] = []
    m.on_key = lambda: seen.append((m.mem(0xB8000 + cols * 2 * 3, cols * 2), m.r['crtc'].get(0x0A, 0),
                                    m.r['crtc'].get(0x0B, 0)))
    r = m.run_com(com, '109 /L /S')
    want = b'\xDB\x0F' + b'\x20\x07\xDB\x0F' * ((cols - 2) // 2) + b'\xDB\x0F'
    check(r.exit == ('exit', 0) and seen and seen[0][0] == want
          and (seen[0][1] & 0x20 or seen[0][1] & 0x1F > seen[0][2] & 0x1F),
          'VBESHOW 109 /L: exit %s, row 3 not the line pattern or the cursor on: %s'
          % (r.exit, [(s.hex()[:40], '%02X %02X' % (a, b)) for s, a, b in seen]))
    return '%d blocks, /L' % len(VBESHOW_ACCEPT)


def t_vbeshow_tty(c: Ctx) -> str:
    """VBESHOW's AH=0Eh line (issues #74, #77): in direct colour mode 111h and packed mode 101h it prints
    'INT 10h AH=0Eh text' through INT 10h AH=0Eh with BX=000Fh, from the row (YRes / 2 + 32) / cell
    rounded up and the column (columns - 19) / 2, and at its next INT 10h call every cell holds the
    glyph in colour 0Fh (tty_cell)."""
    com = c.tool('VBESHOW.COM')
    text = b'INT 10h AH=0Eh text'
    mp = c.machine()
    mp.int10(0x4F02, bx=0x111)
    white = {0x111: tty_pixel(mp, 0x0F, 16), 0x101: tty_pixel(mp, 0x0F, 8)}
    err: list[str] = []
    for mode in (0x111, 0x101):
        calls: list[tuple[int, int]] = []
        at: list[int] = []
        cells: list[str] = []
        def hook(m: Machine, regs: dict[str, int], mode: int = mode) -> None:
            if regs['ax'] >> 8 == 0x0E:
                if not calls:
                    at.append(bda(m, 0x50, 2))
                calls.append((regs['ax'] & 0xFF, regs['bx']))
            elif calls and not cells:
                row, col = at[0] >> 8, at[0] & 0xFF
                cells.append('; '.join(e for e in (tty_cell(m, mode, row, col + k, ch, white[mode])
                                                   for k, ch in enumerate(text)) if e) or 'ok')
        m = c.machine()
        vbe_fixture(m, hook)
        r = m.run_com(com, '%X /S' % mode)
        c.save('VBESHOW-TTY-%X' % mode, r)
        if r.exit != ('exit', 0):
            err.append('%03Xh: VBESHOW ended with %s' % (mode, r.exit))
            continue
        cell = 16
        want = ((240 + 32 + cell - 1) // cell) << 8 | (80 - len(text)) // 2
        if [ch for ch, _ in calls] != list(text) or any(bx != 0x0F for _, bx in calls):
            err.append('%03Xh: AH=0Eh calls %r' % (mode, calls[:4]))
        if at != [want]:
            err.append('%03Xh: the line from cursor %s, not %04X' % (mode, ['%04X' % k for k in at], want))
        if cells != ['ok']:
            err.append('%03Xh: cells %s' % (mode, cells))
    check(not err, '; '.join(err))
    return 'the AH=0Eh line in 111h and 101h'


def vbe_pixel(m: Machine, x: int, y: int, pitch: int, bpp: int) -> int:
    """The pixel at x, y of a VESA graphics mode from video memory: bpp 4 the planes, else bpp / 8
    bytes."""
    v = m.vram
    if bpp == 4:
        a = y * pitch + x // 8
        return sum(((v[4 * a + p] >> (7 - x % 8)) & 1) << p for p in range(4))
    a = y * pitch + x * (bpp // 8)
    return int.from_bytes(bytes(v[a:a + bpp // 8]), 'little')


def vbeshow_picture_errors(m: Machine, mode: int, lines: bool, pitch: int) -> list[str]:
    """The VBESHOW picture on m (as it waits for a key), from vbeshow.asm's header: a 1-pixel frame of
    one colour W on all four edges; without /L 16 distinct bars in the top half (row YRes / 4) and in
    the bottom half (row 3 YRes / 4, the middle half of the line) single-pixel checkers, each pixel
    unlike its right neighbour and like the next row's pixel one to the right; with /L rows YRes / 4
    and 3 YRes / 4 alternate 0 and W inside the frame. pitch: 4F01h's BytesPerScanLine."""
    x0, y0, _, bpp, _, _ = VBE12_MODES[mode]
    m.sync()

    def row(y: int) -> list[int]:
        return [vbe_pixel(m, x, y, pitch, bpp) for x in range(x0)]
    edges = set(row(0)) | set(row(y0 - 1)) | {vbe_pixel(m, x, y, pitch, bpp) for y in range(y0) for x in (0, x0 - 1)}
    err = []
    if len(edges) != 1 or edges == {0}:
        return ['%03Xh: the frame holds %s' % (mode, sorted(edges)[:4])]
    w = edges.pop()
    top, low, low1 = row(y0 // 4), row(3 * y0 // 4), row(3 * y0 // 4 + 1)
    if lines:
        bad = [y for y, r in ((y0 // 4, top), (3 * y0 // 4, low))
               if set(r[1:-1]) != {0, w} or any(r[x] == r[x + 1] for x in range(1, x0 - 2))]
        if bad:
            err.append('%03Xh /L: rows %s not alternating 0 and %X' % (mode, bad, w))
    else:
        if len(set(top[1:-1])) != 16:
            err.append('%03Xh: %d colours in row %d, expected the 16 bars' % (mode, len(set(top[1:-1])), y0 // 4))
        mid = range(x0 // 4, 3 * x0 // 4)
        if not all(low[x] != low[x + 1] and low[x] == low1[x + 1] for x in mid) or not any(low[x] for x in mid):
            err.append('%03Xh: no single-pixel checkers in row %d' % (mode, 3 * y0 // 4))
    return err


def t_vbeshow_picture(c: Ctx) -> str:
    """VBESHOW's picture in the VESA graphics modes (issue #331: only the text modes were checked):
    packed 101h, direct colour 111h and 112h, planar 102h, with and without /L, judged as VBESHOW
    waits for its key (vbeshow_picture_errors)."""
    com = c.tool('VBESHOW.COM')
    err: list[str] = []
    for mode in (0x101, 0x111, 0x112, 0x102):
        for lines in (False, True):
            m = c.machine()
            m.int10(0x4F01, cx=mode, es=0x3000)
            pitch = struct.unpack('<H', m.mem(0x30010, 2))[0]
            seen: list[list[str]] = []

            def key(m: Machine = m, mode: int = mode, lines: bool = lines, pitch: int = pitch) -> None:
                if not seen:
                    seen.append(vbeshow_picture_errors(m, mode, lines, pitch))
            m.on_key = key
            r = m.run_com(com, '%X /S%s' % (mode, ' /L' if lines else ''))
            if r.exit != ('exit', 0) or not seen:
                err.append('%03Xh%s: VBESHOW ended with %s, %s' % (mode, ' /L' if lines else '', r.exit,
                                                                 'no key wait' if not seen else 'after the picture'))
            err += seen[0] if seen else []
    check(not err, '; '.join(err[:4]))
    return '4 modes, with and without /L'


def t_vbeshow_list(c: Ctx) -> str:
    """VBESHOW with no argument lists the modes of 4F00h's list, each with its resolution from 4F01h:
    every mode of the list once, XxYxbpp for a graphics mode, columns x rows x4 text for a text mode,
    as VBE12_MODES has them; exit code 0."""
    m = c.machine()
    r = m.run_com(c.tool('VBESHOW.COM'), '')
    c.save('VBESHOW-LIST', r)
    out = r.stdout.decode('latin1').split('Mode  Resolution', 1)
    check(r.exit == ('exit', 0) and len(out) == 2, 'VBESHOW: exit %s, %s' % (r.exit, 'a list' if len(out) == 2 else 'no list'))
    got = dict((int(n, 16), res) for n, res in re.findall(r'([0-9A-F]{4}) (\S+(?: text)?)', out[1]))
    want = {}
    for mode in VBE12_LISTED:
        x, y, model, bpp, _, _ = VBE12_MODES[mode]
        want[mode] = '%dx%dx%d%s' % (x, y, bpp, ' text' if model == 0 else '')
    check(got == want, 'VBESHOW list: %s' % ['%03X %s/%s' % (k, got.get(k), want.get(k)) for k in sorted(set(got) | set(want))
                                              if got.get(k) != want.get(k)][:6])
    return '%d modes' % len(got)


# The standard mode viewers (src/tools/common/stdshow.inc): each tool's modes with the result line
# its /R run must print (IBM resolution and colour depth), the refresh in Hz and the CRTC total
# lines of the IBM VGA timing, and its AH=12h BL=30h scan line choice with the character height
# (0040:0085h) of its text modes (MODE-3).
STDSHOW: dict[str, tuple[int, int, dict[int, tuple[str, float, int]]]] = {
    'CGASHOW': (0, 8, {0x00: ('320x200x16 text', 70.1, 449), 0x01: ('320x200x16 text', 70.1, 449),
                       0x02: ('640x200x16 text', 70.1, 449), 0x03: ('640x200x16 text', 70.1, 449),
                       0x04: ('320x200x4 graphics', 70.1, 449), 0x05: ('320x200x4 graphics', 70.1, 449),
                       0x06: ('640x200x2 graphics', 70.1, 449)}),
    'EGASHOW': (1, 14, {0x00: ('320x350x16 text', 70.1, 449), 0x01: ('320x350x16 text', 70.1, 449),
                        0x02: ('640x350x16 text', 70.1, 449), 0x03: ('640x350x16 text', 70.1, 449),
                        0x07: ('720x350x2 text', 70.1, 449), 0x0D: ('320x200x16 graphics', 70.1, 449),
                        0x0E: ('640x200x16 graphics', 70.1, 449), 0x0F: ('640x350x2 graphics', 70.1, 449),
                        0x10: ('640x350x16 graphics', 70.1, 449)}),
    'VGASHOW': (2, 16, {0x00: ('360x400x16 text', 70.1, 449), 0x01: ('360x400x16 text', 70.1, 449),
                        0x02: ('720x400x16 text', 70.1, 449), 0x03: ('720x400x16 text', 70.1, 449),
                        0x07: ('720x400x2 text', 70.1, 449), 0x11: ('640x480x2 graphics', 60.0, 525),
                        0x12: ('640x480x16 graphics', 60.0, 525), 0x13: ('320x200x8 graphics', 70.1, 449)}),
}


def stdshow_check(c: Ctx, tool: str) -> None:
    """One /R /S /V run of a standard mode viewer: every mode of STDSHOW[tool] and no other, each with
    its resolution, refresh (within 0.5 Hz) and total lines; AH=12h BL=30h with the tool's choice
    before every mode set and the text modes' character height; 0040:0088h-0089h as before the run;
    a mode the tool does not show refused with exit 1."""
    sel, height, modes = STDSHOW[tool]
    com = c.tool(tool + '.COM')
    m = c.machine(keys=[])
    bda0 = bytes(m.mu.mem_read(0x488, 2))
    r = m.run_com(com, '/R /S /V', max_insn=6_000_000_000)
    c.save(tool + '-R', r)
    out = r.stdout.decode('latin1')
    check(r.exit == ('exit', 0) and '/R results:' in out and 'stopped' not in out,
          '%s /R /S ended with %s' % (tool, r.exit))
    shown = [int(x, 16) for x in re.findall(r'^Mode ([0-9A-F]{2})h', out, re.M)]
    check(shown == sorted(modes), '%s /R /S showed %s, not %s' % (tool, [hex(x) for x in shown],
                                                                [hex(x) for x in sorted(modes)]))
    for mode, (res, hz, total) in modes.items():
        g = re.search(r'^Mode %02Xh  (\S+ \S+), ([0-9.]+) Hz  [0-9.]+ kHz  (\d+) lines total' % mode, out, re.M)
        check(g is not None and g.group(1) == res and abs(float(g.group(2)) - hz) <= 0.5
              and int(g.group(3)) == total,
              '%s mode %02Xh: %r, expected %s %.1f Hz %d lines' % (tool, mode, g and g.group(0), res, hz, total))
    check(bytes(m.mu.mem_read(0x488, 2)) == bda0, '%s: 0040:0088h-0089h %s after the run, %s before' %
          (tool, bytes(m.mu.mem_read(0x488, 2)).hex(), bda0.hex()))
    lines = check_dbg(r.files.get(tool + '.DBG'), tool + '.DBG')
    sets = [l for l in lines if l.startswith('D:I10> AX=12') and ' BX=0030 ' in l]
    check(len(sets) == len(modes) and all(l.startswith('D:I10> AX=12%02X' % sel) for l in sets),
          '%s: AH=12h BL=30h AL=%02Xh not once before each mode set: %s' % (tool, sel, sets[:3]))
    tests = [int(l.split()[2], 16) for l in lines if l.startswith('D:TEST mode ')]
    bda84 = [l for l in lines if l.startswith('D:REG BDA84:')]
    for mode, bl in zip(tests, bda84):
        if modes.get(mode, ('', 0, 0))[0].endswith('text'):
            check(int(bl.split()[3], 16) == height, '%s mode %02Xh: character height %s, expected %d'
                  % (tool, mode, bl.split()[3], height))
    other = next(x for x in (0x13, 0x0D, 0x04) if x not in modes)
    rb = c.machine().run_com(com, '%02X /S' % other)
    check(rb.exit == ('exit', 1) and b'not one of the modes' in bytes(rb.stdout),
          '%s %02X: not refused (%s)' % (tool, other, rb.exit))


def t_vgashow(c: Ctx) -> None:
    """VGASHOW: its modes (00h-03h and 07h at 400 lines, 11h-13h) each at its IBM timing (/R,
    stdshow_check); "VGASHOW 13" prints the result line and draws the same text centred on the
    screen; /V logs D:TEST, D:INF, D:REG and D:FRM records; /I with Down, Enter, Esc ends back in
    the menu."""
    com = c.tool('VGASHOW.COM')
    v = ' /V' if has_verbose() else ''
    r0 = c.machine().run_com(com, '', name='VGASHOW.COM')
    out0 = bytes(r0.stdout)
    check(r0.exit == ('exit', 0) and out0.startswith(b'VGASHOW '), 'VGASHOW list ended with %s: %r' % (r0.exit, out0[:40]))
    for m in (b'Mode 00h', b'Mode 07h', b'Mode 13h'):
        check(m in out0, 'VGASHOW list: no %s line' % m.decode())
    r1 = c.machine().run_com(com, '13 /S' + v)
    c.save('VGASHOW', r1)
    o1 = bytes(r1.stdout)
    check(r1.exit and r1.exit[0] == 'exit' and r1.exit[1] == 0, 'VGASHOW 13 ended with %s' % (r1.exit,))
    check(b'Mode 13h' in o1 and b'320x200x8' in o1 and b'Hz' in o1 and b'kHz' in o1 and b'lines total' in o1,
          'VGASHOW 13: no result line: %r' % o1[-200:])
    rh = c.machine().run_com(com, '/H')
    check(b'VGASHOW' in rh.stdout and b'/A' in rh.stdout, 'VGASHOW /H shows no parameter list')
    rr = c.machine(keys=[]).run_com(com, '/R /S', max_insn=6_000_000_000)
    out = rr.stdout.decode('latin1')
    check(rr.exit == ('exit', 0) and '/R results:' in out and 'stopped' not in out,
          'VGASHOW /R /S ended with %s' % (rr.exit,))
    miss = [m for m in STDSHOW['VGASHOW'][2] if 'Mode %02Xh' % m not in out]
    check(not miss, 'VGASHOW /R /S: missing modes %s' % [hex(m) for m in miss])
    # the resolutions of the default 400-line VGA text modes (docs/bios-rules.md MODE-3)
    for want in ('Mode 00h  360x400x16 text', 'Mode 01h  360x400x16 text', 'Mode 02h  720x400x16 text',
                 'Mode 03h  720x400x16 text', 'Mode 07h  720x400x2 text'):
        check(want in out, 'VGASHOW /R /S: no %r line' % want)
    ri = c.machine(keys=[0x011B]).run_com(com, '/I')
    check(ri.exit == ('exit', 0), 'VGASHOW /I: Esc did not quit the menu: %s' % (ri.exit,))
    rd = c.machine(keys=[0x5000, 0x1C0D, 0x011B]).run_com(com, '/I /S /V')
    check(rd.exit == ('exit', 0), 'VGASHOW /I: Down, Enter, Esc did not end back in the menu: %s' % (rd.exit,))
    dl = check_dbg(rd.files.get('VGASHOW.DBG'), 'VGASHOW.DBG /I')
    shown = [l for l in dl if l.startswith('D:TEST mode')]
    check(shown == ['D:TEST mode 0001'], 'VGASHOW /I: Down+Enter did not show mode 01h once: %s' % shown)
    inf1 = [l for l in dl if l.startswith('D:INF ')]
    check(len(inf1) == 3 and inf1[0] == 'D:INF Mode 01h  360x400x16 text'
          and 'Hz' in inf1[1] and 'kHz' in inf1[1] and inf1[2] == 'D:INF Any key: back to the list',
          'VGASHOW /I: no info-box D:INF lines for the shown mode: %s' % inf1)
    if v:
        lines = check_dbg(r1.files.get('VGASHOW.DBG'), 'VGASHOW.DBG')
        check('D:TEST mode 0013' in lines, 'no D:TEST mode 0013')
        check(any(l.startswith('D:REG CR00:') for l in lines), 'no register dump')
        check(any(l.startswith('D:FRM n=31') for l in lines), 'no frame timing')
        inf = [l for l in lines if l.startswith('D:INF ')]
        check(len(inf) == 3 and inf[0] == 'D:INF Mode 13h  320x200x8 graphics'
              and 'Hz' in inf[1] and 'kHz' in inf[1] and 'lines total' in inf[1]
              and inf[2] == 'D:INF Press any key',
              'VGASHOW 13 /V: no info-box D:INF lines: %s' % inf)
    stdshow_check(c, 'VGASHOW')


def stdshow_chart_errors(c: Ctx, tool: str, tail: str) -> list[str]:
    """What is wrong with the chart of mode 02h, 03h or 07h in VGASHOW, EGASHOW or CGASHOW (tail: the mode,
    then /B or nothing), read while the tool waits for its key (vgashow.asm's header). Blinking, the
    underline and the ninth dot themselves are for the eye on a card."""
    com = c.tool(tool + '.COM')
    mode, blink = int(tail[:2], 16), '/B' not in tail
    lines, _, modes = STDSHOW[tool]
    res = modes[mode][0].split()[0]                     # 720x400x16
    shape = cursor_shape(c, mode, lines=lines)
    m = c.machine()
    snap: list[bytes] = []
    err: list[str] = []

    def look() -> None:
        snap.append(m.mem(0xB0000 if mode == 7 else 0xB8000, 4000))
        err.extend(cursor_errors(m, snap[-1], 80, blink, shape))
    m.on_key = look
    r = m.run_com(com, tail)
    if r.exit != ('exit', 0) or not snap:
        return ['ended with %s, %d key waits' % (r.exit, len(snap))]
    s = snap[0]

    def cells(row: int, col: int, n: int) -> bytes:
        return s[(row * 80 + col) * 2:(row * 80 + col + n) * 2]
    err += frame_errors(s, 80, 25)
    if mode != 7:
        err += attribute_errors(s, 80, 3)
    for k, at in enumerate(ATTR_SAMPLES if mode == 7 else ()):
        for col, a in ((27, at), (47, at | 0x80)):
            want = b'[\x07' + b''.join(bytes((ch, a)) for ch in b'Sample gjpqy') + b']\x07'
            if cells(3 + k, col, 14) != want:
                err.append('the sample of attribute %02Xh is %s' % (a, cells(3 + k, col, 14).hex()))
    for ch, row, col in ((0xC4, 16, 5), (0xCD, 16, 29), (0xDB, 16, 53), (0x5F, 19, 5)):
        run = bytes((ch, 7)) * 20 if res.startswith('720') else b' \x07' * 20
        if cells(row, col - 1, 22) != b' \x07' + run + b' \x07':
            err.append('row %d: not %s: %s' % (row, '20 characters %02Xh' % ch if res.startswith('720') else 'empty',
                                               cells(row, col - 1, 22)[::2].hex()))
    if (b'Mode %02Xh  %s ' % (mode, res.encode())) not in cells(11, 0, 80)[::2]:
        err.append('no info box: %r' % cells(11, 0, 80)[::2])
    return err


def stdshow_checker_errors(c: Ctx, tool: str, mode: int) -> list[str]:
    """What is wrong with the 40-column text picture (00h, 01h) of a viewer: the frame and the row numbers
    (frame_errors; none on row 12, the info box), blocks and spaces alone inside, the info box."""
    m = c.machine()
    snap: list[bytes] = []
    m.on_key = lambda: snap.append(m.mem(0xB8000, 2000))
    r = m.run_com(c.tool(tool + '.COM'), '%02X' % mode)
    if r.exit != ('exit', 0) or not snap:
        return ['ended with %s, %d key waits' % (r.exit, len(snap))]
    err = frame_errors(snap[0], 40, 25, (12,))
    rows = [snap[0][y * 80:y * 80 + 80:2] for y in range(25)]
    if any(set(rows[y][3:37]) != {0x20, 0xDB} for y in range(1, 24) if y not in (11, 12, 13)):
        err.append('the checker is not blocks and spaces')
    if b'Mode %02Xh' % mode not in rows[11] or b' lines total' not in rows[12] or (rows[12][1], rows[12][38]) != (0, 0):
        err.append('info box %r' % rows[11:14])
    return err


def t_stdshow_charts(c: Ctx) -> str:
    """The attribute charts of VGASHOW, EGASHOW and CGASHOW, with and without /B, one sub-check per tool and
    mode (stdshow_chart_errors)."""
    n = 0
    for tool in STDSHOW:
        for mode in (m for m in (2, 3, 7) if m in STDSHOW[tool][2]):
            err = ['%s: %s' % (tail, e) for tail in ('%02X' % mode, '%02X /B' % mode)
                   for e in stdshow_chart_errors(c, tool, tail)]
            c.sub('tool.stdshow.charts.%s_%02xh' % (tool.lower(), mode), 'FAIL' if err else 'PASS', '; '.join(err))
            n += 2
        for m40 in (0, 1):
            err = stdshow_checker_errors(c, tool, m40)
            c.sub('tool.stdshow.charts.%s_%02xh' % (tool.lower(), m40), 'FAIL' if err else 'PASS', '; '.join(err))
    return '%d charts, and the checker of 00h and 01h' % n


def t_egashow(c: Ctx) -> None:
    """EGASHOW /R /S /V: modes 00h-03h and 07h at 350 lines and 0Dh-10h, each at 70 Hz and 449 lines,
    checked as CGASHOW (stdshow_check)."""
    stdshow_check(c, 'EGASHOW')


def t_cgashow(c: Ctx) -> None:
    """CGASHOW /R /S /V: modes 00h-06h, the text modes at 200 lines, each at 70 Hz and 449 lines and
    the IBM resolution, 0040:0088h-0089h as before the run, a mode of another tool refused
    (stdshow_check)."""
    stdshow_check(c, 'CGASHOW')


# The graphics modes of the standard mode viewers drawn through stdshow.inc's gfxfill: tool, mode,
# bar count (ncol), bytes a line, lines. 04h-06h: the CGA frame at B8000h, 80 bytes a line, the odd
# lines from BA000h (stdshow_offset; issue #246); the others: planar at A0000h. 0Fh: one bar for each of
# its pixel values (MODE_0F_VALUES, planes 0 and 2, MODE-4).
MODE_0F_VALUES = (0, 1, 4, 5)
STDSHOW_GFX: tuple[tuple[str, int, int, int, int], ...] = (
    ('CGASHOW', 0x04, 4, 80, 200), ('CGASHOW', 0x05, 4, 80, 200), ('CGASHOW', 0x06, 2, 80, 200),
    ('EGASHOW', 0x0D, 16, 40, 200), ('EGASHOW', 0x0E, 16, 80, 200), ('EGASHOW', 0x0F, 4, 80, 350),
    ('EGASHOW', 0x10, 16, 80, 350), ('VGASHOW', 0x11, 2, 80, 480), ('VGASHOW', 0x12, 16, 80, 480))


def stdshow_bar_byte(mode: int, bar: int, plane: int) -> int:
    """The byte gfxfill writes for a bar: CGA 04h/05h four 2-bit pixels, 06h eight 1-bit pixels
    (as the CPU sees B8000h); planar one plane's bit of the bar colour, 8 pixels."""
    if mode in (0x04, 0x05):
        return bar * 0x55
    if mode == 0x06:
        return 0xFF if bar & 1 else 0
    return 0xFF if (MODE_0F_VALUES[bar] if mode == 0x0F else bar) >> plane & 1 else 0


def stdshow_offset(cga: bool, bpl: int, y: int) -> int:
    """The offset of line y in the frame: CGA the even lines from 0000h and the odd ones from 2000h
    (MODE-2), 80 bytes each; the other modes line after line."""
    return (y & 1) * 0x2000 + (y >> 1) * bpl if cga else y * bpl


def stdshow_cga_pixels(frame: bytes, mode: int) -> list[list[int]]:
    """The 200 lines of colour indexes of a CGA frame (16 KB at B8000h): 04h/05h four 2-bit pixels
    a byte, the leftmost in bits 7-6; 06h eight 1-bit pixels, the leftmost in bit 7."""
    bits = 1 if mode == 0x06 else 2
    rows = []
    for y in range(200):
        line = frame[stdshow_offset(True, 80, y):stdshow_offset(True, 80, y) + 80]
        rows.append([b >> (8 - bits - i) & (1 << bits) - 1 for b in line for i in range(0, 8, bits)])
    return rows


def stdshow_box_errors(frame: bytes, mode: int, ncol: int) -> list[str]:
    """The CGA frame with the info box drawn (issue #246): the pixels off the bars lie in a box
    centred on the screen (within 8 pixels), on each line the span from the first to the last of
    them holds only black and white (colour 15 masked to the mode's colours; the three lines of the
    box differ in width), and the box has white text pixels in it."""
    rows = stdshow_cga_pixels(frame, mode)
    width = len(rows[0])
    white = ncol - 1
    diff = [(x, y) for y, row in enumerate(rows) for x, p in enumerate(row) if p != x * ncol // width]
    if not diff:
        return ['no info box in the frame']
    x0, x1 = min(x for x, _ in diff), max(x for x, _ in diff)
    y0, y1 = min(y for _, y in diff), max(y for _, y in diff)
    err = []
    if abs(x0 + x1 - (width - 1)) > 16 or abs(y0 + y1 - 199) > 16:
        err.append('box %d-%d x %d-%d not centred on %dx200' % (x0, x1, y0, y1, width))
    box = []
    for y in range(y0, y1 + 1):
        xs = [x for x, yy in diff if yy == y]
        box += rows[y][min(xs):max(xs) + 1] if xs else []
    odd = sorted(set(box) - {0, white})
    if odd:
        err.append('box pixels in colours %s, not only 0 and %d' % (odd, white))
    if box.count(white) < 100:
        err.append('box has %d white text pixels' % box.count(white))
    return err


def stdshow_gfx_errors(c: Ctx, tool: str, mode: int, ncol: int, bpl: int, lines: int) -> list[str]:
    """One graphics mode of CGASHOW, EGASHOW or VGASHOW (issues #164, #167, #246): the bars in video
    memory at the tool's first INT 10h call after the mode set (before the info box), in the CGA
    modes at their interleaved lines; in the CGA modes the info box at the mode 03h set that ends the
    run (stdshow_box_errors); and SR02, GR05, GR06 and GR08 in its /V register dump (after the info
    box) as the ROM's mode set leaves them."""
    cga = mode < 0x07
    m0 = c.machine()
    m0.int10(mode)
    want = {'SR02': m0.r['seq'].get(2, 0)}
    want.update({'GR%02X' % i: m0.r['gc'].get(i, 0) for i in (5, 6, 8)})
    snap: list[bytes] = []
    last: list[bytes] = []
    seen = [False]
    def hook(m: Machine, regs: dict[str, int]) -> None:
        if seen[0] and not snap:
            snap.append(m.mem(0xB8000, 0x4000) if cga else bytes(m.vram[:4 * bpl * lines]))
        if seen[0] and cga and regs['ax'] == 0x0003 and not last:  # the closing mode 03h set
            last.append(m.mem(0xB8000, 0x4000))
        if regs['ax'] == mode:                          # AH=00h with this mode
            seen[0] = True
    m = c.machine()
    vbe_fixture(m, hook)
    r = m.run_com(c.tool(tool + '.COM'), '%02X /S /V' % mode)
    c.save('%s-%02X' % (tool, mode), r)
    if r.exit != ('exit', 0) or not snap:
        return ['%s %02X ended with %s, %d snapshots' % (tool, mode, r.exit, len(snap))]
    err: list[str] = []
    bad = []
    n = 1 if cga else 4
    for y in range(lines):
        for x in range(bpl):
            bar = x * ncol // bpl
            o = stdshow_offset(cga, bpl, y) + x
            cell = snap[0][n * o:n * o + n]
            exp = bytes(stdshow_bar_byte(mode, bar, p) for p in range(n))
            if cell != exp:
                bad.append('%d,%d=%s (bar %d)' % (x, y, cell.hex(), bar))
    err += ['bars: %d bytes wrong, %s' % (len(bad), bad[:3])] if bad else []
    if cga:
        err += stdshow_box_errors(last[0], mode, ncol) if last else ['no mode 03h set at the end']
    dump = check_dbg(r.files.get(tool + '.DBG'), tool + '.DBG')
    sr = next((l.split()[2:] for l in dump if l.startswith('D:REG SR00:')), [])
    gr = next((l.split()[2:] for l in dump if l.startswith('D:REG GR00:')), [])
    got = {'SR02': int(sr[2], 16) if len(sr) > 2 else -1}
    got.update({'GR%02X' % i: int(gr[i], 16) if len(gr) > i else -1 for i in (5, 6, 8)})
    err += ['%s %02Xh after the info box, %02Xh after the mode set' % (k, got[k], v)
            for k, v in want.items() if got[k] != v]
    return err


def t_stdshow_gfx(c: Ctx) -> str:
    """CGASHOW, EGASHOW and VGASHOW in each graphics mode drawn by gfxfill, 04h-06h and 0Dh-12h
    (issues #164, #167, #246): the bars are in the mode's frame (B8000h in 04h-06h, its odd lines
    from BA000h, all four planes at A0000h in 0Dh-12h, one byte = the bar's colour for each of its
    pixels), the CGA info box is centred in black and white, and the tool leaves SR02, GR05, GR06
    and GR08 as the mode set did, after drawing the info box pixel by pixel (stdshow_gfx_errors);
    one sub-check per mode."""
    for tool, mode, ncol, bpl, lines in STDSHOW_GFX:
        err = stdshow_gfx_errors(c, tool, mode, ncol, bpl, lines)
        c.sub('tool.stdshow.picture.%02xh' % mode, 'FAIL' if err else 'PASS', '; '.join(err))
    return '%d graphics modes' % len(STDSHOW_GFX)


# the tests of this module: name, test, categories (tests.py TAGS)
TESTS: list[tuple[str, TestFn, str]] = [
    ('tool.vbeshow.run', t_vbeshow, 'vbe tools card vram cleanroom clean'),
    ('tool.vbeshow.text_modes', t_vbeshow_text, 'vbe tools card cleanroom clean'),
    ('tool.vbeshow.text_refused', t_vbeshow_refused, 'vbe tools card cleanroom clean'),
    ('tool.vbeshow.tty_line', t_vbeshow_tty, 'vbe tools card vram cleanroom clean'),
    ('tool.vbeshow.picture', t_vbeshow_picture, 'vbe tools card cleanroom clean'),
    ('tool.vbeshow.list', t_vbeshow_list, 'vbe tools card vram cleanroom clean'),
    ('tool.vgashow.run', t_vgashow, 'mda vga tools card cleanroom clean'),
    ('tool.egashow.run', t_egashow, 'mda ega tools card cleanroom clean'),
    ('tool.cgashow.run', t_cgashow, 'cga tools card cleanroom clean'),
    ('tool.stdshow.charts', t_stdshow_charts, 'mda cga ega vga tools card cleanroom clean'),
    ('tool.stdshow.picture', t_stdshow_gfx, 'cga ega vga tools card cleanroom clean'),
]
