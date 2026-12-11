"""tests_ref.py - ref: third-party test programs.

IBM's VGATEST, run on the ROM in the emulator.

tests.py runs these tests (its header: every group, the options, how CI splits them).

Tests
  ref.vgatest
      VGATEST.EXE from standards/VGATEST2.ZIP (allowlisted public material, in
      the repository; SKIP without it) runs with its IBM
      reference tables (.COL/.MON)
      on the disk and a colour display attached: all 18 tests with -f, error file OUT.TXT.
      One check per test (ref.vgatest.01-18): only test 13 may have error lines, the model's
      (3C2h read bits, ISR1/retrace timing; the model delivers no INT 8); the summary
      line counts the tests with errors. No-op controls for AH=00h/06h/09h must fail
      tests 1/5/6, so the suite drives the mode set, the scroll and the char write/read-back
      that bios-rules B00-5, B06-8 and B09-6 cite
"""
from __future__ import annotations
import os, re, zipfile

from vgaemu import Machine
from testkit import Ctx, SRC, Skip, TestFn, check


def t_vgatest(c: Ctx) -> str:
    """VGATEST.EXE, the shipped EXE of standards/VGATEST2.ZIP (allowlisted public material), runs in
    the emulator with its IBM reference tables (.COL/.MON) on the disk: all
    18 tests with -f, error file OUT.TXT. Only test 13 may have error lines, those that are the model's
    (the 3C2h read, which the model keeps at 10h where IBM reads 70h, the ISR1 bits and the retrace/interrupt counts: the model delivers no INT 8 and
    a tick read moves the virtual clock only 40 counts), one check per test (ref.vgatest.01-18). The
    summary line counts the tests with error lines, and the exit code is not 0 when there are any.
    Negative controls: with one INT 10h function a no-op (Machine.noop), tests 1 (AH=00h),
    5 (AH=06h) and 6 (AH=09h) each fail with per-mode "expected ..." lines, so the suite really drives
    the mode set, the scroll and the character write/read-back that bios-rules B00-5, B06-8 and B09-6
    cite. A run of 14 November 2026: our three ROM levels and the three stock BIOSes all pass
    except those lines."""
    zpath = os.path.join(SRC, 'standards', 'VGATEST2.ZIP')
    if not os.path.exists(zpath):
        raise Skip('%s not in this checkout (allowlisted material, tracked since 14 November 2026; '
                   'older checkouts do not have it)' % zpath)
    z = zipfile.ZipFile(zpath)
    exe = z.read('VGATEST.EXE')
    tables = {n: z.read(n) for n in z.namelist() if n.endswith(('.COL', '.MON'))}
    old_noop = Machine.noop
    m = c.machine(keys=[])              # the no-op runs below run POST themselves (Machine.noop)
    r = m.run_exe(exe, 'OUT.TXT -f', max_insn=8_000_000_000, files=tables)
    for f in os.listdir(c.logs):        # tables an older save kept (before c67d516): not this run's
        if f.startswith('VGATEST-') and f.endswith(('.COL', '.MON')):
            os.remove(os.path.join(c.logs, f))
    c.save('VGATEST', r)
    kept = sorted(f for f in os.listdir(c.logs) if f.startswith('VGATEST-') and f.endswith(('.COL', '.MON')))
    check(not kept, 'the input tables kept in the logs: %s (RX-14 refuses them in the return export)' % kept)
    check(r.exit and r.exit[0] == 'exit', 'VGATEST did not run to its exit: %s' % (r.exit,))
    assert r.exit is not None
    out = bytes(r.files.get('OUT.TXT', b'')).decode('latin1', 'replace')
    check(out.startswith('VGA Test file OUT.TXT'), 'no OUT.TXT or a wrong header: %r' % out[:60])
    sect: int | None = None
    errs: dict[int, list[str]] = {}
    for l in out.replace('\r', '').split('\n'):
        l = l.strip()
        if l.startswith('Test '):
            sect = int(l.split(':')[0].split()[1])
            errs[sect] = []
        elif l.startswith('There '):
            sect = None                     # the summary line ends the sections
        elif l and sect is not None:
            errs[sect].append(l)
    known13 = (re.compile(r'Mode ..h, General -- Input Status 0: IBM=70h\s+Current=1.h'),
               re.compile(r'(Display Enable Not|Vertical Retrace) bit in ISR1 does not toggle'),
               re.compile(r'Expected vertical (retrace|interrupt) 35-40 times in 1/2 sec; got \d+\.'))
    for n in range(1, 19):              # one check per VGATEST test: its lines outside the known groups
        bad = [l for l in errs.get(n, []) if not (n == 13 and any(p.match(l) for p in known13))]
        c.sub('ref.vgatest.%02d' % n, 'FAIL' if bad else 'PASS',
              '%d error lines, first: %s' % (len(bad), '; '.join(bad[:3])) if bad else '')
    told = re.search(r'There (?:were|was) (\d+) tests? that had errors', out)
    check((int(told.group(1)) if told else 0) == len(errs) and (r.exit[1] != 0) == bool(errs),
          'exit code %d, %r, but %d tests have error lines' % (r.exit[1], told and told.group(0), len(errs)))
    for ah, t in ((0x00, '1'), (0x06, '5'), (0x09, '6')):
        Machine.noop = [{'ah': ah}]
        Machine.noop_hits = 0
        try:
            m = Machine(c.rom, keys=[])
            m.post()
            r = m.run_exe(exe, 'OUT.TXT -t%s -f' % t, max_insn=2_000_000_000, files=tables)
        finally:
            Machine.noop = old_noop
        out = bytes(r.files.get('OUT.TXT', b'')).decode('latin1', 'replace')
        check(Machine.noop_hits > 0 and re.search(r'Test\s+%s:' % t, out) and 'expected' in out,
              'no-op AH=%02Xh did not fail VGATEST test %s (hits %d): %r' % (ah, t, Machine.noop_hits, out[:120]))
    return '18 tests; error sections %s; no-op AH=00h/06h/09h fail tests 1/5/6' % sorted(errs)


# the tests of this module: name, test, categories (tests.py TAGS)
TESTS: list[tuple[str, TestFn, str]] = [
    ('ref.vgatest', t_vgatest, 'mda cga ega vga emu cleanroom clean'),
]
