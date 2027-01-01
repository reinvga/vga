# WRENCH: the GDI and DirectDraw test for Windows 98 SE

WRENCH.EXE is a Win32 program for Windows 98 and 98 SE that tests a video ROM through the display
driver: GDI and DirectDraw function checks, pixel checks, repeated-median workloads, diagnostics and
scores. It comes from the dirty side (the cleanroom export 9e824e4, `src/w9xbench`, where it is
dirty-side issue 455), ported here in issue #502; the dirty-side issue and PR numbers in this file and
in bench.c are theirs, not this repository's.

**Our own ROM only** (decision WR-3, 20 December 2026). At start, before any test runs and before the
log names any ROM text, WRENCH checks the video ROM at C0000h (`rom_is_ours` in bench.c): an option
ROM header (55h AAh) and the build line of our sign-on, `Build reinVGA-<version>-<sha>`, anywhere in
the image, as the DOS tools' `common/romid.inc` reads it. Any other ROM is refused with a message,
and no log is written. The check needs no knowledge of any other ROM. A card's stock speed comes from
the dirty side (the WR-2 summaries, `fact-base/s3/results/490-WRENCH/765-HERC-STOCK/STOCK.txt`).

| File | Purpose |
| --- | --- |
| [bench.c](bench.c) | WRENCH.EXE, the GDI and DirectDraw test runner, and WRENCHR.EXE, its build with `-DWRENCH_REPEAT` |
| [gates.sh](gates.sh) | The CPU and import build gates |
| [wrench.ico](wrench.ico) | WRENCH.EXE's icon: an original wrench in the Windows 9x style, drawn for this project, 32x32 and 16x16 in 16 colours (the uncompressed 4-bit format Windows 98 reads) |
| [wrench.rc](wrench.rc) | The resource script that puts the icon into WRENCH.EXE |
| [toolchain.sh](toolchain.sh) | Installs the pinned mingw-lite cross toolchain |
| [exports/](exports/) | Win98 SE export lists used by the import gate, including `advapi32.dll` and `version.dll` |

## Building

    make                    # builds WRENCH.EXE and the other tools into build/, all in TOOLS.ZIP
    make tools              # the same without TOOLS.ZIP and the ROM
    make wrench             # build/WRENCH.EXE and build/WRENCHR.EXE alone
    make wrench-toolchain   # the toolchain alone

The EXE is built in `build/bench/wrench/` and copied to `build/` once it has passed the gates below.
The first build installs the toolchain into `cache/mingw-lite-16.2.0-r1` from the download cache:
toolchain.sh uses `cache/x-mingw32_486-msvcrt_win98-16.2.0-r1.tar.zst` when its SHA-256 is the
pinned one, and otherwise downloads it (103 MB) into `cache/`, checks it and keeps it there (needs
curl, tar with zstd and sha256sum). It is mingw-lite's
profile `32_486-msvcrt_win98`: GCC 16.2.0 and mingw-w64 14.0.0, with the runtime built for the i486.
`WRENCH_TC=dir` names another copy. `cache/` is ignored by git, and `make clean` leaves it alone.
The code is C11 (`-std=c11 -Wall -Wextra -pedantic`). WRENCH's version is the tools' version
(`src/tools/common/version.inc`) with the same short SHA, as every DOS tool prints it. WRENCH is not
in the Makefile's `TOOLS`, so `make check` and `make coverage` need no toolchain.

An EXE is kept only if it passes both gates of [gates.sh](gates.sh):

1. **CPU gate:** no instruction newer than the i486 (no CPUID, RDTSC, CMOV, FCOMI, MMX, 3DNow! or
   SSE), so the tools run on every test machine, including the Pentium 75. Ubuntu's mingw-w64 fails
   it because its runtime is i686 code.
2. **Import gate:** every imported function is in the export lists of [exports/](exports/). The
   current lists cover `msvcrt.dll`, `kernel32.dll`, `user32.dll`, `gdi32.dll`, `ddraw.dll`,
   `advapi32.dll` and `version.dll`.

CI's `tools` job installs the same toolchain (its `cache/` kept in the Actions cache) and runs the same build and
gates; WRENCH.EXE is in the tools artifact.

## Requirements on the test machine

- Windows 98 or 98 SE.
- `msvcrt.dll` 6.00.9782.0 or newer, installed with the Visual C++ 6.0 SP6 `vcredist.exe` and a
  reboot. BENCH checks the version at start and stops if it is older. `vcredist.exe` is not in the
  repository.
- DirectX 5 or later for the DirectDraw tests. The source defines `DIRECTDRAW_VERSION` as 0x0500
  and uses the DirectDraw 1/2 interfaces, with `IDirectDraw2` queried at run time for
  `GetAvailableVidMem`.
- For a run that judges a ROM, or compares two: start Windows straight after a cold boot, with
  nothing in `AUTOEXEC.BAT` or at the DOS prompt that uses the graphics engine or sets a VESA mode
  first. Record any prior activity with the run. The log records Windows uptime (`Started`).

## WRENCH.EXE

    WRENCH.EXE [/G] [/D] [/V] [/B | /T] [/P 1..10] [/S]
    WRENCH.EXE /L [1..9] [/R 1..10000] [/T] [/S]

- `/G` runs the GDI group only; `/D` runs the DirectDraw group only; no switch runs both. DG7 still
  needs GDI `ChangeDisplaySettings` to select its windowed modes, even in a `/D` run.
- `/V` adds owner-guided pictures and GLITCHES to the score line. Space or Enter advances and G opens
  the note dialog. Owner time is excluded from the test budget.
- `/P <n>` sets repeatable steps to `n` passes, from 1 through 10; the default is 3. `/P<n>` and
  `/P=<n>` are also accepted. A missing, non-numeric or out-of-range value stops before testing.
- `/B` records the workload rates at the selected pass count in `BASE.TXT` beside the EXE. Without
  `/B`, an existing `BASE.TXT` is loaded and scores are geometric means of speed / baseline * 100.
  Without a baseline, the log reports raw median rates. Copy a card's baseline aside before recording
  another card. The baseline header records its `/P` value; use the same pass count for recording and
  comparison. A baseline recorded with the old single-pass build is not comparable.
- `/T` traces the GDI calls, to find where a lock-up happens (below). No score, and not with `/B`.
- `/S` logs the chip's state before each GDI readback of the screen (below).
- `/L <n>` repeats one short sequence of GDI calls, arm `n` or all nine, to find which calls a lock-up needs
  (below). `/R <n>` is the number of rounds of each arm, 300 by default; it needs `/L`.

The results go to `wresults\<code>_<rev>\<CR2D>_<CR2E>_<CR2F>\<nnn>.log` next to the EXE, for example
`wresults\765_54\88_11_54\001.log`: the folders and the numbering of RUNTESTS' archives in `RESULTS`
([tools.md](../../../tools.md), "NEXTNAME"), with the extra folder and prefix for a card whose PCI subsystem ID
names its maker (`wresults\775_06\89_01_06\10B41234\1234_001.log`) and `wresults\UNKNOWN` when no chip is found.
The folders are created when missing, and the number is one plus the highest in the folder; at 999 WRENCH stops
with a message before any test. Until 31 December 2026 the logs were `wroutput\<chip>_<counter>.log`; those do
not count. Our runs from the test cards are kept in [bench/results/wrench/](../../../bench/results/wrench/). The PCI revision and subsystem ID come from Windows, CR2D-CR2F (and CR6F bit 0 on the Trio64V2, for
`775` or `785`) from the card's ports, as VGAREGSW reads them, once at start with CR38, CR39 and the CRTC index
put back. WRENCH does not run NEXTNAME.COM for this: it would open a DOS box just before
the display is tested, need a second program beside the EXE, and names only `.ZIP` files in `RESULTS`. In a DOS
box NEXTNAME finds the same folder (86Box, Windows 98 SE, our ROM on the Trio64V+: both `765_40\88_11_40`). So
`sp_chip_code` in bench.c repeats the chip codes of [chip.inc](../common/chip.inc); change the two together.
The score line is also shown in a message box at the
end, naming the log file; a path longer than 48 characters is cut to its tail at a directory boundary with `...` in front,
so the dialog stays narrow on 640x480 (the full path always stays in the log header). The process exit status is 1 when ERRORS is nonzero and 0 otherwise.

**Repeated-median rule (owner decision, supersedes the 18 December 2026 single-pass override made for
practical 86Box runs):** every repeatable timed step runs 3 times by default; `/P` selects 1 through
10 passes. The log line reports the median rate, the spread `(max - min) / median` and the individual
pass times. For an even pass count, the median is the average of the two middle values. A pass with a
failed call or an exact-pixel mismatch is marked `*` and excluded from the median and the score. The
score and `/B` baselines use the median of the successful passes. Loops that compose one frame, such
as twelve sprites in DG3 or the tiles in D1, are part of that single frame; pixel comparison loops
verify every pass. Single-shot steps keep one sample regardless of `/P` and say
`single sample, spread n/a`: mode-set times, DG9 recovery, the YUY2 overlay Show, the GG4 system
palette switch and D5 pitch verification. DirectDraw detail timings repeat inside one mode setup, so
the mode set is not repeated and identical error texts in different steps count separately.
Accumulating steps such as GG3, GG5, G1 screen-to-screen, G6 and DG8 restore their setup before each
pass, outside the timed region. A failure counts once per failing test, not once per pass (the
issue's rule); inside a repeated step, identical error and SKIP texts are counted and printed once.
Use the same pass count for a baseline and its comparison; old single-pass baselines are not
comparable.

**Finding a lock-up (`/T`, issue #613):** without it the log gets a line only when a step has finished, so
after a lock-up it names the last finished step. With `/T` each GDI call that draws on, reads or sets up the
screen logs a line before it is made, one straight after it, and one after a `GdiFlush` (issue #627):

      TRACE: GG5 TextOut screen
      TRACE: GG5 TextOut screen returned
      TRACE: GG5 TextOut screen done

After a lock-up the last line tells where the CPU stopped, as far as a log can:

| Last line | The stop is in |
| --- | --- |
| the call alone | the call, or the write of the `returned` line |
| `returned` | the `GdiFlush`, or the write of the `done` line |
| `done` | WRENCH's own code between two calls, a call that is not traced, or the write of the next line |

The writes go over the network when WRENCH runs from a share; run it from the local disk to leave the network out.
Logs from before issue #627 have no `returned` line: there a missing `done` covers the first two rows.

- Traced: the mode set, the progress title, the GDI function checks, GG1-GG5, the timing sync, each call
  of the readbacks and the details G1-G7, with the same calls on the reference bitmap (`reference`), which come
  between the screen's. Not traced: DirectDraw, the pictures of `/V` and a quit. For a lock in GDI, run
  `WRENCH /G /T`.
- The graphics engine can hang on one call and the CPU stop only at a later access, so the last line is
  not proof of the cause.
- The disk writes and flushes put pauses between the calls. A lock that needs them in quick succession can
  stay away with `/T`, so a clean `/T` run says little unless the same card still locks without it. Find how
  often it locks first, with repeated `WRENCH /G /P1` runs.
- The times and rates in the log are not valid: there is no score, `BASE.TXT` is not loaded, and `/B` with
  `/T` is refused with a message before any test. The log's header has a `Trace` line. The run also takes
  longer, so the fifteen-minute budget can end it with SKIP lines; `/P1` makes it shorter.
- Without `/T` the calls and the log are as they were.

**The chip's state (`CHIP:` lines):** at the start and after each GDI mode set the log has the registers
a lock-up may depend on, as the display driver left them. At the start, on a Hercules Terminator 64 (example values):

      CHIP: at the start: CR36 92, CR40 21, CR66 98, SRD 03, SR10 47, SR11 7D (MCLK 50.51 MHz), 9AE8h 0400 (engine idle, queue empty)
      CHIP: memory: CR3A 16 (PCI read bursts on), CR66 98 (PCI disconnects on), CR54 30, CR58 12, CR60 FF, CR68 FF, SRA 80, SR15 02
      CHIP: RAS: low 3.5 MCLKs = 69.3 ns, precharge 2.5 MCLKs = 49.5 ns (MM81EC 00003000)
      CHIP: refresh: screen 60.45 Hz, 628 lines, 37.97 kHz; DRAM 2 row(s) a line, 512 rows in 6.74 ms

- First line: CR36 is the memory type and size, CR66 the PCI disconnects (bits 7 and 3), SRD the feature connector
  (bits 1-0), SR10 and SR11 the memory clock, and 9AE8h the engine's status (GP_STAT).
- `memory`: CR3A bit 7 = 1 turns the PCI read bursts off, CR54 and CR60 are the display FIFO, CR58 bit 7 moves half an
  MCLK from the RAS precharge to the RAS low time, CR68 is the board's strapped DRAM timing (bit 3 RAS precharge, bit 2
  RAS low, bits 1-0 CAS and OE stretch), SRA bit 7 = 1 the 2-MCLK CPU writes. Our ROM sets CR3A and CR66 in each mode set.
- `RAS`, at the start only: the times those registers and, on the Trio64V+, MM81EC (bit 15 RAS low, bit 16 precharge)
  give at the memory clock. MM81EC is memory-mapped: WRENCH has Windows map the page through the DPMI call 0800h
  and reads it once, when the driver has the new MMIO on. Otherwise the line says why not and uses CR68 alone.
- `refresh`, at the start only: the screen's rate is measured over nine vertical retraces; the DRAM's refresh cycles a line
  are from CR3A bits 2-0 or CR11 bit 6, and the time for 512 rows follows from them (compare the DRAM's data sheet).
- Only on the Trio64 family. On another chip there is no line.
- With `/S` the first line also comes before each GDI readback of the screen, except G7's, which is timed. After a hang of the
  graphics engine alone, the last line would show it busy or its queue not empty.
- All but MM81EC are read through the ports. CR38, CR39 and SR8 are opened, SR9 bit 7 (MMIO only, set by the driver) is
  cleared for the one read of 9AE8h, and all are put back. Those writes and the log line come between the drawing and
  the readback, right where the lock-ups are, so `/S` is not part of `/T` or `/L`: find the lock without it first.

**Finding which calls a lock-up needs (`/L`, issue #627):** a full run makes the suspected calls only a few times.
`/L` repeats them in one display mode, `/R` rounds per arm. A round of arm 1 is GG5's text on the screen, `GdiFlush`,
`GetPixel` and the `BitBlt` of the window into a DIB. The other arms change one thing:

| Arm | Calls in each round | What it tells |
| --- | --- | --- |
| 1 | text + readback | the suspected pair |
| 2 | fill + readback | a lock here: the text is not needed |
| 3 | text only | a lock here: the readback is not needed |
| 4 | text + small fill + readback | clean where 1 locks: the state that text leaves in the engine matters, or the time the fill takes (arm 5) |
| 5 | text + the same delay + readback | clean where 1 locks: the time alone matters |
| 6 | text + readback in bands of 16 lines | with `/T`, which band it stops at |
| 7, 8, 9 | text + 480000 bytes read, at 8, 16 and 32 bpp | whether the colour depth matters, with the same amount of data |

- Arms 1 to 6 run in 800x600x16, arms 7 to 9 in 800x600. An arm whose mode the driver does not list is a SKIP (32 bpp on
  a 1 MB card).
- The fill of arm 4 is 32x32 pixels. Arm 5 waits for the time that this fill adds: the median of arm 4's drawing with
  its `GdiFlush` and `GetPixel` less that of arm 5's with an empty wait, both measured at the start of the arm and logged.
  An empty wait still reads the clock twice, which can take as long as the fill: then the delay is 0. Both arms have one more `GdiFlush` than arm 1. Compare the two without `/T`, whose
  log lines come between the calls of arm 4 but not into the delay of arm 5.
- The arms leave out what GG5 has besides: the fill of the window before the text and the `SetPixel` after it. When all
  arms stay clean on a card where WRENCHR locks, the lock needs one of those.
- A round of arm 3 takes well under a millisecond, so give it more rounds (`/R 10000`).
- Without `/T` and `/S` nothing is written to the log inside a round. A line every 10 rounds tells how far the arm
  came, so after a lock-up the count is known to 10 rounds. It also ends at Esc or Alt+F4, with the count.
- Each arm but 3 starts with two frames, one per colour of the drawing, each drawn on a black screen until two drawings in
  a row read the same. The rounds draw in the two colours by turns and are compared with their frame. Wrong pixels are logged (the first five of a round, 20 rounds
  per arm), read a second time to tell a bad read from bad video memory, and counted as one ERROR per arm. Arm 3 reads
  nothing and checks nothing.
- `/L` alone runs all arms in order and stops at the first that locks, so run them one by one, each after a cold boot,
  to compare their rates.
- 300 clean rounds put the rate below 1 % per round (95 % confidence). A clean arm says little until another arm has
  locked on the same card and the same boot conditions.
- No score and no fifteen-minute budget; refused with `/B`, `/D` and `/V`. `/P` has no effect.

**Repeating the steps that lock up (WRENCHR.EXE):**

    WRENCHR.EXE [/R 1..10000] [/T] [/P 1..10] [/S]

The lock-ups of the Trio64V+ cards (issues #532 and #627) all came at 16 bpp, in the text steps of the function
check or in GG5, on the Hercules in 5 of 10 runs of 31 December 2026. WRENCHR is the same source built with `-DWRENCH_REPEAT`. It
runs those steps with the step before and the step after, through the functions of the full run and with their
log lines, progress titles and pixel checks:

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

**Quitting:** Esc or Alt+F4 stops WRENCH at any point of a run, also in `/V` (where Esc used to end
the visual run) and while the glitch note dialog is open. The log keeps every finished test and ends
with a `QUIT:` line naming the key, the time into the run and the ERRORS so far; there is no score
line, no message box and no `BASE.TXT` from a quit run, and the exit status is 1. WRENCH sets the
registry display mode again, or, with an exclusive DirectDraw object, lets DirectDraw restore it as
the process ends. After setting the mode it also sets the system palette back to its static colours
(a second `QUIT:` line logs the mode it replaced): the 8-bit GDI sections run with `SYSPAL_NOSTATIC`,
which changes the system palette during the test (dirty-side issue 496). A watcher thread polls the two keys every 30 ms, because the test thread pumps
window messages only between sections; it only raises a flag, and the test thread stops at its next
log line, budget check or message pump, so a timed loop or a long driver call runs to its end first.
A driver call that never returns still cannot be interrupted: ending a thread inside one can hang
Windows 9x.

**Exit:** for the same reason WRENCH ends its watcher thread itself, at the end of a complete run and on a
quit: it asks the thread to return, waits for it (at most 2 s, with a `WARNING:` line in the log if it did
not end) and closes its handle. Up to 1.4.1 the thread was left for the process exit to kill. That is the
suspected cause of an entry without a name seen in the task list after a complete run on 31 December 2026;
it was not reproduced, so the cause is not confirmed. The log is closed and the test window destroyed
before the message box; on a quit with an exclusive DirectDraw object the window goes with the process.

**Progress and crash safety:** the current section is drawn on the test window surface with TextOut
between test sections, never inside a timed loop. A nonempty title remains visible for 750 ms while
window messages are pumped, so a short title is readable and a long test is distinguishable from a
freeze. This hold counts toward the fifteen-minute budget and is skipped on every later pass of a
repeated step; clearing the title has no hold. The window
intentionally remains `WS_POPUP`, with no title bar or border, for a clean drawing surface and
DirectDraw exclusive mode. Every log line is flushed and committed with `FlushFileBuffers`, so a
freeze or power cut leaves the last started test in the log.

**Phase order:** the log header comes first. GDI function checks and workloads run in the four score
modes, then the scored windowed DG7 runs on a fresh `DDSCL_NORMAL` DirectDraw object and contributes
its rates to the DirectDraw score. A separate exclusive object runs the DirectDraw score modes, DG5
low-resolution tests, DG9 recovery, the DirectDraw mode sweep and
D1-D5 details. That object is released before the GDI mode sweep and G1-G7 details, so no GDI
`ChangeDisplaySettings` call is made while an exclusive DirectDraw object exists. The saved desktop
mode is restored at the end. The score modes are 640x480x8, 800x600x8, 800x600x16 and 1024x768x8.

**Timing rule:** a timed GDI measurement ends with `GdiFlush` and a known SetPixel/GetPixel pair on
both the window and its reference. The known color is palette index 77 in 8-bit modes, checked against
its realized system RGB entry, and full-intensity magenta in the other modes. Magenta is exact in
5-5-5 and 5-6-5; low channels such as RGB(1,2,3) all quantize to zero in 5-6-5 and are not a valid
exact expectation. A DirectDraw measurement ends with a Lock of the target surface; Unlock and pixel
comparison happen after the timestamp. Setup, CPU reference generation, owner visual time and cleanup
are outside the measured operation. Failed calls and exact-pixel mismatches are excluded from scored
workload rates. A non-integer stretch still logs its completed-call rate: there is no single exact
resampling reference, so its pixel differences remain REPORT lines rather than being hidden or
reclassified as proven hardware failures. Integer-ratio mismatches still count and exclude the rate.
Each repeatable timed step runs the selected number of passes and reports the median; a failed pass
is excluded from the median and the score. The clock is checked between steps against the
fifteen-minute budget; a blocking driver call cannot be interrupted, and inside a repeated step the
estimate scales by the passes still to run. The refresh estimate also scales from its default
three-pass sample. Higher `/P` values can therefore exhaust the unchanged budget and produce SKIP
lines.

## Correctness checks

- **GDI:** primitives are drawn on the window and with the same parameters into a same-format DIB
  section reference. The window is read back with BitBlt into another DIB and active bytes are
  compared, never padding. Fills, blits, ROPs and transfers are exact. Lines, ellipses, text and
  non-integer stretch resampling are REPORT only; an API or readback failure still counts. GG2 gives
  `StretchDIBits` a dedicated source-sized bottom-up buffer. Integer-ratio GG2 pixel comparisons remain exact and counted.
- **DirectDraw:** known packed frames are written or blitted and locked surfaces are compared with
  CPU-computed frames, including 8-bit indices and 15/16/24/32-bit pixel masks. Fills, copies,
  colour keys, flips and transfers are exact where the sampling ratio is integer. Non-integer stretch
  differences are REPORT only. D5 compares pitched primary-surface line markers with GDI GetPixel.
- **Refresh and memory:** the median of the selected number of measured vertical-blank intervals
  (3 by default, also set by `/P`) is compared with the driver's reported frequency; more than 1 Hz
  off counts in ERRORS (owner decision, supersedes the single-sample guard band). `GetAvailableVidMem` is checked for consistency with the initial
  `GetCaps` total (a pool difference is REPORT), and the `GetCaps` total is compared with
  the ground-truth table of bench cards keyed by PCI vendor:device:revision (STB `5333:8811:40`
  1 MB, Hercules `5333:8811:54` 2 MB, ST775C `5333:8901:04` 1 MB, GW503A `5333:8901:06` 2 MB).
  `dwVidMemTotal` is documented (Microsoft Learn, ddraw.h `DDCAPS`) to exclude the primary
  surface and driver-private reservations, so a probe at or below the fitted size logs a
  REPORT with the byte difference (dirty-side issue 488, replacing the exact-equality check of dirty-side PR 473);
  only a probe above the fitted size counts in ERRORS, since no reservation explains it. `5333:8811:00` is shared by the VI-940 (1 MB), VI-941B (2 MB) and
  DSP-3364P (2 MB), so that identity logs a MEMORY line naming the candidates instead of guessing;
  unknown ids log that no ground-truth entry exists. A back buffer that falls back to
  system memory is logged as SKIP rather than timed as a card test.
- **Overlay:** when GetCaps reports overlay support and the mode can contain the destination, one
  generic YUY2 frame is created, written and read back while hidden. Only Show plus a primary-surface
  synchronization Lock is timed. Position is read afterward, and the overlay is hidden before
  Release; the overlay itself is never locked while visible. Unsupported capabilities, small modes and a driver that refuses the overlay
  surface at creation (a capability gap, dirty-side issue 470) are SKIP lines; real creation
  failures stay ERROR.
- **Failure logging:** every comparison scans the whole frame, counts the mismatching pixels and
  logs the first five with their full pixel bytes and the mode tag. Screen readback and DirectDraw
  surface comparisons are confirmed with one synced re-read (GdiFlush plus a GetPixel sync before
  a GDI readback, a lock/unlock cycle before a DirectDraw read): a mismatch that vanishes on the
  re-read is an unstable readback, logged as REPORT and summarized before the score line, not
  counted in ERRORS and not excluding a workload rate; only a persistent mismatch counts as an
  ERROR. A report-only GDI step (ellipse, line, text, non-integer stretch) that differs from the reference is read a
  second time too, and the two reads are compared with each other: the same difference is on the screen, another one is
  an unstable readback and is logged with its pixels. G1 screen->screen copies what G1 mem->screen left on the screen, so after a mem->screen
  ERROR WRENCH restores the screen from the reference and reads it back before the screen->screen
  step (logged as REPORT, not counted); when that restore does not match, screen->screen is a
  SKIP for that pass. After a confirmed G1 screen->screen pixel mismatch, WRENCH reports the
  source-only, destination-only, overlapping and outside mismatch counts against the expected
  frame after the copy. It reads the source rectangle separately, then reads the full frame
  again after 50 ms without writing to the screen. These diagnostics are outside the timed step
  and do not add to ERRORS (issue #539). One failed blit counts once.
  Failed blit comparisons add a focused probe (keyed blit: source pixel, key, background
  and the expected skip/write; GDI overlap blit: the mapped source pixel from screen and
  reference).
- **Mode X:** DG5 requires an enumerated 320x240x8 Mode X mode and acceptance of
  `DDSCL_ALLOWMODEX`. Refusal or absence is SKIP, not an error. The log reports if GetDisplayMode does
  not confirm the Mode X cap after a request.

GDI details cover pattern brushes, overlapping blits, the ROP set, all line octants, blit-size and
fixed-box sweeps, round trips, SetPixel, brushes, ellipses, pens and text. DirectDraw details cover
primary Lock read/write MB/s, one and two back buffers, tiles, growing stretches, vsync COLORFILL,
unaligned upload and pitch agreement. Mode-set times are logged for both APIs.

## Log header

The header names the running EXE (version with the short git hash, file size, CRC-32 and
build stamp) and records the Windows,
`msvcrt.dll` and `ddraw.dll` versions, the local start time and the Windows uptime (whether the
run is the first after a boot), timer frequency, display
devices, driver registry data, PCI IDs, GDI/DirectDraw capabilities, FourCC codes and the mode lists.
It also reads the video ROM generically as Windows 98 maps it at linear C0000h:

- size and checksum from the option ROM header (55h AAh and the size in 512-byte blocks);
- CRC-32 of the image;
- the first four runs of at least 16 printable characters in the first 4 KB, with offsets.

The scan uses no vendor ROM layout, so the source can be reviewed for crossing. A log of a run with
a card's stock ROM contains that ROM's text and stays on the dirty side; of such a run only the
summary of decision WR-2 crosses. A log of a run with the clean ROM crosses with its driver and path
lines held (decision WR-1).

## Validation and limits

The local build and both gates are the build evidence, not proof of hardware correctness. Real-card
VALIDATE and WRENCH logs remain the final hardware evidence. 86Box results are emulator evidence
and must be reported separately, especially for virtual vertical-blank timing and bus throughput.

DAC port readback and CRTC flip-address port reads are intentionally absent pending the issue's
leak-review rules. Clean-room crossing, export-control pinning and baseline review are separate
remaining work. A successful build alone does not clear the source.
