# WRENCHR: a probe for the lock-ups of the Trio64V+ under Windows 98

WRENCHR.EXE repeats the GDI steps of [WRENCH](../../tools/wrench/README.md) in which the Trio64V+ cards locked up.
It is a probe for that one question, not a tool for general use (owner, 1 January 2027): `make`, `make tools`,
`TOOLS.ZIP` and CI leave it out.

## Building

    make probes             # build/WRENCHR.EXE

[wrenchr.c](wrenchr.c) has the repeated steps and includes WRENCH's
[bench.c](../../tools/wrench/bench.c), so the toolchain, the two build gates, the version, the requirements
on the test machine, the check for our own ROM and the log are WRENCH's. CI does not build it: after a change to
bench.c, run `make probes`.

## Use

    WRENCHR.EXE [/R 1..10000] [/T] [/P 1..10] [/S]

The lock-ups of the Trio64V+ cards (issues #532 and #627) all came at 16 bpp, in the text steps of the function
check or in GG5, on the Hercules in 5 of 10 runs of 31 December 2026. WRENCHR runs those steps with the step
before and the step after, through the functions of the full run and with their log lines, progress titles and
pixel checks:

| Mode | Steps of one round |
| --- | --- |
| 640x480x16 | mode set; Rectangle, Ellipse, TextOut, ExtTextOut, StretchBlt |
| 800x600x16 | mode set; the same five; GG3 and GG5, `/P` passes each |

- After GG5 comes the mode set of the next round, as in the full run, where GG4 is a SKIP at 16 bpp.
- `/R <n>` is the number of rounds, 200 by default. There is no fifteen-minute budget and no score, and `/D`,
  `/V`, `/B` and `/L` are refused. `/T` and `/S` work as in WRENCH. Esc or Alt+F4 stops it.
- A round reads the screen back 7 times after text; a full run on a 2 MB card does that 9 times at 16 bpp.
- Each round starts with a `REPEAT round <n> of <m>` line, so after a lock-up the log tells how many rounds were
  clean, and its last lines are those of the step that locked. ERRORS counts a failing step once per round.
- The log goes where WRENCH's go, with the next number; its first line says WRENCHR.
