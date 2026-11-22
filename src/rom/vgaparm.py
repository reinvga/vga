#!/usr/bin/env python3
"""Write src/rom/vgaparm.inc, the video parameter table, from VALIDATE's vgaref.inc.

    python3 src/rom/vgaparm.py [--vgaref ../tools/src/tools/validate/vgaref.inc] [-o src/rom/vgaparm.inc]
    python3 src/rom/vgaparm.py --dac256 src/rom/dac256.inc   (the mode 13h palette only)

vgaref.inc (reinvga/tools) holds IBM's register values and state blocks of the standard VGA modes,
from VGATEST's published tables (PC Tech Journal, November 1988; CRTC.COL, GENERAL.COL, DSTATE.COL
and the .MON variants of the allowlisted VGATEST2.ZIP), cross-checked against the IBM parameter table
as Ferraro Table 11.2 prints it. This script rearranges those values into the 29 entries of the VGA
parameter table (bios-rules TAB-13 to TAB-15); it adds no value of its own, except entry 07h (mode
07h at 350 lines, which vgaref.inc does not carry): mono07_350 puts it together from two of its
entries (see there). Any other entry vgaref.inc has no values for is written as 64 zero bytes and
named so in its comment.

Entry (TAB-13), 64 bytes: 00h columns, 01h rows - 1, 02h character height, 03h-04h page length,
05h-08h SR01-04, 09h MISC, 0Ah-22h CR00-18, 23h-36h AR00-13, 37h-3Fh GR00-08.
"""
import argparse
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
FERRARO = os.path.join(HERE, '../../cleanroom-facts/s3/cleanroom/primary-extracts/'
                       'ferraro-table-8-14-color-register-defaults.md')

# TAB-14/TAB-15: parameter table entry -> (mode, 350-line variant) in vgaref.inc, or None
ENTRIES = {
    0x00: None, 0x01: None, 0x02: None, 0x03: None,      # modes 00h-03h at 200 lines
    0x04: (0x04, False), 0x05: (0x05, False), 0x06: (0x06, False),
    0x07: None,                                          # mode 07h at 350 lines: mono07_350
    0x08: None, 0x09: None, 0x0A: None, 0x0B: None, 0x0C: None,   # not VGA modes (MODE-1)
    0x0D: (0x0D, False), 0x0E: (0x0E, False),
    0x0F: None, 0x10: None,                              # modes 0Fh, 10h with 64 KB
    0x11: (0x0F, False), 0x12: (0x10, False),            # modes 0Fh, 10h with more than 64 KB
    0x13: (0x00, True), 0x14: (0x01, True), 0x15: (0x02, True), 0x16: (0x03, True),
    0x17: (0x01, False), 0x18: (0x03, False),            # 00h/01h, 02h/03h at 400 lines
    0x19: (0x07, False),
    0x1A: (0x11, False), 0x1B: (0x12, False), 0x1C: (0x13, False),
}
WHY = {
    0x00: 'mode 00h at 200 lines', 0x01: 'mode 01h at 200 lines', 0x02: 'mode 02h at 200 lines',
    0x03: 'mode 03h at 200 lines', 0x07: 'mode 07h at 350 lines', 0x0F: 'mode 0Fh with 64 KB',
    0x10: 'mode 10h with 64 KB',
}


def parse(path: str) -> dict[tuple[int, bool], tuple[list[int], list[int]]]:
    """vgaref.inc entries: {(mode, 350 lines): (62 register values, 47 state block bytes)}."""
    lines = open(path).read().splitlines()
    out = {}
    for i, line in enumerate(lines):
        m = re.match(r'\s*db 0x([0-9a-f]+),(0x[0-9a-f]+|\d+),(\d+) ; mode, memtype', line)
        if not m:
            continue
        mode, memtype = int(m.group(1), 16), int(m.group(2), 0)
        regs = [int(x, 16) for x in re.findall(r'0x([0-9a-f]+)', lines[i + 2])]
        state = [int(x, 16) for x in re.findall(r'0x([0-9a-f]+)', lines[i + 3])]
        assert len(regs) == 62 and len(state) == 47, (mode, len(regs), len(state))
        out[(mode, bool(memtype & 0x80))] = (regs, state)
    return out


def dac_mono(path: str) -> list[int]:
    """The first 64 entries (192 bytes) of vgaref.inc's dac_mon table."""
    t = open(path).read()
    i = t.index('dac_mon:')
    vals = [int(x, 16) for x in re.findall(r'0x([0-9a-f]+)', t[i:])][:64 * 3]
    assert len(vals) == 192 and all(v < 64 for v in vals)
    return vals


def dac_col(path: str) -> list[int]:
    """The 256 entries (768 bytes) of vgaref.inc's dac_col table, IBM's 256-colour default palette
    of mode 13h, checked entry for entry against Ferraro Table 8.14 as the cleared extract carries
    it (B00-10: the two public sources are identical)."""
    t = open(path).read()
    i = t.index('dac_col:')
    vals = [int(x, 16) for x in re.findall(r'0x([0-9a-f]+)', t[i:])][:256 * 3]
    assert len(vals) == 768 and all(v < 64 for v in vals)
    ferraro = []
    for line in open(FERRARO):
        cells = [c.strip() for c in line.strip().strip('|').split('|')] if line.startswith('| ') else []
        for k in range(0, len(cells) - 1, 2):
            if cells[k].isdigit():
                assert int(cells[k]) == len(ferraro) // 3, (cells[k], len(ferraro))
                ferraro += [int(v) for v in cells[k + 1].split()]
    assert ferraro == vals, 'vgaref.inc dac_col and Ferraro Table 8.14 differ'
    return vals


def write_dac256(vgaref: str, path: str) -> None:
    """src/rom/dac256.inc: dac_col_tab, the 256-colour default palette of mode 13h (dac_col)."""
    col = dac_col(vgaref)
    out = ['; The 256-colour default DAC palette of mode 13h (B00-10), entries 00h-FFh, red, green, blue',
           '; (6 bits): VGATEST DAC.COL as reinvga/tools vgaref.inc carries it (dac_col), checked entry for',
           '; entry against Ferraro Table 8.14 (cleanroom/primary-extracts). 16 CGA colours, 16 greys, then',
           '; nine hue rings. Written by src/rom/vgaparm.py --dac256; do not edit.',
           'dac_col_tab:']
    for k in range(0, 256 * 3, 12):
        out.append('        db ' + ','.join('0x%02X' % b for b in col[k:k + 12]))
    open(path, 'w').write('\n'.join(out) + '\n')
    print('vgaparm.py: %s, 256 entries' % path)


def entry(regs: list[int], state: list[int]) -> list[int]:
    """The 64-byte entry (TAB-13) from the register values and the AH=1Bh state block (offset 04h on)."""
    cols = state[0x05 - 4] | state[0x06 - 4] << 8
    page = state[0x07 - 4] | state[0x08 - 4] << 8
    rows = state[0x22 - 4]
    height = state[0x23 - 4] | state[0x24 - 4] << 8
    misc, sr, cr, ar, gr = regs[0], regs[2:7], regs[7:32], regs[32:53], regs[53:62]
    e = [cols, rows - 1, height, page & 0xFF, page >> 8] + sr[1:5] + [misc] + cr + ar[:20] + gr
    assert len(e) == 64
    return e


def mono07_350(m07: list[int], m03: list[int]) -> list[int]:
    """Entry 07h, mode 07h at 350 lines, from entry 19h (07h at 400 lines) and entry 16h (03h at 350
    lines). Both are 80 columns of 720 dots at the 28 MHz clock with the same horizontal timing
    (CR00-05), and a 350-line mode differs from the 400-line one in its vertical timing and cell
    height only (MODE-3: 9x14 cells, 720x350; MODE-12: 07h stays 9 dots wide at 350 lines). So
    entry 19h is taken with, from entry 16h: the character height (02h), the sync polarities of
    MISC (bits 7-6: 350 lines), and CR06, CR07, CR09-0B, CR10-12, CR15 and CR16; and CR14, the
    underline line, on the last line of the 14-line cell (0Dh), as entry 19h has it on the last
    line of its 16-line cell (0Fh). SR01 (9 dots), the attribute and graphics registers and the
    page length stay those of entry 19h."""
    e = list(m07)
    e[0x02] = m03[0x02]                                  # character height 14
    e[0x09] = m03[0x09] & 0xC0 | m07[0x09] & 0x3F        # MISC: 350-line sync polarities
    for cr in (0x06, 0x07, 0x09, 0x0A, 0x0B, 0x10, 0x11, 0x12, 0x15, 0x16):
        e[0x0A + cr] = m03[0x0A + cr]
    assert m07[0x0A + 0x14] == m07[0x02] - 1             # 19h: underline on the cell's last line
    e[0x0A + 0x14] = e[0x02] - 1
    assert e[0x0A:0x0A + 6] == m03[0x0A:0x0A + 6]        # the same horizontal timing
    return e


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--vgaref', default=os.path.join(HERE, '../../../tools/src/tools/validate/vgaref.inc'))
    ap.add_argument('-o', default=os.path.join(HERE, 'vgaparm.inc'))
    ap.add_argument('--dac256', metavar='FILE',
                    help='write only the 256-colour default palette (dac_col_tab) to FILE, src/rom/dac256.inc')
    a = ap.parse_args()
    if a.dac256:
        write_dac256(a.vgaref, a.dac256)
        return
    ref = parse(a.vgaref)
    out = ['; The video parameter table (bios-rules TAB-13 to TAB-15): 29 entries of 64 bytes.',
           '; Written by src/rom/vgaparm.py from reinvga/tools src/tools/validate/vgaref.inc: IBM\'s',
           '; register values and state blocks from VGATEST\'s published tables (PC Tech Journal, November',
           '; 1988), cross-checked against IBM\'s parameter table as Ferraro Table 11.2 prints it.',
           '; Entry 07h (mode 07h at 350 lines) is put together from entries 19h and 16h (mono07_350).',
           '; Do not edit: change vgaref.inc or the script and run it again.',
           '; Entry: 00h columns, 01h rows - 1, 02h character height, 03h-04h page length, 05h-08h SR01-04,',
           '; 09h MISC, 0Ah-22h CR00-18, 23h-36h AR00-13, 37h-3Fh GR00-08.',
           'vgaparm:']
    for n in range(0x1D):
        src = ENTRIES[n]
        if n == 0x07:
            e = mono07_350(entry(*ref[(0x07, False)]), entry(*ref[(0x03, True)]))
            out.append('        ; 07h: mode 07h at 350 lines, from entries 19h and 16h (vgaparm.py mono07_350)')
            for k in range(0, 64, 16):
                out.append('        db ' + ','.join('0x%02X' % b for b in e[k:k + 16]))
            continue
        if src is None:
            label = WHY.get(n, 'unused on a VGA')
            out.append('        times 64 db 0           ; %02Xh: %s, no values in vgaref.inc' % (n, label))
            continue
        e = entry(*ref[src])
        out.append('        ; %02Xh: mode %02Xh%s' % (n, src[0], ' at 350 lines' if src[1] else ''))
        for k in range(0, 64, 16):
            out.append('        db ' + ','.join('0x%02X' % b for b in e[k:k + 16]))
    mono = dac_mono(a.vgaref)
    out += ['', '; The monochrome default DAC palette, entries 00h-3Fh (RGB, 6 bits): VGATEST DAC.MON',
            '; (allowlisted VGATEST2.ZIP), as vgaref.inc carries it (dac_mon), a grey ramp.',
            'dac_mono_tab:']
    for k in range(0, 64 * 3, 12):
        out.append('        db ' + ','.join('0x%02X' % b for b in mono[k:k + 12]))
    open(a.o, 'w').write('\n'.join(out) + '\n')
    m3 = entry(*ref[(0x03, False)])
    assert m3[:5] == [80, 24, 16, 0x00, 0x10], m3[:5]          # mode 03h: 80x25, 9x16, 1000h
    print('vgaparm.py: %s, %d entries' % (a.o, 0x1D))


if __name__ == '__main__':
    main()
