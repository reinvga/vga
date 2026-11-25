#!/usr/bin/env python3
"""suite.py - the emulator suite as CI runs it: the tests split over several emulator processes, run
side by side, then one result from all of them.

    python3 src/emu/suite.py --out emu-logs [--at-once N] -- <tests.py arguments>

The tests.py arguments (--rom, --chip, --build, --nasm, ...) go to every process. The processes:
each VALIDATE group (tests.py validate.<tag>, VALIDATE /G <tag>) as "tests.py --tests validate.<tag>";
each part of REST_PARTS (the slow tests outside the groups, by kind) as "tests.py --tests <its
tests>"; and "rest", every other test, as "tests.py --skip <all of those>", so a test that is new or
renamed still runs there. At most --at-once processes run at a time (default: the number of cores +
1, 5 on a four-core machine), each with tests.py -j 1; a process that ends lets the next one start
at once. They start the slowest first (SECONDS), so that a long one does not start last and hold up
the end. Each process writes its own output, <out>/<name>.txt (stdout and stderr), and its tool
logs to <out>/<name>/ (tests.py --logs).

When all have ended, the outputs are printed one after the other, then the combined summary line,
in tests.py's form (the counts added up), so the result lines and the last line read as one
tests.py run. The exit code is 1 when a process found a FAIL or an XPASS, ended without its
summary line (a crash) or with an exit code other than 0 or 1, else 0.
"""
import argparse, os, re, subprocess, sys, time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
TESTS_PY = os.path.join(HERE, 'tests.py')
SUMMARY = re.compile(r'^(\d+) passed, (\d+) failed, (\d+) expected failures, (\d+) unexpected passes, '
                     r'(\d+) skipped;', re.M)
# The slow tests outside the VALIDATE groups, in processes of their own by kind; each name is used only
# when tests.py --list has it (a chip can leave a test out).
REST_PARTS = {
    'validate_pass2': ('validate_pass2',),                         # one whole VALIDATE run, the slowest test
    'validate_runs': ('validate_dac_retry', 'validate_vga', 'validate_groups', 'validate_vbe',
                      'validate_bench', 'validate_nochip', 'validate_vlog'),  # the other VALIDATE runs
    'vgatest': ('vgatest',),                                       # IBM's VGATEST, one slow test
}
# Seconds each process took in CI (PR #55, run 45268132139: a 2-core runner, 5 VALIDATE groups at a
# time beside the other tests at -j 2; a part is the sum of its tests), only to start the slowest
# first; a process not listed counts as the slowest (not measured yet). Refresh from the "ended" lines
# of a CI run when they shift.
SECONDS = {'rest': 321, 'validate_runs': 282, 'validate_pass2': 213, 'vgatest': 161,
           'validate.vgamodes': 99, 'validate.pass2': 92, 'validate.core': 65, 'validate.biosfn': 20,
           'validate.vesafn': 16, 'validate.bench': 12, 'validate.vesamodes': 11, 'validate.post': 8,
           'validate.vesafn_1mb': 16, 'validate.bench_1mb': 12, 'validate.vesamodes_1mb': 11}  # 1 MB: as 2 MB, not measured
KEYS = ('passed', 'failed', 'expected failures', 'unexpected passes', 'skipped')


def cores() -> int:
    """The cores this process may run on (the affinity mask, as a container limits it), else all."""
    try:
        return len(os.sched_getaffinity(0))
    except AttributeError:
        return os.cpu_count() or 1


def test_names(targs: list[str]) -> list[str]:
    """The tests that tests.py --list names, in its order."""
    out = subprocess.run([sys.executable, TESTS_PY, '--list'] + targs, capture_output=True, text=True, check=True).stdout
    return [l.split()[0] for l in out.splitlines() if l and not l.startswith(' ')]


def run(name: str, extra: list[str], targs: list[str], out: str) -> tuple[str, int, float]:
    """One tests.py process: -> (name, exit code, seconds). Its output goes to <out>/<name>.txt."""
    t0 = time.time()
    with open(os.path.join(out, name + '.txt'), 'wb') as f:
        code = subprocess.run([sys.executable, '-u', TESTS_PY] + targs + extra + ['--logs', os.path.join(out, name)],
                              stdout=f, stderr=subprocess.STDOUT).returncode
    print('%-20s ended, exit code %d, %4.0fs' % (name, code, time.time() - t0), flush=True)
    return name, code, time.time() - t0


def main() -> None:
    ap = argparse.ArgumentParser(description='the emulator suite split over several processes')
    ap.add_argument('--out', default=os.path.join(HERE, 'logs'), help='folder for the outputs and logs of each process')
    ap.add_argument('--at-once', type=int, default=cores() + 1, metavar='N',
                    help='processes run at a time (default: cores + 1, here %d)' % (cores() + 1))
    ap.add_argument('targs', nargs=argparse.REMAINDER, help='-- then the arguments for tests.py')
    a = ap.parse_args()
    targs = a.targs[1:] if a.targs[:1] == ['--'] else a.targs
    os.makedirs(a.out, exist_ok=True)
    names = test_names(targs)
    jobs = [(g, ['--tests', g]) for g in names if g.startswith('validate.')]
    for part, tests in REST_PARTS.items():
        have = [t for t in tests if t in names]
        if have:
            jobs.append((part, ['--tests', ','.join(have)]))
    named = [t for _, e in jobs for t in e[1].split(',')]
    jobs.append(('rest', ['--skip', ','.join(named)]))
    jobs.sort(key=lambda j: -SECONDS.get(j[0], 1e9))
    print('suite: %d processes, %d at a time, slowest first: %s; outputs in %s'
          % (len(jobs), a.at_once, ' '.join(n for n, _ in jobs), a.out), flush=True)
    with ThreadPoolExecutor(max(1, a.at_once)) as pool:
        futs = [pool.submit(run, n, e + ['-j', '1'], targs, a.out) for n, e in jobs]
        ended = {f.result()[0]: f.result()[1] for f in futs}
    totals, bad = [0] * len(KEYS), []
    for name, _ in jobs:
        text = open(os.path.join(a.out, name + '.txt'), encoding='latin1').read()
        print('\n=== %s (%s) ===' % (name, os.path.join(a.out, name + '.txt')))
        print(text.rstrip('\n'))
        m = None
        for m in SUMMARY.finditer(text):
            pass
        if not m:
            bad.append('%s: no summary line (exit code %d)' % (name, ended[name]))
            continue
        totals = [t + int(v) for t, v in zip(totals, m.groups())]
        if ended[name] not in (0, 1):
            bad.append('%s: exit code %d' % (name, ended[name]))
    print()
    for b in bad:
        print('suite: %s' % b)
    print('%d passed, %d failed, %d expected failures, %d unexpected passes, %d skipped; '
          'tool output and /V debug logs in %s/<process>/ (%d processes)' % (*totals, a.out, len(jobs)))
    sys.exit(1 if bad or totals[1] or totals[3] else 0)


if __name__ == '__main__':
    main()
