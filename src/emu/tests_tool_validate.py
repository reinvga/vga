"""tests_tool_validate.py - tool.validate: VALIDATE itself.

The tool, not the ROM: its options, its debug log, its fault handling (with faults put
into the model), the environment check, and parts of it built alone.

tests.py runs these tests (its header: every group, the options, how CI splits them).

Tests
  tool.validate.group_option
      VALIDATE /G: an unknown tag is a bad argument (exit code 1), tags are taken without
      case, after a colon, as a comma list and from several /G; each group left out is
      one SKIP line, and only the sections of the groups named run (the selections are
      of the quick groups post, bench and biosfn)
  tool.validate.dac_retry
      VALIDATE's DAC checks with one DAC access corrupted by the model (vgaemu dac_fault):
      AX=101Bh entry 39h read wrong once WARN 02, its write lost once WARN 04 (right after
      the call again), lost every time FAIL 0001 ("again same"); mode 13h entry 68h lost
      once WARN 04; no other line reports a DAC entry, /V has the D:DAC records; each case
      runs only the group of its line (/G biosfn, /G vgamodes)
  tool.validate.debug_log
      VALIDATE /V /G vesamodes,vesafn,bench: the ROM named (D:ENV VROMID=, CRC=), each result
      line whole in D:RES, D:TEST VESA with the mode, the planar D:PLN/D:PPG records, clean
      and with the card faults of 25 November 2026 (planar banks aliased, VRAM bit 15 of
      the upper dword), register dumps follow; on the console the same output and D:RES
      records (issue #106); and /V /S prints what /S does, with a well-formed VALIDATE.DBG and a
      D:TEST record for each result line, for those groups
  tool.validate.debug_log_vga
      the same of /V /S against /S for vgamodes,biosfn (a test of its own: the suite runs the two
      side by side)
  tool.validate.window_b_faults
      negative controls of VALIDATE's 'VBE window B, 4F05-4F07 in std modes' line, fixtures on
      the INT 10h entry: window B and 4F06h/4F07h in modes 03h and 13h accepted with nothing
      changed WARN 55, accepted with window A's bank (its mark in video memory) or CR13
      changed FAIL 00A2 (bank=02(01))
  tool.validate.vesa_text
      Negative controls of VALIDATE's AH=0Eh text test (dtext, issue #77; the run with the ROM intact is
      validate.vesafn): with AH=0Eh and AH=07h no-ops (Machine.noop, POST run fresh) every AH=0Eh line is
      FAIL 40h, nothing drawn although ModeAttributes D2 = 1 (issue #74), and every 'BIOS output' line
      (doone) FAIL 10h, the window not scrolled down; with the engine stuck from the 'Q' that wraps below the last row
      (a fixture on the INT 10h entry) the scroll does not happen and every line fails with bit 8.
  tool.validate.pass2_faults
      VALIDATE's pass 2 alone, each VGA and Mode X line exactly once, with 4F02h a no-op
      (every line names the refused call and fails with bit 80h), with 4F01h a no-op
      (every line says no VESA mode was offered, pass 2 makes no 4F02h call and no line
      fails with bit 80h), with 0111h reported without windowed access (D6, its lines
      fall back to 0101h) and with a refusal of the second mode set of the mode 13h DAC
      check (that line fails with bit 80h); these two fixtures share one run
  tool.validate.environment_check
      the environment check: with a resident INT 10h hook (a font loader as
      DISPLAY.SYS in run 765_013; also behind VGALOG; in S3TESTS) an error that names
      it, no test and exit code 2; with VGALOG alone 'Environment check OK'
"""
from __future__ import annotations
import os, re, subprocess, tempfile
from typing import Any

from unicorn.x86_const import UC_X86_REG_BX
from vgaemu import Machine
from testkit import (Ctx, ENV_ERROR, ENV_OK, GROUP_SKIP, RESULT_RE, TOOLS, TestFn, VALIDATE_GROUPS,
                     VLOG_GROUPS, bda, build_validate_cut, check, check_dbg, need_nasm, no_time, read_vgaref,
                     skips_counted, tagged, tty_text_lines, vbe_fixture, vlog_run)


# the section heading each group prints (validate.asm compat_run); post and core have none
GROUP_HEADS = {'vgamodes': '--- VGA BIOS modes vs IBM', 'biosfn': '--- VGA BIOS functions ---',
               'vesamodes': '--- VESA modes (every listed mode', 'vesafn': '--- VESA functions ---',
               'pass2': '--- Pass 2:'}


def t_validate_groups(c: Ctx) -> str:
    """VALIDATE /G: a bad tag is refused before any test, the tags are read without case, after a
    colon, as a comma list and from several /G, a group left out is one SKIP line, and only the
    sections of the groups named run. The selections use the quickest groups (post, bench,
    biosfn): what is tested is the parsing, and validate.<group> runs every group anyway."""
    com = c.tool('VALIDATE.COM')
    for arg in ('/S /G nosuch', '/S /G post,', '/S /G posts', '/S /G'):
        r = c.machine().run_com(com, arg, max_insn=50_000_000)
        out = r.stdout.decode('latin1')
        check(r.exit == ('exit', 1) and 'bad argument' in out and 'Passed:' not in out,
              'VALIDATE %s: not refused as a bad argument (%s): %r' % (arg, r.exit, out[:80]))
    for arg, want in (('/S /G:POST /g Bench', {'post', 'bench'}), ('/S /G biosfn,post', {'biosfn', 'post'})):
        r = c.machine().run_com(com, arg, max_insn=6_000_000_000)
        c.save('VALIDATE-G-%s' % '-'.join(sorted(want)).upper(), r)
        check(r.exit and r.exit[0] == 'exit', 'VALIDATE %s did not end: %s' % (arg, r.exit))
        out = r.stdout.decode('latin1')
        skips_counted(out, 'VALIDATE')
        tagged(out, 'VALIDATE')
        left = set(GROUP_SKIP.findall(out))
        check(left == set(VALIDATE_GROUPS) - want, 'VALIDATE %s: the groups left out are %s' % (arg, sorted(left)))
        for g, head in GROUP_HEADS.items():
            check((head in out) == (g in want), 'VALIDATE %s: section %r %s' % (arg, head, 'missing' if g in want else 'ran'))
        check(('ROM checksum' in out) == ('post' in want), 'VALIDATE %s: the ROM checksum line' % arg)
    return '4 bad tags refused, 2 selections'


def build_validate_vga(tmp: str) -> bytes:
    """VALIDATE with phase 1 and everything after the VGA BIOS
    functions cut out."""
    cuts = [("        call phase1\n", ""),
            ("        call setup\n        mov byte [pass],1\n", "        mov byte [pass],1\n"),
            ("        PS 13,10,'--- VESA BIOS ---',13,10\n",
             "        jmp emu_end\n        PS 13,10,'--- VESA BIOS ---',13,10\n"),
            ("        call cleanup\n", "        call cleanup\nemu_end:\n")]
    return build_validate_cut(tmp, 'valvga', cuts)


def build_validate_vbe(tmp: str) -> bytes:
    """VALIDATE with only the VBE function tests of vesa_more (4F00/4F08, 4F04 masks, invalid and
    undefined functions, 4F0A table, 4F10, 4F15), which need no banked or linear video memory."""
    cuts = [("        call phase1\n", ""),
            ("        call setup\n        mov byte [pass],1\n", "        mov byte [pass],1\n        call vesa_more\n        jmp emu_end\n"),
            ("        call cleanup\n", "        call cleanup\nemu_end:\n")]
    return build_validate_cut(tmp, 'valvbe', cuts)


def t_validate_dac_retry(c: Ctx) -> str:
    """VALIDATE's DAC checks confirm a mismatch before failing (dacconf): the model corrupts one DAC
    access (vgaemu dac_fault) and the line must give WARN 02 (a read wrong once), WARN 04 (a write lost
    once, right after the BIOS call again) or FAIL (lost every time). Cases: the AX=101Bh grey of
    entry 39h (25h: the IBM weighted grey of VGATEST's DAC.COL entry, (30R+59G+11B+50)/100; the fault
    turns red into 27h) and mode 13h entry 68h blue (1Ch, DAC.COL) in pass 1. Each case runs only the
    group of its line (/G biosfn, /G vgamodes), in the VALIDATE without phase 1 and setup
    (build_validate_vga): their DAC writes would take a fault that happens once."""
    with tempfile.TemporaryDirectory() as tmp:
        com = build_validate_vga(tmp)
    g = 'AX=101B grey summing vs IBM'
    cases = [  # fault, group, line, result, detail
        (dict(op='r', entry=0x39, comp=0, value=0x25, xor=2, count=1), 'biosfn', g, 'WARN 02',
         'DAC#39=27,25,25 exp 25,25,25 ok on 2nd read'),
        (dict(op='w', entry=0x39, comp=0, value=0x25, count=1), 'biosfn', g, 'WARN 04',
         'DAC#39=27,25,25 exp 25,25,25 ok after the call again'),
        (dict(op='w', entry=0x39, comp=0, value=0x25, count=None), 'biosfn', g, 'FAIL 0001',
         'DAC#39=27,25,25 exp 25,25,25 again same'),
        (dict(op='w', entry=0x68, comp=2, value=0x1C, count=1), 'vgamodes', 'Mode 13h ', 'WARN 04',
         'DAC#68=00,00,'),
    ]
    for i, (fault, group, name, res, det) in enumerate(cases):
        m = c.machine()
        m.dac_fault = dict(fault)
        r = m.run_com(com, '/V /G ' + group, max_insn=6_000_000_000)
        c.save('S3CDAC%d' % (i + 1), r)
        check(r.exit and r.exit[0] == 'exit', 'VALIDATE did not end: %s' % (r.exit,))
        tests = [l for _, l in tagged(r.stdout.decode('latin1'), 'VALIDATE')]
        hit = [l for l in tests if l.startswith(name)]
        check(hit, 'no line %r' % name)
        l = hit[0].rstrip()
        check(l.endswith('  ' + res) and det in l, '%s: %r, expected %s with %r' % (fault, l, res, det))
        others = [t.strip() for t in tests if t is not hit[0] and ('DAC#' in t)]
        check(not others, 'other lines report the fault: %s' % others)
        dl = check_dbg(r.files.get('VALIDATE.DBG'), 'VALIDATE.DBG')
        tries = [d for d in dl if d.startswith('D:DAC try=') and 'ok' not in d]
        check(tries, '%s: no D:DAC record of the mismatch' % fault)
    return '%d cases' % len(cases)


def t_validate_vlog(c: Ctx) -> str:
    """VALIDATE /V, the records that diagnose a card run (VLOG_GROUPS): the ROM (D:ENV VROMID=, CRC=),
    each result line whole in a D:RES record, the VESA tests named with their mode; the planar check's
    D:PLN and the planar pages' D:PPG records with a register dump in the mode, on a clean model and on
    one with the faults of the 25 November card runs (vlog_faults), that one also at 1 MB, where only
    the 104h planar check finds them. The same run with stdout on the console prints the same and logs
    the same D:RES records (issue #106: the console output is held outside the program's segment). And
    /V /S against /S for those groups (vlog_same_as_quiet); t_validate_vlog_vga has the VGA groups."""
    note = vlog_run(c, 'validate', VLOG_GROUPS)
    n = vlog_same_as_quiet(c, c.tool('VALIDATE.COM'), 'vesamodes,vesafn,bench')
    return '%s; /V prints what /S does (%d lines)' % (note, n)


def t_validate_vlog_vga(c: Ctx) -> str:
    """VALIDATE /V /S against /S for the VGA groups vgamodes,biosfn (vlog_same_as_quiet)."""
    return '/V prints what /S does (%d lines)' % vlog_same_as_quiet(c, c.tool('VALIDATE.COM'), 'vgamodes,biosfn')


def vlog_same_as_quiet(c: Ctx, com: bytes, groups: str) -> int:
    """VALIDATE /V /S /G groups prints what /S /G groups does, and its VALIDATE.DBG is well formed
    with a D:TEST record for each result line. Returns the result lines."""
    rv = c.machine().run_com(com, '/V /S /G ' + groups)
    rs = c.machine().run_com(com, '/S /G ' + groups)
    check(no_time(rv.stdout) == no_time(rs.stdout), 'VALIDATE /G %s: /V prints other text than /S' % groups)
    tests = tagged(rs.stdout.decode('latin1'), 'VALIDATE')
    dl = check_dbg(rv.files.get('VALIDATE.DBG'), 'VALIDATE.DBG (/G %s)' % groups)
    check(sum(1 for l in dl if l.startswith('D:TEST')) >= len(tests),
          'VALIDATE /V /G %s: fewer D:TEST records than result lines' % groups)
    return len(tests)


def build_validate_winb(tmp: str) -> bytes:
    """VALIDATE with only the 'VBE window B, 4F05-4F07 in std modes' test (vesa_winb)."""
    cuts = [("        call phase1\n", ""),
            ("        call setup\n        mov byte [pass],1\n", "        mov byte [pass],1\n        call vesa_winb\n        jmp emu_end\n"),
            ("        call cleanup\n", "        call cleanup\nemu_end:\n")]
    return build_validate_cut(tmp, 'valwinb', cuts)


def t_validate_winb(c: Ctx) -> str:
    """Negative controls of VALIDATE's 'VBE window B, 4F05-4F07 in std modes' line (the run with the ROM
    intact is validate.vesafn), two fixtures on the INT 10h entry:
    - accepted, nothing changed: 4F05h BL = 1 and 4F06h/4F07h in modes 03h and 13h return 004Fh at
      once: WARN 55 (1, 4, 10h, 40h);
    - accepted with a change: 4F05h BL = 1 runs as BL = 0 (it moves window A), 4F06h/4F07h in modes
      03h and 13h return 004Fh with CR13 changed: FAIL 00A2 (2, 20h, 80h), the line showing the bank
      window A shows (its mark in video memory, issue #253) moved from 1 to 2 as bank=02(01).
    A third run refuses 4F05h BL = 1 but flips CR6A bits 7-6, an S3 register VALIDATE does not read:
    the line passes (S3TESTS's line compares the bank bits 5-0 only, tool.s3tests.window_b_faults)."""
    with tempfile.TemporaryDirectory() as tmp:
        com = build_validate_winb(tmp)
    res = []
    for change, want in ((False, 'WARN 55'), (True, 'FAIL 00A2'), (None, 'PASS')):
        def fix(m: Machine, regs: dict[str, int]) -> dict[str, int] | None:
            if regs['ax'] == 0x4F05 and regs['bx'] & 0xFF == 1:
                if change is None:
                    m.r['crtc'][0x6A] = m.r['crtc'].get(0x6A, 0) ^ 0xC0
                    return {'ax': 0x014F}
                if not change:
                    return {'ax': 0x004F}
                m.mu.reg_write(UC_X86_REG_BX, regs['bx'] & 0xFF00)
                return None
            if change is None:
                return None
            if regs['ax'] in (0x4F06, 0x4F07) and bda(m, 0x49) in (0x03, 0x13):
                if change:
                    m.r['crtc'][0x13] = 0x99         # not the 28h of modes 03h and 13h (VGA offset)
                return {'ax': 0x004F}
            return None
        m = c.machine()
        vbe_fixture(m, fix)
        r = m.run_com(com, '')
        c.save('VALWINB-%s' % want.split()[0], r)
        check(r.exit and r.exit[0] == 'exit', 'VALIDATE did not end: %s' % (r.exit,))
        lines = [l.strip() for _, l in tagged(r.stdout.decode('latin1'), 'VALIDATE') if l.startswith('VBE window B')]
        check(len(lines) == 1 and lines[0].endswith('  ' + want), 'expected one line ending %s: %s' % (want, lines))
        check(('bank=02(01)' in lines[0]) == bool(change), 'bank=02(01) expected on the FAIL line only: %s' % lines)
        res.append(want)
    return ', '.join(res)


def t_validate_vesa_text(c: Ctx) -> str:
    """Negative controls of VALIDATE's AH=0Eh text test (dtext, issue #77; the run with the ROM intact is
    validate.vesafn): with AH=0Eh and AH=07h no-ops (Machine.noop, POST run fresh) every AH=0Eh line is
    FAIL 40h, nothing drawn although ModeAttributes D2 = 1 (issue #74), and every 'BIOS output' line
    (doone) FAIL 10h, the window not scrolled down; with the engine stuck from the 'Q' that wraps below the last row
    (a fixture on the INT 10h entry) the scroll does not happen and every line fails with bit 8."""
    with tempfile.TemporaryDirectory() as tmp:
        com = build_validate_vbe(tmp)
    old_noop = Machine.noop
    try:
        Machine.noop = [{'ah': 0x0E}, {'ah': 0x07}]
        Machine.noop_hits = 0
        m = Machine(c.rom, keys=[])
        m.post()
        r = m.run_com(com, '/S')
    finally:
        Machine.noop = old_noop
    c.save('VALDTX-NOOP', r)
    check(r.exit and r.exit[0] == 'exit', 'AH=0Eh no-op: VALIDATE did not end: %s' % (r.exit,))
    text = r.stdout.decode('latin1')
    warn = tty_text_lines([l for _, l in tagged(text, 'VALIDATE')], 'AH=0Eh no-op')
    bad = [l for l in warn.values() if not l.endswith('nothing drawn, D2 = 1  FAIL 0040')]
    check(bool(warn) and not bad, 'AH=0Eh no-op: lines not FAIL 0040 (%d lines):\n    ' % len(warn) + '\n    '.join(bad))
    out = tty_text_lines([l for _, l in tagged(text, 'VALIDATE')], 'AH=07h no-op', 'BIOS output')
    bad = [l for l in out.values() if not l.endswith('FAIL 0010')]
    check(len(out) == len(warn) and not bad, 'AH=07h no-op: BIOS output lines not FAIL 0010 (%d lines):\n    '
          % len(out) + '\n    '.join(bad))
    m = c.machine()
    def stick(mm: Machine, regs: dict[str, int]) -> None:
        if regs['ax'] == 0x0E51:
            mm.engine.stuck = True
    vbe_fixture(m, stick)
    r = m.run_com(com, '/S')
    c.save('VALDTX-STUCK', r)
    check(r.exit and r.exit[0] == 'exit', 'stuck engine: VALIDATE did not end: %s' % (r.exit,))
    fail = tty_text_lines([l for _, l in tagged(r.stdout.decode('latin1'), 'VALIDATE')], 'stuck engine')
    bad = [l for l in fail.values() if not re.search(r'  FAIL ([0-9A-F]+)$', l) or not int(l.split()[-1], 16) & 8]
    check(bool(fail) and not bad, 'stuck engine: lines without fail bit 8 (%d lines):\n    ' % len(fail) + '\n    '.join(bad))
    return '%d modes: FAIL 40h without AH=0Eh, FAIL 10h without AH=07h, FAIL 8 without the scroll' % len(warn)


def build_validate_pass2(tmp: str) -> bytes:
    """VALIDATE with only setup, pass 2 (every VGA mode and the Mode X family set right after a VESA
    mode) and cleanup."""
    cuts = [("        call phase1\n", ""),
            ("        mov byte [pass],1\n", "        jmp .emu_p2\n        mov byte [pass],1\n"),
            # a local label: a global one would take compat_run's later .clean as its own
            ("        mov byte [pass],2\n", ".emu_p2:\n        mov byte [pass],2\n")]
    return build_validate_cut(tmp, 'valpass2', cuts)


def pass2_labels() -> list[str]:
    """The labels of VALIDATE's pass-2 lines: the vgaref.inc modes in their order ('Mode 00h', ...)
    and the Mode X family of vtshared.inc (mxtab), without the 80x50 text line (no VESA mode)."""
    t = open(os.path.join(TOOLS, 'validate', 'vtshared.inc')).read()
    mx = re.findall(r"db '(Mode [XY] [^$']+)\$'", t)
    return ['Mode %02Xh' % e[0] for e in read_vgaref()[0]] + mx


def pass2_lines(text: str, what: str) -> dict[str, str]:
    """The pass-2 result lines of a VALIDATE transcript, {label: [lines]}, checked: every label of
    pass2_labels() exactly once (a repeated line must not stand in for a missing one)."""
    p2 = text.split('--- Pass 2:', 1)
    check(len(p2) == 2, '%s: no pass 2 section' % what)
    body = p2[1].split('--- Final state', 1)[0]
    got: dict[str, list[str]] = {}
    for l in body.split('\r\n'):
        mm = re.match(r'(?:MDA|CGA|EGA|VGA)  (Mode \S+h|Mode [XY] \d+x\d+(?: unchained)?) after ', l)
        if mm:
            got.setdefault(mm.group(1), []).append(l.rstrip())
    labels = pass2_labels()
    wrong = ['%s x%d' % (n, len(got.get(n, []))) for n in labels if len(got.get(n, [])) != 1]
    extra = sorted(set(got) - set(labels))
    check(not wrong and not extra, '%s: pass-2 lines not there exactly once: %s; unknown %s'
          % (what, wrong, extra))
    return {n: got[n][0] for n in labels}


def bit80(l: str) -> bool:
    mm = re.search(r'  FAIL ([0-9A-F]+)$', l)
    return bool(mm and int(mm.group(1), 16) & 0x80)


def t_validate_pass2(c: Ctx) -> str:
    """VALIDATE's pass 2 sets a VESA mode before each VGA mode only when 4F01h reports it supported,
    and checks what 4F02h returns (VBE 2.0 functions 01h and 02h, status 004Fh). Every case needs
    each pass-2 mode line exactly once (pass2_lines). Two negative controls, each with one VBE
    function a no-op (Machine.noop, POST run fresh):
    - 4F02h a no-op (AX comes back 4F02h): every pass-2 mode line names the refused call
      ('4F02h AX=4F02') and fails with bit 80h;
    - 4F01h a no-op (no mode reported supported): every line says 'after no VESA mode (... not
      offered)', no line has fail bit 80h, and pass 2 makes no 4F02h call (counted at the INT 10h entry
      while the pass-2 section is the output's last).
    Two fixtures on the INT 10h entry:
    - 4F01h for 0111h reports D0 and D6 set, D7 clear (no windowed access, no linear frame buffer,
      VBE 2.0 Function 01h): neither 0111h nor 4111h is offered, so their lines fall back to 0101h;
    - 4F02h refuses its second call on the mode 13h line, and the DAC loses every write of mode 13h's
      entry 68h blue (dac_fault), so the mode 13h DAC check sets the modes again: the mode 13h line
      fails with bit 80h (and 20h, the DAC), the others not.
    The two fixtures share one run, as they touch other lines (0111h/4111h and mode 13h): no line
    but mode 13h may fail with bit 80h. The run with both functions intact is the validate test
    (every line names the mode it set)."""
    with tempfile.TemporaryDirectory() as tmp:
        com = build_validate_pass2(tmp)
    old_noop = Machine.noop
    res = []
    for ax, what in ((0x4F02, 'refused'), (0x4F01, 'none offered')):
        Machine.noop = [{'ax': ax}]
        Machine.noop_hits = 0
        n4f02 = [0]
        def count(m: Machine, regs: dict[str, int]) -> None:             # the 4F02h calls of pass 2 (setup and cleanup zero VRAM with 0101h)
            if regs['ax'] == 0x4F02 and b'--- Pass 2:' in m.com.stdout and b'--- Final state' not in m.com.stdout:
                n4f02[0] += 1
        try:
            m = Machine(c.rom, keys=[])     # POST runs here: the no-op hook is installed by post()
            m.post()
            vbe_fixture(m, count)
            r = m.run_com(com, '/S', max_insn=3_000_000_000)
        finally:
            Machine.noop = old_noop
        c.save('VALPASS2-%04X' % ax, r)
        check(r.exit and r.exit[0] == 'exit', '%04X no-op: VALIDATE did not end: %s' % (ax, r.exit))
        text = r.stdout.decode('latin1')
        skips_counted(text, 'VALIDATE')
        tagged(text, 'VALIDATE')            # the summary agrees with the result lines
        lines = pass2_lines(text, '%04X no-op' % ax)
        check(Machine.noop_hits > 0, '%04X no-op: never hit' % ax)
        if ax == 0x4F02:
            bad = [l.strip() for l in lines.values() if '4F02h AX=4F02' not in l or not bit80(l)]
            check(not bad, '4F02h refused, lines without the refusal and fail bit 80h:\n    ' + '\n    '.join(bad[:8]))
        else:
            bad = [l.strip() for l in lines.values() if not re.search(r' after no VESA mode \([0-9A-F]{4} not offered\)', l)
                   or '4F02h AX=' in l or bit80(l)]
            check(not bad, '4F01h a no-op, lines that set or check a VESA mode:\n    ' + '\n    '.join(bad[:8]))
            check(n4f02[0] == 0, '4F01h a no-op: %d 4F02h calls made' % n4f02[0])
        res.append('%s: %d lines' % (what, len(lines)))
    # one run for both fixtures, as they touch other lines: D6, 0111h reported without windowed
    # access and without a linear frame buffer; and a refusal of the mode 13h DAC check's second
    # mode set
    n = [0]
    def fixtures(m: Machine, regs: dict[str, int]) -> dict[str, int] | None:
        if regs['ax'] == 0x4F01 and regs['cx'] & 0x1FF == 0x111:
            a = regs['es'] * 16 + regs['di']
            m.mu.mem_write(a, bytes([0x41, 0x00]) + bytes(254))
            return {'ax': 0x004F}
        # the 4F02h calls of the mode 13h line, whichever mode pvset chose
        if regs['ax'] == 0x4F02 and m.com.stdout.rsplit(b'\r\n', 1)[-1].startswith(b'VGA  Mode 13h after '):
            n[0] += 1
            if n[0] == 2:
                return {'ax': 0x014F}
        return None
    m = c.machine(keys=[])
    m.dac_fault = dict(op='w', entry=0x68, comp=2, value=0x1C, count=None)  # lost every time: the check retries
    vbe_fixture(m, fixtures)
    r = m.run_com(com, '/S', max_insn=3_000_000_000)
    c.save('VALPASS2-FIX', r)
    check(r.exit and r.exit[0] == 'exit', 'D6 and retry fixtures: VALIDATE did not end: %s' % (r.exit,))
    text = r.stdout.decode('latin1')
    tagged(text, 'VALIDATE')
    lines = pass2_lines(text, 'D6 and retry fixtures')
    hit = [l.strip() for l in lines.values() if re.search(r' after (0111|4111)\b', l)]
    check(not hit, 'D6 fixture: a line sets 0111h, which has no windowed access:\n    ' + '\n    '.join(hit))
    fb = [l for l in lines.values() if re.search(r' after 0101 \([04]111 not offered\)', l)]
    check(len(fb) == 2, 'D6 fixture: not two lines that fall back from 0111h/4111h to 0101h: %s' % fb)
    res.append('D6: %d fallbacks' % len(fb))
    check(n[0] >= 2, 'retry fixture: 4F02h called %d times on the mode 13h line, the DAC check did not set it again' % n[0])
    l13 = lines['Mode 13h']
    check(bit80(l13) and l13.count('4F02h AX=014F') == 1,
          'retry fixture: the mode 13h line does not report the refusal once: %r' % l13)
    bad = [l.strip() for k, l in lines.items() if k != 'Mode 13h' and bit80(l)]
    check(not bad, 'D6 and retry fixtures: other lines than mode 13h with fail bit 80h:\n    ' + '\n    '.join(bad))
    res.append('retry: refused once')
    return ', '.join(res)


# A resident INT 10h handler as DOS code page switching makes one (DISPLAY.SYS with MODE CON CP
# SELECT, run 765_013): after every text mode set it loads a font through AH=11h, here the BIOS's
# own 8x16 font (AX=1130h BH=06h, then AX=1100h)
FONT_TSR = """bits 16
org 0x100
        cli
        xor ax,ax
        mov es,ax
        mov eax,[es:0x40]
        mov [old10],eax
        mov word [es:0x40],hook10
        mov [es:0x42],cs
        sti
        mov dx,(theend-$$+0x100+15)/16
        mov ax,0x3100
        int 0x21
hook10: or ah,ah
        jz .set
        jmp far [cs:old10]
.set:   pushf
        call far [cs:old10]
        pusha
        push es
        and al,0x7F
        cmp al,3
        jbe .load
        cmp al,7
        jne .r
.load:  mov ax,0x1130
        mov bh,6
        int 0x10
        mov ax,0x1100
        mov bx,0x1000
        mov cx,0x100
        xor dx,dx
        int 0x10
.r:     pop es
        popa
        iret
old10   dd 0
theend:
"""


def env_failed(out: str, exit_: Any, what: str, seg: str, behind: bool) -> None:
    """The environment check failed: the error names the handler at segment seg (behind VGALOG when
    behind), no test ran (no result line, no summary) and the exit code is 2."""
    e = ENV_ERROR.search(out)
    check(e is not None, '%s: no environment check error' % what)
    assert e is not None
    check(e.group(1) == seg and bool(e.group(2)) == behind,
          '%s: the error names %s%s (%s%s expected)' % (what, e.group(1), ' behind VGALOG' if e.group(2) else '',
                                                        seg, ' behind VGALOG' if behind else ''))
    check('No test was run.' in out and 'Passed:' not in out and not re.search(RESULT_RE, out, re.M),
          '%s: tests ran after the error' % what)
    check(exit_ == ('exit', 2), '%s: exit %s, 2 expected' % (what, exit_))


def t_validate_resident_font(c: Ctx) -> str:
    """The environment check (envchk, src/tools/common/toolbox.inc): INT 10h must lead to the video
    BIOS with no resident program in between but VGALOG, else an error that names the handler, no
    test and exit code 2. Cases, each in a fresh machine:
    - FONT_TSR resident (a font load after every text mode set, as DISPLAY.SYS in run 765_013),
      VALIDATE /G biosfn: the error names 2000h, also on stderr;
    - VGALOG /M resident (as RUNTESTS loads it), VALIDATE /G post: 'Environment check OK', the tests run;
    - FONT_TSR at 1000h, then VGALOG /M: the error names 1000h, behind VGALOG;
    - FONT_TSR resident, S3TESTS /G post: the same error.
    Without a resident program every tool run says 'Environment check OK' (validate_group_run)."""
    nasm = need_nasm()
    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, 'fonttsr.asm')
        open(src, 'w').write(FONT_TSR)
        out = os.path.join(tmp, 'FONTTSR.COM')
        subprocess.run([nasm, '-f', 'bin', '-o', out, src], check=True)
        tsr = open(out, 'rb').read()
    vgalog = c.tool('VGALOG.COM')

    def resident(m: Machine, com: bytes, seg: int, tail: str = '') -> None:
        r = m.run_com(com, tail, seg=seg)
        check(r.exit is not None and r.exit[0] == 'tsr', 'not resident at %04Xh: %s' % (seg, r.exit))
        m.com = None
    m = c.machine()
    resident(m, tsr, 0x2000)
    r = m.run_com(c.tool('VALIDATE.COM'), '/S /G biosfn', seg=0x4000, max_insn=6_000_000_000)
    c.save('VALIDATE-ENV-FONT', r)
    env_failed(r.stdout.decode('latin1'), r.exit, 'VALIDATE, font loader', '2000', False)
    check(b'ERROR: INT 10h is hooked by a program resident in DOS' in r.stderr, 'VALIDATE: no error on stderr')
    m = c.machine()
    resident(m, vgalog, 0x2000, '/M')
    r = m.run_com(c.tool('VALIDATE.COM'), '/S /G post', seg=0x4000, max_insn=6_000_000_000)
    c.save('VALIDATE-ENV-VGALOG', r)
    out = r.stdout.decode('latin1')
    check(ENV_OK in out and 'Passed:' in out and r.exit == ('exit', 0),
          'VALIDATE under VGALOG: %s, exit %s' % ('no ' + ENV_OK if ENV_OK not in out else 'no summary', r.exit))
    m = c.machine()
    resident(m, tsr, 0x1000)
    resident(m, vgalog, 0x2000, '/M')
    r = m.run_com(c.tool('VALIDATE.COM'), '/S /G post', seg=0x4000, max_insn=6_000_000_000)
    c.save('VALIDATE-ENV-BEHIND', r)
    env_failed(r.stdout.decode('latin1'), r.exit, 'VALIDATE, font loader behind VGALOG', '1000', True)
    m = c.machine()
    resident(m, tsr, 0x2000)
    r = m.run_com(c.tool('S3TESTS.COM'), '/S /G post', seg=0x4000, max_insn=6_000_000_000)
    c.save('S3TESTS-ENV-FONT', r)
    env_failed(r.stdout.decode('latin1'), r.exit, 'S3TESTS, font loader', '2000', False)
    return '4 cases: a resident hook, VGALOG alone (OK), a hook behind VGALOG, S3TESTS'


# the tests of this module: name, test, categories (tests.py TAGS)
TESTS: list[tuple[str, TestFn, str]] = [
    ('tool.validate.group_option', t_validate_groups, 'rom vga tools card cleanroom clean'),
    ('tool.validate.dac_retry', t_validate_dac_retry, 'vga card cleanroom clean'),
    ('tool.validate.debug_log', t_validate_vlog, 'vbe tools card vram cleanroom clean'),
    ('tool.validate.debug_log_vga', t_validate_vlog_vga, 'vga tools card cleanroom clean'),
    ('tool.validate.window_b_faults', t_validate_winb, 'vbe card cleanroom clean'),
    ('tool.validate.vesa_text', t_validate_vesa_text, 'vbe card vram cleanroom clean'),
    ('tool.validate.pass2_faults', t_validate_pass2, 'vga vbe card cleanroom clean'),
    ('tool.validate.environment_check', t_validate_resident_font, 'ega tools card cleanroom clean'),
]
