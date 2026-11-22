#!/usr/bin/env python3
"""Write src/rom/vgaparm.inc, the video parameter table, from VALIDATE's vgaref.inc.

    python3 src/rom/vgaparm.py [--vgaref ../tools/src/tools/validate/vgaref.inc] [-o src/rom/vgaparm.inc]
    python3 src/rom/vgaparm.py --dac256 src/rom/dac256.inc   (the mode 13h palette only)
    python3 src/rom/vgaparm.py --entries200   (entries 00h-03h only, in the existing vgaparm.inc)

vgaref.inc (reinvga/tools) holds IBM's register values and state blocks of the standard VGA modes,
from VGATEST's published tables (PC Tech Journal, November 1988; CRTC.COL, GENERAL.COL, DSTATE.COL
and the .MON variants of the allowlisted VGATEST2.ZIP), cross-checked against the IBM parameter table
as Ferraro Table 11.2 prints it. This script rearranges those values into the 29 entries of the VGA
parameter table (bios-rules TAB-13 to TAB-15); it adds no value of its own, except entry 07h (mode
07h at 350 lines, which vgaref.inc does not carry): mono07_350 puts it together from two of its
entries (see there). Any other entry vgaref.inc has no values for is written as 64 zero bytes and
named so in its comment.

--entries200 writes entries 00h-03h (modes 00h-03h at 200 lines, TAB-14) into the existing
vgaparm.inc and leaves its other lines as they are; it needs only sources in this repository.
Their registers are the 200-line columns of Ferraro Table 9.6 (the cleared extract,
cleanroom/primary-extracts/ferraro-table-9-6-control-register-initial-values.md): MISC, SR01-04,
CR00-18, AR00-13 and GR00-08 as printed. Bytes 00h-04h: the columns, rows and page length of the
same mode at 400 lines from vgaref.inc's state block (a scan line choice changes neither the text
geometry nor the buffer, MODE-3), and the character height from Table 9.6's CR09 (bits 4-0 + 1:
8, the 8x8 cell of MODE-3). Whether these are the values IBM's table holds is open
(return/dirty-side-questions.md Q-2026-11-22-4).

Entry (TAB-13), 64 bytes: 00h columns, 01h rows - 1, 02h character height, 03h-04h page length,
05h-08h SR01-04, 09h MISC, 0Ah-22h CR00-18, 23h-36h AR00-13, 37h-3Fh GR00-08.
"""
import argparse
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
FERRARO = os.path.join(HERE, '../../cleanroom-facts/s3/cleanroom/primary-extracts/'
                       'ferraro-table-8-14-color-register-defaults.md')
FERRARO_9_6 = os.path.join(HERE, '../../cleanroom-facts/s3/cleanroom/primary-extracts/'
                           'ferraro-table-9-6-control-register-initial-values.md')
VGAREF = os.path.join(HERE, '../tools/validate/vgaref.inc')    # this repository's copy

# TAB-14/TAB-15: parameter table entry -> (mode, 350-line variant) in vgaref.inc, or None
ENTRIES = {
    0x00: None, 0x01: None, 0x02: None, 0x03: None,      # modes 00h-03h at 200 lines: entry_200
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


def table_9_6() -> dict[str, dict[int, dict[int, int]]]:
    """Ferraro Table 9.6 from the extract: {group: {mode: {index: value}}}, the groups 'general',
    'sequence', 'crtc', 'graphics' and 'attribute' (the extract's headings)."""
    groups = {'General': 'general', 'Sequence': 'sequence', 'CRTC': 'crtc',
              'Graphics': 'graphics', 'Attribute': 'attribute'}
    out, group, modes = {}, None, None
    for line in open(FERRARO_9_6):
        if line.startswith('### '):
            group = groups[line[4:].split()[0]]
            out[group] = {}
            continue
        if group is None or not line.startswith('| '):
            continue
        cells = [c.strip() for c in line.strip().strip('|').split('|')]
        if cells[0] == 'Index':
            modes = [int(c, 16) for c in cells[1:]]
        elif cells[0] != '---':
            for m, v in zip(modes, cells[1:]):
                out[group].setdefault(m, {})[int(cells[0], 16)] = int(v, 16)
    assert all(len(out[g][0x03]) == n for g, n in
               (('general', 4), ('sequence', 5), ('crtc', 25), ('graphics', 9), ('attribute', 21)))
    return out


def entry_200(mode: int, t96: dict, ref: dict) -> list[int]:
    """The 64-byte entry (TAB-13) of text mode 00h-03h at 200 lines: registers from Table 9.6, bytes
    00h, 01h, 03h and 04h from the mode's 400-line state block in vgaref.inc, 02h from CR09."""
    e400 = entry(*ref[(mode, False)])
    sr = t96['sequence'][mode]
    cr = t96['crtc'][mode]
    ar = t96['attribute'][mode]
    gr = t96['graphics'][mode]
    height = (cr[0x09] & 0x1F) + 1
    assert height == 8, height                           # MODE-3: 8x8 cells at 200 lines
    e = e400[:2] + [height] + e400[3:5] + [sr[i] for i in range(1, 5)] + [t96['general'][mode][0]]
    e += [cr[i] for i in range(0x19)] + [ar[i] for i in range(0x14)] + [gr[i] for i in range(9)]
    assert len(e) == 64
    return e


def write_entries_200(vgaref: str, path: str) -> None:
    """Entries 00h-03h of the existing vgaparm.inc from entry_200; the other lines stay."""
    ref, t96 = parse(vgaref), table_9_6()
    lines = open(path).read().splitlines()
    for n in range(4):
        e = entry_200(n, t96, ref)
        new = ['        ; %02Xh: mode %02Xh at 200 lines, Ferraro Table 9.6 (vgaparm.py entry_200)' % (n, n)]
        new += ['        db ' + ','.join('0x%02X' % b for b in e[k:k + 16]) for k in range(0, 64, 16)]
        i = next(k for k, s in enumerate(lines) if re.match(r'\s*(times 64 db 0\s*)?; %02Xh: ' % n, s))
        if lines[i].lstrip().startswith('times'):
            lines[i:i + 1] = new
        else:
            lines[i:i + 5] = new
    open(path, 'w').write('\n'.join(lines) + '\n')
    print('vgaparm.py: %s, entries 00h-03h at 200 lines' % path)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--vgaref', default=os.path.join(HERE, '../../../tools/src/tools/validate/vgaref.inc'))
    ap.add_argument('-o', default=os.path.join(HERE, 'vgaparm.inc'))
    ap.add_argument('--dac256', metavar='FILE',
                    help='write only the 256-colour default palette (dac_col_tab) to FILE, src/rom/dac256.inc')
    ap.add_argument('--entries200', action='store_true',
                    help='write only entries 00h-03h (200 lines) into the existing -o file, from this '
                         'repository\'s vgaref.inc and the Ferraro Table 9.6 extract')
    a = ap.parse_args()
    if a.entries200:
        write_entries_200(VGAREF, a.o)
        return
    if a.dac256:
        write_dac256(a.vgaref, a.dac256)
        return
    ref, t96 = parse(a.vgaref), table_9_6()
    out = ['; The video parameter table (bios-rules TAB-13 to TAB-15): 29 entries of 64 bytes.',
           '; Written by src/rom/vgaparm.py from reinvga/tools src/tools/validate/vgaref.inc: IBM\'s',
           '; register values and state blocks from VGATEST\'s published tables (PC Tech Journal, November',
           '; 1988), cross-checked against IBM\'s parameter table as Ferraro Table 11.2 prints it.',
           '; Entry 07h (mode 07h at 350 lines) is put together from entries 19h and 16h (mono07_350).',
           '; Entries 00h-03h (200 lines) are Ferraro Table 9.6\'s registers (entry_200, --entries200).',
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
        if n < 4:
            e = entry_200(n, t96, ref)
            out.append('        ; %02Xh: mode %02Xh at 200 lines, Ferraro Table 9.6 (vgaparm.py entry_200)' % (n, n))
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
