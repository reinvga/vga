#!/usr/bin/env python3
"""suite.py - the emulator suite as CI runs it: each VALIDATE test group in an emulator process of its
own, the rest of the suite in one more, then one result from all of them.

    python3 src/emu/suite.py --out emu-logs [--at-once N] [-j N] -- <tests.py arguments>

The tests.py arguments (--rom, --chip, --build, --nasm, ...) go to every process. Each VALIDATE group
(tests.py validate.<tag>, VALIDATE /G <tag>) runs as "tests.py --tests validate.<tag>", at most
--at-once of them at a time (default: the number of cores + 1, 5 on a four-core machine), the
slowest first (GROUP_SECONDS), so that a long group does not start last and hold up the end; the
other tests run in one "tests.py --skip <the groups> -j N" process (default -j: the number of
cores) that starts first and runs alongside them. Each process writes its own output,
<out>/<name>.txt (stdout and stderr), and its tool logs to <out>/<name>/ (tests.py --logs).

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
# Seconds each VALIDATE group took in CI (PR #55, run 45268132139: a 2-core runner, 5 groups at a time
# next to the other tests), only to start the slowest first; a group not listed counts as the slowest
# (a new group is not measured yet). Refresh from the "ended" lines of a CI run when they shift.
GROUP_SECONDS = {'vgamodes': 99, 'pass2': 92, 'core': 65, 'biosfn': 20, 'vesafn': 16, 'bench': 12,
                 'vesamodes': 11, 'post': 8}
KEYS = ('passed', 'failed', 'expected failures', 'unexpected passes', 'skipped')


def cores():
    """The cores this process may run on (the affinity mask, as a container limits it), else all."""
    try:
        return len(os.sched_getaffinity(0))
    except AttributeError:
        return os.cpu_count() or 1


def validate_groups(targs):
    """The validate.<tag> tests that tests.py --list names (VALIDATE_GROUPS in tests.py)."""
    out = subprocess.run([sys.executable, TESTS_PY, '--list'] + targs, capture_output=True, text=True, check=True).stdout
    return [l.split()[0] for l in out.splitlines() if l.startswith('validate.')]


def run(name, extra, targs, out):
    """One tests.py process: -> (name, exit code, seconds). Its output goes to <out>/<name>.txt."""
    t0 = time.time()
    with open(os.path.join(out, name + '.txt'), 'wb') as f:
        code = subprocess.run([sys.executable, '-u', TESTS_PY] + targs + extra + ['--logs', os.path.join(out, name)],
                              stdout=f, stderr=subprocess.STDOUT).returncode
    print('%-20s ended, exit code %d, %4.0fs' % (name, code, time.time() - t0), flush=True)
    return name, code, time.time() - t0


def main():
    ap = argparse.ArgumentParser(description='the emulator suite with each VALIDATE group in a process of its own')
    ap.add_argument('--out', default=os.path.join(HERE, 'logs'), help='folder for the outputs and logs of each process')
    ap.add_argument('--at-once', type=int, default=cores() + 1, metavar='N',
                    help='VALIDATE groups run at a time (default: cores + 1, here %d)' % (cores() + 1))
    ap.add_argument('-j', type=int, default=cores(), metavar='N',
                    help='tests.py -j of the process with the other tests (default: cores, here %d)' % cores())
    ap.add_argument('targs', nargs=argparse.REMAINDER, help='-- then the arguments for tests.py')
    a = ap.parse_args()
    targs = a.targs[1:] if a.targs[:1] == ['--'] else a.targs
    os.makedirs(a.out, exist_ok=True)
    groups = sorted(validate_groups(targs), key=lambda g: -GROUP_SECONDS.get(g.split('.', 1)[1], 1e9))
    jobs = [('rest', ['--skip', ','.join(groups), '-j', str(a.j)])] + [(g, ['--tests', g]) for g in groups]
    print('suite: %d VALIDATE groups (%s), %d at a time, the other tests with -j %d; outputs in %s'
          % (len(groups), ' '.join(g.split('.', 1)[1] for g in groups), a.at_once, a.j, a.out), flush=True)
    with ThreadPoolExecutor(1) as rest, ThreadPoolExecutor(max(1, a.at_once)) as pool:
        futs = [rest.submit(run, *jobs[0], targs, a.out)] + [pool.submit(run, n, e, targs, a.out) for n, e in jobs[1:]]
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
