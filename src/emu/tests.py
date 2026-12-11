#!/usr/bin/env python3
"""tests.py - emulator tests for the S3 Trio64-family VBIOS and the DOS tools (needs python3 and unicorn).

    python3 src/emu/tests.py --rom build/video/rein/86c764.vbi [--build build] [-k name] [-v]
                                   (--chip 764p, the default)
    make check                     (-t clean through suite.py on the ROMs built here, 86c764.vbi, and 86c765.vbi for the 765 group)
    make check ROM=<image> CHIP=764x

--rom takes the 64 KB image (make vbios builds it). The tools run with /V;
their output (NAME.LOG) and debug files (NAME.DBG, VGALOG.BIN) are kept in src/emu/logs (--logs).
Run against a stock BIOS with --stock: the tests tagged patch run there too and describe it. The tools are taken from
--build (run make first). Each test prints PASS, FAIL (with the reason) or SKIP, and a test that
judges many checks (VALIDATE's lines, the modes of vgaref.inc, VGATEST's 18 tests) a line per check
below it, indented, under the check's own name (validate.vga.mode_03h, vgatest.07, ...).
EXPECTED_FAIL names the tests and checks (fnmatch patterns) that need more than the ROM has now:
their failures report XFAIL with what they need, and one that passes XPASS. The exit code is 1 when
a test or check FAILs or XPASSes, so only a new failure, or a fix still listed there, fails the run;
the last line counts the results. On our ROM a SKIP that EXPECTED_SKIP does not list (the chip
model's, the memory size's and the tools' own SKIPs) is a FAIL too: a missing input (a tool not built,
NASM, build/fonts) does not leave a test out unseen. The emulator models the VGA/S3 registers, the card's video memory (1, 2 or 4 MB)
behind the banked A0000 window, and a virtual clock that drives the PIT, the BIOS tick and the
retrace bit (see vgaemu.py). It has no linear frame buffer (INT 15h AH=87h) and no real bus speed,
so the LFB lines and the banked write throughput stay with the hardware runs.

Tests
  post             the ROM initialises and hooks INT 10h into C000
  memsize_bank     (emulator only) POST after a warm boot that left bank 31 or 63 in the old bank fields
                   (CR35, CR51): the card's size still found (issue #355; EXPECTED_FAIL until the fix)
  validate_whole   VALIDATE whole (no /G), as RUNTESTS.BAT runs it, against VALIDATE /G of each group on
                   machines of their own: the same result lines with the same statuses (issue #331)
  s3tests_whole    the same for S3TESTS
  mclk_build       build.py --mclk (make MCLK=): the POST-23 examples 50, 54.9, 60, 69.8 and 70 MHz each
                   build an image whose POST loads the SR10/SR11 of that table and signs on with the
                   clock, SRA bit 7 (2-MCLK CPU writes) after POST and after mode 12h 1 at 50 and 54.9
                   MHz and 0 from 60 MHz on (issue #186), the FIFO M of 105h (2 MB) after 4F02h that
                   clock's (MODE-137); 49.9 and 70.1 MHz are refused (POST-22), so are 55,
                   56 and 57 MHz (POST-23, MCLK-SKIP).
                   Needs NASM and build/fonts (make fonts): without them a SKIP, a FAIL on our ROM
  dmt_timings      the DMT timings of vesaparm.py (DMT_* and the graphics modes using them) and of
                   VBE12_MODES against dmt113.py, the fixture typed in from VESA DMT 1.13: pixel clock,
                   porches with the borders, sync, totals, polarities; and the fixture's own sums
  rom.*            every test of rom_test.py (make vbios-test), on a machine of its own
  mode.00h-13h     INT 10h AH=00h for each standard mode: AH=0Fh, the BIOS data area (0040:0049h, 4Ah,
                   84h, 85h), text or graphics and the buffer address (GR06, AR10), the resolution the
                   CRTC, sequencer and attribute registers give, and the refresh rate of the IBM VGA
                   modes (70 Hz; 60 Hz for the 480-line modes 11h and 12h)
  dac.mode03       the 64 EGA colours a mode 03h set loads (each of rgbRGB adds 15h or 2Ah)
  dac.mode13       the 16 CGA colours and the 16 greys of the mode 13h default palette
  int10.state      AH=1Bh: the state block in mode 03h (Ralf Brown's list, table 00040)
  int10.state_cases AH=1Bh: the static functionality table, BX other than 0, exactly 64 bytes, a buffer
                   that wraps at FFFFh, the scan line code at 200/350/400 lines, the character blocks
                   and the save pointer state, the sequencer and CRTC indexes as found
  int10.pixel      AH=0Ch/0Dh: write and read pixels in every graphics mode, XOR, page 1 in mode 0Dh
  int10.gfx_text   AH=06h-0Ah, 0Eh, 13h and AH=05h pages in every graphics mode; CGA: both halves of
                   B800h, codes 80h-FFh from INT 1Fh
  int10.mono_colour AH=09h/0Ah in 06h and 11h: BL bits 6-0 do not count, the foreground 1 or 0Fh (B09-12)
  int10.cursor_off AH=01h: CH bits 6-5 = 01b gives CR0Ah/CR0Bh = 1Eh/00h, 10b/11b as given (B01-7)
  int10.cga_palette AH=0Bh: 0040:0066h, the border in mode 03h, background, border and palettes in
                   mode 04h and the same in 05h (B0B-13), the foreground in 06h, mode 0Dh, BH=02h
  int10.m3_calls   the milestone 3 calls in order (Superscape 3D Bench, milestone-calls.md OBS-M3):
                   AX=0013h erases the screen, five AX=1012h BX=0 CX=0100h load all 256 DAC entries
                   (table and registers kept), AX=0003h gives the registers and EGA colours of a fresh
                   mode 03h
  int10.m4_calls   the milestone 4 calls in order (Chris's 3D Benchmark, milestone-calls.md OBS-M4-320 and
                   OBS-M4-640): AX=1A00h, AH=12h BL=34h, mode 13h; 3 x 4F00h, 4F01h 100h and 101h (D0 = 1),
                   4F02h 101h with CR6A, CR35, CR51 bits 3-2 at bank 0 and CR31 bits 0, 3 set, AH=0Fh = 40h,
                   the program's own CR35 banking reaching bank 4; each run back to a fresh mode 03h, the
                   S3 registers and SR included (MODE-144)
  vbe              VBE 1.2 as milestone 4 needs it, one check per rule of spec C: 4F00h (VBE-20 to VBE-27,
                   the list of VBE12_MODES, a buffer that wraps at FFFFh, no 512-byte VBE2 block), 4F01h
                   101h, 100h and the refused numbers (VBE-30 to VBE-37), the functions outside
                   00h-03h, 05h-07h (VBE-3), 4F03h in standard and VESA modes (VBE12 6.5), 4F05h-4F07h refused
                   in mode 03h (VBE-6), refused 4F02h numbers (VBE-2, VBE-41), 4F02h of a standard mode
                   (BX = 0003h etc.) equal to AH=00h (VBE12 4, issue #223), the clear of all memory
                   and the bit 15 keep (VBE-43), the registers, timing and DAC after 4F02h 101h (VBE-44,
                   MODE-104 to MODE-136; the blank end at HT - 2, issue #50), the BIOS data, AH=0Fh = 40h and AH=00h AL=40h/C0h (VBE-45),
                   the same state after any mode (VBE-47), 4F05h and the far window function on every
                   bank, their refusals, the old CR35/CR51 bank fields, locks and indexes (VBE-5,
                   VBE-50 to VBE-57); 4F06h and 4F07h in 101h: locks and indexes, the old start fields
                   (CR31 bits 5-4, CR51 bits 1-0), CR43 bit 2 as offset bit 8, offset 0 refused
  vbe_modes        every VBE 1.2 mode the ROM lists, with 1, 2 and 4 MB, one check per mode
                   (vbe_modes.<mode>) against VBE12_MODES (the resolution and colours of VBE12 4, the
                   DMT and IBM timings): 4F01h's 40 bytes (D0 from the memory, D2, the pages, the
                   colour fields), 4F02h, the rate within 0.5 %, sync polarities, blank and sync
                   lengths, the vertical blank end at VT - 2 (issue #152), the clear, the BIOS data, 4F03h, AH=00h with AH=0Fh's number, 4F05h on every bank
                   (4 CR6A pages a bank in a planar mode), the text calls where D2 = 1 and none
                   elsewhere, refusals of the 2 MB modes on 1 MB, a fresh mode 03h after (MODE-144),
                   4F01h into a buffer that wraps at FFFFh; 4F06h (get, a wider line and its CRTC
                   offset, refusals, 0040:004Ah in 102h, back to the default at 4F02h) and 4F07h (the
                   start in CR0C/CR0D/CR69, the get, refusals) in the graphics modes, both refused in
                   the text modes
  vga_registers    every VGA mode in validate/vgaref.inc: the registers VGATEST establishes (MISC, FEAT,
                   CR00-18, vgamask) and the AH=1Bh state block equal the IBM reference; one check per
                   mode for the registers (vga_registers.03h) and one for the state block (...state)
  vga_palettes     default DAC after each mode set: 256-colour table (13h), CGA (04h-06h, 0Dh, 0Eh),
                   mono (07h, 0Fh: grey 2Ah for bit 3, 15h for bit 4), EGA (all others)
  mode_rules       (emulator only) SR01/02/04, GR00-08, AR00-14h and CR0E/CR0F after every standard
                   mode set (00h-03h at 200, 350 and 400 lines, 07h at 350 and 400) against MODE-17 to
                   MODE-28, one check per mode and scan line count; every parameter table entry of a VGA
                   mode set against the same rules, entries 00h-03h against TAB-31 (mode_rules.table)
  validate.<tag>   VALIDATE on every ROM and chip (a stock BIOS, a clean ROM, ours), one test per test
                   group of VALIDATE (/G <tag>, validate.asm header: post core vgamodes biosfn
                   vesamodes vesafn bench pass2), each on a machine of its own and with its own log
                   (VALIDATE-<TAG>.LOG): the other seven groups are SKIP lines, the ROM checksum line
                   is there in post alone and no version line anywhere (the identification string
                   is the ROM's own, spec A ROM-8), every check from a public source passes, one
                   check each (validate.<tag>.<category>.<check>; pass2 also validate.pass2.after_vesa):
                   no FAIL line, with or without a bit mask, and exit code 0, except the 4F02h clear
                   test on a BIOS that clears with the graphics engine, which the model does not run;
                   VALIDATE is chip-free: no line in the S3 category (issue #253), and every VGA and
                   Mode X line has a refresh prediction from the standard registers (no 'Hz m/0.0').
                   And every line judged has a negative control (<tool>.<tag>.negctl): a row of
                   NEG_CONTROLS, a test of its own (NEG_ELSEWHERE) or a reason none can fail it (NEG_NONE).
                   src/emu/suite.py (CI) runs each of these in a process of its own
  s3tests.<tag>    S3TESTS the same way, one test per group (post core vgamodes vesamodes vesafn bench
                   pass2 764 765; S3TESTS-<TAG>.LOG), one check each (s3tests.<tag>.<category>.<check>):
                   no FAIL line and exit code 0; vesamodes, vesafn, bench, 764 and 765 also at 1 MB
                   (_1mb). The chip groups 764 and 765 (issue #293): on another chip one SKIP line
                   alone; on theirs FIFO M lines, none WARN or FAIL on our ROM, and one SKIP line
                   for the planar and text modes
  negctl.<tool>.<tag>  the negative controls of VALIDATE's and S3TESTS's lines (issue #331), one test per
                   group: each fault of the group's NEG_CONTROLS rows in a run of its own (/S /G <tag>):
                   an INT 10h function a no-op, accepted with nothing done, an S3TESTS /O register
                   override after the mode sets, or a fixture (the ROM checksum, the MCLK PLL, ...); the
                   lines each row names are there and FAIL or WARN as it gives. The chip groups run on
                   their chip; group 765 also in suite.py's 765 group
  negctl_table     NEG_CONTROLS itself: groups, faults and patterns, and a no-op row for every INT 10h
                   function the ROM offers (AH=00h-1Ch, 4F00h-4F08h, 4F15h; NEG_NOOP_OK the others)
  tool_summary     every VALIDATE and S3TESTS run of every test (Machine.on_exit, tool_summary): the exit
                   code is 1 exactly when a line FAILs (2 when the environment check failed), the summary
                   counts the result lines in all and by category and the SKIP lines; this test shows
                   that a count one off, a FAIL line, a wrong exit code or a missing summary fails it
  validate_groups  VALIDATE /G: an unknown tag is a bad argument (exit code 1), tags are taken without
                   case, after a colon, as a comma list and from several /G; each group left out is
                   one SKIP line, and only the sections of the groups named run (the selections are
                   of the quick groups post, bench and biosfn)
  vbeshow           VBESHOW 101 runs; with /V the output is the same and VBESHOW.DBG is well formed; the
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
  vbeshow_text     VBESHOW in each VESA text mode 108h-10Ch, one check each (vbeshow_text.<mode>h): exit
                   code 0, the result line (columns x rows x 4 text, the rate within 0.5 % of VBE12_MODES,
                   the total lines), three D:INF lines and, while VBESHOW waits for its key, the white
                   frame, the 16 bars and the info box in the text buffer
  vgashow           VGASHOW lists its modes (00h-03h and 07h at 400 lines, 11h-13h) and runs them (/A, /R) with measured
                   refresh and line frequency (every mode at its IBM timing, stdshow_check); "VGASHOW 13" prints the result line (mode, resolution,
                   Hz, kHz, lines) and draws the same info centred on the screen (text modes on the
                   text screen, graphics modes as a black box with white 8x16 text); /V log
                   VGASHOW.DBG with D:TEST mode, D:INF info-box lines, D:REG and D:FRM records; all
                   PASS on the current ROMs (mono modes 07h/0Fh measured at 3B4h/3BAh)
  cgashow          CGASHOW /R /S /V: the CGA modes 00h-06h, the text modes at 200 lines (AH=12h BL=30h
                   AL=00h before every mode set, 8x8 cells), each at 70 Hz and 449 lines, the IBM
                   resolutions, 0040:0088h-0089h as before the run, a mode of another tool refused
  egashow          EGASHOW /R /S /V: 00h-03h and 07h at 350 lines (AL=01h, 8x14 and 9x14 cells) and
                   0Dh-10h, each at 70 Hz and 449 lines, as cgashow
  validate_vga     VALIDATE's VGA, Mode X and VGA BIOS function parts (built with nasm from the source
                   with the rest cut out): every test passes (registers, BIOS data, refresh, planar
                   memory, palettes, AH=01h-1Ch, AH=13h, CGA scroll, graphics XOR, AX=1120h-1124h, the
                   video save pointer table), only the known warnings of the mono palette in modes
                   07h and 0Fh; with /V the output is the same and VALIDATE.DBG is well formed
  validate_dac_retry VALIDATE's DAC checks with one DAC access corrupted by the model (vgaemu dac_fault):
                   AX=101Bh entry 39h read wrong once WARN 02, its write lost once WARN 04 (right after
                   the call again), lost every time FAIL 0001 ("again same"); mode 13h entry 68h lost
                   once WARN 04; no other line reports a DAC entry, /V has the D:DAC records; each case
                   runs only the group of its line (/G biosfn, /G vgamodes)
  validate_vlog    VALIDATE /V /G vesamodes,vesafn,bench: the ROM named (D:ENV VROMID=, CRC=), each result
                   line whole in D:RES, D:TEST VESA with the mode, the planar D:PLN/D:PPG records, clean
                   and with the card faults of 25 November 2026 (planar banks aliased, VRAM bit 15 of
                   the upper dword), register dumps follow; on the console the same output and D:RES
                   records (issue #106)
  s3tests_vlog     S3TESTS /V with the same groups and faults: the VRAM test's D:VRS (clean: no error;
                   faulty: lane 5 bit 15, adding up to the VRAM line) and D:PPG with CR6A = bank*4
  validate_vbe     VALIDATE's extra VBE function tests alone (4F00 capabilities vs 4F08, 4F04 per state mask,
                   invalid subfunctions, window B and 4F05h-4F07h in modes 03h and 13h and undefined
                   functions refused, 4F0A table layout, 4F10 DPMS states, 4F15 DDC): each of the
                   eight labels exactly once, and each result may be PASS or INFO on any ROM; one
                   AH=0Eh text line for each packed and direct colour mode, all PASS
  s3tests_ddcprobe S3TESTS /V's DDC wiring probe (issue #282): on the Trio32, Trio64 and Trio64V+ models
                   one D:DDC record (no CR6F, #267), eight D:DDCGOP records (GOP bit n toggled in the
                   CR5C found) and a D:DDC end record with CR55, CR5C and the DAC write index as
                   found; one D:DDC skip record on the other chips; CR55 and CR5C as found after the
                   run and the same log as without /V
  s3tests_override S3TESTS /O (issue #282) with /G vesamodes: the overrides (CR54=A7, CR31+04, SR15-80)
                   after every VESA mode set that returns 004Fh and every S3 mode set through AH=00h,
                   once per outermost call (not inside a nested mode set), never after a standard or
                   refused one; the override line, the INT 10h vector back at the end; '+' on AR
                   refused
  s3tests_vbe      S3TESTS's VBE function lines alone (window B and the standard modes in CR31, CR35,
                   CR51 and CR6A, 4F10h SR0D sync control, 4F14 S3 OEM functions with the refresh rates
                   measured, the DCLK VCO): each of the four once, PASS or INFO
  validate_winb    negative controls of VALIDATE's 'VBE window B, 4F05-4F07 in std modes' line, fixtures on
                   the INT 10h entry: window B and 4F06h/4F07h in modes 03h and 13h accepted with nothing
                   changed WARN 55, accepted with window A's bank (its mark in video memory) or CR13
                   changed FAIL 00A2 (bank=02(01))
  s3tests_winb     the same fixtures on S3TESTS's window B line: nothing changed PASS, CR6A and CR51
                   changed FAIL 00A2 (CR6A=02(01)), CR6A bits 7-6 flipped PASS
  s3tests_s3numbers  S3TESTS's lines '4F02 0049h/004Bh = AH=00 49h/4Bh' (S3M-4) and '4F02 0201h/0203h
                   = VESA 0101/0103' (S3M-7) alone: PASS with the ROM intact (WARN 02 on 0201h and
                   0203h, 4F03h 0101h/0103h: S3-2XX-2, Q-2026-12-05-1 open), and under fixtures on the
                   INT 10h entry each fail and warn bit (0049h refused FAIL 0007, 8201h clearing FAIL
                   0008, 0204h accepted FAIL 0020, 0201h refused WARN 01, an empty 4F01h 0203h block
                   FAIL 0004, 4F03h 0105h after 0203h FAIL 0010) and 4F03h 0201h after 0201h PASS
  validate_bench  VALIDATE's bench observation section alone: the 4F07 display start near
                   the end of memory and the planar 102h pages past 256 KB/plane PASS, and cleanup
                   still finds the mode 03 baseline of the standard registers (PASS; the S3 ones are
                   S3TESTS's cleanup since issue #253)
  s3tests_nochip  chipfind on PCI devices 8811h, 8813h and 8905h-890Fh (T64-ID-1, VP-ID-1, POST-44,
                   The PCI ID Repository), through S3TESTS's chip ID and MCLK lines: on 8811h and
                   8813h CR2E 10h/11h with CR2F 00h give the Trio32/Trio64 and a judged MCLK, on
                   8811h CR2F 40h, 41h, 54h and 55h (bit 6 set) the Trio64V+, 8905h and 890Fh the
                   Trio64V+ (8900h: nextname); CR2F 80h, CR2F 40h on 8813h, CR2E 12h and device 8910h
                   are not classified: chip n/a, the POST MCLK line INFO with the limit
                   n/a, the phase-2 MCLK test a SKIP and no result (no chip limit is judged); classified:
                   one phase-2 MCLK result and no SKIP. SKIP on a model that
                   is no 8811h chip (the Trio64V2, the Trio64UV+)
  s3tests_engine_fill  S3TESTS's engine fill speed lines (#157) alone: two S3 INFO lines with MCLKs a
                   pixel, the time and the MCLK, and a D:EFL record with ok=1; with the engine stuck
                   from the first fill both say 'engine did not finish' (D:EFL ok=0) and S3TESTS ends
                   cleanly; with 4F02h 101h a no-op one SKIP line. The values are not judged (the model
                   has no memory timing)
  s3tests_mclk_board  S3TESTS's POST and phase-2 MCLK lines on a Trio64 with CR2F 20h (86C764X): 70 MHz
                   is INFO with 'board max 70000' (T64-MEM-7, the owner's decision of 25 November
                   2026), 72.4 MHz and 70 MHz with CR2F 02h (86C764-P) WARN 02, 50 MHz PASS. SKIP on
                   the other chip models
  s3tests_cr54_reserved  S3TESTS group 764 when the reserved CR54 bits 2-0 read set (issue #311): a model
                   that shows bit 0 in 107h gives that line INFO with 'chip sets bits 2-0', /O CR54+01
                   (written, stored) WARN 02 on every FIFO M line. SKIP on the other chip models
  validate_pass2   VALIDATE's pass 2 alone, each VGA and Mode X line exactly once, with 4F02h a no-op
                   (every line names the refused call and fails with bit 80h), with 4F01h a no-op
                   (every line says no VESA mode was offered, pass 2 makes no 4F02h call and no line
                   fails with bit 80h), with 0111h reported without windowed access (D6, its lines
                   fall back to 0101h) and with a refusal of the second mode set of the mode 13h DAC
                   check (that line fails with bit 80h); these two fixtures share one run
  validate_resident_font  the environment check: with a resident INT 10h hook (a font loader as
                   DISPLAY.SYS in run 765_013; also behind VGALOG; in S3TESTS) an error that names
                   it, no test and exit code 2; with VGALOG alone 'Environment check OK'
  vgalog           VGALOG installs, writes the file header with the chip and ROM block (CR2D-CR30, CR36,
                   ROM size, SR10/SR11, the ROM version: what follows the sign-on's "reinVGA-") and
                   logs 32 bytes per call, returns the BIOS results with the caller's interrupt flag;
                   second install refused, /H, /U closes the file and unhooks (nothing logged after
                   it, a second /U refused); /M and /T files carry the same block
  vgalog_mem       VGALOG /M keeps the calls in memory (the text/pixel calls AH=02h,03h,08h,09h,0Ah,0Ch,
                   0Dh,0Eh,13h skipped but counted, nested BIOS calls with their depth,
                   registers in and out, SR10/SR11 and CR58-5A/6D after), /D writes them in call order
                   plus a VGALOGC1 part with the nine counts at the end and a VGALOGX1 part with
                   those made in an extended mode (the first 64 also kept as records: AH=0Eh in
                   101h is, in 03h it is not),
                   the S3 locks are put back, /U unhooks, /D afterwards is refused; /D commits the file
                   and resets the disk before it says it is written; a program's mode 07h and 03h
                   (M7.COM) loaded where /D runs next are logged
  vgalog_xl        VGALOG /M /XL installs with a 128 KB ring (4096 slots): the message says 4096 and
                   128 KB, /D then writes more than 1024 records (the default ring caps at 1024);
                   /XL without a memory mode is refused
  vgalog_trace     VGALOG /T: every OUT the BIOS makes in the mode sets AX=0003h and 4F02h 101h is in the
                   trace in order with its value, behind the marker of its call; other calls not traced,
                   INT 1 put back after each mode set, the trap flag clear on return
  vgalog_win       VGALOG /W: 4F01h's WinFuncPtr points to VGALOG, far calls through it set the bank the
                   BIOS's routine sets and return to the caller, the first 64 are records, all counted
                   with the BIOS's routine in the chip and ROM block; /U gives the BIOS's address back;
                   /M and /W together are refused (exit code 1, INT 10h not hooked)
  vgalog_post      VGALOG /P: after a program's 4F02h its own OUTs are traced in order (also after an
                   INT 21h), its mode 03h ends the trace, INT 1 put back; the trace stops by itself
                   after 12288 events and before 0F 01h (a protected mode switch)
  vgaregs          VGAREGS.COM and VGAREGSW.EXE (the Win32 one on a 32-bit CPU with the same register
                   model, vgaemu.run_pe32) write the same snapshot, keep indexes and locks, and
                   VGAREGSW /W logs register changes with their time (cursor registers ignored)
  vgaregs_pci      VGAREGS and VGAREGSW find PCI devices 8813h, 8905h-890Fh and 8900h (The PCI ID
                   Repository) on the model whose registers they borrow, and not 8910h
  vgaregs_plain    VGAREGS and VGAREGSW without a Trio64-family PCI device (#269): no SR or CR data
                   register written (no S3 lock touched), SR00-04, CR00-18 and GR00-08 read as the
                   model holds them, "--" for the rest, the same snapshot from both
  vgaregsw_index_race VGAREGSW (#344): a driver that moves the SR, CR or GR index between the tool's index
                   write and data read does not put another register's value in the snapshot or the watch
  vgaregsw_engine  VGAREGSW /E (#342): GP_STAT, SUBSYS_STAT, SR09 and the eleven BEE8h read-back registers
                   as the model holds them, with SR09 = 80h (MMIO only) cleared for the reads and put back;
                   a busy engine is not read back, a closed one (CR40 bit 0 = 0) not touched
  vgaregs_streams  VGAREGS /M on the Trio64V+ (#314): the Streams Processor registers of table A-6
                   from the emulator's model (vgaemu attach_streams) through the new MMIO by INT 15h
                   AH=87h, an MMSRC line and four MM81xx lines as the model holds them; mode 03h and
                   the locks as found after; without /M, and on the other chips, no MM line; all
                   registers FFFFFFFFh (nothing answers, #316): ", no answer" on MMSRC, no values
  streams_kept     (emulator only, Trio64V+/V2/UV+ models) the Streams Processor registers (#314) as
                   found after POST and after AH=00h 03h, 12h, 13h and 4F02h 101h, 8111h, 8114h: none
                   written (also not through the Trio64-type window), CR53 = 00h after each
  s3tests_streams_drift
                   S3TESTS group 765 on the Trio64V+ model with a Streams register that changes
                   between reads with no write (#325): MM81C0 bit 4 (no power-on value) as on the
                   STB, every line PASS and the INFO line 5 of 6 reads changed; MM8180 bit 24 (a
                   power-on value) WARN 02 on the mode lines it differs in
  s3tests_streams_none
                   S3TESTS group 765 on the Trio64V+ model when nothing answers at the new MMIO (#316):
                   every register FFFFFFFFh gives the INFO line "no answer at the new MMIO (MM81EC
                   FFFFFFFFh)" and one SKIP line for the mode lines
  ddcread          DDCREAD.COM (issue #282) with the emulator's MMFF20 and DDC2 monitor model (vgaemu
                   attach_ddc, DdcMonitor) on the Trio64V+, V2 and UV+: every pass reads the monitor's
                   128 bytes (sum 00, header ok); with no monitor NACK at A0h in every pass; on a board
                   gating the lines with CR5C bits 1-0 only passes 2, 4 and 5 (and 9 on the V2); passes
                   9 and 10 (I/O port) only on the V2, a SKIP line on the V+ and UV+ (CR6F not read,
                   #267); CR38/39/53/5C, SR0D/1C, the 3D4h index and MMFF20 left as found. On the
                   Trio32 and Trio64: nothing probed, exit 1
  vbe_ddc          (emulator only, Trio64V+/V2/UV+ models) 4F15h with the same model: with a monitor BL=00h
                   reports DDC2 and BL=01h returns the monitor's 128 bytes (A0h, then A1h); without one
                   no DDC level and no EDID; registers that are not outputs, MMFF20's lines, CR53 and
                   CR6F as found (part C VBE-100 to VBE-113, VBE-121 to VBE-127); SKIP on the Trio32
                   and Trio64 models and on a BIOS without VBE/DDC. Expected to fail on the V2 and UV+
                   models, which this image does not serve (CHIP_EXPECTED_FAIL)
  vbe_ddc_more     (emulator only, --chip 765) a monitor that stretches SCL still gives the EDID, one that
                   holds SCL LOW for good makes BL=01h fail without a hang; 86c765.vbi on the Trio64 model
                   answers as a board without DDC lines (VBE-84, VBE-104)
  vbeshow_picture  VBESHOW's picture in 101h, 111h, 112h and 102h, with and without /L: the frame, the
                   16 bars and the checkers, or the 1-pixel lines (issue #331)
  vbeshow_list     VBESHOW with no argument: every mode of 4F00h's list with its resolution
  vgaregs_append   a second VGAREGS run keeps the first snapshot and appends one of the same layout
  runtests_bat     RUNTESTS.BAT read as text: every file it writes zipped and nothing else, the header
                   names them, every DOS tool runs (RUNTESTS_NOT_RUN apart), VGALOG /M, /D, /U in turn
  s3tests_q        S3TESTS /Q /G vesafn: the VRAM test one SKIP line, every other line as without /Q
  nextname         NEXTNAME.COM names RUNTESTS' next archive, RESULTS\\<code>_<nnn>.ZIP, in ZIPNAME.BAT: the
                   modelled chip's code, 001 first, the highest nnn + 1 (other names ignored), a stale
                   ZIPNAME.BAT deleted and 999 refused with exit 1, the file committed
  mono             (emulator only) monochrome addressing: mode 07h from colour and back (CRTC port, MISC,
                   equipment word bits 4-5, BDA), the grey of attributes 00h/07h/0Fh in 07h (00/2A/3F),
                   text output, cursor and scrolls at B000, 350 lines,
                   mode 0Fh pixels and characters, every DCC table pair through AX=1A01h/1A00h, a mixed
                   sequence of mono and colour mode sets
  lines200         (emulator only) modes 00h-03h at 200 lines (AH=12h BL=30h AL=00h): the registers of
                   Ferraro Table 9.6's 200-line columns, the BIOS data (8-line characters), the CGA
                   palette and the 8x8 font in plane 2, one check per mode; AX=1112h/1111h there
                   (display end rows x H x 2 - 1); AL=02h gives 400 lines again, and 07h has no
                   200-line form
  display_switch   AH=12h BL=35h: AL=02h saves at most 128 bytes at ES:DX and AL=03h restores mode 03h
                   after a mode 13h set; AL=12h; AL=01h, 04h and 80h change nothing (VALIDATE checks
                   the same on the card; the 3C3h board case is in rom_test wake3c3, issue #143)
  video_state      AH=1Ch: the sizes per class, a save and a restore for every CX 1-7 (only the classes
                   chosen come back; nothing written past BX x 64 bytes; the save changes nothing; video
                   memory, the timer and the keyboard pointers kept), latches and indexes, MISC and the
                   CRTC port of 07h restored in 03h, CX = 0, a buffer that wraps at FFFFh, AX=1C03h
  vbe_state        4F04h: the sizes per CX 0-0Fh, DL=03h refused, a CX=0Fh save and restore in 101h, 103h,
                   102h, 03h, 107h and the direct colour 10Dh, 112h, 117h (those that fit) over another
                   mode (VGA and S3 registers with CR67, SR15, SR18, 4AE8h, DAC, BIOS data, timing,
                   the S3 keys as found, SR15 bit 5 pulsed), CX=08h restoring the S3 registers alone
  vbe_winfunc      the far window function of 4F01h in the planar 102h, 104h and the direct colour 111h,
                   112h, with 1, 2 and 4 MB: set and get of the first, second and last position (CR6A
                   x 4 in planar), the registers kept, a position past the last ignored (VBE-56, VBE-54)
  int10.edges      AH=13h AL=02h/03h (attribute bytes) in modes 12h and 13h: glyphs in their colours,
                   the cursor (B13-2, B13-9, B13-7); AX=1012h past entry FFh in one run and entry by
                   entry (CX = 272), with grey summing (B1012-2)
  775_writes        (emulator only, Trio64V2 model) the datasheet rules about writes (docs/chip-rules.md):
                   CR26 = 00h after CR39 = A5h on every mode set, with CR23 = 00h at that moment although
                   CR23 was 5Ah before the mode set (V2-REG-5, p19), CR40 bit 0 and CR66 bit 0 changed
                   only with the screen off or in vertical retrace (V2-REG-6); modes 03h, 12h, 13h, 101h,
                   111h, 112h
  engine_init      (emulator only, Trio64V+/UV+/V2 models) a BIOS that uses the graphics engine writes
                   BEE8h index D and E before its first command (ENG-1); skipped when it uses none
  engine_model     (emulator only) the graphics engine model (engine.py), driven through OUT/IN as a ROM
                   would: one rectangle fill of all lines clears every MB of video memory and the
                   packed window shows it, GP_STAT busy then idle, scissors, the -X/-Y directions, XOR
                   through the write mask, 16 bits a pixel, CR40 bit 0 closing the ports, a stuck engine
                   and its reset, and an EngineError for what the model does not cover; BitBLT in
                   the four directions over overlapping rectangles (a direction against the overlap
                   smears, as on the chip), with XOR through the write mask; colour expansion through
                   PIX_TRANS in 8 and 16-bit transfers, byte swap on and off, a transparent background,
                   the scissors, GP_STAT busy until the last write, and the errors around a transfer
  engine_clear     (emulator only) 4F02h in every VESA graphics mode that fits, with 1, 2 and 4 MB, A5h in
                   memory first: all of video memory cleared by one graphics engine fill (MODE-151, issue
                   #72), CR50, 4AE8h and CR40 bit 0 afterwards as a set with bit 15 (no clear) leaves
                   them, which keeps memory and runs no fill; with the engine stuck the CPU clears
                   instead, the engine is reset and CR6A, CR50, 4AE8h, CR40 bit 0 are as with it
                   working (101h, 111h, 102h, 104h at 1, 2 and 4 MB)
  -t cga,vbe       run only the tests with one of these categories (TAGS: mda cga ega vga vbe s3 rom
                   patch 765 764 call tools card emu vram cleanroom clean vendor; --list shows them;
                   vram = depends on the memory size; cleanroom/clean = every expected value from a public
                   source or pure observation, no expectation or tolerated line from a vendor BIOS image,
                   so the test may cross to the clean side (a clean-room distribution runs
                   -t clean); vendor = the test carries vendor-derived material and stays on the dirty side)
  driver_putback   (emulator only) a display driver that puts its own MISC (2Fh) and CR58 (12h) back
                   at the mode set's first 4AE8h/9AE8h access (Windows 98 on the Trio64V+, issue #220):
                   AX=0083h from 4F02h 114h still gives MISC 67h, CR58 bit 4 = 0 and 70 Hz
  csel2            (emulator only) clock select 2 (MISC bits 3-2 = 10b) has no defined clock source:
                   frame() returns all None (VALIDATE's predict answers AX=0 "unknown" there) and the
                   retrace bit of 3DAh never asserts; with mode 03h's clock select it does
  v2_subsys        (emulator only, Trio64V2 model) V2-PCI-1: CR37 bit 2 powers up 1, so a PCI read of
                   2Ch before the BIOS clears it returns the ROM bytes C000:0040-0043, not CR81-CR84;
                   after POST (the BIOS copied C0040-C0043 to CR81-CR84 and cleared the bit) 2Ch is
                   CR81-CR84
  tool_locks       VBESHOW, VGASHOW, EGASHOW and CGASHOW with /V, and VALIDATE and S3TESTS /V /G post,
                   each on a locked card and with the S3 keys open: SR08 bits 3-0, CR38 and CR39 after
                   the run as before it (issue #225: the /V register dump left them unlocked)
  tool_cr6f        no tool reads CR6F on the Trio64V+ (VGAREGS and /V dumps show "--"; issue #267: on the STB
                   Powergraph 64 a CR6F read leaves CR38 = CR39 = 10h until POST); on other models the dumps
                   read it, and chipfind (NEXTNAME) on the Trio64V2 only
  sr8_readback     (emulator only, Trio64 model) T64-REG-1/#237: SR8 bits 7-4 are reserved and do not
                   read back as written on the 86C764X (06h written reads 46h); bits 3-0, the lock
                   key, read back as written
  window_map       (emulator only) the A0000h window follows GR06 bits 3-2: off in mode 03h (a CPU
                   read gives FFh after a write, as on the card), on in mode 13h
  sr8_lock         (emulator only, every chip model) REG-4: a write to SR9+ while SR8 does not hold
                   the unlock key xxxx0110b is dropped, the Trio64V2 included (CLK-3; the V2 book
                   does not redefine SR8); bits 3-0 of SR8 are the key, bits 7-4 don't-care
  --chip 775|765|767|764|764x|764p|732   the chip of the model by its S3 part number (default 764p, the Trio64 86C764-P)
  --vram 1|2|4     the video memory size in MB (CR36 and Machine.vram: 2 the card, 4 the chip maximum,
                   1 the smallest). The BIOS finds the size at POST; the model answers with the size given
                   here and keeps that many megabytes behind the banked A0000 window (no LFB)
  -j N             run N tests at a time in separate processes (make check uses every CPU); each
                   process runs POST once and starts every machine from a snapshot of it (POST_CACHE)
  --tests a,b      run these tests in this order; -x stops at the first failure
  --noop SPEC      mutation test: INT 10h calls matching SPEC return unchanged
  --profile FILE   per test: the INT 10h calls and the ROM bytes it executes or reads
  --call-limit N   instructions an INT 10h call of a test may take (default 50 million)
  --coverage FILE  records the ROM bytes all tests execute and read, for src/emu/codemap.py (test coverage)
  dos_exe          the emulated DOS runs an MZ program built with nasm: relocation, memory blocks
                   (62h/4Ah/48h), and an INT 21h hook that turns the program's own AH=4Ch into AH=31h
  vgatest          VGATEST.EXE from standards/VGATEST2.ZIP (allowlisted public material, in
                   the repository; SKIP without it) runs with its IBM
                   reference tables (.COL/.MON)
                   on the disk and a colour display attached: all 18 tests with -f, error file OUT.TXT.
                   One check per test (vgatest.01-18): only test 13 may have error lines, the model's
                   (3C2h read bits, ISR1/retrace timing; the model delivers no INT 8); the summary
                   line counts the tests with errors. No-op controls for AH=00h/06h/09h must fail
                   tests 1/5/6, so the suite drives the mode set, the scroll and the char write/read-back
                   that bios-rules B00-5, B06-8 and B09-6 cite
"""
import argparse, fnmatch, os, re, shutil, struct, subprocess, sys, tempfile, time, zipfile, zlib
from typing import Any, Callable

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from dmt113 import DMT  # noqa: E402
from vgaemu import STREAMS_REGS, ComResult, DdcMonitor, Machine, Engine, EngineError, REGNAMES, CHIPS, CHIP_CODES, CHIP_CR2F, chip_ids, budget_msg  # noqa: E402
from unicorn import UC_HOOK_CODE, UC_HOOK_INSN, UC_HOOK_MEM_READ, UC_HOOK_MEM_WRITE  # noqa: E402
from unicorn.x86_const import (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_ESI, UC_X86_REG_EDI,  # noqa: E402
                               UC_X86_REG_AX, UC_X86_REG_CX, UC_X86_REG_EBP, UC_X86_REG_IP, UC_X86_REG_SI, UC_X86_REG_DI, UC_X86_REG_BP,
                               UC_X86_REG_DS, UC_X86_REG_ES, UC_X86_REG_EFLAGS,
                               UC_X86_REG_BX, UC_X86_REG_DX, UC_X86_REG_CS, UC_X86_REG_SS, UC_X86_REG_SP,
                               UC_X86_INS_IN, UC_X86_INS_OUT)

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(os.path.dirname(HERE))   # this file is src/emu/tests.py
TOOLS = os.path.join(REPO, 'src', 'tools')
ROMS = os.path.join(REPO, 'src', 'roms')
# the font tables of our ROMs are dirty-side and imported only by the dirty-*.py
# fragments; the clean runner does not need them.
# SRC is the repository root (legacy name used throughout this file for path joins)
SRC = REPO


# the assembler for the tests that build code (--nasm, make NASM=...): $NASM, else the bundled NASM 3.02
# of the Makefile (nasm/nasm-3.02/nasm) when it is unpacked, else nasm from PATH; main() refuses
# another version than 3.02 (nasm 3.01 assembles "jmp near" as a short jump)
NASM_LOCAL = os.path.join(REPO, 'nasm', 'nasm-3.02', 'nasm')
NASM = os.environ.get('NASM') or (NASM_LOCAL if os.path.isfile(NASM_LOCAL) else 'nasm')


class Skip(Exception):
    pass


def check(cond: object, msg: str) -> None:
    if not cond:
        raise AssertionError(msg)


# ---------------------------------------------------------------- reference data from vgaref.inc
def read_vgaref() -> tuple[list[tuple[int, int, list[int], list[int]]], bytes]:
    t = open(os.path.join(TOOLS, 'validate', 'vgaref.inc')).read()
    lines = [l.strip() for l in t.split('\n')]
    ents = []
    i = 0
    while i < len(lines):
        l = lines[i]
        if l.startswith('db') and 'mode, memtype' in l:
            f = l.split(';')[0].split()[1].split(',')
            mode, memtype = int(f[0], 16), int(f[1], 0)
            regs = [int(x, 16) for x in lines[i + 2].split(';')[0][3:].split(',')]
            ds = [int(x, 16) for x in lines[i + 3].split(';')[0][3:].split(',')]
            ents.append((mode, memtype, regs, ds))
            i += 4
        else:
            i += 1
    k = t.index('dac_col:')
    dac = []
    for l in t[k:].split('\n')[1:]:
        l = l.strip()
        if not l.startswith('db'):
            break
        dac += [int(x, 16) for x in l[2:].split(',')]
    return ents, bytes(dac)


def ega(i: int) -> tuple[int, int, int]:
    c = lambda hi, lo: (0x2A if i & hi else 0) + (0x15 if i & lo else 0)
    return (c(4, 0x20), c(2, 0x10), c(1, 8))


def mono(i: int) -> int:
    """The mono palette grey of DAC entry i (modes 07h, 0Fh): 2Ah for bit 3 (video), 15h for bit 4."""
    return (0x2A if i & 8 else 0) + (0x15 if i & 0x10 else 0)


def cga(i: int) -> tuple[int, int, int]:
    n = 0x15 if i & 0x10 else 0
    r, g, b = (0x2A if i & 4 else 0) + n, (0x2A if i & 2 else 0) + n, (0x2A if i & 1 else 0) + n
    if (i & 0x17) == 6:
        g = 0x15
    return (r, g, b)


# ---------------------------------------------------------------- helpers
# One POST snapshot per process, keyed by (chip, memory size, ROM): Ctx.machine starts every Machine
# from it instead of running the ROM initialisation again (Machine.post_snapshot/load_post_snapshot).
# Off when coverage, a profile, a call list or a noop mutation is recorded (POST_CACHE_OFF): those
# must see POST run in the machine under test. With -j, main() primes the cache before the worker
# processes are forked, so they inherit it.
POST_CACHE: dict[tuple[str, Any, bytes], dict[str, Any]] = {}
POST_CACHE_OFF = False
ROM_POST_CACHE: dict[tuple[Any, ...], dict[str, Any]] = {}     # the same for rom_test's Recorder (_rom_test)
# one result line: (name, status, detail)
Result = tuple[str, str, str]


class Ctx:
    def __init__(self, rom: str, build: str, verbose: bool, logs: str) -> None:
        self.rom = open(rom, 'rb').read()
        self.build = build
        self.verbose = verbose
        self.logs = logs
        # which ROM of the dirty side's this is, if any: the clean tests do not ask; identify_rom (a
        # dirty-*.py hook, a no-op here) sets these for the dirty tests (leak review of 21 November 2026)
        self.ours = self.vours = self.tours = False
        identify_rom(self)
        os.makedirs(logs, exist_ok=True)
        self.subs: list[Result] = []    # (name, status, detail) of the running test's checks (sub)

    def sub(self, name: str, status: str, detail: object = '') -> None:
        """One result of a test that judges many checks (VALIDATE's lines, the modes, VGATEST's
        tests): PASS, FAIL or SKIP under its own name, so that EXPECTED_FAIL can name one check."""
        self.subs.append((name, status, ' '.join(str(detail).split())))

    def checks(self, prefix: str) -> tuple[Callable[[str, object, str], None], Callable[[], None]]:
        """Named checks of a test, one result each (c.sub): chk(name, cond, what) records what as a
        failure of prefix.name when cond is false; report() gives each name PASS or FAIL with its
        failures, in the order the names were first checked."""
        fails: dict[str, list[str]] = {}

        def chk(name: str, cond: object, what: str) -> None:
            fails.setdefault(prefix + '.' + name, [])
            if not cond:
                fails[prefix + '.' + name].append(what)

        def report() -> None:
            for name, f in fails.items():
                self.sub(name, 'FAIL' if f else 'PASS', '; '.join(f))
        return chk, report

    def save(self, name: str, res: ComResult) -> None:
        """Keep a tool run in the log folder: NAME.LOG (stdout and stderr) and every file it created or
        changed. A file put on the disk before the run (files=) and left as it was is not kept: it is
        input, not a log (VGATEST's IBM tables are not of a kind the return export allows, RX-14)."""
        with open(os.path.join(self.logs, name + '.LOG'), 'wb') as f:
            f.write(bytes(res.stdout))
            if res.stderr:
                f.write(b'\r\n--- stderr ---\r\n' + bytes(res.stderr))
        for fn, data in res.files.items():
            if res.given.get(fn) == bytes(data):
                continue
            with open(os.path.join(self.logs, name + '-' + fn if not fn.startswith(name) else fn), 'wb') as f:
                f.write(bytes(data))

    def machine(self, keys: list[int] | None = None) -> Machine:
        if POST_CACHE_OFF:
            m = Machine(self.rom, keys)
            m.post()
            return m
        key = (Machine.chip, Machine.vram, self.rom)
        snap = POST_CACHE.get(key)
        if snap is None:
            m = Machine(self.rom, keys)
            m.post()
            POST_CACHE[key] = snap = m.post_snapshot()
            return m
        m = Machine(self.rom, keys)
        m.load_post_snapshot(snap)
        return m

    def tool(self, name: str) -> bytes:
        p = os.path.join(self.build, name)
        if not os.path.exists(p):
            raise Skip('%s not built (run make)' % p)
        return open(p, 'rb').read()


# a test: its note for the result line, or None
TestFn = Callable[[Ctx], str | None]


def has_verbose() -> bool:
    return os.path.exists(os.path.join(TOOLS, 'common', 'vdebug.inc'))


def check_dbg(dbg: bytes | bytearray | None, name: str) -> list[str]:
    """A /V debug file: first line D:ENV NASM=<version>, every line a D: record, INT 10h records balanced, ends with D:END lost=0."""
    check(dbg is not None, '%s was not created' % name)
    assert dbg is not None
    lines = dbg.decode('latin1').split('\r\n')
    if lines and lines[-1] == '':
        lines.pop()
    check(lines, '%s is empty' % name)
    check(lines[0].startswith('D:ENV NASM=') and
          re.fullmatch(r'[0-9]+(\.[0-9]+)+', lines[0][len('D:ENV NASM='):]),
          '%s: first line %r, expected D:ENV NASM=<version>' % (name, lines[0]))
    bad = [l for l in lines if not l.startswith('D:')]
    check(not bad, '%s: line without D: tag: %r' % (name, bad[:1]))
    n_in = sum(1 for l in lines if l.startswith('D:I10>'))
    n_out = sum(1 for l in lines if l.startswith('D:I10<'))
    check(n_in == n_out, '%s: %d INT 10h calls but %d returns' % (name, n_in, n_out))
    check(lines[-1] == 'D:END lost=0', '%s: last line %r, expected D:END lost=0' % (name, lines[-1]))
    for l in lines:
        if l.startswith('D:I10<') and 'T=' in l:
            t = int(l.split('T=')[1])
            check(t < 50_000_000, '%s: implausible call duration %r' % (name, l))
    return lines


# ---------------------------------------------------------------- tests
def rom_header_errors(rom: bytes) -> list[str]:
    """What is wrong with the option ROM header, read without running a byte of the ROM (PCI Local Bus
    Specification 2.3, 6.3.1): 55AAh, the size in 512-byte units, a byte sum of 0 over that size, and a
    PCI data structure ('PCIR', S3's vendor ID 5333h, an image length equal to the size byte, code type 0,
    x86). The class code is not checked: some BIOSes store it as 03h 00h 00h, base class first, against
    the specification's order."""
    errs = []
    if rom[:2] != b'\x55\xAA':
        return ['no 55AAh signature']
    size = rom[2] * 512
    if size == 0 or size > len(rom):
        return ['size byte %02Xh: %d bytes, the image has %d' % (rom[2], size, len(rom))]
    if sum(rom[:size]) & 0xFF:
        errs.append('byte sum over %d bytes is %02Xh, not 00h' % (size, sum(rom[:size]) & 0xFF))
    pcir = struct.unpack_from('<H', rom, 0x18)[0]
    if pcir + 24 > size or rom[pcir:pcir + 4] != b'PCIR':
        return errs + ['no PCIR structure at %04Xh' % pcir]
    vendor, _dev = struct.unpack_from('<HH', rom, pcir + 4)
    if vendor != 0x5333:
        errs.append('PCIR vendor %04Xh, not 5333h' % vendor)
    if struct.unpack_from('<H', rom, pcir + 0x10)[0] * 512 != size:
        errs.append('PCIR image length %d bytes, the size byte says %d'
                    % (struct.unpack_from('<H', rom, pcir + 0x10)[0] * 512, size))
    if rom[pcir + 0x14] != 0:
        errs.append('PCIR code type %02Xh, not 00h (x86)' % rom[pcir + 0x14])
    return errs


def hang_rom() -> bytes:
    """A 32 KB option ROM that hooks INT 10h, as a real one does early in POST, and then loops forever:
    POST must not count as passed for it."""
    code = (b'\xFA'                                     # cli
            b'\x31\xC0\x8E\xD8'                         # xor ax,ax ; mov ds,ax
            b'\xC7\x06\x40\x00\x00\x01'                 # mov word [40h],0100h
            b'\xC7\x06\x42\x00\x00\xC0'                 # mov word [42h],C000h
            b'\xEB\xFE')                                 # jmp $
    rom = bytearray(0x8000)
    rom[0:3] = b'\x55\xAA\x40'
    rom[3:5] = b'\xEB\x1B'                                 # jmp 0020h
    rom[0x20:0x20 + len(code)] = code
    rom[0x100] = 0xCF                                       # the hooked INT 10h: iret
    rom[-1] = -sum(rom) & 0xFF
    return bytes(rom) + bytes(0x8000)


def t_post(c: Ctx) -> None:
    """The ROM header is valid without running it, POST returns to its caller and leaves INT 10h at
    C000h; and a ROM that hooks INT 10h and then hangs fails POST here."""
    errs = rom_header_errors(c.rom)
    check(not errs, 'ROM header: ' + '; '.join(errs))
    m = Machine(c.rom)
    seg, off = m.post()
    check(seg == 0xC000, 'INT 10h vector %04X:%04X, expected C000:xxxx' % (seg, off))
    try:
        Machine(hang_rom()).post(limit=200_000)
    except RuntimeError as e:
        check('did not return' in str(e) and 'C000:0031' in str(e), 'hanging ROM: unexpected error %s' % e)
    else:
        raise AssertionError('a ROM that hooks INT 10h and then loops passed POST')


def t_mclk_build(c: Ctx) -> str:
    """build.py --mclk: the PLL setting of each POST-23 example (spec A) is what POST loads into
    SR10/SR11, and the sign-on shows its clock; requests outside 50-70 MHz are refused (POST-22), and
    so are 55, 56 and 57 MHz (POST-23, decision MCLK-SKIP).
    SRA bit 7 (2-MCLK CPU writes) after POST (mode 03h) and after mode 12h is 1 below 57 MHz and 0
    from there on (T32/64 SRA; POST-20; mode/s3regs.inc; issue #186). The display FIFO M after 4F02h
    105h with 2 MB follows the MCLK (MODE-137: floor(128 x MCLK / (9 x 65.15 MHz)) - 1), and in the
    Trio64V+ image (--chip 765, on that model) the M of 117h in MCLKs (issue #293). The model has 2 MB
    whatever --vram says: the M values are the 2 MB ones (issue #331)."""
    nasm = need_nasm()
    fonts = os.path.join(c.build, 'fonts')
    if not os.path.isdir(fonts):
        raise Skip('%s not found (make fonts)' % fonts)
    build = os.path.join(REPO, 'src', 'rom', 'build.py')
    # POST-23: the asked MHz, SR10, SR11, the sign-on's MHz, SRA bit 7 (POST-20) and the FIFO M of
    # 105h with 2 MB (MODE-137, 1024x768 at 65.15 MHz, a byte a pixel)
    table = ((50, 0x41, 0x28, '50.1', 0x80, 9), (54.9, 0x41, 0x2C, '54.9', 0x80, 10), (60, 0x42, 0x41, '60.0', 0, 12),
             (69.8, 0x22, 0x25, '69.8', 0, 14), (70, 0x27, 0x56, '70.0', 0, 14))
    saved_mb = Machine.vram
    Machine.vram = 2
    try:
        _mclk_build_runs(c, nasm, fonts, build, table)
    finally:
        Machine.vram = saved_mb
    return '%d clocks as POST-23, out of range and 55-57 MHz refused' % len(table)


def _mclk_build_runs(c: Ctx, nasm: str, fonts: str, build: str, table: tuple[tuple[Any, ...], ...]) -> None:
    """t_mclk_build's builds and checks, with the model at 2 MB."""
    with tempfile.TemporaryDirectory() as tmp:
        out = os.path.join(tmp, 'mclk.vbi')
        for mhz, sr10, sr11, shown, sra7, fifo_m in table:
            subprocess.run([sys.executable, build, '--nasm', nasm, '--fonts', fonts, '-o', out,
                            '--sha', '00000000', '--mclk', str(mhz)], check=True, capture_output=True)
            m = rom_test.Recorder(open(out, 'rb').read())     # records the sign-on's teletype text
            m.post()
            got = (m.r['seq'][0x10], m.r['seq'][0x11])
            check(got == (sr10, sr11), '--mclk %s: SR10/SR11 = %02Xh/%02Xh after POST, expected'
                  ' %02Xh/%02Xh (POST-23)' % ((mhz,) + got + (sr10, sr11)))
            sra = m.r['seq'].get(0x0A, 0)
            check(sra & 0xBF == sra7, '--mclk %s: SRA = %02Xh after POST, expected bit 7 = %d, bits 5-0 = 0'
                  ' (POST-20)' % (mhz, sra, sra7 >> 7))
            m.far_call(b'\xB8\x12\x00\xCD\x10\xF4')
            sra = m.r['seq'].get(0x0A, 0)
            check(sra & 0x80 == sra7, '--mclk %s: SRA = %02Xh after mode 12h, expected bit 7 = %d (issue #186)'
                  % (mhz, sra, sra7 >> 7))
            text = m.tty.decode('ascii', 'replace')
            check(' %sMHz\r\n' % shown in text, '--mclk %s: sign-on %r, expected %s MHz' % (mhz, text, shown))
            m.far_call(b'\xB8\x02\x4F\xBB\x05\x01\xCD\x10\xF4')
            cr54 = m.r['crtc'].get(0x54, 0)
            check(cr54 == fifo_m << 3, '--mclk %s: CR54 = %02Xh after 4F02h 105h, expected %02Xh (FIFO M %d,'
                  ' MODE-137)' % (mhz, cr54, fifo_m << 3, fifo_m))
        # the Trio64V+ image (--chip 765) counts M in MCLKs (issue #293): 117h with 2 MB, M =
        # floor(128 x MCLK / 130.30 MB/s) - 9, from 40 at 50.11 MHz to 59 at 70 MHz
        saved = Machine.chip
        Machine.chip = 'vplus'      # vplus: the S3 86C765; trio64: the 86C764 (vgaemu.CHIPS)
        try:
            for mhz, fifo_m in ((50, 40), (70, 59)):
                subprocess.run([sys.executable, build, '--nasm', nasm, '--fonts', fonts, '-o', out, '--chip', '765',
                                '--sha', '00000000', '--mclk', str(mhz)], check=True, capture_output=True)
                m = rom_test.Recorder(open(out, 'rb').read())
                m.post()
                m.far_call(b'\xB8\x02\x4F\xBB\x17\x01\xCD\x10\xF4')
                cr54, want = m.r['crtc'].get(0x54, 0), rom_test.fifo_cr54(fifo_m)
                check(cr54 == want, '--chip 765 --mclk %s: CR54 = %02Xh after 4F02h 117h, expected %02Xh (FIFO M %d'
                      ' MCLKs, issue #293)' % (mhz, cr54, want, fifo_m))
        finally:
            Machine.chip = saved
        for mhz, rule in ((49.9, 'POST-22'), (70.1, 'POST-22'), (55, 'POST-23'), (56, 'POST-23'), (57, 'POST-23')):
            r = subprocess.run([sys.executable, build, '--nasm', nasm, '--fonts', fonts, '-o', out,
                                '--mclk', str(mhz)], capture_output=True, text=True)
            check(r.returncode != 0 and rule in r.stderr,
                  '--mclk %s: not refused (exit %d, %r)' % (mhz, r.returncode, r.stderr))


def read_vgamask() -> list[int]:
    """vgaref.inc's vgamask: 1 where vgaref holds a value VGATEST establishes (MISC, FEAT, CR00-18)."""
    t = open(os.path.join(TOOLS, 'validate', 'vgaref.inc')).read()
    k = t.index('vgamask:')
    return [int(x) for x in t[k:].split('\n')[1].split(';')[0].strip()[3:].split(',')]


def t_vga_registers(c: Ctx) -> str:
    """Every mode of vgaref.inc: the registers VGATEST establishes (vgamask: MISC, FEAT, CR00-18) and
    the AH=1Bh state block equal the IBM reference after the mode set. One check per mode for the
    registers (vga_registers.<mode>h[.350]) and one for its state block (...state)."""
    ents, _ = read_vgaref()
    mask = read_vgamask()
    m = c.machine()
    for mode, memtype, regs, ds in ents:
        tag = '%02Xh%s' % (mode, ' 350' if memtype & 0x80 else '')
        name = 'vga_registers.%02xh%s' % (mode, '.350' if memtype & 0x80 else '')
        if memtype & 0x80:
            m.int10(0x1201, bx=0x30)
        m.int10(mode)
        snap = m.snapshot()
        errs = ['%s=%02X(%02X)' % (REGNAMES[j], a, e) for j, (a, e) in enumerate(zip(snap, regs))
                if mask[j] and a != e]
        c.sub(name, 'FAIL' if errs else 'PASS', '%s: %d differences: %s' % (tag, len(errs), ' '.join(errs[:12]))
              if errs else '')
        sb = m.state_block()[4:51]
        errs = []
        for j, (a, e) in enumerate(zip(sb, ds)):
            off = j + 4
            if off in (0x26, 0x2D):                          # model artefacts (equipment, flags)
                continue
            if a != e:
                errs.append('DS+%02X=%02X(%02X)' % (off, a, e))
        c.sub(name + '.state', 'FAIL' if errs else 'PASS', '%s: %d differences: %s' % (tag, len(errs), ' '.join(errs[:12]))
              if errs else '')
        if memtype & 0x80:
            m.int10(0x1202, bx=0x30)
    return '%d modes' % len(ents)


MODE_RULE_PALETTE = {          # MODE-24: AR00-0Fh of the modes with a palette of their own
    0x04: [0x00, 0x13, 0x15, 0x17, 0x02, 0x04, 0x06, 0x07] + list(range(0x10, 0x18)),
    0x06: [0x00] + [0x17] * 15, 0x07: [0x00] + [0x08] * 7 + [0x10] + [0x18] * 7,
    0x0F: [0x00, 0x08, 0x00, 0x00, 0x18, 0x18, 0x00, 0x00, 0x00, 0x08, 0x00, 0x00, 0x00, 0x18, 0x00, 0x00],
    0x11: [0x00] + [0x3F] * 15, 0x13: list(range(16))}


def mode_rules(mode: int, lines: int) -> dict[str, int]:
    """What a program reads after AH=00h with a standard mode at 200, 350 or 400 lines (lines counts
    for 00h-03h only): SR01, SR02, SR04 (MODE-17 to MODE-19), GR00-08 (MODE-20 to MODE-23),
    AR00-14h (MODE-24 to MODE-27) and CR0E/CR0F (MODE-28)."""
    text = mode <= 3 or mode == 7
    nine = mode == 7 or mode <= 3 and lines == 400                      # MODE-12
    r = {'SR01': (0 if nine else 1) | (8 if mode in (0, 1, 4, 5, 0x0D) else 0),
         'SR02': 0x03 if text or mode in (4, 5) else 0x01 if mode == 6 else 0x0F,
         'SR04': 0x02 if text or mode in (4, 5) else 0x0E if mode == 0x13 else 0x06,
         'GR05': 0x10 if text else 0x30 if mode in (4, 5) else 0x40 if mode == 0x13 else 0x00,
         'GR06': (0x0E if mode <= 3 else 0x0A if mode == 7 else 0x0F if mode in (4, 5)
                  else 0x0D if mode == 6 else 0x05),
         'GR07': (0x0F if mode in (0x0D, 0x0E, 0x10, 0x12, 0x13) else 0x05 if mode == 0x0F
                  else 0x01 if mode == 0x11 else 0x00),
         'GR08': 0xFF,
         'AR10': (0x0C if mode <= 3 and nine else 0x08 if mode <= 3 else 0x0E if mode == 7
                  else 0x0B if mode == 0x0F else 0x41 if mode == 0x13 else 0x01),
         'AR11': 0x00,
         'AR12': 0x03 if mode in (4, 5) else 0x01 if mode == 6 else 0x05 if mode == 0x0F else 0x0F,
         'AR13': 0x08 if nine else 0x00, 'AR14': 0x00, 'CR0E': 0x00, 'CR0F': 0x00}
    r.update({'GR%02X' % i: 0x00 for i in range(5)})
    if mode <= 3 and lines == 200 or mode in (0x0D, 0x0E):
        pal = list(range(8)) + list(range(0x10, 0x18))
    elif mode <= 3 or mode in (0x10, 0x12):
        pal = [0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x14, 0x07] + list(range(0x38, 0x40))   # B00-11
    else:
        pal = MODE_RULE_PALETTE[4 if mode == 5 else mode]
    r.update({'AR%02X' % i: v for i, v in enumerate(pal)})
    return r


# TAB-14/TAB-15: parameter table entry -> (mode, lines) for the entries a VGA mode set reads
TABLE_ENTRIES = {**{e: (e, 200) for e in range(4)}, 0x04: (0x04, 0), 0x05: (0x05, 0), 0x06: (0x06, 0),
                 0x07: (0x07, 350), 0x0D: (0x0D, 0), 0x0E: (0x0E, 0), 0x11: (0x0F, 0), 0x12: (0x10, 0),
                 **{0x13 + k: (k, 350) for k in range(4)}, 0x17: (0x01, 400), 0x18: (0x03, 400),
                 0x19: (0x07, 400), 0x1A: (0x11, 0), 0x1B: (0x12, 0), 0x1C: (0x13, 0)}


def table_rule_errors(e: bytes, mode: int, lines: int) -> list[str]:
    """The registers of one parameter table entry (TAB-13 layout) against mode_rules; for entries
    00h-03h also TAB-31's bytes 00h-04h, MISC = 63h, CR09 = C7h and CR0A/CR0B = 06h/07h."""
    want = mode_rules(mode, lines)
    offs = {'SR%02X' % i: 0x04 + i for i in (1, 2, 4)}
    offs.update({'CR0E': 0x0A + 0x0E, 'CR0F': 0x0A + 0x0F})
    offs.update({'AR%02X' % i: 0x23 + i for i in range(0x14)})
    offs.update({'GR%02X' % i: 0x37 + i for i in range(9)})
    errs = ['%s=%02X(%02X)' % (r, e[o], want[r]) for r, o in offs.items() if e[o] != want[r]]
    if lines == 200:
        tab31 = bytes([0x28 if mode < 2 else 0x50, 0x18, 0x08, 0x00, 0x08 if mode < 2 else 0x10])
        if e[:5] != tab31:
            errs.append('bytes 00h-04h %s (%s)' % (e[:5].hex(), tab31.hex()))
        if bytes([e[0x09], *e[0x13:0x16]]) != bytes([0x63, 0xC7, 0x06, 0x07]):
            errs.append('MISC/CR09/CR0A/CR0B %s (63c70607)' % bytes([e[0x09], *e[0x13:0x16]]).hex())
    return errs


def t_mode_rules(c: Ctx) -> str:
    """The sequencer, graphics and attribute registers and the cursor location after AH=00h of every
    standard mode, against MODE-17 to MODE-28 (bios-rules, export b88fe46; issue #87): 00h-03h at
    200, 350 and 400 lines (AH=12h BL=30h AL=00h, 01h, 02h first), 07h at 350 and 400 lines, the
    graphics modes; one check each (mode_rules.<mode>h[.<lines>]). SR03 is not checked (no rule of
    the group gives it). mode_rules.table: every parameter table entry a VGA mode set reads, through
    the save pointer table at 0040:00A8h, against the same rules, and entries 00h-03h against TAB-31."""
    m = c.machine()
    runs = [(mode, lines) for mode in (0, 1, 2, 3) for lines in (200, 350, 400)]
    runs += [(7, 350), (7, 400)] + [(mode, 0) for mode in (4, 5, 6, 0x0D, 0x0E, 0x0F, 0x10, 0x11, 0x12, 0x13)]
    for mode, lines in runs:
        m.int10(0x1200 | {200: 0, 350: 1}.get(lines, 2), bx=0x30)
        m.int10(mode)
        r = m.r
        got = {'SR%02X' % i: r['seq'].get(i, 0) for i in (1, 2, 4)}
        got.update({'GR%02X' % i: r['gc'].get(i, 0) for i in range(9)})
        got.update({'AR%02X' % i: r['atc'].get(i, 0) for i in range(0x15)})
        got.update({'CR0E': r['crtc'].get(0x0E, 0), 'CR0F': r['crtc'].get(0x0F, 0)})
        errs = ['%s=%02X(%02X)' % (k, got[k], v) for k, v in mode_rules(mode, lines).items() if got[k] != v]
        c.sub('mode_rules.%02xh%s' % (mode, '.%d' % lines if lines else ''), 'FAIL' if errs else 'PASS',
              ' '.join(errs))
    m.int10(0x1202, bx=0x30)
    off, seg = struct.unpack('<HH', m.mem(0x4A8, 4))
    off, seg = struct.unpack('<HH', m.mem(seg * 16 + off, 4))
    errs = []
    for n, (mode, lines) in TABLE_ENTRIES.items():
        bad = table_rule_errors(m.mem(seg * 16 + off + 64 * n, 64), mode, lines)
        errs += ['entry %02Xh: %s' % (n, ' '.join(bad))] if bad else []
    c.sub('mode_rules.table', 'FAIL' if errs else 'PASS', '; '.join(errs))
    return '%d mode sets, %d table entries' % (len(runs), len(TABLE_ENTRIES))


def t_vga_palettes(c: Ctx) -> str:
    """The default DAC after each mode set of vgaref.inc, one check per mode (vga_palettes.<mode>h)."""
    ents, dac_col = read_vgaref()
    m = c.machine()
    for mode, memtype, regs, ds in ents:
        if memtype & 0x80:
            m.int10(0x1201, bx=0x30)
        m.int10(mode)
        d = m.dac_bytes()
        err = ''
        if mode == 0x13:
            if d[:744] != dac_col[:744]:
                err = '13h not the IBM 256-colour table'
        elif mode in (0x07, 0x0F):
            # the mono palette (modepal.inc dac_mono): the palette registers put out bit 3 video and
            # bit 4 intensify (Ferraro Tables 6.4, 8.3, 11.8), grey 2Ah and 15h as in the EGA palette;
            # not VGATEST's DAC.MON, a ramp for the values 00h-0Fh that made MDA text dark (CT770R CT 7)
            for i in range(64):
                if tuple(d[3 * i:3 * i + 3]) != (mono(i),) * 3:
                    err = '%02Xh entry %02X %s, expected %02X' % (mode, i, d[3 * i:3 * i + 3].hex(), mono(i))
                    break
        else:
            f = cga if mode in (4, 5, 6, 0x0D, 0x0E) else ega
            for i in range(64):
                if tuple(d[3 * i:3 * i + 3]) != f(i):
                    err = '%02Xh%s entry %02X %s' % (mode, ' 350' if memtype & 0x80 else '', i,
                                                     d[3 * i:3 * i + 3].hex())
                    break
        c.sub('vga_palettes.%02xh%s' % (mode, '.350' if memtype & 0x80 else ''), 'FAIL' if err else 'PASS', err)
        if memtype & 0x80:
            m.int10(0x1202, bx=0x30)
    return '%d modes' % len(ents)


def mode_cat(mode: int) -> str:
    """The category of a BIOS mode: the IBM adapter that introduced it, VBE for VESA modes."""
    if mode >= 0x100:
        return 'VBE'
    mode &= 0x7F
    return 'MDA' if mode in (7, 0x0F) else 'CGA' if mode <= 6 else 'EGA' if 0x0D <= mode <= 0x10 else 'VGA'


# the category column of the tools' result lines (toolbox.inc): ROM (the image), MDA CGA EGA VGA
# (the IBM BIOS standards), VBE (VESA), S3 (the chip)
CATS = ('ROM', 'MDA', 'CGA', 'EGA', 'VGA', 'VBE', 'S3')
RESULT_RE = r'  (PASS|FAIL [0-9A-F]+|FAIL|WARN [0-9A-F]+|INFO)$'


def tagged(text: str, tool: str) -> list[tuple[str, str]]:
    """The result lines of VALIDATE as (category, line without the category column); every
    result line must start with a category in a 5-column field, and the summary by category at the
    end must count the same lines."""
    lines = text.split('\r\n')
    out = []
    last = None                                     # the test line a continuation line belongs to
    for l in lines:
        m = re.match(r'^(%s) +(?=\S)' % '|'.join(CATS), l)
        if m and m.end() == 5:
            last = m.group(1)
        if re.search(RESULT_RE, l.rstrip()):
            if l.startswith('      ') and last:     # the result after detail lines (VALIDATE initial state)
                out.append((last, l.strip()))
                continue
            check(m and m.end() == 5, '%s: result line without a category column: %r' % (tool, l))
            assert m is not None
            out.append((m.group(1), l[5:].rstrip()))
    sums = {}
    for l in lines:
        m = re.match(r'^(%s) +PASS (\d+)  FAIL (\d+)(?:  WARN (\d+))?  INFO (\d+)$' % '|'.join(CATS), l)
        if m:
            sums[m.group(1)] = (int(m.group(2)), int(m.group(3)), int(m.group(4) or 0), int(m.group(5)))
    if sums:
        got: dict[str, list[int]] = {}
        for cat, l in out:
            k = 0 if l.endswith('PASS') else 1 if re.search(r'FAIL( [0-9A-F]+)?$', l) else 2 if 'WARN' in l[-8:] else 3
            got.setdefault(cat, [0, 0, 0, 0])[k] += 1
        check({k: tuple(v) for k, v in got.items()} == sums, '%s: summary by category %s, the lines give %s'
              % (tool, sums, got))
    return out


def skips_counted(text: str, tool: str) -> list[str]:
    """The SKIP lines (tests and steps the chip, its ROM or the memory leave out) and the 'Skipped: N' of
    the summary agree; returns the SKIP lines."""
    lines = [l for l in text.split('\r\n') if '  SKIP: ' in l]
    m = re.search(r'Skipped: (\d+)', text)
    check(m and int(m.group(1)) == len(lines), '%s: summary %s, %d SKIP lines' % (tool, m and m.group(0), len(lines)))
    return lines


# the first line of VALIDATE and S3TESTS (and of the variants the tests build from their source), and
# their summary line (toolbox.inc)
TOOL_HEAD = re.compile(rb'(VALIDATE|S3TESTS) [0-9]')
TOOL_SUMMARY = re.compile(r'^Passed: (\d+)  Failed: (\d+)  Warnings: (\d+)  Info: (\d+)  Skipped: (\d+)\r?$', re.M)


def tool_summary(r: ComResult) -> None:
    """Machine.on_exit, after every program run (issue #331): a VALIDATE or S3TESTS run that ended
    with AH=4Ch has the exit code of its results (src/tools/CLAUDE.md: 0 when nothing failed, 1
    otherwise), its summary counts the result lines, in all (PASS, FAIL, WARN, INFO) and by category
    (tagged), and the SKIP lines (skips_counted). A run without a summary printed no result line, and
    ended with 2 when its environment check failed (#328). Every run is checked here, the fault
    runs included, so a test need not ask for it."""
    hm = TOOL_HEAD.match(bytes(r.stdout))
    if hm is None or not r.exit or r.exit[0] != 'exit':
        return
    tn = hm.group(1).decode()
    out = r.stdout.decode('latin1')
    sm = TOOL_SUMMARY.search(out)
    if sm is None:
        res = [l for l in out.split('\r\n') if re.search(RESULT_RE, l.rstrip())]
        check(not res, '%s: %d result lines and no summary, first %r' % (tn, len(res), res[:1]))
        check(r.exit == ('exit', 2) or not ENV_ERROR.search(out),
              '%s: the environment check failed, exit %s (expected 2)' % (tn, r.exit[1]))
        return
    tl = tagged(out[:sm.start()], tn)
    got = [sum(1 for _, l in tl if l.endswith('PASS')), sum(1 for _, l in tl if re.search(r'FAIL( [0-9A-F]+)?$', l)),
           sum(1 for _, l in tl if re.search(r'WARN [0-9A-F]+$', l)), sum(1 for _, l in tl if l.endswith('INFO'))]
    want = [int(x) for x in sm.groups()[:4]]
    check(got == want, '%s: summary Passed, Failed, Warnings, Info %s, the result lines give %s' % (tn, want, got))
    skips_counted(out[:sm.end()], tn)
    check(r.exit == ('exit', 1 if want[1] else 0), '%s: exit %s with %d FAIL' % (tn, r.exit[1], want[1]))


Machine.on_exit = tool_summary


VALIDATE_HEAD = re.compile(r'^(ROM|MDA|CGA|EGA|VGA|VBE|S3) +(\S.*)$')
VALIDATE_STATUS = re.compile(r'\s(PASS|FAIL(?: [0-9A-F]+)?|WARN(?: \S+)?|INFO)\s*$')


def validate_results(text: str) -> list[tuple[str, str, str, str]]:
    """VALIDATE's result lines: (category, check, status, detail), status PASS, FAIL [mask],
    WARN mask or SKIP. The status ends the line, or the last of its continuation lines (6 spaces);
    INFO lines are left out, and so is the count per category after the "Passed:" summary."""
    items = []                                   # category, the line, its continuation lines
    for line in text.replace('\r', '').split('\n'):
        if line.startswith('Passed:'):
            break
        mm = VALIDATE_HEAD.match(line)
        if mm:
            items.append([mm.group(1), mm.group(2).rstrip(), ''])
        elif line.startswith('      ') and items:
            items[-1][2] += ' ' + line.strip()
    out = []
    for cat, head, more in items:
        name = re.split(r' \.{2,}| {2,}| = ', head)[0].strip()
        skip = re.search(r'\bSKIP: (.*)$', head)
        st = VALIDATE_STATUS.search(head) or VALIDATE_STATUS.search(more)
        if skip:
            out.append((cat, name, 'SKIP', skip.group(1)))
        elif st and st.group(1) != 'INFO':
            rest = head[len(name):st.start()] if st.string == head else head[len(name):]
            status = st.group(1)
            detail = ' '.join(rest.strip(' .').split())
            if status != 'PASS':
                detail = ('%s %s%s' % (status, detail, more if status.startswith('FAIL') else '')).strip()
            out.append((cat, name, status, detail))
    return out


def slug(s: str) -> str:
    return re.sub(r'[^a-z0-9]+', '_', s.lower()).strip('_')


def validate_subs(c: Ctx, prefix: str, text: str, ok: Callable[[str, str, str], bool]) -> int:
    """One check per VALIDATE result line, <prefix>.<category>.<check> (a repeated name gets .2,
    .3, ...): SKIP as VALIDATE says, else PASS when ok(category, check, status). Returns the
    number of checks that are not PASS or SKIP."""
    seen: dict[str, int] = {}
    bad = 0
    for cat, name, status, detail in validate_results(text):
        key = '%s.%s.%s' % (prefix, cat.lower(), slug(name))
        seen[key] = seen.get(key, 0) + 1
        if seen[key] > 1:
            key += '.%d' % seen[key]
        st = 'SKIP' if status == 'SKIP' else 'PASS' if ok(cat, name, status) else 'FAIL'
        bad += st == 'FAIL'
        c.sub(key, st, detail)
    return bad


# The test groups of VALIDATE and S3TESTS (/G, the headers of src/tools/validate/validate.asm and
# src/tools/s3tests/s3tests.asm), in their run order; validate.<tag> and s3tests.<tag> run one of
# them (src/emu/suite.py runs each in a process of its own). S3TESTS has no biosfn: the VGA BIOS
# functions read no S3 register (issue #253)
VALIDATE_GROUPS = ('post', 'core', 'vgamodes', 'biosfn', 'vesamodes', 'vesafn', 'bench', 'pass2')
S3TESTS_GROUPS = ('post', 'core', 'vgamodes', 'vesamodes', 'vesafn', 'bench', 'pass2', '764', '765')
# S3TESTS's chip groups (issue #293): the model chip each judges; on another chip the group is one SKIP
CHIP_GROUPS = {'764': ('trio64', r'Group 764: the Trio64 display FIFO M +SKIP: not a Trio64 \(chip\)'),
               '765': ('vplus', r'Group 765: the Trio64V\+ display FIFO M, Streams Processor +SKIP: not a Trio64V\+ \(chip\)')}
# The Trio64V+ Streams Processor registers as the STB Powergraph 64 with the clean ROM read them through
# the new MMIO after a power-on (VGAREGS /M, 6 and 7 December 2026, the same both times; issue #314):
# the data book's power-on values where it gives them (V+ 21), but MM8198 = 00000400h and MM81A0 =
# FFFFFFFFh, and the reserved bits read 1. S3TESTS's group 765 runs on these on the Trio64V+ model
STREAMS_STB_POWER_ON = {
    0x8180: 0, 0x8184: 0, 0x8190: 0, 0x8194: 0, 0x8198: 0x0000_0400, 0x81A0: 0xFFFF_FFFF,
    0x81C0: 0x0FFF_D050, 0x81C4: 0x0FFF_FFFF, 0x81C8: 0x0FFF_01F0, 0x81CC: 0x0FFF_FF00,
    0x81D0: 0x0FFF_FFFF, 0x81D4: 0x0FFF_FFFF, 0x81D8: 0x0FFF_FFFF, 0x81DC: 0x1FFF_FFFF,
    0x81E0: 0x1FFF_F800, 0x81E4: 0x1FFF_F800, 0x81E8: 0x1FFF_F000, 0x81EC: 0x1FF0_3000,
    0x81F0: 0x1FFF_37FF, 0x81F4: 0x1FFF_37FF, 0x81F8: 0x1FFF_37FF, 0x81FC: 0x1FFF_37FF}
# S3TESTS's INFO line after the Streams mode lines (#325): % (changed reads, reads)
STREAMS_UNDEF_RE = r'Streams without a power-on value +%d of %d reads changed'
TOOL_GROUPS = {'validate': VALIDATE_GROUPS, 's3tests': S3TESTS_GROUPS}
GROUP_SKIP = re.compile(r'^\S+ +Group (\w+): .*  SKIP: not selected \(/G\)\r?$', re.M)


def t_validate_group(c: Ctx, group: str, mb: int = 0, tool: str = 'validate') -> str:
    """VALIDATE (or S3TESTS, tool), test group group alone
    (/G), on every ROM and chip (a stock BIOS, a clean ROM, ours): every other group is a SKIP line,
    the ROM checksum line is there in VALIDATE's post alone, and every check from a public source
    passes, one check each (<tool>.<group>.<category>.<check>); no test tied to one ROM runs here.
    Neither tool reads a version text (spec A ROM-8: the identification string is the ROM's own
    choice). mb: the video memory size for this run (<tool>.<group>_<mb>mb, VALIDATE_MB), else
    --vram's."""
    saved = Machine.vram
    if mb:
        Machine.vram = mb
    try:
        return validate_group_run(c, group, '%s_%dmb' % (group, mb) if mb else group, tool)
    finally:
        Machine.vram = saved


def validate_group_run(c: Ctx, group: str, name: str, tool: str = 'validate') -> str:
    """t_validate_group at the current Machine.vram; name: the test's name after <tool>."""
    tn = tool.upper()
    com = c.tool(tn + '.COM')
    m = c.machine()
    if tool == 's3tests' and group == '765' and Machine.chip == 'vplus':
        m.attach_streams(STREAMS_STB_POWER_ON)          # the Streams Processor lines read them
    r = m.run_com(com, '/S /G %s' % group, max_insn=6_000_000_000)
    c.save('%s-%s' % (tn, name.upper()), r)
    check(r.exit and r.exit[0] == 'exit', '%s did not end: %s' % (tn, r.exit))
    out = r.stdout.decode('latin1')
    check('Passed:' in out, 'no summary line')
    # no resident program hooks INT 10h here: the environment check passes (validate_resident_font)
    check(ENV_OK in out.split('Group ', 1)[0], '%s: no %r after the header' % (tn, ENV_OK))
    tl = tagged(out, tn)
    left = GROUP_SKIP.findall(out)
    check(sorted(left) == sorted(g for g in TOOL_GROUPS[tool] if g != group),
          '%s /G %s: the groups left out are %s' % (tn, group, left))
    # every FAIL, with or without a bit mask, is a failed check (WARN is not); a model limit, not
    # the BIOS: a BIOS whose engine clear the model dropped (Machine.engine_strict = False,
    # engine.skipped; engine.py runs only the rectangle fill) fails the 4F02h clear test here
    limit = []

    def ok(cat: str, name: str, status: str) -> bool:
        if (tool == 'validate' and m.engine.skipped and name.startswith('4F02 clear / D15 keep memory')
                and status == 'FAIL 0002'):
            limit.append(name)
            return True
        return not status.startswith('FAIL')
    # the SKIP lines of the groups left out are no checks of this test
    bad = validate_subs(c, tool + '.' + name, GROUP_SKIP.sub('', out), ok)
    # every line judged has a negative control (NEG_CONTROLS, issue #331)
    judged = [n for _, n, st, _ in validate_results(GROUP_SKIP.sub('', out)) if st != 'SKIP']
    un = neg_uncovered(tool, judged)
    c.sub('%s.%s.negctl' % (tool, name), 'FAIL' if un else 'PASS',
          'lines without a negative control (NEG_CONTROLS): %s' % '; '.join(un[:5]) if un else '%d lines' % len(judged))
    check(r.exit == ('exit', 0) or (r.exit == ('exit', 1) and (bad or limit)),
          '%s ended with %s, with %d checks FAIL' % (tn, r.exit, bad))
    skips = skips_counted(out, tn)
    cks = [l for cat, l in tl if cat == 'ROM' and 'checksum' in l.lower()]
    check(len(cks) == (group == 'post' and tool == 'validate'), '%s /G %s: ROM checksum lines: %s' % (tn, group, cks))
    check(not any('ROM version' in l for _, l in tl), '%s: a ROM version line (it reads no sign-on)' % tn)
    check(not any('ROM signature' in l for _, l in tl), '%s: a ROM signature check ran (it judges no one ROM)' % tn)
    if tool == 'validate':
        # VALIDATE is chip-free (issue #253): no line in the S3 category
        s3 = [l for cat, l in tl if cat == 'S3'] + [l for l in skips if l.startswith('S3 ')]
        check(not s3, 'VALIDATE: lines in the S3 category: %s' % s3[:3])
        # the refresh of every VGA and Mode X line is predicted from the standard registers (fail
        # bit 40h): 'Hz measured/0.0' is a line the prediction left unjudged
        nopred = [l for _, l in tl if re.search(r' Hz [\d.]+/0\.0 ', l)]
        check(not nopred, 'VALIDATE: no refresh prediction on %d lines, first %r' % (len(nopred), nopred[:1]))
    results = [l for cat, l in tl if l.endswith(('PASS', 'FAIL'))]
    if tool == 's3tests' and group in CHIP_GROUPS:
        return chip_group_checks(c, out, tl, group, len(skips) - len(left))
    check(results, 'no result lines')
    if group == 'pass2':
        # pass 2 sets only a VESA mode that 4F01h offers and names it: on a BIOS without a linear
        # frame buffer or the S3 mode numbers (such as a VBE 1.2 BIOS) the line names the mode it
        # fell back to
        p2 = out.split('--- Pass 2:', 1)
        after = re.findall(r' after ([0-9A-F]{4})\b', p2[1]) if len(p2) == 2 else []
        unset = sorted({a for a in after if int(a, 16) & 0x1FF not in vesa_supported(c.machine())})
        c.sub(tool + '.pass2.after_vesa', 'PASS' if len(p2) == 2 and len(after) >= 20 and not unset else 'FAIL',
              'no pass 2 section' if len(p2) != 2 else
              'only %d lines name the VESA mode set before' % len(after) if len(after) < 20 else
              'modes 4F01h does not offer: %s' % unset if unset else '%d lines' % len(after))
    return '%d results, %d SKIP%s' % (len(results), len(skips) - len(left), ', 1 model limit' if limit else '')


def chip_group_checks(c: Ctx, out: str, tl: list[tuple[str, str]], group: str, skips: int) -> str:
    """S3TESTS /G 764 or 765 alone (issue #293): on its chip FIFO M lines, none WARN or FAIL on our ROM
    (INFO for a mode the memory does not hold; on another ROM WARN 01, M above the bound, is no failed
    check: the bound takes the slowest entry cycle), and one SKIP line for the planar and text modes; on another chip the group's SKIP
    line and nothing else. Group 765 on its chip also: the 7 Streams Processor lines (issue #314), read
    from STREAMS_STB_POWER_ON, all PASS on our ROM, MM81EC = 00003000h on the first, and after them
    the INFO line of the registers without a power-on value (#325): none changed in the 6 reads."""
    chip, skip = CHIP_GROUPS[group]
    fifo = [l for cat, l in tl if l.startswith('FIFO M ')]
    if Machine.chip != chip:
        check(re.search(skip, out) is not None and not fifo, 'S3TESTS /G %s on the %s model: expected only %r, got %d FIFO M lines'
              % (group, Machine.chip, skip, len(fifo)))
        return 'one SKIP: not this chip'
    check(fifo, 'S3TESTS /G %s: no FIFO M lines' % group)
    sp = [l for cat, l in tl if l.startswith('Streams ')]
    if group == '765':
        check(len(sp) == 8 and sp[0].startswith('Streams as found, in 101h') and 'MM81EC=00003000(00003000)' in sp[0]
              and re.match(STREAMS_UNDEF_RE % (0, 6), sp[7]) is not None,
              'S3TESTS /G 765: the Streams Processor lines: %s' % sp)
        sp = sp[:7]
    if b'reinVGA-' in c.rom:
        bad = [l for l in sp if not l.endswith('  PASS')]
        check(not bad, 'S3TESTS /G %s: Streams Processor lines not PASS on our ROM: %s' % (group, bad[:3]))
        bad = [l for l in fifo if re.search(r'  (WARN|FAIL) [0-9A-F]+$', l)]
        check(not bad, 'S3TESTS /G %s: FIFO M lines WARN or FAIL on our ROM: %s' % (group, bad[:3]))
        check('FIFO M of the planar and text modes' in out, 'S3TESTS /G %s: no SKIP line for the planar and '
              'text modes' % group)
    return '%d FIFO M lines, %d Streams lines, %d SKIP' % (len(fifo), len(sp), skips)


def _group_test(group: str, mb: int = 0, tool: str = 'validate') -> TestFn:
    """<tool>.<group>: t_validate_group for one group (at mb MB of video memory when not 0)."""
    return lambda c: t_validate_group(c, group, mb, tool)


# the groups whose results depend on the memory size, run again at 1 MB whatever --vram is: the
# 1 MB cards (the 764-P, the ST775C) fail what the 2 MB default does not show (issue #102); the same
# three groups of both tools
VALIDATE_MB = (('vesamodes', 1), ('vesafn', 1), ('bench', 1), ('764', 1), ('765', 1))
VALIDATE_TESTS: list[tuple[str, TestFn]] = [
    ('%s.%s' % (tool, g), _group_test(g, 0, tool)) for tool, groups in TOOL_GROUPS.items() for g in groups] + [
    ('%s.%s_%dmb' % (tool, g, mb), _group_test(g, mb, tool)) for tool in TOOL_GROUPS for g, mb in VALIDATE_MB
    if g in TOOL_GROUPS[tool]]

# the section heading each group prints (validate.asm compat_run); post and core have none
GROUP_HEADS = {'vgamodes': '--- VGA BIOS modes vs IBM', 'biosfn': '--- VGA BIOS functions ---',
               'vesamodes': '--- VESA modes (every listed mode', 'vesafn': '--- VESA functions ---',
               'pass2': '--- Pass 2:'}


def t_memsize_bank(c: Ctx) -> str:
    """Issue #355: a warm boot that left a program's bank in the old bank fields (CR35 bits 3-0 = 0Fh,
    CR51 bits 3-2 = 01b or 11b: bank 31 or 63) before POST: on 1 and 2 MB EDO, 2 MB fast page and
    4 MB fast page cards CR36 bits 7-5 must still be the card's size (POST-15). POST's memory test
    selects its pages through CR6A, and while CR6A is 0 the chip takes the page from those fields."""
    rc = rom_test.Ctx(c.rom, None)
    bad = []
    for mb, fpm in ((1, False), (2, False), (2, True), (4, True)):
        for cr51 in (0x04, 0x0C):
            def warm(m: Any, cr51: int = cr51) -> None:
                m.r['crtc'].update({0x35: 0x0F, 0x51: cr51})
            m = rom_test._memsize_post(rc, mb, fpm, warm)
            got = {6: 1, 4: 2, 0: 4}.get(m.r['crtc'].get(0x36, 0) >> 5, 0)
            if got != mb:
                bad.append('%d MB %s, CR51 %02Xh: %d MB found' % (mb, 'fast page' if fpm else 'EDO', cr51, got))
    check(not bad, 'CR35 = 0Fh before POST: ' + '; '.join(bad))
    return '8 cards'


def t_tool_summary(c: Ctx) -> str:
    """tool_summary (Machine.on_exit) on runs of VALIDATE and S3TESTS /G post: the runs as they are
    pass it, and each fault fails it (issue #331): a summary count one off (Passed, Failed, Warnings,
    Info, Skipped), a PASS line turned FAIL with the summary and the exit code left, the exit code
    1 with no FAIL, the summary gone after the result lines, and the environment check's error with
    exit code 0."""
    n = 0
    for tool in ('VALIDATE', 'S3TESTS'):
        Machine.on_exit = None                      # the faults are judged here, not at the run
        try:
            r = c.machine().run_com(c.tool(tool + '.COM'), '/S /G post')
        finally:
            Machine.on_exit = tool_summary
        tool_summary(r)
        out = r.stdout.decode('latin1')
        sm = TOOL_SUMMARY.search(out)
        check(sm is not None, '%s: no summary line' % tool)
        assert sm is not None
        line = sm.group(0).rstrip('\r')
        faults = []
        for i, field in enumerate(('Passed', 'Failed', 'Warnings', 'Info', 'Skipped')):
            v = int(sm.group(i + 1))
            faults.append(('%s + 1' % field, out.replace(line, line.replace('%s: %d' % (field, v), '%s: %d' % (field, v + 1))),
                           r.exit))
        pl = next(l for l in out.split('\r\n') if l.endswith('  PASS'))
        faults += [('a PASS line FAIL 0001', out.replace(pl, pl[:-4] + 'FAIL 0001', 1), r.exit),
                   ('exit 1 with no FAIL', out, ('exit', 1)),
                   ('no summary', out[:sm.start()], ('exit', 1)),
                   ('environment error, exit 0', out.split('\r\n')[0] + '\r\nEnvironment check: ERROR, INT 10h is '
                    'hooked by a program resident in DOS at 1234:0000.\r\n', ('exit', 0))]
        for what, text, ex in faults:
            f = ComResult()
            f.stdout, f.exit = bytearray(text.encode('latin1')), ex
            try:
                tool_summary(f)
            except AssertionError:
                n += 1
                continue
            raise AssertionError('%s /G post, %s: tool_summary did not fail it' % (tool, what))
    return '%d faults found on runs of VALIDATE and S3TESTS /G post' % n


# Negative controls of VALIDATE's and S3TESTS's result lines (issue #331): each line is shown to
# fail (or warn) under a fault of the BIOS, so a check that cannot fail does not pass unseen. One
# row: the tool, its group (/G), the fault, the lines (re.match on the line's name, validate_results)
# and the status each of them must then have (re.fullmatch), the chip model the row needs ('' any).
# Every line the row names must be there under the fault and have that status. The faults (neg_fault):
#   'AH=0E', 'AX=4F06', 'AX=4F05 BH=02'  INT 10h calls whose registers match return at the entry with
#                                         nothing done and every register kept (a no-op)
#   '... ok'                             the same calls return AX = 004Fh at once (accepted, nothing done)
#   '/O ...'                             S3TESTS's register overrides after every VESA and S3 mode set
#   '@name'                              NEG_FIXTURES[name], on the machine before the run
# A row for every INT 10h function the ROM offers is a no-op of it (NEG_FUNCTIONS), so each
# function, taken away, fails at least one line. The faults are coarse (a whole function gone, a
# register overwritten after the mode set): they show that a line can fail, not each of its bits.
NEG_CONTROLS: list[tuple[str, str, str, str, str, str]] = [
    # VALIDATE post: the ROM checksum, the setup and cleanup of every group
    ('validate', 'post', '@romsum', r'ROM checksum', r'FAIL', ''),
    ('validate', 'post', 'AX=4F02', r'Setup: mode 03|Cleanup: VRAM zeroed', r'FAIL 0001', ''),
    ('validate', 'post', 'AH=00', r'Mode 03 after all tests', r'WARN 01', ''),
    # core: the mode set clear, the scrolls, AH=09h, the font load
    ('validate', 'core', 'AH=00', r'VGA mode set clear', r'FAIL.*', ''),
    ('validate', 'core', 'AH=06', r'Text scroll AH=06h/07h|Planar scroll 12h/0Dh|Mode 13h scroll', r'FAIL.*', ''),
    ('validate', 'core', 'AH=07', r'Text scroll AH=06h/07h|Planar scroll 12h/0Dh|Mode 13h scroll', r'FAIL.*', ''),
    ('validate', 'core', 'AH=09', r'AH=09h text char', r'FAIL.*', ''),
    ('validate', 'core', 'AH=11', r'Font load 8x16', r'FAIL.*', ''),
    # vgamodes: every mode against the IBM tables; AH=0Fh and AH=1Bh read the mode back
    ('validate', 'vgamodes', 'AH=00', r'Mode [0-9A-F]{2}h$|Mode X 320x400|Mode Y', r'FAIL.*', ''),
    ('validate', 'vgamodes', 'AH=0F', r'Mode [0-9A-F]{2}h$', r'FAIL.*', ''),
    ('validate', 'vgamodes', 'AH=1B', r'Mode [0-9A-F]{2}h$', r'FAIL.*', ''),
    ('validate', 'vgamodes', 'AH=11', r'Text 80x50', r'FAIL.*', ''),
    ('validate', 'vgamodes', '@modex', r'Mode X 320x240|Mode X 360x', r'FAIL.*', ''),
    # biosfn: each function taken away fails its own lines
    ('validate', 'biosfn', 'AH=01', r'AH=01/02/03 cursor', r'FAIL.*', ''),
    ('validate', 'biosfn', 'AH=02', r'AH=01/02/03 cursor|AH=08/09/0A/0E text I/O', r'FAIL.*', ''),
    ('validate', 'biosfn', 'AH=03', r'AH=08/09/0A/0E text I/O|AH=13h write string', r'FAIL.*', ''),
    ('validate', 'biosfn', 'AH=04', r'AH=04 light pen', r'FAIL.*', ''),
    ('validate', 'biosfn', 'AH=05', r'AH=05 pages', r'FAIL.*', ''),
    ('validate', 'biosfn', 'AH=06', r'AH=06/07 scroll full', r'FAIL.*', ''),
    ('validate', 'biosfn', 'AH=07', r'AH=06/07 ', r'FAIL.*', ''),
    ('validate', 'biosfn', 'AH=08', r'AH=08/09/0A/0E text I/O|AH=13h write string', r'FAIL.*', ''),
    ('validate', 'biosfn', 'AH=09', r'AH=09/08 graphics char|AH=09/0A graphics glyph', r'FAIL.*', ''),
    ('validate', 'biosfn', 'AH=0A', r'AH=08/09/0A/0E text I/O', r'FAIL.*', ''),
    ('validate', 'biosfn', 'AH=0B', r'AH=0B CGA', r'FAIL.*', ''),
    ('validate', 'biosfn', 'AH=0C', r'AH=0C/0D pixels', r'FAIL.*', ''),
    ('validate', 'biosfn', 'AH=0D', r'AH=0C/0D pixels mode (0[46DE]|1[012])|AH=09/0A graphics glyph', r'FAIL.*', ''),
    ('validate', 'biosfn', 'AH=0E', r'AH=08/09/0A/0E text I/O', r'FAIL.*', ''),
    ('validate', 'biosfn', 'AH=10', r'AX=10|Video save pointer table', r'FAIL.*', ''),
    ('validate', 'biosfn', 'AH=11', r'AX=11(00|11|12|20)|AX=1130 BH=[36]', r'FAIL.*', ''),
    ('validate', 'biosfn', 'AH=00', r'AX=1114|AX=1130 BH=1 ', r'FAIL.*', ''),     # 1114h and INT 43h kept from before
    ('validate', 'biosfn', 'AH=11', r'AX=1130 BH=[24]', r'WARN 0[12]', ''),
    ('validate', 'biosfn', 'AH=12', r'AH=12 BL=(10|3)', r'FAIL.*', ''),
    ('validate', 'biosfn', 'AH=12', r'AH=12 BL=20', r'WARN 01', ''),
    ('validate', 'biosfn', 'AH=13', r'AH=13h write string', r'FAIL.*', ''),
    ('validate', 'biosfn', '@ah14', r'AH=14-19 no action', r'FAIL.*', ''),
    ('validate', 'biosfn', 'AH=1A', r'AH=1A display combination', r'FAIL.*', ''),
    ('validate', 'biosfn', 'AH=1B', r'AH=1B static functionality', r'FAIL.*', ''),
    ('validate', 'biosfn', 'AH=1C', r'AH=1C save/restore', r'FAIL.*', ''),
    ('validate', 'biosfn', '@pel', r'DAC mask/status regs', r'FAIL.*', ''),
    # vesamodes: 4F00h-4F08h and every VESA mode line
    ('validate', 'vesamodes', 'AX=4F00', r'4F00 VESA BIOS information', r'FAIL.*', ''),
    ('validate', 'vesamodes', '@4f00past', r'4F00 VBE2 sig', r'FAIL.*', ''),
    ('validate', 'vesamodes', '@4f00past', r'4F00 VESA sig', r'WARN 01', ''),
    ('validate', 'vesamodes', '@4f01past', r'4F01 writes 256 bytes only', r'FAIL.*', ''),
    ('validate', 'vesamodes', 'AX=4F01', r'VESA 01', r'FAIL.*', ''),
    ('validate', 'vesamodes', 'AX=4F02', r'VESA 01', r'FAIL.*', ''),
    ('validate', 'vesamodes', 'AX=4F04', r'4F04 state buffer size', r'FAIL.*', ''),
    ('validate', 'vesamodes', 'AX=4F06', r'VESA 01[01][0-9A-F] [0-9]+x[0-9]+x(8|15|16|32)$', r'FAIL.*', ''),
    ('validate', 'vesamodes', 'AX=4F07', r'VESA 01[01][0-9A-F] [0-9]+x[0-9]+x(8|15|16|32)$', r'FAIL.*', ''),
    ('validate', 'vesamodes', 'AX=4F08', r'4F08 DAC width', r'FAIL.*', ''),
    # vesafn: the VBE functions, and the AH=0Eh text and BIOS output in the VESA modes
    ('validate', 'vesafn', 'AX=4F03', r'4F01/4F02 reject|4F02 standard VGA modes|VBE undefined functions', r'FAIL.*', ''),
    ('validate', 'vesafn', 'AX=4F02', r'4F02 clear', r'FAIL.*', ''),
    ('validate', 'vesafn', 'AX=4F04', r'4F04 save/restore round trip|4F04 state masks', r'FAIL.*', ''),
    ('validate', 'vesafn', 'AX=4F05', r'4F05 bank set/get', r'FAIL.*', ''),
    ('validate', 'vesafn', 'AX=4F06', r'4F06 logical width', r'FAIL.*', ''),
    ('validate', 'vesafn', 'AX=4F07', r'4F07 start set/get', r'FAIL.*', ''),
    ('validate', 'vesafn', 'AX=4F08 ok', r'4F00 capabilities vs 4F08', r'FAIL.*', ''),
    ('validate', 'vesafn', 'AX=4F05 BH=02 ok', r'VBE invalid subfunctions', r'FAIL.*', ''),
    ('validate', 'vesafn', 'AX=4F15', r'4F15 DDC EDID', r'WARN 02', 'vplus'),
    ('validate', 'vesafn', 'AH=0E', r'AH=0Eh text in mode', r'FAIL.*', ''),
    ('validate', 'vesafn', 'AH=08', r'BIOS output in mode', r'FAIL.*', ''),
    # bench
    ('validate', 'bench', 'AX=4F05', r'Planar 102h pages', r'FAIL.*', ''),
    ('validate', 'bench', 'AX=4F07', r'4F07 display start near the end', r'FAIL.*', ''),
    # pass2: every mode after a VESA mode
    ('validate', 'pass2', 'AH=00', r'Mode [0-9A-F]{2}h after|Mode X 320x400|Mode Y', r'FAIL.*', ''),
    ('validate', 'pass2', 'AH=11', r'Text 80x50', r'FAIL.*', ''),
    ('validate', 'pass2', 'AX=4F02', r'Mode X 320x240|Mode X 360x', r'FAIL.*', ''),
    # S3TESTS post: the MCLK, the setup and cleanup
    ('s3tests', 'post', '@mclkfast', r'MCLK SR10 SR11 kHz/chip max', r'WARN 02', ''),
    ('s3tests', 'post', '@mclkvco', r'MCLK PLL \(SR10/SR11\)', r'FAIL 0001', ''),
    ('s3tests', 'post', 'AX=4F02', r'Setup: S3 baseline|Cleanup: VRAM zeroed', r'FAIL.*', ''),
    ('s3tests', 'post', '@memsmall', r'Memory above TotalMemory', r'FAIL 0001', ''),
    ('s3tests', 'post', 'AH=00', r'Mode 03 after all tests', r'FAIL.*', ''),
    # core, vgamodes, pass2: the S3 extensions left on after a standard mode set
    ('s3tests', 'core', 'AH=07', r'Planar scroll S3 6Ah', r'FAIL.*', ''),
    ('s3tests', 'vgamodes', 'AH=00', r'Mode |Text 80x50', r'FAIL.*', ''),
    ('s3tests', 'pass2', 'AH=00', r'Mode |Text 80x50', r'FAIL.*', ''),
    # vesamodes: the VESA graphics mode lines against the data book, with S3TESTS /O (issue #331):
    # the vertical display end in CR12 (geometry vs 4F01h, fail 100), the colour mode in CR67 (fail
    # 200; 1280x1024x8 takes CR67 = 10h, so not 107h). The text modes: NEG_NONE
    ('s3tests', 'vesamodes', '/O CR12=10', r'VESA 01(0[0-7]|0[D-F]|1[0-7])', r'FAIL 0100', ''),
    ('s3tests', 'vesamodes', '/O CR67=10', r'VESA 01(0[0-5]|0[D-F]|1[0-7])', r'FAIL 0200', ''),
    # vesafn and bench: a VBE call accepted with nothing done leaves the S3 registers as they were
    ('s3tests', 'vesafn', 'AX=4F04 ok', r'4F04 save/restore: S3 registers', r'FAIL.*', ''),
    ('s3tests', 'vesafn', 'AX=4F06 ok', r'4F06 1024 pitch', r'FAIL.*', ''),
    ('s3tests', 'vesafn', 'AX=4F07 ok', r'4F07 start in CR0C', r'FAIL.*', ''),
    # /O CR13 does not reach '4F06 1024 pitch' (4F06h writes CR13 after the mode set) but the start
    # 4F07h computes from the pitch the mode set left
    ('s3tests', 'vesafn', '/O CR13=10', r'4F07 start in CR0C', r'FAIL 0001', ''),
    ('s3tests', 'vesafn', 'AX=4F08', r'4F08 DAC 6 bit only', r'FAIL.*', ''),
    ('s3tests', 'vesafn', 'AX=4F05', r'VRAM all banks', r'FAIL.*', ''),
    ('s3tests', 'bench', 'AX=4F07 ok', r'4F07 start near the end', r'FAIL.*', ''),
    ('s3tests', 'bench', 'AX=4F05', r'Planar 102h pages: CR6A', r'WARN 01', ''),
    # the chip groups (/O CR54, issue #331): on the Trio64 M = 31 is above the bound of every mode; on
    # the Trio64V+ M = 63 (bit 2 the high bit) above the bound of the modes that read the most, and
    # CR54 bits 1-0 (byte swap) fail every mode
    ('s3tests', '764', '/O CR54=F8', r'FIFO M 01', r'WARN 01', 'trio64'),
    ('s3tests', '765', '/O CR54=FC', r'FIFO M 01(07|12|15|16|17)', r'WARN 01', 'vplus'),
    ('s3tests', '765', '/O CR54+03', r'FIFO M 01', r'FAIL 0002', 'vplus'),
]
# Lines whose negative controls are in a test of their own (tool, line, the test)
NEG_ELSEWHERE: list[tuple[str, str, str]] = [
    ('validate', r'VBE window B', 'validate_winb'),
    ('s3tests', r'VBE window B', 's3tests_winb'),
    ('s3tests', r'4F02 00(49|4B)h|AH=00 (49|4B)h|4F02 020[13]h', 's3tests_s3numbers'),
    ('s3tests', r'Streams ', 's3tests_streams_drift'),
]
# Lines no fault of the model can fail, with why
NEG_NONE: list[tuple[str, str, str]] = [
    ('validate', r'Banked window and LFB same memory', 'the model has no linear frame buffer'),
    ('s3tests', r'VESA 010[89A-C] ', 'the VESA text modes: S3TESTS judges their refresh prediction alone, and the '
                                     "model's refresh follows the registers as the prediction reads them; VALIDATE's "
                                     'line of each is shown to fail (AX=4F01, AX=4F02)'),
]
# The INT 10h functions each of which needs a no-op row (any group), or a reason here why a no-op
# of it is no fault of our ROM
NEG_FUNCTIONS = ['AH=%02X' % ah for ah in range(0x1D)] + ['AX=4F%02X' % f for f in (*range(0x0B), 0x10, 0x15)]
NEG_NOOP_OK = {
    **{'AH=%02X' % ah: 'reserved, no action (IBM): a no-op is what the BIOS does; '
                       "VALIDATE's 'AH=14-19 no action' line is shown to fail by @ah14" for ah in range(0x14, 0x1A)},
    'AX=4F09': 'VBE 2.0, not offered by our ROM (4F00h VBE 1.2): unsupported, as a no-op answers',
    'AX=4F0A': 'VBE 2.0, not offered by our ROM (4F00h VBE 1.2): unsupported, as a no-op answers',
    'AX=4F10': 'VBE/PM, not offered by our ROM: unsupported, as a no-op answers',
}


def _neg_noop(m: Machine, pat: dict[str, int], ret: dict[str, int], hits: list[int]) -> None:
    """A fixture on the INT 10h entry: the calls whose registers match pat return at once with ret
    set (ret = {}: a no-op); hits[0] counts them."""
    def f(m: Machine, regs: dict[str, int]) -> dict[str, int] | None:
        v = {'ax': regs['ax'], 'ah': regs['ax'] >> 8, 'bx': regs['bx'], 'bh': regs['bx'] >> 8, 'bl': regs['bx'] & 0xFF}
        if all(v[k] == x for k, x in pat.items()):
            hits[0] += 1
            return ret
        return None
    vbe_fixture(m, f)


def _neg_past(fn: int, off: int) -> Callable[[Machine, list[int]], None]:
    """@4f00past, @4f01past: function fn writes a byte at ES:DI+off, past the block the
    specification gives it, and then runs as the BIOS has it."""
    def fix(m: Machine, hits: list[int]) -> None:
        def f(m: Machine, regs: dict[str, int]) -> None:
            if regs['ax'] == fn:
                hits[0] += 1
                m.mu.mem_write(regs['es'] * 16 + ((regs['di'] + off) & 0xFFFF), b'\x00')
        vbe_fixture(m, f)
    return fix


def _neg_seq(sr10: int, sr11: int) -> Callable[[Machine, list[int]], None]:
    """@mclkfast, @mclkvco: SR10/SR11 (the MCLK PLL) set after POST."""
    def fix(m: Machine, hits: list[int]) -> None:
        m.r['seq'][0x10], m.r['seq'][0x11] = sr10, sr11
        hits[0] += 1
    return fix


def _neg_romsum(m: Machine, hits: list[int]) -> None:
    """@romsum: one bit of the ROM's last byte flipped, C000:7FFFh (the checksum byte, never run)."""
    m.mu.mem_write(0xC7FFF, bytes([m.mem(0xC7FFF, 1)[0] ^ 1]))
    hits[0] += 1


def _neg_memsmall(m: Machine, hits: list[int]) -> None:
    """@memsmall: a card with more memory than POST found (S3TESTS 'Memory above TotalMemory'): on a
    larger model CR36 bits 7-5 = 110b (1 MB) after POST, as a ROM whose sizing found too little leaves
    them, and 4F00h's TotalMemory follows; on the 1 MB model the card's memory doubled behind the
    1 MB that POST found."""
    if Machine.vram == 1:
        m.sync()
        m.vram.extend(bytes(len(m.vram)))
    else:
        m.r['crtc'][0x36] = m.r['crtc'].get(0x36, 0) & 0x1F | 0xC0
    hits[0] += 1


def _neg_ah14(m: Machine, hits: list[int]) -> None:
    """@ah14: AH=14h returns at once with BX changed (VALIDATE: registers kept, BX = 1234h)."""
    _neg_noop(m, {'ah': 0x14}, {'bx': 0x4321}, hits)


def _neg_pel(m: Machine, hits: list[int]) -> None:
    """@pel: the DAC pixel mask 3C6h set to 0Fh, and the mode sets (AH=00h and 4F02h load FFh) and
    AX=1018h (which sets it) no-ops."""
    m.r['pel'] = 0x0F
    for pat in ({'ah': 0x00}, {'ax': 0x4F02}, {'ax': 0x1018}):
        _neg_noop(m, pat, {}, hits)


def _neg_modex(m: Machine, hits: list[int]) -> None:
    """@modex: mode 13h, which Mode X starts from, a no-op that leaves the dot clock halved (SR01 =
    09h, as in modes 0Dh and 0Eh)."""
    def f(m: Machine, regs: dict[str, int]) -> dict[str, int] | None:
        if regs['ax'] != 0x0013:
            return None
        hits[0] += 1
        m.r['seq'][0x01] = 0x09
        return {}
    vbe_fixture(m, f)


NEG_FIXTURES: dict[str, Callable[[Machine, list[int]], None]] = {
    'romsum': _neg_romsum, 'ah14': _neg_ah14, 'memsmall': _neg_memsmall, 'pel': _neg_pel, 'modex': _neg_modex,
    '4f00past': _neg_past(0x4F00, 600), '4f01past': _neg_past(0x4F01, 256),
    'mclkfast': _neg_seq(0x27, 0x59),       # 72.4 MHz: above every chip's MCLK limit and the 70 MHz board policy
    'mclkvco': _neg_seq(0x63, 0x7F),        # VCO 14.318 * 129 / 5 = 369 MHz, above the PLL range; MCLK 46 MHz
}


def neg_fault(m: Machine, fault: str, hits: list[int]) -> str:
    """Put fault (a NEG_CONTROLS fault) on machine m after POST; returns the tool arguments it adds."""
    if fault.startswith('/O'):
        hits[0] += 1
        return fault
    if fault.startswith('@'):
        NEG_FIXTURES[fault[1:]](m, hits)
        return ''
    words = fault.split()
    pat = {k.lower(): int(v, 16) for k, v in (w.split('=') for w in words if '=' in w)}
    _neg_noop(m, pat, {'ax': 0x004F} if 'ok' in words else {}, hits)
    return ''


def neg_rows(tool: str, group: str) -> list[tuple[str, str, str, str, str, str]]:
    """The rows of NEG_CONTROLS for tool and group (the _1mb runs share their group's) that run on
    this chip model."""
    return [r for r in NEG_CONTROLS if r[:2] == (tool, group) and r[5] in ('', Machine.chip)]


def neg_uncovered(tool: str, names: list[str]) -> list[str]:
    """The line names (validate_results) of a tool that no NEG_CONTROLS row, NEG_ELSEWHERE or NEG_NONE
    entry names."""
    pats = ([r[3] for r in NEG_CONTROLS if r[0] == tool] + [p for t, p, _ in NEG_ELSEWHERE if t == tool]
            + [p for t, p, _ in NEG_NONE if t == tool])
    return [n for n in names if not any(re.match(p, n) for p in pats)]


def t_negctl(c: Ctx, tool: str, group: str) -> str:
    """negctl.<tool>.<group>: the NEG_CONTROLS rows of one group, each fault a run of its own (/S /G
    <group>; one check per fault, negctl.<tool>.<group>.<fault>): the fault was hit, every line the
    row names is there and has the row's status. tool_summary judges each run's exit code and counts."""
    rows = neg_rows(tool, group)
    if not rows:
        raise Skip('no negative control of %s group %s on the %s model' % (tool.upper(), group, Machine.chip))
    com = c.tool(tool.upper() + '.COM')
    faults = list(dict.fromkeys(r[2] for r in rows))
    for fault in faults:
        m = c.machine()
        if tool == 's3tests' and group == '765' and Machine.chip == 'vplus':
            m.attach_streams(STREAMS_STB_POWER_ON)
        hits = [0]
        args = neg_fault(m, fault, hits)
        r = m.run_com(com, ('%s /S /G %s' % (args, group)).strip(), max_insn=6_000_000_000)
        c.save('NEG-%s-%s-%s' % (tool.upper(), group.upper(), slug(fault).upper()), r)
        res = validate_results(GROUP_SKIP.sub('', r.stdout.decode('latin1')))
        bad = [] if r.exit and r.exit[0] == 'exit' else ['%s did not end: %s' % (tool.upper(), r.exit)]
        if not hits[0]:
            bad.append('the fault was never hit')
        for _, _, _, line, want, _ in (x for x in rows if x[2] == fault):
            got = [(n, s) for _, n, s, _ in res if re.match(line, n)]
            if not got:
                bad.append('no line %r' % line)
            bad += ['%r: %s, expected %s' % (n, s, want) for n, s in got if not re.fullmatch(want, s)]
        c.sub('negctl.%s.%s.%s' % (tool, group, slug(fault)), 'FAIL' if bad else 'PASS', '; '.join(bad[:4]))
    return '%d faults, %d rows' % (len(faults), len(rows))


def _negctl_test(tool: str, group: str) -> TestFn:
    return lambda c: t_negctl(c, tool, group)


NEG_TESTS: list[tuple[str, TestFn]] = [('negctl.%s.%s' % (tool, g), _negctl_test(tool, g))
                                       for tool, groups in TOOL_GROUPS.items() for g in groups]


def t_negctl_table(c: Ctx) -> str:
    """NEG_CONTROLS itself: every group a tool has, every fault known (NEG_FIXTURES, an /O of S3TESTS
    alone), every pattern compiles; and every INT 10h function of NEG_FUNCTIONS has a no-op row or a
    reason in NEG_NOOP_OK (no row and a reason both is an error too)."""
    for tool, group, fault, line, want, chip in NEG_CONTROLS:
        check(group in TOOL_GROUPS[tool], '%s has no group %s' % (tool, group))
        check(not fault.startswith('@') or fault[1:] in NEG_FIXTURES, 'no fixture %s' % fault)
        check(not fault.startswith('/O') or tool == 's3tests', '/O is S3TESTS\'s: %s' % fault)
        check(chip in ('', 'trio64', 'vplus', 'uvplus', 'v2', 'trio32'), 'chip %r' % chip)
        re.compile(line)
        re.compile(want)
    noops = {f for _, _, f, _, _, _ in NEG_CONTROLS if re.fullmatch(r'A[HX]=[0-9A-F]+', f)}
    missing = [f for f in NEG_FUNCTIONS if f not in noops and f not in NEG_NOOP_OK]
    both = [f for f in NEG_NOOP_OK if f in noops]
    check(not missing, 'INT 10h functions without a no-op row or a reason: %s' % missing)
    check(not both, 'a no-op row and a reason in NEG_NOOP_OK: %s' % both)
    return '%d rows, %d functions with a no-op row' % (len(NEG_CONTROLS), len(noops))


def tool_lines(c: Ctx, com: bytes, tool: str, args: str, save: str) -> dict[str, set[str]]:
    """One run of tool (VALIDATE or S3TESTS) with args on a machine of its own: {line name: the
    statuses it had} of its result lines, the SKIP lines of groups left out not counted."""
    m = c.machine()
    if tool == 's3tests' and Machine.chip == 'vplus':
        m.attach_streams(STREAMS_STB_POWER_ON)
    r = m.run_com(com, args, max_insn=12_000_000_000)
    c.save(save, r)
    check(r.exit and r.exit[0] == 'exit', '%s %s did not end: %s' % (tool.upper(), args, r.exit))
    out: dict[str, set[str]] = {}
    for _, name, st, _ in validate_results(GROUP_SKIP.sub('', r.stdout.decode('latin1'))):
        out.setdefault(name, set()).add(st)
    return out


def t_tool_whole(c: Ctx, tool: str) -> str:
    """<tool>_whole (issue #331): VALIDATE or S3TESTS run whole (no /G), as RUNTESTS.BAT runs them,
    against the same tool run one group at a time (/G, each on a fresh machine): every result line of
    the one is in the other, with the same statuses. A line that differs shows a group whose result
    depends on what an earlier group left (or a test the group runs miss)."""
    tn = tool.upper()
    com = c.tool(tn + '.COM')
    whole = tool_lines(c, com, tool, '/S', '%s-WHOLE' % tn)
    groups: dict[str, set[str]] = {}
    for g in TOOL_GROUPS[tool]:
        for name, st in tool_lines(c, com, tool, '/S /G %s' % g, '%s-WHOLE-G-%s' % (tn, g.upper())).items():
            groups.setdefault(name, set()).update(st)
    only_whole = sorted(set(whole) - set(groups))
    only_groups = sorted(set(groups) - set(whole))
    differ = sorted(n for n in set(whole) & set(groups) if whole[n] != groups[n])
    check(not (only_whole or only_groups or differ),
          '%s whole against /G: only whole %s; only in the group runs %s; statuses differ %s'
          % (tn, only_whole[:4], only_groups[:4],
             ['%s %s/%s' % (n, sorted(whole[n]), sorted(groups[n])) for n in differ[:4]]))
    return '%d lines, the same whole and by group' % len(whole)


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


VBESHOW_TEXT = (0x108, 0x109, 0x10A, 0x10B, 0x10C)


def vbeshow_text_errors(c: Ctx, com: bytes, mode: int) -> list[str]:
    """What is wrong with "VBESHOW <mode> /S /V" in a VESA text mode: the run (exit code 0), the result
    line (the mode, columns x rows x 4 text, the rate within 0.5 % of the VBE12_MODES timing, its
    total lines), the three D:INF lines and the picture in the text buffer while VBESHOW waits for its
    key: the white frame (DBh, 0Fh) on every edge cell, the 16 bars (DBh in the top half, B1h in the
    bottom half, foreground colour = column x 16 / columns) and the info lines centred in it."""
    cols, rows, _, _, tim, _ = VBE12_MODES[mode]
    m = c.machine()
    snap: list[bytes] = []
    m.on_key = lambda: snap.append(m.mem(0xB8000, cols * rows * 2))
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
    edge = [(y, x) for y in range(rows) for x in range(cols) if y in (0, rows - 1) or x in (0, cols - 1)]
    bad = ['%d,%d=%04X' % (y, x, cell(y, x)) for y, x in edge if cell(y, x) != 0x0FDB]
    err += ['frame cells %s' % bad[:4]] if bad else []
    for y, ch in ((1, 0xDB), (rows - 2, 0xB1)):
        bad = ['%d,%d=%04X' % (y, x, cell(y, x)) for x in range(1, cols - 1) if cell(y, x) != (x * 16 // cols) << 8 | ch]
        err += ['bar cells %s' % bad[:4]] if bad else []
    for n, text in enumerate(inf):
        row = bytes(s[2 * ((rows - 3) // 2 + n) * cols::2][:cols]).decode('latin1')
        if ' %s ' % text not in row:
            err.append('info line %d not on the screen: %r' % (n, row.strip()))
    return err


def t_vbeshow_text(c: Ctx) -> str:
    """VBESHOW in every VESA text mode, 108h-10Ch, one check each (vbeshow_text.<mode>h, see
    vbeshow_text_errors)."""
    com = c.tool('VBESHOW.COM')
    for mode in VBESHOW_TEXT:
        err = vbeshow_text_errors(c, com, mode)
        c.sub('vbeshow_text.%xh' % mode, 'FAIL' if err else 'PASS', '; '.join(err))
    return '%d text modes' % len(VBESHOW_TEXT)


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


# The graphics modes of the standard mode viewers drawn through stdshow.inc's gfxfill: tool, mode,
# bar count (ncol), bytes a line, lines. 04h-06h: the CGA frame at B8000h, 80 bytes a line, the odd
# lines from BA000h (stdshow_offset; issue #246); the others: planar at A0000h.
STDSHOW_GFX: tuple[tuple[str, int, int, int, int], ...] = (
    ('CGASHOW', 0x04, 4, 80, 200), ('CGASHOW', 0x05, 4, 80, 200), ('CGASHOW', 0x06, 2, 80, 200),
    ('EGASHOW', 0x0D, 16, 40, 200), ('EGASHOW', 0x0E, 16, 80, 200), ('EGASHOW', 0x0F, 2, 80, 350),
    ('EGASHOW', 0x10, 16, 80, 350), ('VGASHOW', 0x11, 2, 80, 480), ('VGASHOW', 0x12, 16, 80, 480))


def stdshow_bar_byte(mode: int, bar: int, plane: int) -> int:
    """The byte gfxfill writes for a bar: CGA 04h/05h four 2-bit pixels, 06h eight 1-bit pixels
    (as the CPU sees B8000h); planar one plane's bit of the bar colour, 8 pixels."""
    if mode in (0x04, 0x05):
        return bar * 0x55
    if mode == 0x06:
        return 0xFF if bar & 1 else 0
    return 0xFF if bar >> plane & 1 else 0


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
        c.sub('stdshow_gfx.%02xh' % mode, 'FAIL' if err else 'PASS', '; '.join(err))
    return '%d graphics modes' % len(STDSHOW_GFX)


def t_cgashow(c: Ctx) -> None:
    """CGASHOW /R /S /V: modes 00h-06h, the text modes at 200 lines, each at 70 Hz and 449 lines and
    the IBM resolution, 0040:0088h-0089h as before the run, a mode of another tool refused
    (stdshow_check)."""
    stdshow_check(c, 'CGASHOW')


def t_egashow(c: Ctx) -> None:
    """EGASHOW /R /S /V: modes 00h-03h and 07h at 350 lines and 0Dh-10h, each at 70 Hz and 449 lines,
    checked as CGASHOW (stdshow_check)."""
    stdshow_check(c, 'EGASHOW')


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


def no_time(out: bytes | bytearray) -> bytes:
    """The output without the 'Time spent:' line of VALIDATE (the run time differs with /V)."""
    return re.sub(rb'Time spent: [0-9.]+ s\r\n', b'', bytes(out))


def need_nasm() -> str:
    """The assembler's path (--nasm); a SKIP without one."""
    nasm = shutil.which(NASM)
    if not nasm:
        raise Skip('%s not found (--nasm)' % NASM)
    return nasm


def build_validate_cut(tmp: str, name: str, cuts: list[tuple[str, str]], tool: str = 'validate') -> bytes:
    """VALIDATE (or S3TESTS, tool) assembled in tmp as name.asm with each cut (a text found once in
    the tool's source, its replacement) made: the builds below, each a part of the tool alone."""
    nasm = need_nasm()
    t = open(os.path.join(TOOLS, tool, tool + '.asm')).read()
    for a, b in cuts:
        check(t.count(a) == 1, 'cannot cut %s.asm at %r' % (tool, a[:40]))
        t = t.replace(a, b)
    src = os.path.join(tmp, name + '.asm')
    open(src, 'w').write(t)
    out = os.path.join(tmp, name.upper() + '.COM')
    inc = [os.path.join(TOOLS, d) + os.sep for d in ('common', 'validate')]
    subprocess.run([nasm, '-f', 'bin'] + ['-i' + i for i in inc] + ['-o', out, src], check=True, cwd=tmp)
    return open(out, 'rb').read()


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



def build_validate_winb(tmp: str) -> bytes:
    """VALIDATE with only the 'VBE window B, 4F05-4F07 in std modes' test (vesa_winb)."""
    cuts = [("        call phase1\n", ""),
            ("        call setup\n        mov byte [pass],1\n", "        mov byte [pass],1\n        call vesa_winb\n        jmp emu_end\n"),
            ("        call cleanup\n", "        call cleanup\nemu_end:\n")]
    return build_validate_cut(tmp, 'valwinb', cuts)

def build_validate_bench(tmp: str) -> bytes:
    """VALIDATE with only the bench observation section (the 4F07 wrap, the planar CR6A pages) and the cleanup around it: setup stays (it sets [banks] and the
    mode 03 baseline), everything from the VGA mode lines on is cut out."""
    cuts = [("        call phase1\n", ""),
            ("        mov byte [pass],1\n", "        mov byte [pass],1\n        call bench_more\n        jmp emu_end\n"),
            ("        call cleanup\n", "emu_end:\n        call cleanup\n")]
    return build_validate_cut(tmp, 'valbench', cuts)


def build_s3tests_post(tmp: str) -> bytes:
    """S3TESTS with only the chip ID and POST MCLK lines of phase 1 and the POST tests of phase 2
    (setup, post_tests, cleanup): the paths that read chipfind's result."""
    cuts = [("        call t_post\n", "        call t_post\n        ret\n"),
            ("        GCALL G_POST,post_tests\n", "        GCALL G_POST,post_tests\n        jmp emu_end\n"),
            ("        call cleanup\n", "emu_end:\n        call cleanup\n")]
    return build_validate_cut(tmp, 's3post', cuts, 's3tests')


def t_s3tests_nochip(c: Ctx) -> str:
    """chipfind's classification of PCI devices 8811h and 8813h by CR2E and CR2F (T64-ID-1, VP-ID-1)
    and of 8905h-890Fh by the device alone ("Trio 64V+ family" in The PCI ID Repository), seen through
    S3TESTS's chip ID and MCLK lines: CR2E 10h Trio32 and 11h Trio64 with CR2F bits 7-6 clear on
    8811h and 8813h; on 8811h every CR2F with bit 6 set the Trio64V+ (spec A POST-44; 40h the data
    book's, 41h and 54h our two boards', 55h one the old nibble test missed); 8905h and 890Fh, the
    ends of the range, the Trio64V+. 8900h is a Trio64V2, whose limits this register model fails:
    t_nextname checks it on the Trio64V2 model. CR2F 80h (bit 7 alone), CR2F 40h on 8813h (no Trio64V+ test
    there), CR2E 12h with CR2F 00h and device 8910h (past the range) have no public source and are
    not classified, so no chip limit is judged: the chip ID shows n/a, the POST MCLK line is INFO with
    the limit n/a, and the phase-2 MCLK test is a SKIP. Only on a model with device 8811h, whose
    register model the other devices borrow."""
    chip = CHIPS[Machine.chip]
    if chip['dev'] != 0x8811:
        raise Skip('the %s model is no PCI device 8811h' % chip['name'])
    with tempfile.TemporaryDirectory() as tmp:
        com = build_s3tests_post(tmp)
    ids, old_cr2f = chip['ids'], Machine.cr2f      # Machine.cr2f (a fixture override) wins over ids: set both
    cases = (((0x8811, 0x10, 0x00), 'Trio32'), ((0x8811, 0x11, 0x00), 'Trio64'),
             ((0x8811, 0x11, 0x40), 'Trio64V+'), ((0x8811, 0x11, 0x41), 'Trio64V+'),
             ((0x8811, 0x11, 0x54), 'Trio64V+'), ((0x8811, 0x11, 0x55), 'Trio64V+'),
             ((0x8811, 0x11, 0x80), None), ((0x8811, 0x12, 0x00), None),
             ((0x8813, 0x10, 0x00), 'Trio32'), ((0x8813, 0x11, 0x02), 'Trio64'), ((0x8813, 0x11, 0x40), None),
             ((0x8905, 0x11, 0x00), 'Trio64V+'), ((0x890F, 0x11, 0x00), 'Trio64V+'), ((0x8910, 0x11, 0x40), None))
    try:
        for (dev, cr2e, cr2f), name in cases:
            m = c.machine()
            chip['dev'], chip['ids'], Machine.cr2f = dev, (ids[0], cr2e, cr2f, ids[3]), cr2f
            r = m.run_com(com, '/S')
            chip['dev'], chip['ids'], Machine.cr2f = 0x8811, ids, old_cr2f
            what = 'device %04X CR2E %02X CR2F %02X' % (dev, cr2e, cr2f)
            c.save('S3C%04X%02X%02X' % (dev & 0xFFF, cr2e, cr2f), r)
            check(r.exit == ('exit', 0), '%s: S3TESTS did not end cleanly: %s' % (what, r.exit))
            out = r.stdout.decode('latin1')
            skips = skips_counted(out, 'S3TESTS')
            lines = [l.rstrip() for _, l in tagged(out, 'S3TESTS')]
            cid = [l for l in lines if 'PCI' in l and l.endswith('INFO')]
            mclk = [l for l in lines if 'MCLK SR10 SR11' in l]
            check(len(mclk) == 1, '%s: no POST MCLK line: %s' % (what, lines))
            pll = [l for l in skips if 'MCLK PLL (SR10/SR11) vs datasheet' in l]
            pllr = [l for l in lines if l.startswith('MCLK PLL (SR10/SR11) vs datasheet')]
            if name:
                check(any(l.endswith(name + '  INFO') or (name + ' ') in l for l in cid),
                      '%s: the chip ID line does not name the %s: %s' % (what, name, cid))
                check(not mclk[0].endswith('INFO') and 'n/a' not in mclk[0],
                      '%s: the MCLK line is not judged: %r' % (what, mclk[0]))
                check(not pll, '%s: the phase-2 MCLK test was skipped: %s' % (what, pll))
                check(len(pllr) == 1, '%s: not one phase-2 MCLK result line: %s' % (what, pllr))
            else:
                check(any('n/a' in l for l in cid), '%s: the chip ID line names a chip: %s' % (what, cid))
                check(mclk[0].endswith('  INFO') and '/n/a kHz' in mclk[0],
                      '%s: the MCLK line judges a limit: %r' % (what, mclk[0]))
                check(len(pll) == 1 and 'SKIP: no chip classified' in pll[0],
                      '%s: no SKIP line for the phase-2 MCLK test: %s' % (what, skips))
                check(not pllr, '%s: the phase-2 MCLK test is judged next to its SKIP: %s' % (what, pllr))
    finally:
        chip['dev'], chip['ids'], Machine.cr2f = 0x8811, ids, old_cr2f
    return '%d cases' % len(cases)


def build_s3tests_efill(tmp: str) -> bytes:
    """S3TESTS with only the engine fill speed lines (t_efill, issue #157) of phase 1 and no phase 2."""
    cuts = [("        call t_pl6a\n", ""),
            ("        call compat_run\n", "")]
    return build_validate_cut(tmp, 's3efill', cuts, 's3tests')


EFILL_RE = re.compile(r'^Engine fill: (column, 4 KB apart|row, one run) \.+ (.*)  INFO$')


def efill_lines(out: str, what: str) -> dict[str, str]:
    """S3TESTS's two engine fill lines (category S3, INFO), {kind: the details}."""
    got = {}
    for cat, l in tagged(out, 'S3TESTS'):
        mm = EFILL_RE.match(l.rstrip())
        if mm:
            check(cat == 'S3', '%s: engine fill line in category %s' % (what, cat))
            check(mm.group(1) not in got, '%s: engine fill %s twice' % (what, mm.group(1)))
            got[mm.group(1)] = mm.group(2)
    check(len(got) == 2, '%s: not both engine fill lines: %s' % (what, got))
    return got


def t_s3tests_engine_fill(c: Ctx) -> str:
    """S3TESTS's engine fill speed lines (t_efill, issue #157): INFO only, never a verdict. On the
    model both lines give MCLKs a pixel, the time and the MCLK, the /V record D:EFL has the three
    runs of each kind and ok=1; with the engine stuck from the test's first fill both lines say it
    did not finish and S3TESTS ends cleanly (the 42E8h reset); with 4F02h refused there is one SKIP
    line and no engine fill line. The model has no memory timing (every fill takes its bytes / 128
    PIT counts), so the values are not checked: the card runs give them."""
    with tempfile.TemporaryDirectory() as tmp:
        com = build_s3tests_efill(tmp)
    m = c.machine()
    r = m.run_com(com, '/S /V /G core')
    c.save('S3EFILL', r)
    check(r.exit == ('exit', 0), 'S3TESTS did not end cleanly: %s' % (r.exit,))
    out = r.stdout.decode('latin1')
    lines = efill_lines(out, 'clean')
    for kind, d in lines.items():
        check(re.fullmatch(r'\d+\.\d MCLK/px, \d+\.\d us at \d+ kHz', d) is not None and not d.startswith('0.0'),
              'clean: engine fill %s: %r' % (kind, d))
    dbg = check_dbg(r.files.get('S3TESTS.DBG'), 'S3TESTS.DBG')
    efl = [l for l in dbg if l.startswith('D:EFL ')]
    check(len(efl) == 1 and re.match(r'D:EFL mclk=\d+ col=\d+,\d+,\d+ row=\d+,\d+,\d+ ok=1 cr31=[0-9A-F]{2} '
                                      r'cr50=[0-9A-F]{2} sr01=[0-9A-F]{2} cr68=[0-9A-F]{2}$', efl[0]) is not None,
          'D:EFL records: %s' % efl)
    m = c.machine()
    write = m.engine.write
    stuck_once: list[int] = []

    def stick(mm: Any, port: int, size: int, val: int) -> None:
        # stuck from t_efill's first fill on (a command with CR31 bit 1 set): the 101h mode set's
        # engine clear before it would reset the engine (42E8h) and clear the fault
        if mm.r['crtc'].get(0x31, 0) & 0x02 and port == 0x9AE8 and not stuck_once:
            mm.engine.stuck = True
            stuck_once.append(port)
        write(mm, port, size, val)
    m.engine.write = stick  # type: ignore[method-assign, assignment]
    r = m.run_com(com, '/S /V /G core')
    c.save('S3EFILL-STUCK', r)
    check(r.exit == ('exit', 0), 'stuck engine: S3TESTS did not end cleanly: %s' % (r.exit,))
    bad = {k: d for k, d in efill_lines(r.stdout.decode('latin1'), 'stuck engine').items()
           if d != 'engine did not finish'}
    check(not bad, 'stuck engine: lines that do not say so: %s' % bad)
    efl = [l for l in check_dbg(r.files.get('S3TESTS.DBG'), 'S3TESTS.DBG (stuck)') if l.startswith('D:EFL ')]
    check(len(efl) == 1 and ' ok=0 ' in efl[0], 'stuck engine: D:EFL records: %s' % efl)
    old_noop = Machine.noop
    try:
        Machine.noop = [{'ax': 0x4F02, 'bx': 0x0101}]
        m = Machine(c.rom, keys=[])
        m.post()
        r = m.run_com(com, '/S /G core')
    finally:
        Machine.noop = old_noop
    c.save('S3EFILL-NO101', r)
    check(r.exit == ('exit', 0), '4F02h refused: S3TESTS did not end cleanly: %s' % (r.exit,))
    out = r.stdout.decode('latin1')
    sk = [l for l in skips_counted(out, 'S3TESTS') if 'Engine fill' in l]
    check(len(sk) == 1 and sk[0].rstrip().endswith('SKIP: 4F02h 101h refused'), '4F02h refused: SKIP lines %s' % sk)
    check(not [l for _, l in tagged(out, 'S3TESTS') if l.startswith('Engine fill')],
          '4F02h refused: an engine fill result line')
    return ', '.join('%s %s' % (k.split(',')[0], d.split(',')[0]) for k, d in lines.items())


def t_s3tests_mclk_board(c: Ctx) -> str:
    """S3TESTS's two MCLK lines against the 86C764X board policy (mclkbrd: T64-MEM-7 and the owner's
    decision of 25 November 2026): on a Trio64 with CR2F 20h, the 86C764X of the card runs, an MCLK
    above the data book's 60 MHz (MEM-1) up to 70 MHz is INFO with ' board max 70000', not WARN 02;
    above 70 MHz, and with CR2F 02h (the 86C764-P cards) at 70 MHz, it stays WARN 02; 50 MHz is a
    PASS. SR10/SR11 are set after POST to the POST-23 values. Only on the Trio64 model."""
    if Machine.chip != 'trio64':
        raise Skip('the board policy is for the Trio64 (--chip 764, 764x or 764p)')
    with tempfile.TemporaryDirectory() as tmp:
        com = build_s3tests_post(tmp)
    chip = CHIPS[Machine.chip]
    ids, old_cr2f = chip['ids'], Machine.cr2f
    # CR2F, SR10, SR11 (MCLK kHz), the verdict of both lines
    cases = ((0x20, 0x27, 0x56, 'INFO'),        # 70.0 MHz on the 86C764X: the board policy
             (0x02, 0x27, 0x56, 'WARN 02'),     # 70.0 MHz on the 86C764-P: above MEM-1
             (0x20, 0x27, 0x59, 'WARN 02'),     # 72.4 MHz on the 86C764X: above the policy
             (0x20, 0x41, 0x28, 'PASS'))        # 50.1 MHz
    try:
        for cr2f, sr10, sr11, verdict in cases:
            chip['ids'], Machine.cr2f = (ids[0], 0x11, cr2f, ids[3]), cr2f
            m = c.machine()
            m.r['seq'][0x10], m.r['seq'][0x11] = sr10, sr11
            r = m.run_com(com, '/S')
            what = 'CR2F %02X SR10/SR11 %02X/%02X' % (cr2f, sr10, sr11)
            c.save('S3MCLK%02X%02X%02X' % (cr2f, sr10, sr11), r)
            check(r.exit == ('exit', 0), '%s: S3TESTS did not end cleanly: %s' % (what, r.exit))
            lines = [l.rstrip() for _, l in tagged(r.stdout.decode('latin1'), 'S3TESTS')]
            got = [l for l in lines if 'MCLK SR10 SR11' in l or l.startswith('MCLK PLL (SR10/SR11)')]
            check(len(got) == 2, '%s: not two MCLK lines: %s' % (what, lines))
            for l in got:
                check(l.endswith('  ' + verdict), '%s: expected %s: %r' % (what, verdict, l))
                check(('board max 70000' in l) == (verdict == 'INFO'), '%s: board note: %r' % (what, l))
    finally:
        chip['dev'], chip['ids'], Machine.cr2f = 0x8811, ids, old_cr2f
    return '%d cases' % len(cases)


def t_s3tests_cr54_reserved(c: Ctx) -> str:
    """S3TESTS group 764 when CR54 bits 2-0, reserved on the Trio64 (T32/64 CR54), read back set (issue
    #311). fifo_res writes CR54 again with them 0 and reads it: (1) a model that shows bit 0 in 107h
    whatever is written (CR67 = 10h, 107h's colour mode alone; the 2 MB Trio64 cards read 31h after
    the ROM's 30h): the 107h line is INFO with ' chip sets bits 2-0', its D:FIF record cr54=31
    cr54w=31, the other lines PASS with cr54w=--; (2) /O CR54+01, bit 0 written and stored: every
    FIFO M line WARN 02 without the note, cr54w with bits 2-0 0. Only on the Trio64 model, 2 MB."""
    if Machine.chip != 'trio64':
        raise Skip('group 764 is the Trio64 FIFO M (--chip 764, 764x or 764p)')
    com = c.tool('S3TESTS.COM')
    saved = Machine.vram
    Machine.vram = 2
    try:
        res = []
        for shown, tail in ((True, ''), (False, ' /O CR54+01')):
            m = c.machine()
            if shown:
                m.cr_shown[0x54] = lambda r: 1 if r['crtc'].get(0x67, 0) == 0x10 else 0
            r = m.run_com(com, '/S /V /G 764' + tail, max_insn=6_000_000_000)
            what = 'S3TESTS /G 764' + tail + (' (bit 0 shown in 107h)' if shown else '')
            c.save('S3CR54R' if shown else 'S3CR54W', r)
            check(r.exit is not None and r.exit[0] == 'exit', '%s did not end: %s' % (what, r.exit))
            fifo = [l.rstrip() for cat, l in tagged(r.stdout.decode('latin1'), 'S3TESTS') if l.startswith('FIFO M ')]
            fif = {l.split()[1][5:]: l for l in check_dbg(r.files.get('S3TESTS.DBG'), 'S3TESTS.DBG')
                   if l.startswith('D:FIF ')}
            check(len(fifo) > 1 and '0107' in fif, '%s: FIFO M lines %s, D:FIF modes %s' % (what, fifo, sorted(fif)))
            for l in fifo:
                mode = l.split()[2]
                rec = fif.get(mode, '')
                if shown and mode == '0107':
                    check(l.endswith(' chip sets bits 2-0  INFO'), '%s: 107h line %r' % (what, l))
                    check(' cr54=31 cr54w=31 ' in rec, '%s: 107h record %r' % (what, rec))
                elif shown:
                    check(l.endswith('  PASS') and ' cr54w=-- ' in rec, '%s: %r, %r' % (what, l, rec))
                else:
                    w = re.search(r'  WARN ([0-9A-F]{2})$', l)
                    cw = re.search(r' cr54w=([0-9A-F]{2}) ', rec)
                    check(w is not None and int(w.group(1), 16) & 2 and 'chip sets' not in l,
                          '%s: expected WARN 02: %r' % (what, l))
                    check(cw is not None and not int(cw.group(1), 16) & 7, '%s: record %r' % (what, rec))
            res.append(len(fifo))
    finally:
        Machine.vram = saved
    return '%d and %d FIFO M lines' % tuple(res)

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
ENV_OK = 'Environment check OK'
ENV_ERROR = re.compile(r'^Environment check: ERROR, INT 10h is hooked by a program resident in DOS at '
                       r'([0-9A-F]{4}):[0-9A-F]{4}(\r\n\(behind VGALOG, which RUNTESTS loads and the check allows\))?\.\r?$', re.M)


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


def t_validate_bench(c: Ctx) -> str:
    """VALIDATE's bench observation section alone: the bench lines PASS and cleanup still finds
    the mode 03 baseline of the standard registers."""
    with tempfile.TemporaryDirectory() as tmp:
        com = build_validate_bench(tmp)
    r = c.machine().run_com(com, '/S')
    c.save('VALBENCH', r)
    check(r.exit == ('exit', 0), 'VALIDATE bench did not end cleanly: %s' % (r.exit,))
    text = r.stdout.decode('latin1')
    skips_counted(text, 'VALIDATE')
    names: tuple[str, ...] = ('4F07 display start near the end of memory', 'Planar 102h pages past 256 KB/plane',
                              'Mode 03 after all tests', 'Cleanup: VRAM zeroed')
    lines = [l for _, l in tagged(text, 'VALIDATE')]
    if Machine.vram < 2:               # no planar page past 256 KB/plane: a SKIP line instead
        names = tuple(n for n in names if not n.startswith('Planar'))
        check(any('no page past 256 KB/plane' in l for l in skips_counted(text, 'VALIDATE')),
              'no planar SKIP line at %d MB' % Machine.vram)
    got = [l for l in lines for n in names if l.startswith(n)]
    check(len(got) == len(names), 'only %d of the %d bench lines: %s' % (len(got), len(names), lines))
    # mode 03 after the tests: VALIDATE compares the standard registers only (issue #253), so any
    # leftover is an error; a leftover in the S3 extensions is S3TESTS's cleanup line
    bad = [l.strip() for l in got if not l.rstrip().endswith('PASS')]
    check(not bad, '%d bench lines not PASS:\n    ' % len(bad) + '\n    '.join(bad))
    return '%d lines' % len(got)


def t_validate_vbe(c: Ctx) -> str:
    """VALIDATE's VBE function tests alone (vesa_more: 4F00 vs 4F08, 4F04 state masks, invalid
    subfunctions, window B and 4F05h-4F07h in modes 03h and 13h, undefined functions, 4F0A table, 4F10
    power, 4F15 DDC): each of the eight lines exactly once, each PASS or INFO (4F15 its own check,
    validate_vbe.4f15; 4F14h and the DCLK VCO are S3TESTS's, s3tests_vbe); and one
    'AH=0Eh text in mode xxxx' line for each packed and direct colour mode the ROM offers, every one
    PASS."""
    with tempfile.TemporaryDirectory() as tmp:
        com = build_validate_vbe(tmp)
    r = c.machine().run_com(com, '')
    c.save('VALVBE', r)
    check(r.exit and r.exit[0] == 'exit', 'VALIDATE did not end: %s' % (r.exit,))
    lines = [l for _, l in tagged(r.stdout.decode('latin1'), 'VALIDATE')]
    skips_counted(r.stdout.decode('latin1'), 'VALIDATE')
    names = ('4F00 capabilities', '4F04 state masks', 'VBE invalid', 'VBE window B', 'VBE undefined', '4F0A table',
             '4F10 power', '4F15 DDC')
    tests = [l for l in lines if l.startswith(names) and re.search(r'  (PASS|FAIL [0-9A-F]+|WARN [0-9A-F]+|INFO)$', l)]
    # each of the eight labels exactly once: a repeated label must not stand in for a missing one
    count = {n: sum(1 for l in tests if l.startswith(n)) for n in names}
    wrong = ['%s x%d' % (n, k) for n, k in count.items() if k != 1]
    check(not wrong, 'VBE lines not there exactly once: %s; lines %s' % (', '.join(wrong), tests))
    # PASS or INFO: the model has no DDC lines and the ROM's 4F15h BL=00h reports no DDC level
    # (VBE-84, INFO "DDC2 not offered"), and a BIOS may lack the VBE 2.0 functions (INFO); a FAIL or WARN is an error on every ROM. The 4F15 line is its own check (validate_vbe.4f15), so that
    # EXPECTED_FAIL can name it alone
    ddc = [l.strip() for l in tests if l.startswith('4F15 DDC')]
    ok = ('PASS', 'INFO')
    c.sub('validate_vbe.4f15', 'PASS' if all(l.endswith(ok) for l in ddc) else 'FAIL', '; '.join(ddc))
    bad = [l.strip() for l in tests if not l.startswith('4F15 DDC') and not l.rstrip().endswith(ok)]
    check(not bad, '%d tests not PASS or INFO:\n    ' % len(bad) + '\n    '.join(bad))
    vendor_checks(c, 'validate_vbe', tests=tests)
    direct = tty_text_lines(lines, 'validate_vbe')
    want = [mode for mode in vesa_supported(c.machine()) if mode in TTY_MODES]
    check(sorted(direct) == want, 'AH=0Eh text lines for %s, not the packed and direct colour modes %s'
          % (['%03Xh' % k for k in sorted(direct)], ['%03Xh' % k for k in want]))
    bad = [l for l in direct.values() if not l.endswith('PASS')]
    check(not bad, '%d AH=0Eh text lines not PASS:\n    ' % len(bad) + '\n    '.join(bad))
    return '%d tests, AH=0Eh text in %d modes' % (len(tests), len(direct))



def t_validate_winb(c: Ctx) -> str:
    """Negative controls of VALIDATE's 'VBE window B, 4F05-4F07 in std modes' line (the run with the ROM
    intact is validate_vbe), two fixtures on the INT 10h entry:
    - accepted, nothing changed: 4F05h BL = 1 and 4F06h/4F07h in modes 03h and 13h return 004Fh at
      once: WARN 55 (1, 4, 10h, 40h);
    - accepted with a change: 4F05h BL = 1 runs as BL = 0 (it moves window A), 4F06h/4F07h in modes
      03h and 13h return 004Fh with CR13 changed: FAIL 00A2 (2, 20h, 80h), the line showing the bank
      window A shows (its mark in video memory, issue #253) moved from 1 to 2 as bank=02(01).
    A third run refuses 4F05h BL = 1 but flips CR6A bits 7-6, an S3 register VALIDATE does not read:
    the line passes (S3TESTS's line compares the bank bits 5-0 only, s3tests_winb)."""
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

def build_s3tests_vbe(tmp: str) -> bytes:
    """S3TESTS with only the VBE function lines of s3_vesa_more (window B and the standard modes in the
    S3 registers, the DPMS sync in SR0D, 4F14h, the DCLK VCO)."""
    cuts = [("        call phase1\n", ""),
            ("        call setup\n        GCALL G_POST,post_tests\n", ""),
            ("        mov byte [pass],1\n", "        mov byte [pass],1\n        call s3_vesa_more\n        jmp emu_end\n"),
            ("        call cleanup\n", "        call cleanup\nemu_end:\n")]
    return build_validate_cut(tmp, 's3vbe', cuts, 's3tests')


def t_s3tests_vbe(c: Ctx) -> str:
    """S3TESTS's VBE function lines alone (s3_vesa_more: window B and 4F05h-4F07h in modes 03h and 13h
    against the S3 registers, 4F10h DPMS sync control in SR0D, 4F14h S3 OEM functions with the refresh
    rates measured, the DCLK VCO at every rate): each of the four lines exactly once, each PASS or
    INFO on any ROM (a BIOS may lack 4F10h or the S3 OEM 4F14h: INFO)."""
    with tempfile.TemporaryDirectory() as tmp:
        com = build_s3tests_vbe(tmp)
    r = c.machine().run_com(com, '/S')
    c.save('S3VBE', r)
    check(r.exit and r.exit[0] == 'exit', 'S3TESTS did not end: %s' % (r.exit,))
    out = r.stdout.decode('latin1')
    lines = [l for _, l in tagged(out, 'S3TESTS')]
    skips_counted(out, 'S3TESTS')
    names = ('VBE window B, std modes: S3', '4F10 DPMS sync control', '4F14 S3 OEM', 'DCLK VCO')
    tests = [l for l in lines if l.startswith(names) and re.search(r'  (PASS|FAIL [0-9A-F]+|WARN [0-9A-F]+|INFO)$', l)]
    count = {n: sum(1 for l in tests if l.startswith(n)) for n in names}
    wrong = ['%s x%d' % (n, k) for n, k in count.items() if k != 1]
    check(not wrong, 'S3 VBE lines not there exactly once: %s; lines %s' % (', '.join(wrong), tests))
    bad = [l.strip() for l in tests if not l.rstrip().endswith(('PASS', 'INFO'))]
    check(not bad, '%d tests not PASS or INFO:\n    ' % len(bad) + '\n    '.join(bad))
    return '%d tests' % len(tests)


def t_s3tests_winb(c: Ctx) -> str:
    """Negative controls of S3TESTS's 'VBE window B, std modes: S3 registers' line (the run with the
    ROM intact is s3tests_vbe), fixtures on the INT 10h entry:
    - accepted, nothing changed: 4F05h BL = 1 and 4F06h/4F07h in modes 03h and 13h return 004Fh at
      once: PASS (the calls not refused are VALIDATE's warn bits);
    - accepted with a change: 4F05h BL = 1 runs as BL = 0 (it moves window A, CR6A), 4F06h/4F07h in
      modes 03h and 13h return 004Fh with CR51 changed: FAIL 00A2 (2, 20h, 80h), the line showing the
      bank moved from 1 to 2 as CR6A=02(01);
    - 4F05h BL = 1 refused but CR6A bits 7-6 flipped, reserved (T32/64 table A-17), as the DSP-3364P
      read them (41h before, 81h after, 764x_015): PASS, the bank bits 5-0 only are compared."""
    with tempfile.TemporaryDirectory() as tmp:
        com = build_s3tests_vbe(tmp)
    res = []
    for change, want in ((False, 'PASS'), (True, 'FAIL 00A2'), (None, 'PASS')):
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
                    m.r['crtc'][0x51] = 0x30     # the extended offset bits, 0 in modes 03h and 13h
                return {'ax': 0x004F}
            return None
        m = c.machine()
        vbe_fixture(m, fix)
        r = m.run_com(com, '/S')
        c.save('S3WINB-%s-%s' % (want.split()[0], {False: 'N', True: 'C', None: 'F'}[change]), r)
        check(r.exit and r.exit[0] == 'exit', 'S3TESTS did not end: %s' % (r.exit,))
        lines = [l.strip() for _, l in tagged(r.stdout.decode('latin1'), 'S3TESTS') if l.startswith('VBE window B')]
        check(len(lines) == 1 and lines[0].endswith('  ' + want), 'expected one line ending %s: %s' % (want, lines))
        check(('CR6A=02(01)' in lines[0]) == bool(change), 'CR6A=02(01) expected on the FAIL line only: %s' % lines)
        res.append(want)
    return ', '.join(res)


def build_s3tests_s3num(tmp: str) -> bytes:
    """S3TESTS with only its section 'S3 SVGA modes via INT 10h AH=00' (svga_modes: the AH=00h lines,
    4F02h with BH = 0, 0201h and 0203h)."""
    cuts = [("        call phase1\n", ""),
            ("        call setup\n        GCALL G_POST,post_tests\n", ""),
            ("        mov byte [pass],1\n", "        mov byte [pass],1\n        call svga_modes\n        jmp emu_end\n"),
            ("        call cleanup\n", "        call cleanup\nemu_end:\n")]
    return build_validate_cut(tmp, 's3num', cuts, 's3tests')


# S3NUM_RUNS: the fixtures of t_s3tests_s3numbers, each with the result it wants on the lines
# 4F02 0049h, 4F02 004Bh, 4F02 0201h, 4F02 0203h. Faults (fixture keys): 'bh0' 4F02h 0049h refused;
# 'keep' 8201h runs as 0201h (memory cleared); 'next' 0204h runs as 0103h (accepted); 'no201' 4F02h
# and 4F01h with 0201h/8201h refused; 'mib203' 4F01h 0203h returns 004Fh with no block; 'cur' 4F03h
# after 0201h returns 0201h (S3M-7: PASS) and after 0203h returns 0105h. The ROM's own 4F03h, 0101h
# or 0103h (owner decision S3-2XX-2), is WARN 02 until Q-2026-12-05-1 is answered.
S3NUM_RUNS: tuple[tuple[str, tuple[str, ...], tuple[str, str, str, str]], ...] = (
    ('intact', (), ('PASS', 'PASS', 'WARN 02', 'WARN 02')),
    ('A', ('bh0', 'keep', 'next'), ('FAIL 0007', 'PASS', 'FAIL 0008', 'FAIL 0020')),
    ('B', ('no201', 'mib203'), ('PASS', 'PASS', 'WARN 01', 'FAIL 0004')),
    ('C', ('cur',), ('PASS', 'PASS', 'PASS', 'FAIL 0010')))


def s3num_fixture(faults: tuple[str, ...]) -> Callable[[Machine, dict[str, int]], dict[str, int] | None]:
    """The INT 10h fixture of one S3NUM_RUNS entry: the faults named, on top of the ROM."""
    last = [0]                          # the number of the last 4F02h, bit 15 clear (0: an AH=00h set)

    def fix(m: Machine, regs: dict[str, int]) -> dict[str, int] | None:
        ax, bx, cx = regs['ax'], regs['bx'], regs['cx']
        if ax >> 8 == 0:
            last[0] = 0
        if ax == 0x4F02:
            if 'bh0' in faults and bx == 0x0049:
                return {'ax': 0x014F}
            if 'no201' in faults and bx & 0x7FFF == 0x0201:
                return {'ax': 0x014F}
            if 'keep' in faults and bx == 0x8201:
                m.mu.reg_write(UC_X86_REG_BX, 0x0201)
            if 'next' in faults and bx == 0x0204:
                m.mu.reg_write(UC_X86_REG_BX, 0x0103)
            if bx & 0x7FFF not in (0x0202, 0x0204):
                last[0] = bx & 0x7FFF
        if ax == 0x4F01 and cx == 0x0201 and 'no201' in faults:
            return {'ax': 0x014F}
        if ax == 0x4F01 and cx == 0x0203 and 'mib203' in faults:
            return {'ax': 0x004F}
        if ax == 0x4F03 and 'cur' in faults and last[0] in (0x0201, 0x0203):
            return {'ax': 0x004F, 'bx': 0x0201 if last[0] == 0x0201 else 0x0105}
        return None
    return fix


def t_s3tests_s3numbers(c: Ctx) -> str:
    """S3TESTS's lines '4F02 0049h/004Bh = AH=00 49h/4Bh' (spec C S3M-4, VBE-42) and '4F02 0201h/0203h
    = VESA 0101/0103' (S3M-7) with the ROM intact (PASS, and WARN 02 on 0201h/0203h: 4F03h returns
    0101h/0103h, owner decision S3-2XX-2, asked back as Q-2026-12-05-1) and under the fault fixtures of S3NUM_RUNS on the INT 10h
    entry, so that each fail and warn bit and a 4F03h of 0201h (PASS) are seen to work. The
    lines 'AH=00 49h/4Bh' are not touched by the faults and PASS in every run."""
    with tempfile.TemporaryDirectory() as tmp:
        com = build_s3tests_s3num(tmp)
    names = ('4F02 0049h', '4F02 004Bh', '4F02 0201h', '4F02 0203h')
    res = []
    for run, faults, want in S3NUM_RUNS:
        m = c.machine()
        if faults:
            vbe_fixture(m, s3num_fixture(faults))
        r = m.run_com(com, '/S')
        c.save('S3NUM-%s' % run.upper(), r)
        check(r.exit and r.exit[0] == 'exit', 'S3TESTS did not end: %s' % (r.exit,))
        lines = [l.strip() for _, l in tagged(r.stdout.decode('latin1'), 'S3TESTS')]
        for name, w in zip(names, want):
            got = [l for l in lines if l.startswith(name)]
            check(len(got) == 1 and got[0].endswith('  ' + w), 'run %s: expected one %s line ending %s: %s'
                  % (run, name, w, got))
        ah00 = [l for l in lines if l.startswith('AH=00 ')]
        check(len(ah00) == 2 and all(l.endswith('  PASS') for l in ah00), 'run %s: AH=00 lines %s' % (run, ah00))
        res.append('%s %s' % (run, '/'.join(w.split()[-1] for w in want)))
    return ', '.join(res)


def tty_text_lines(lines: list[str], what: str, name: str = 'AH=0Eh text') -> dict[int, str]:
    """VALIDATE's 'AH=0Eh text in mode xxxx' result lines (dtext, issue #77), or those of another name
    ('BIOS output', doone, issue #74), by mode, each mode once."""
    out: dict[int, str] = {}
    for l in lines:
        mm = re.match(re.escape(name) + r' in mode ([0-9A-F]{4}) .*  (PASS|FAIL [0-9A-F]+|WARN [0-9A-F]+|INFO)$', l)
        if mm:
            k = int(mm.group(1), 16)
            check(k not in out, '%s: %s in mode %04X twice' % (what, name, k))
            out[k] = l.strip()
    return out


def t_validate_vesa_text(c: Ctx) -> str:
    """Negative controls of VALIDATE's AH=0Eh text test (dtext, issue #77; the run with the ROM intact is
    validate_vbe): with AH=0Eh and AH=07h no-ops (Machine.noop, POST run fresh) every AH=0Eh line is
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


def t_validate_vga(c: Ctx) -> str:
    """VALIDATE's VGA modes, Mode X and VGA BIOS function parts alone (build_validate_vga): each mode
    line in the category of its mode, at least 21 mode and 35 function lines, every line PASS but
    the known WARN 01 lines (modes 07h and 0Fh: the mono palette), one check each (validate_vga.<category>.<check>); with /V the same output
    as /S and VALIDATE.DBG with a D:TEST record per test. The INT 1Fh vector is the same before and
    after the run (#288: the AX=1120h test left it pointing into VALIDATE)."""
    with tempfile.TemporaryDirectory() as tmp:
        com = build_validate_vga(tmp)
    v = '/V' if has_verbose() else ''
    m0 = c.machine()
    i1f = bytes(m0.mem(0x7C, 4))
    r0 = m0.run_com(com, v)
    c.save('VALVGA', r0)
    check(r0.exit and r0.exit[0] == 'exit', 'VALIDATE did not end: %s' % (r0.exit,))
    # the machine as found (src/tools/CLAUDE.md): the AX=1120h test points INT 1Fh at a font inside
    # VALIDATE and a mode set does not reset it, so the test puts it back (#288)
    after1f = bytes(m0.mem(0x7C, 4))
    check(after1f == i1f, 'VALIDATE left INT 1Fh at %04X:%04X, found %04X:%04X (#288)'
          % (struct.unpack('<HH', after1f)[::-1] + struct.unpack('<HH', i1f)[::-1]))
    tl = tagged(r0.stdout.decode('latin1'), 'VALIDATE')
    skips_counted(r0.stdout.decode('latin1'), 'VALIDATE')
    tests = [l for _, l in tl]
    for cat, l in tl:
        m = re.match(r'Mode ([0-9A-F]{2})h', l)
        check(not m or cat == mode_cat(int(m.group(1), 16)), 'VALIDATE: %s in category %s' % (l[:12], cat))
    vga = [l for l in tests if l.startswith(('Mode ', 'Text 80x50'))]
    func = [l for l in tests if l.startswith(('AH=', 'AX=', 'DAC '))]
    # the 15 VGATEST modes of vgaref.inc (no 350-line variants since 21 November 2026) and the Mode X lines
    check(len(vga) >= 15 + 6, 'only %d VGA/Mode X lines' % len(vga))
    check(len(func) >= 35, 'only %d VGA BIOS function lines' % len(func))
    # lines that may give WARN/INFO instead of PASS, each with its public or project source:
    # in the mono modes a palette other than the mono formula (VALIDATE dac_mono) is a WARN, as
    # IBM's is not published (other BIOSes may load another); the Chip ID line is INFO by design (no tolerance here rests on a vendor BIOS's values)
    # (INFO lines are no checks); one check each, validate_vga.<category>.<check>
    known = (('Mode 07h', 'WARN 01'), ('Mode 0Fh', 'WARN 01'))
    validate_subs(c, 'validate_vga', r0.stdout.decode('latin1'),
                  lambda cat, name, st: st == 'PASS' or any(name.startswith(a) and st == b for a, b in known))
    if v:
        r1 = c.machine().run_com(com, '/S')
        check(b'kHz' not in bytes(r1.stderr or b''), 'VALIDATE /S: the notice is still printed')
        check(no_time(r1.stdout) == no_time(r0.stdout), 'output differs without /V')
        dl = check_dbg(r0.files.get('VALIDATE.DBG'), 'VALIDATE.DBG')
        check(sum(1 for l in dl if l.startswith('D:TEST')) >= len(tests), 'fewer D:TEST records than tests')
    return '%d tests' % len(tests)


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


VLOG_GROUPS = '/V /S /G vesamodes,vesafn,bench'   # the VRAM test, the planar modes and the planar pages


def rom_id(rom: bytes) -> str:
    """What VALIDATE's D:ENV VROMID= names (vdebug.inc vromid): the first run of 12 or more printable
    characters (20h-7Eh, at most 64, trailing spaces off) in the ROM's size, or 'none'."""
    last = (rom[2] * 512 or 0x10000) - 1
    i = 0
    while i <= last:
        n = d = 0
        while i + n <= last and n < 64 and 0x20 <= rom[i + n] <= 0x7E:
            n += 1
            if rom[i + n - 1] != 0x20:
                d = n
        if d >= 12:
            return rom[i:i + d].decode('ascii')
        i += n + 1
    return 'none'


def vlog_faults(m: Machine) -> None:
    """The two faults of the 25 November 2026 card runs, put into the model: the planar window shows
    bank 0 whatever the page (every planar bank aliased, issue #99) and, in the packed window, bit 15 of
    the upper dword of each 64-bit memory word reads 0 (byte 5, bit 7: the 2 MB 764-P card)."""
    wkey = m._wkey

    def aliased() -> tuple[str, int]:
        kind, base = wkey()
        return (kind, 0) if kind == 'planar' else (kind, base)

    def md47(uc: Any, acc: int, addr: int, size: int, val: int, ud: Any) -> None:
        if m.win[0] != 'packed':
            return
        for a in range(addr, addr + size):
            if a % 8 == 5:
                b = uc.mem_read(a, 1)[0]
                if b & 0x80:
                    uc.mem_write(a, bytes([b & 0x7F]))
    setattr(m, '_wkey', aliased)
    m.mu.hook_add(UC_HOOK_MEM_READ, md47, None, 0xA0000, 0xAFFFF)


def vlog_lines(out: str, dl: list[str], what: str) -> None:
    """Every result line of stdout is a whole D:RES record (the name, the details and the verdict),
    apart from the timed lines (nothing is logged in timed code) and the SKIP lines (D:SKIP)."""
    res = {l[len('D:RES '):] for l in dl if l.startswith('D:RES ')}
    lines = [l for l in out.split('\r\n') if re.match(r'(%s) +\S' % '|'.join(CATS), l)
             and re.search(r'  (PASS|FAIL [0-9A-F]{4}|WARN [0-9A-F]{2}|INFO)$', l) and 'Time:' not in l]
    check(lines, '%s: no result lines' % what)
    miss = [l for l in lines if l not in res]
    check(not miss, '%s: %d result lines not a D:RES record, first %r' % (what, len(miss), miss[:1]))
    dbl = [l for l in dl if l.startswith('D:RES') and 'D:RES' in l[5:]]
    check(not dbl, '%s: D:RES record with a second D:RES in it: %r' % (what, dbl[:1]))


def vlog_clean(c: Ctx, out: str, dl: list[str], tool: str = 'validate') -> None:
    """A run without faults: the ROM named, every result a D:RES record, the VESA tests named with
    their mode; VALIDATE: no D:PLN and each planar page read back right (D:PPG); S3TESTS: D:VRS with no
    error and CR6A = bank*4 in each planar page (D:PPG)."""
    size = c.rom[2] * 512 or 0x10000
    env = [l for l in dl if l.startswith('D:ENV SYSBIOS=')]
    check(env and env[0].endswith(' CRC=%08X' % zlib.crc32(c.rom[:size])), 'D:ENV CRC wrong: %r' % env[:1])
    check('D:ENV VROMID=' + rom_id(c.rom) in dl, 'no D:ENV VROMID=%s' % rom_id(c.rom))
    vlog_lines(out, dl, 'clean run')
    vesa = [l for l in dl if l.startswith('D:TEST VESA')]
    check(vesa and all(re.fullmatch(r'D:TEST VESA [0-9A-F]{4}( linear)?', l) for l in vesa),
          'D:TEST VESA without the mode: %r' % [l for l in vesa if not re.fullmatch(r'D:TEST VESA [0-9A-F]{4}.*', l)][:1])
    if tool == 's3tests':
        vrs = [l for l in dl if l.startswith('D:VRS')]
        check([l.split()[1] for l in vrs] == ['pat=00000000', 'pat=FFFFFFFF'], 'D:VRS records: %r' % vrs)
        check(all(' err=0 or=00000000:00000000 lanes=0 0 0 0 0 0 0 0' in l for l in vrs), 'D:VRS errors: %r' % vrs)
        for l in dl:
            if l.startswith('D:PPG'):
                m = re.fullmatch(r'D:PPG bank=([0-9A-F]{2}) CR6A=([0-9A-F]{2})', l)
                check(m is not None and int(m.group(2), 16) & 0x3F == int(m.group(1), 16) * 4, 'D:PPG %r' % l)
        return
    check(not [l for l in dl if l.startswith('D:PLN')], 'D:PLN without a planar error')
    for l in dl:
        if l.startswith('D:PPG'):
            m = re.fullmatch(r'D:PPG bank=([0-9A-F]{2}) exp=([0-9A-F]{8}) got=([0-9A-F]{8})', l)
            check(m is not None and m.group(2) == m.group(3) == '5A5A00' + m.group(1), 'D:PPG %r' % l)


def vlog_faulty(out: str, dl: list[str], tool: str = 'validate') -> None:
    """The faulty run. S3TESTS: D:VRS names bit 15 of the upper dword in byte lane 5 alone, with the
    count the VRAM line prints. VALIDATE: the planar check logs its wrong bytes (D:PLN) and the planar
    pages every bank (D:PPG, all showing bank 0's last write), each followed by a register dump in the
    mode."""
    vlog_lines(out, dl, 'faulty run')
    if tool == 's3tests':
        vr = re.search(r'VRAM all banks.* ([0-9]+) errors, first at', out)
        check(vr is not None, 'the VRAM test found no error')
        assert vr is not None
        vrs = [re.fullmatch(r'D:VRS pat=([0-9A-F]{8}) err=([0-9]+) or=([0-9A-F:]{17}) lanes=0 0 0 0 0 ([0-9]+) 0 0', l)
               for l in dl if l.startswith('D:VRS')]
        check(len(vrs) == 2 and all(m and m.group(3) == '00008000:00000000' and m.group(2) == m.group(4) for m in vrs),
              'D:VRS records do not name bit 15 of the upper dword in lane 5: %r' % [l for l in dl if l.startswith('D:VRS')])
        check(sum(int(m.group(2)) for m in vrs if m) == int(vr.group(1)), 'D:VRS errors do not add up to the VRAM line')
        return
    pl = [i for i, l in enumerate(dl) if l.startswith('D:PLN')]
    if re.search(r'VESA 0104 .*plane 00 @00000000 .*FAIL 0020', out):
        check(pl and dl[pl[0] + 1].startswith('D:REG'), 'no D:PLN record or no register dump after the first')
    pg = [i for i, l in enumerate(dl) if l.startswith('D:PPG')]
    if Machine.vram >= 2:
        check(len(pg) == Machine.vram * 4, '%d D:PPG records, expected %d' % (len(pg), Machine.vram * 4))
        last = '5A5A%04X' % (len(pg) - 1)
        check(all(dl[i].split()[3] == 'got=' + last for i in pg), 'D:PPG: not every bank shows %s' % last)
        check(dl[pg[-1] + 1].startswith('D:REG'), 'no register dump after the planar pages: %r' % dl[pg[-1] + 1])


def vlog_run(c: Ctx, tool: str, groups: str) -> str:
    """t_validate_vlog and t_s3tests_vlog: tool (validate or s3tests) /V with groups, clean, on the
    console, with the faults of vlog_faults and with them at 1 MB."""
    tn = tool.upper()
    com = c.tool(tn + '.COM')
    dbg = tn + '.DBG'
    r0 = c.machine().run_com(com, groups)
    c.save(tn[:3] + 'VLOG', r0)
    check(r0.exit and r0.exit[0] == 'exit', '%s did not end: %s' % (tn, r0.exit))
    out0 = r0.stdout.decode('latin1')
    d0 = check_dbg(r0.files.get(dbg), dbg)
    vlog_clean(c, out0, d0, tool)
    r1 = c.machine().run_com(com, groups, stdout_is_file=False)
    check(no_time(r1.stdout) == no_time(r0.stdout), '%s on the console prints other text than to a file' % tn)
    d1 = check_dbg(r1.files.get(dbg), dbg + ' (console)')
    check([l for l in d1 if l.startswith('D:RES')] == [l for l in d0 if l.startswith('D:RES')],
          'the D:RES records differ on the console')
    m = c.machine()
    vlog_faults(m)
    r2 = m.run_com(com, groups)
    c.save(tn[:3] + 'VLOGF', r2)
    check(r2.exit and r2.exit[0] == 'exit', '%s did not end with the faults: %s' % (tn, r2.exit))
    vlog_faulty(r2.stdout.decode('latin1'), check_dbg(r2.files.get(dbg), dbg + ' (faults)'), tool)
    saved = Machine.vram                        # the 1 MB cards: no planar pages test
    Machine.vram = 1
    try:
        m = c.machine()
        vlog_faults(m)
        r3 = m.run_com(com, groups)
        c.save(tn[:3] + 'VLOGF1', r3)
        check(r3.exit and r3.exit[0] == 'exit', '%s did not end with the faults at 1 MB: %s' % (tn, r3.exit))
        out3 = r3.stdout.decode('latin1')
        if tool == 'validate':
            check(re.search(r'VESA 0104 .*plane 00 @00000000 .*FAIL 0020', out3) is not None, '1 MB: 0104 does not fail')
        vlog_faulty(out3, check_dbg(r3.files.get(dbg), dbg + ' (faults, 1 MB)'), tool)
    finally:
        Machine.vram = saved
    return '%d D:RES records' % sum(1 for l in d0 if l.startswith('D:RES'))


def t_validate_vlog(c: Ctx) -> str:
    """VALIDATE /V, the records that diagnose a card run (VLOG_GROUPS): the ROM (D:ENV VROMID=, CRC=),
    each result line whole in a D:RES record, the VESA tests named with their mode; the planar check's
    D:PLN and the planar pages' D:PPG records with a register dump in the mode, on a clean model and on
    one with the faults of the 25 November card runs (vlog_faults), that one also at 1 MB, where only
    the 104h planar check finds them. The same run with stdout on the console prints the same and logs
    the same D:RES records (issue #106: the console output is held outside the program's segment)."""
    return vlog_run(c, 'validate', VLOG_GROUPS)


def t_s3tests_vlog(c: Ctx) -> str:
    """S3TESTS /V /S /G vesamodes,vesafn,bench, the records that diagnose a card run: as validate_vlog
    (the ROM, D:RES, D:TEST VESA, the console run), and the VRAM test's D:VRS summary, clean (no error)
    and with the faults of the 25 November card runs (vlog_faults: bit 15 of the upper dword in byte
    lane 5, also at 1 MB), and the planar pages' D:PPG records with CR6A = bank*4."""
    return vlog_run(c, 's3tests', VLOG_GROUPS)


def vgalog_dump(m: Machine, com: bytes, what: str = 'VGALOG.BIN has no memory-mode header',
                seg: int = 0x4000) -> tuple[ComResult, bytes, int, int, int]:
    """VGALOG /D on m, loaded at seg (above the resident copy and its ring: /M /XL at 2000h reaches
    409Bh): its run and VGALOG.BIN of the memory mode, with the header's total calls, record count and
    flags; what: the failure when there is no such file."""
    rd = m.run_com(com, '/D', seg=seg)
    check(rd.exit == ('exit', 0), '/D ended with %s' % (rd.exit,))
    b = rd.files.get('VGALOG.BIN')
    check(b is not None and b[:8] == b'VGALOGM2', what)
    assert b is not None
    total, n, flags = struct.unpack_from('<IHH', b, 8)
    return rd, bytes(b), total, n, flags


def vgalog_info(c: Ctx, m: Machine, blk: bytes, what: str, tail: bytes = bytes(8)) -> None:
    """Check the hardware fields, the ROM version and the /W trailer of the 32-byte VGALOG block."""
    ids = chip_ids()
    cr36 = {1: 0xD2, 2: 0x92, 4: 0x12}[Machine.vram]
    if Machine.chip in ('trio64', 'trio32'):
        cr36 |= 0x0C if Machine.vram == 4 else 0x08
    hardware = bytes(ids) + bytes([cr36, c.rom[2], m.r['seq'].get(0x10, 0), m.r['seq'].get(0x11, 0)])
    check(len(blk) == 32 and blk[:8] == hardware and blk[24:] == tail,
          '%s: unexpected chip, ROM-size, clock or window-function fields: %s' % (what, blk.hex(' ')))
    check(blk[8:24] == rom_version(c.rom), '%s: ROM version field %r, expected %r (issue #170)'
          % (what, blk[8:24].rstrip(bytes(1)), rom_version(c.rom).rstrip(bytes(1))))


def rom_version(rom: bytes) -> bytes:
    """VGALOG's ROM version field (block +8): the version and commit after our sign-on's "reinVGA-",
    up to 15 characters, zero-padded to 16 bytes (empty for a ROM without the sign-on)."""
    i = rom.find(b'reinVGA-')
    word = rom[i + 8:].split(b' ')[0].split(b'\r')[0].split(b'\0')[0][:15] if i >= 0 else b''
    return word.ljust(16, b'\0')


def t_vgalog(c: Ctx) -> str | None:
    """VGALOG: installs resident, writes the file header with the chip and ROM block, logs 32 bytes per
    INT 10h call (a B and an A record each) and returns the BIOS results with the caller's interrupt
    flag; a second install is refused, /H, /U closes the file and puts the INT 10h vector back,
    nothing is logged after it, and a second /U is refused."""
    if not os.path.exists(os.path.join(TOOLS, 'vgalog', 'vgalog.asm')):
        raise Skip('no src/tools/vgalog/ in this tree')
    com = c.tool('VGALOG.COM')
    m = c.machine()
    ri = r = m.run_com(com, '', seg=0x2000)
    check(r.exit and r.exit[0] == 'tsr', 'VGALOG did not stay resident: %s' % (r.exit,))
    log = r.files.get('VGALOG.BIN')
    check(log is not None, 'VGALOG.BIN not created')
    assert log is not None
    check(log[:16] == b'VGALOGF1' + bytes(8), 'no file-mode header: %r' % bytes(log[:16]))
    vgalog_info(c, m, bytes(log[16:48]), 'file mode')
    del log[:48]                                # the records follow
    m.com = r                                   # keep collecting the resident copy's DOS writes
    m.stdout_is_file = True
    m.psp = 0x2000
    m.handles = {5: 'VGALOG.BIN'}
    calls = [(0x0003, 0, 0x0003), (0x4F02, 0x101, 0x004F), (0x4F01, 0x101, 0x004F), (0x0E41, 0, None)]
    for ax, bx, want in calls:
        res = m.int10(ax, bx=bx, cx=0x101, es=0x3000)
        check(res['flags'] & 0x200, 'AX=%04X returned with interrupts disabled' % ax)
        if want is not None:
            check(res['ax'] == want, 'AX=%04X returned AX=%04X' % (ax, res['ax']))
    m.com = None
    c.save('VGALOG', ri)
    check(len(log) == 3 * 32, 'VGALOG.BIN has %d bytes after the header, expected 96 (3 logged calls)' % len(log))
    recs = [log[i:i + 16] for i in range(0, len(log), 16)]
    check([x[0] for x in recs] == [ord('B'), ord('A')] * 3, 'records not B/A pairs')
    rh = m.run_com(com, '/H', seg=0x4000)
    if b'/U' not in rh.stdout:
        return 'no /U in this version'
    r = m.run_com(com, '', seg=0x4000)
    check(r.exit == ('exit', 1), 'second install not refused: %s' % (r.exit,))
    r = m.run_com(com, '/U', seg=0x4000)
    check(r.exit == ('exit', 0), '/U failed: %s %r' % (r.exit, bytes(r.stdout)))
    check(5 not in m.handles, 'VGALOG.BIN not closed by /U')
    seg, off = struct.unpack('<HH', m.mem(0x42, 2) + m.mem(0x40, 2))
    check(seg == 0xC000, 'INT 10h vector not restored: %04X:%04X' % (seg, off))
    n = len(log)
    m.com, m.handles = ri, {5: 'VGALOG.BIN'}   # a resident copy would write here again
    m.int10(0x0003)
    m.com = None
    check(len(log) == n, 'still logging after /U')
    r = m.run_com(com, '/U', seg=0x4000)
    check(r.exit == ('exit', 1), 'second /U not refused: %s' % (r.exit,))
    return None


EXE_SRC = r"""
bits 16
org 0
        mov ax,0                        ; relocated: the load segment
        mov ds,ax
        mov dx,msg
        mov ah,9
        int 21h
        mov ah,62h                      ; shrink the program block, then allocate one above it
        int 21h
        mov es,bx
        mov bx,40h
        mov ah,4Ah
        int 21h
        jc fail
        mov bx,10h
        mov ah,48h
        int 21h
        jc fail
        mov ax,3521h                    ; hook INT 21h: our own AH=4Ch becomes AH=31h
        int 21h
        mov [old],bx
        mov [old+2],es
        mov dx,hook
        mov ax,2521h
        int 21h
        mov ax,4C00h
        int 21h
fail:   mov ax,4C02h
        int 21h
hook:   cmp ah,4Ch
        jne .c
        mov ah,31h
        mov dx,60h
.c:     jmp far [cs:old]
old     dd 0
msg     db 'MZ OK',13,10,'$'
"""


def build_exe(tmp: str) -> bytes:
    """A small MZ program (one relocation, stack after the image) built from EXE_SRC with nasm."""
    nasm = need_nasm()
    src = os.path.join(tmp, 'mz.asm')
    open(src, 'w').write(EXE_SRC)
    subprocess.run([nasm, '-f', 'bin', '-o', os.path.join(tmp, 'mz.bin'), src], check=True)
    img = open(os.path.join(tmp, 'mz.bin'), 'rb').read()
    total = 32 + len(img)
    hdr = struct.pack('<2s13H', b'MZ', total % 512, (total + 511) // 512, 1, 2, 0x10, 0xFFFF,
                      (len(img) + 15) // 16, 0x100, 0, 0, 0, 0x1C, 0) + struct.pack('<HH', 1, 0)
    return hdr.ljust(32, b'\0') + img


def t_dacdump(c: Ctx) -> str:
    """DACDUMP.COM prints 3C2h, 3CCh and all 256 DAC entries it reads; the DAC model after POST is
    the reference, so the printed palette must equal it byte for byte."""
    com = c.tool('DACDUMP.COM')
    m = c.machine()
    r = m.run_com(com, '', name='DACDUMP.COM')
    check(r.exit == ('exit', 0), 'DACDUMP ended with %s, stdout %r' % (r.exit, bytes(r.stdout)[:120]))
    lines = bytes(r.stdout).replace(b'\r\n', b'\n').split(b'\n')
    check(lines[0].startswith(b'DACDUMP '), 'title %r' % lines[:1])
    check(re.fullmatch(rb'3C2h=[0-9A-F]{2} 3CCh=[0-9A-F]{2}', lines[1]), 'header %r' % lines[1])
    ents = lines[2:2 + 256]
    pat = re.compile(rb'[0-9A-F]{2}: [0-9A-F]{2} [0-9A-F]{2} [0-9A-F]{2}')
    check(len(ents) == 256 and all(pat.fullmatch(l) for l in ents),
          'entry lines malformed: %r' % [l for l in ents if not pat.fullmatch(l)][:3])
    got = bytes(int(l[4 + 3 * k:6 + 3 * k], 16) for l in ents for k in range(3))
    want = m.dac_bytes()
    check(got == want, 'palette differs from the DAC model, first at byte %s' %
          next((i for i in range(len(want)) if got[i] != want[i]), '?'))
    h = m.run_com(com, '/H', name='DACDUMP.COM')
    check(h.exit == ('exit', 0) and bytes(h.stdout).startswith(b'DACDUMP '),
          '/H ended with %s, %r' % (h.exit, bytes(h.stdout)[:60]))
    return '256 entries match the DAC model, header %r' % lines[1]


def t_nextname(c: Ctx) -> str:
    """NEXTNAME.COM writes ZIPNAME.BAT, "set ZIPNAME=RESULTS\\<code>_<nnn>.ZIP": the code of the modelled chip
    (764X/764P by CR2F 20h/02h on a Trio64, else 764; 765, 775, 732, 767), nnn one more than the highest
    <code>_<three digits>.ZIP in RESULTS (001 when there is none); other names do not count. With 999 there it
    ends with exit 1 and leaves no ZIPNAME.BAT, not even a stale one. The file is committed before the exit.
    On the Trio64V2 model with PCI device 8900h (the 86C755) chipfind names the Trio64V2/DX and the code
    is 755."""
    com = c.tool('NEXTNAME.COM')
    cr2f = chip_ids()[2]
    code = {'v2': '775', 'vplus': '765', 'trio32': '732', 'uvplus': '767'}.get(
        Machine.chip, {0x20: '764X', 0x02: '764P'}.get(cr2f, '764'))
    other = '775' if code != '775' else '765'
    def run(names: list[str], stale: bool = False) -> tuple[ComResult, str | None]:
        files = {'RESULTS\\' + n: b'PK' for n in names}
        if stale:
            files['ZIPNAME.BAT'] = b'set ZIPNAME=RESULTS\\OLD.ZIP\r\n'
        r = c.machine().run_com(com, '', name='NEXTNAME.COM', files=files)
        bat = r.files.get('ZIPNAME.BAT')
        return r, None if bat is None else bytes(bat).decode('latin1')
    r, bat = run([])
    want = 'set ZIPNAME=RESULTS\\%s_001.ZIP\r\n' % code
    check(r.exit == ('exit', 0) and bat == want, 'empty RESULTS: exit %s, ZIPNAME.BAT %r, expected %r; stdout %r'
          % (r.exit, bat, want, bytes(r.stdout)))
    out = bytes(r.stdout).decode('latin1')
    check(out.startswith('NEXTNAME ') and ', code %s\r\n' % code in out, 'stdout %r: no title or code %s' % (out, code))
    check('ZIPNAME.BAT' in r.synced, 'ZIPNAME.BAT closed without a commit (AH=68h or AH=0Dh)')
    r, bat = run(['%s_003.ZIP' % code, '%s_099.ZIP' % code, '%s_12.ZIP' % code, '%s_ABC.ZIP' % code,
                  '%s_5000.ZIP' % code, '%s_500.ZIP' % other], stale=True)
    want = 'set ZIPNAME=RESULTS\\%s_100.ZIP\r\n' % code
    check(r.exit == ('exit', 0) and bat == want, 'after 099: exit %s, ZIPNAME.BAT %r, expected %r' % (r.exit, bat, want))
    r, bat = run(['%s_999.ZIP' % code], stale=True)
    check(r.exit == ('exit', 1) and bat is None, 'with 999: exit %s, ZIPNAME.BAT %r, expected exit 1 and none'
          % (r.exit, bat))
    h = c.machine().run_com(com, '/H', name='NEXTNAME.COM')
    check(h.exit == ('exit', 0) and bytes(h.stdout).startswith(b'NEXTNAME '), '/H ended with %s' % (h.exit,))
    if Machine.chip == 'v2':
        CHIPS['v2']['dev'] = 0x8900
        try:
            r, bat = run([])
        finally:
            CHIPS['v2']['dev'] = 0x8901
        want = 'set ZIPNAME=RESULTS\\755_001.ZIP\r\n'
        check(r.exit == ('exit', 0) and bat == want, 'device 8900h: ZIPNAME.BAT %r, expected %r' % (bat, want))
        out = bytes(r.stdout).decode('latin1')
        check('chip: Trio64V2/DX' in out, 'device 8900h: stdout %r does not name the Trio64V2/DX' % out)
        code += ', 755 on 8900h'
    return 'code %s: 001, 100 after 099, 999 refused' % code


# The PCI devices the snapshot tools find besides the CHIPS ones, by the model whose registers they borrow:
# 8813h (Trio32/64 vers 3), 8905h-890Fh (the Trio64V+ family, both ends) and 8900h (the 86C755 Trio64V2/DX),
# all from The PCI ID Repository; 8910h is past the range and must not be found.
VGAREGS_PCI = {'trio64': (0x8813,), 'trio32': (0x8813,), 'vplus': (0x8905, 0x890F, 0x8910), 'v2': (0x8900,)}


# the DOS tools of TOOLS.ZIP that RUNTESTS.BAT does not run, with why (t_runtests_bat)
RUNTESTS_NOT_RUN = {'DACDUMP': 'a bench dump of the DAC by hand; VALIDATE and S3TESTS read the DAC themselves',
                    'VGAREGSW': 'the Win32 build of VGAREGS, for a DOS box under Windows'}
RUNTESTS = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'tools', 'runtests.bat')
MAKEFILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..', 'Makefile')


def t_runtests_bat(c: Ctx) -> str:
    """RUNTESTS.BAT, read as text (issue #331; the emulator runs no COMMAND.COM): every file the run
    writes is packed by a ZIP line (the redirections, the REN targets, the .DBG of each tool run with
    /V, VGAREGS.TXT, VGALOG.BIN, CARD.TXT) and nothing else is, the header names the same files, every DOS tool of the
    Makefile's TOOLS runs (RUNTESTS_NOT_RUN apart), and every VGALOG /M is followed by /D and /U."""
    lines = [l.strip() for l in open(RUNTESTS, encoding='latin1') if l.strip()]
    head = ' '.join(l[4:] for l in lines if l.lower().startswith('@rem'))
    body = [l.lstrip('@') for l in lines if not l.lower().startswith('@rem')]
    zipped = {w.upper() for l in body if l.lower().startswith('zip ') for w in l.split()[3:]}
    written = {l.split('>')[-1].strip().upper() for l in body if '>' in l and not l.lower().startswith('echo')}
    written |= {mm.group(1).upper() for l in body for mm in [re.search(r'\bren \S+ (\S+)$', l, re.I)] if mm}
    written |= {l.split()[0].upper() + '.DBG' for l in body if ' /V' in l.upper()}
    written |= {'VGAREGS.TXT', 'VGALOG.BIN', 'CARD.TXT'}
    check(written <= zipped, 'RUNTESTS.BAT writes files no ZIP line packs: %s' % sorted(written - zipped))
    check(zipped <= written, 'RUNTESTS.BAT packs files the run does not write (stale ones from before): %s'
          % sorted(zipped - written))
    named = {w.upper() for w in re.findall(r'\b(\w+\.(?:LOG|DBG|TXT|BIN))\b', head, re.I)}
    named |= {t + '.DBG' for t in ('VALIDATE', 'S3TESTS', 'VBESHOW', 'VGASHOW', 'EGASHOW', 'CGASHOW')
              if 'the .DBG files' in head}
    check(zipped - {'CARD.TXT'} <= named, 'RUNTESTS.BAT header does not name %s' % sorted(zipped - named - {'CARD.TXT'}))
    tools = re.search(r'^TOOLS = (.*)$', open(MAKEFILE).read(), re.M)
    assert tools is not None
    dos = {os.path.splitext(os.path.basename(t))[0].upper() for t in tools.group(1).split()} - {'RUNTESTS'}
    ran = {l.split()[0].upper() for l in body}
    missing = sorted(dos - ran - set(RUNTESTS_NOT_RUN))
    check(not missing, 'RUNTESTS.BAT does not run %s (nor does RUNTESTS_NOT_RUN say why)' % missing)
    check(not set(RUNTESTS_NOT_RUN) & ran, 'RUNTESTS_NOT_RUN lists tools it runs: %s' % sorted(set(RUNTESTS_NOT_RUN) & ran))
    vl = [l.split()[1].upper() for l in body if l.lower().startswith('vgalog ')]
    order = ''.join({'/M': 'M', '/D': 'D', '/U': 'U'}.get(a, '?') for a in vl)
    check(re.fullmatch(r'(MDU)+', order) is not None, 'VGALOG /M, /D, /U order in RUNTESTS.BAT: %s' % order)
    return '%d files zipped, %d tools run, %d VGALOG runs' % (len(zipped), len(dos & ran), order.count('M'))


def t_s3tests_q(c: Ctx) -> str:
    """S3TESTS /Q (issue #331: not run anywhere): with /G vesafn the VRAM test is one SKIP line,
    'VRAM test ... SKIP: option /Q', instead of its PASS line, and every other result line is as in
    the run without /Q."""
    com = c.tool('S3TESTS.COM')
    without = tool_lines(c, com, 's3tests', '/S /G vesafn', 'S3TESTS-NOQ')
    withq = tool_lines(c, com, 's3tests', '/S /Q /G vesafn', 'S3TESTS-Q')
    vram = [n for n in without if n.startswith('VRAM all banks')]
    check(vram and all(without[n] == {'PASS'} for n in vram), 'without /Q: VRAM lines %s' % {n: without[n] for n in vram})
    check(not any(n in withq for n in vram) and withq.get('VRAM test') == {'SKIP'},
          'with /Q: VRAM lines %s, VRAM test %s' % ({n: withq.get(n) for n in vram}, withq.get('VRAM test')))
    rest = {n: st for n, st in without.items() if n not in vram}
    diff = sorted(n for n in set(withq) | set(rest) if n not in vram and n != 'VRAM test' and withq.get(n) != rest.get(n))
    check(not diff, 'with /Q other lines differ: %s' % diff[:4])
    return '%d lines, the VRAM test SKIP' % len(withq)


def t_vgaregs_append(c: Ctx) -> str:
    """VGAREGS appends (issue #331: only a first snapshot into a new file was run): a second run with
    VGAREGS.TXT already there keeps the first snapshot byte for byte and adds one of the same number
    of lines, with its own label; the file is committed again."""
    com = c.tool('VGAREGS.COM')
    r1 = c.machine().run_com(com, 'first snapshot')
    first = r1.files.get('VGAREGS.TXT')
    check(r1.exit == ('exit', 0) and first, 'VGAREGS first run: exit %s, no VGAREGS.TXT' % (r1.exit,))
    assert first is not None
    m = c.machine()
    m.int10(0x0012)                                     # another mode: the second snapshot differs
    r2 = m.run_com(com, 'second snapshot', files={'VGAREGS.TXT': bytes(first)})
    c.save('VGAREGS-APPEND', r2)
    both = r2.files.get('VGAREGS.TXT')
    check(r2.exit == ('exit', 0) and both is not None and both[:len(first)] == first,
          'VGAREGS second run: exit %s, the first snapshot %s' % (r2.exit, 'kept' if both and both[:len(first)] == first
                                                                 else 'changed or gone'))
    assert both is not None
    added = bytes(both[len(first):])
    check(b'second snapshot' in added and b'first snapshot' not in added
          and added.count(b'\r\n') == bytes(first).count(b'\r\n') and added != bytes(first),
          'VGAREGS second snapshot: %d lines (the first has %d), label %s'
          % (added.count(b'\r\n'), bytes(first).count(b'\r\n'), b'second snapshot' in added))
    check('VGAREGS.TXT' in r2.synced, 'VGAREGS.TXT closed without a commit after the append')
    return '%d + %d bytes' % (len(first), len(added))


def t_vgaregs_pci(c: Ctx) -> str:
    """VGAREGS (chipfind) and VGAREGSW (its own scan of ports CF8h/CFCh) find the PCI devices of
    VGAREGS_PCI that suit the modelled chip: the PCI00 line of both snapshots starts with the device and
    vendor; 8910h gives n/a in both. SKIP on a model without such devices (the Trio64UV+)."""
    devs = VGAREGS_PCI.get(Machine.chip)
    if not devs:
        raise Skip('no extra PCI device for the %s model' % CHIPS[Machine.chip]['name'])
    com, exe = c.tool('VGAREGS.COM'), c.tool('VGAREGSW.EXE')
    chip = CHIPS[Machine.chip]
    old = chip['dev']
    try:
        for dev in devs:
            chip['dev'] = dev
            m = c.machine()
            r, r32 = m.run_com(com, 'pci'), m.run_pe32(exe, 'VGAREGSW.EXE pci')
            check(r.exit == ('exit', 0) and r32.exit == ('exit', 0), '%04Xh: exits %s %s' % (dev, r.exit, r32.exit))
            want = 'PCI00: n/a' if dev == 0x8910 else 'PCI00: %04X5333 ' % dev
            for tool, res in (('VGAREGS', r), ('VGAREGSW', r32)):
                pci = [l for l in res.files['VGAREGS.TXT'].decode('latin1').split('\r\n') if l.startswith('PCI00:')]
                check(len(pci) == 1 and pci[0].startswith(want), '%04Xh: %s %s, expected %r' % (dev, tool, pci, want))
    finally:
        chip['dev'] = old
    return ', '.join('%04Xh' % d for d in devs)


def t_vgaregs_plain(c: Ctx) -> str:
    """Issue #269: on a card without a Trio64-family chip VGAREGS (chipfind) and VGAREGSW (its PCI scan)
    write no lock register, since SR08, CR38 and CR39 may mean something else on another chip, and read
    the standard VGA registers only: SR00-SR04, CR00-CR18, GR00-GR08; the rest show as "--". The
    model's device ID is set to 8910h, which neither tool takes for the family (t_vgaregs_pci)."""
    com, exe = c.tool('VGAREGS.COM'), c.tool('VGAREGSW.EXE')
    chip = CHIPS[Machine.chip]
    old = chip['dev']
    try:
        chip['dev'] = 0x8910
        m = c.machine()
        sr, cr, gr = dict(m.r['seq']), dict(m.r['crtc']), dict(m.r['gc'])
        before = (m.r['si'], m.r['gi'], m.r['ci'])
        m.wlog = []
        r, r32 = m.run_com(com, 'plain'), m.run_pe32(exe, 'VGAREGSW.EXE plain')
        check(r.exit == ('exit', 0) and r32.exit == ('exit', 0), 'exits %s %s' % (r.exit, r32.exit))
        check(m.wlog == [], 'SR or CR data registers written: %s' % ['%s%02X=%02X' % w[:3] for w in m.wlog])
        check((m.r['si'], m.r['gi'], m.r['ci']) == before, 'indexes changed: %s -> %s'
              % (before, (m.r['si'], m.r['gi'], m.r['ci'])))
    finally:
        chip['dev'] = old
    want = {'SR00:': [sr.get(i, 0) for i in range(5)] + [None] * 11, 'SR10:': [None] * 16,
            'GR00:': [gr.get(i, 0) for i in range(9)]}
    for row in range(16):
        want['CR%X0:' % row] = [cr.get(16 * row + i, 0) if 16 * row + i <= 0x18 else None for i in range(16)]
    want_rows = sorted(k + ' ' + ' '.join('--' if v is None else '%02X' % v for v in vals) for k, vals in want.items())
    for tool, res in (('VGAREGS', r), ('VGAREGSW', r32)):
        lines = res.files['VGAREGS.TXT'].decode('latin1').split('\r\n')
        got = sorted(l for l in lines if l[:2] in ('SR', 'CR', 'GR'))
        check(got == want_rows, '%s snapshot:\n%s\nexpected:\n%s' % (tool, '\n'.join(got), '\n'.join(want_rows)))
        check('PCI00: n/a' in lines, '%s: PCI line %s' % (tool, [l for l in lines if l.startswith('PCI')]))
    return 'no lock written, SR00-04 CR00-18 GR00-08 read, the rest "--", DOS and Win32 equal'


def ddc_edid() -> bytes:
    """A test EDID block 0 for the DdcMonitor: the header 00 FF FF FF FF FF FF 00, 119 bytes that differ
    from one another in a fixed pattern, and the last byte making the sum of the 128 bytes 00h (VESA
    EDID, RBIL table 00127). Not a real monitor's EDID: the tests only follow the bytes through."""
    edid = bytearray([0x00, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0xFF, 0x00] + [(i * 37 + 11) & 0xFF for i in range(8, 127)])
    edid.append(-sum(edid) & 0xFF)
    return bytes(edid)


def ddcread_board(c: Ctx, com: bytes, name: str, mon: bool, gate: bool, edids: tuple[int, ...]) -> str:
    """One DDCREAD run of t_ddcread on a fresh machine with attach_ddc(monitor if mon, gate): the passes
    in edids read the 128 bytes, every other pass gets NACK at A0h, and the registers are left as
    found."""
    edid = ddc_edid()
    want = ''.join('  EDID %02X: %s\r\n' % (o, ' '.join('%02X' % b for b in edid[o:o + 16])) for o in range(0, 128, 16))
    v2 = Machine.chip == 'v2'
    m = c.machine()
    d = m.attach_ddc(DdcMonitor(edid) if mon else None, gate)
    cr, sq = m.r['crtc'], m.r['seq']
    if gate:                        # the board's lines start disconnected (whatever POST left in CR5C)
        cr[0x5C] = cr.get(0x5C, 0) & ~3
    before = {k: cr.get(k, 0) for k in (0x38, 0x39, 0x53, 0x5C)}
    sbefore = {k: sq.get(k, 0) for k in (0x0D, 0x1C)}
    idx = m.r.get('ci')
    r = m.run_com(com, '', name='DDCREAD.COM')
    c.save('DDCREAD-' + name, r)
    out = bytes(r.stdout).decode('latin1')
    check(r.exit == ('exit', 0), '%s: exit %s' % (name, r.exit))
    check(out.startswith('DDCREAD '), '%s: first line %r, expected the version line' % (name, out[:60]))
    hdr = 'CR6F=%s CR53=%02X CR5C=%02X SR0D=%02X SR1C=%02X\r\n' % (
        '%02X' % cr.get(0x6F, 0) if v2 else '--', before[0x53], before[0x5C], sbefore[0x0D], sbefore[0x1C])
    check(hdr in out, '%s: chip line without %r: %r' % (name, hdr, out[:200]))
    n = 10 if v2 else 8
    blocks = out.split('Pass ')[1:]
    check(len(blocks) == n, '%s: %d passes, expected %d' % (name, len(blocks), n))
    check(v2 or 'Passes 9 and 10 (I/O port) SKIP: CR6F is not read' in out,
          '%s: no SKIP line for passes 9 and 10 (CR6F not read, #267)' % name)
    for k, b in enumerate(blocks, 1):
        if k in edids:
            check('A0h=ACK 00h=ACK A1h=ACK' in b and want in b and 'EDID sum=00 header=ok' in b,
                  '%s pass %d: no EDID read:\n%s' % (name, k, b))
        else:
            check('A0h=NACK' in b and 'EDID 00:' not in b and 'no answer at A0h' in b,
                  '%s pass %d: expected NACK at A0h:\n%s' % (name, k, b))
    check('Summary: %d of %d passes read an EDID' % (len(edids), n) in out, '%s: summary: %r' % (name, out[-80:]))
    if d.monitor is not None:
        acks = d.monitor.acks
        check(acks.count(0xA0) == len(edids) and acks.count(0xA1) == len(edids),
              '%s: the monitor acknowledged %s, expected A0h and A1h %d times'
              % (name, ' '.join('%02X' % a for a in acks), len(edids)))
    after = {k: cr.get(k, 0) for k in before}
    safter = {k: sq.get(k, 0) for k in sbefore}
    check(after == before and safter == sbefore and d.mmff20 == 0 and m.r.get('ci') == idx,
          '%s: left CR38/39/53/5C %s (found %s), SR0D/1C %s (found %s), MMFF20 %02X, 3D4h index %s (found %s)'
          % (name, after, before, safter, sbefore, d.mmff20, m.r.get('ci'), idx))
    return '%s %d EDID' % (name, len(edids))


def t_ddcread(c: Ctx) -> str:
    """DDCREAD.COM (issue #282) on a model with the serial port register MMFF20 (Machine.attach_ddc) and
    a DDC2 monitor on its lines (DdcMonitor, ddc_edid): on the Trio64V+, V2 and UV+ models every pass
    gets ACK at A0h, 00h and A1h and prints the 128 bytes, the sum 00 and the header ok (MMIO: 1 as
    found, 2 SR0D bits 1-0 cleared and CR5C bits 1-0 set, 3 SR0D and SR1C bits 1-0 cleared, 4 and 5 one
    SR0D bit, 6 to 8 CR5C bits 1-0 = 01b, 10b, 00b; on the Trio64V2 also the I/O port E8h: 9 as 2, 10
    as 3; on the Trio64V+ and UV+ CR6F is not read (#267), so passes 9 and 10 are one SKIP line; the
    model does not hold the clock with SR0D, so every pass reads); with no monitor every pass prints
    NACK at A0h and no EDID; on a board that connects the lines only while CR5C bits 1-0 = 11b (a test
    fixture, which starts with them clear) only passes 2, 4, 5 (and 9) read it. DDCREAD leaves CR53,
    CR5C, SR0D, SR1C, CR38, CR39, the 3D4h index and MMFF20 as found. On the Trio32 and Trio64 models
    (no MMFF20, the data books) it probes nothing and exits 1. Every expectation is the EDID the
    fixture holds, the EDID header and checksum (VESA) and MMFF20 as the data book defines it."""
    com = c.tool('DDCREAD.COM')
    h = c.machine().run_com(com, '/H', name='DDCREAD.COM')
    check(h.exit == ('exit', 0) and bytes(h.stdout).startswith(b'DDCREAD '),
          '/H ended with %s, %r' % (h.exit, bytes(h.stdout)[:60]))
    if not CHIPS[Machine.chip]['mmff20']:
        r = c.machine().run_com(com, '', name='DDCREAD.COM')
        c.save('DDCREAD', r)
        out = bytes(r.stdout).decode('latin1')
        check(r.exit == ('exit', 1) and 'no serial port register MMFF20' in out,
              'on %s: exit %s, output %r' % (Machine.chip, r.exit, out[-200:]))
        check(out.startswith('DDCREAD '), 'first line %r, expected the version line' % out[:60])
        return 'no MMFF20 on the %s: nothing probed, exit 1' % CHIPS[Machine.chip]['name']
    v2 = Machine.chip == 'v2'
    every = tuple(range(1, 11 if v2 else 9))
    gated = (2, 4, 5, 9) if v2 else (2, 4, 5)
    return ', '.join(ddcread_board(c, com, name, mon, gate, edids) for name, mon, gate, edids in (
        ('monitor', True, False, every), ('none', False, False, ()), ('gated', True, True, gated)))


# The registers a 4F15h call leaves as found (VBE-113): CRTC and sequencer registers by index.
DDC_FOUND_CR = (0x38, 0x39, 0x53, 0x5C, 0x6F)
DDC_FOUND_SR = (0x08, 0x0D, 0x1C)


def ddc_found(m: Machine) -> dict[str, int]:
    """The registers of DDC_FOUND_CR and DDC_FOUND_SR and the two index registers, by name."""
    r = m.r
    v = {'CR%02X' % i: r['crtc'].get(i, 0) for i in DDC_FOUND_CR}
    v.update({'SR%02X' % i: r['seq'].get(i, 0) for i in DDC_FOUND_SR})
    v.update({'3D4h index': r['ci'], '3C4h index': r['si']})
    return v


def vbe_ddc_call(m: Machine, d: Any, name: str, found: dict[str, int], bl: int, cx: int, dx: int,
                 cli: bool = False) -> tuple[dict[str, int], bytes]:
    """One 4F15h call of t_vbe_ddc with a buffer of 55h around the 128 bytes at ES:DI, IF set (or clear
    with cli) by the caller. Checked: the registers that are not outputs, MMFF20's lines and the
    registers of ddc_found as found (VBE-113), the bytes around the buffer; every access to MMFF20 with
    interrupts off; every port access made with interrupts on with CR39 and CR53 as found (the MMIO
    window closed, VBE-105, VBE-112), and some such accesses when the caller had IF set, none when not;
    SR0D bits 1-0 = 0 at every write to MMFF20 (VBE-131). Not the bus times of VBE-104: in the model one
    access to MMFF20 with its CR39 and CR53 writes already takes longer than a Standard-mode clock phase,
    so no check of them could fail here. Returns the registers and the 128 bytes."""
    buf, pad = 0x30000, 0x10
    m.mu.mem_write(buf, b'\x55' * (128 + 2 * pad))
    d.writes, d.sr0d, d.access_if, d.if_ports, d.if_regs = [], [], [], 0, set()
    regs = int10x(m, 0x4F15, bx=bl, cx=cx, dx=dx, si=0x2222, di=pad, bp=0x3333, es=buf >> 4, cli=cli)
    call = '%s, BL=%02Xh%s' % (name, bl, ', IF = 0' if cli else '')
    want = dict(cx=cx, dx=dx, si=0x2222, di=pad, bp=0x3333, es=buf >> 4)
    bad = ['%s=%04X' % (k.upper(), regs[k]) for k in want if regs[k] != want[k]]
    check(not bad, '%s: %s changed (given %s)' % (
        call, ' '.join(bad), ' '.join('%s=%04X' % (k.upper(), v) for k, v in want.items())))
    check(not d.mmff20 & 0x10 or d.mmff20 & 3 == 3,
          '%s: MMFF20 left at %02Xh, a line still driven low' % (call, d.mmff20))
    now = ddc_found(m)
    check(now == found, '%s: %s, found %s' % (call, ' '.join('%s %02X' % kv for kv in now.items() if found[kv[0]] != kv[1]),
                                              ' '.join('%s %02X' % kv for kv in found.items() if now[kv[0]] != kv[1])))
    check(not any(d.access_if), '%s: %d of %d MMFF20 accesses with interrupts on' % (call, sum(d.access_if), len(d.access_if)))
    check(d.if_regs <= {(found['CR39'], found['CR53'])}, '%s: port accesses with interrupts on saw (CR39, CR53) %s, '
          'found %02X %02X' % (call, sorted(d.if_regs), found['CR39'], found['CR53']))
    check((d.if_ports > 0) == (not cli and bool(d.writes)), '%s: %d port accesses with interrupts on, %d MMFF20 writes'
          % (call, d.if_ports, len(d.writes)))
    check(not any(v & 3 for v in d.sr0d), '%s: SR0D %s at the MMFF20 writes, bits 1-0 not 0'
          % (call, ' '.join(sorted({'%02X' % v for v in d.sr0d}))))
    mem = bytes(m.mu.mem_read(buf, 128 + 2 * pad))
    check(mem[:pad] == b'\x55' * pad and mem[-pad:] == b'\x55' * pad, '%s: bytes written outside the 128 at ES:DI' % call)
    return regs, mem[pad:pad + 128]


class HeldSda(DdcMonitor):
    """A device that holds SDA LOW for its first `held` clock pulses (a bus left mid-byte), then answers
    as DdcMonitor; held < 0: it never lets go."""

    def __init__(self, edid: bytes, held: int) -> None:
        super().__init__(edid)
        self.held, self.sda_out = held, 0

    def step(self, scl_m: int, sda_m: int) -> int:
        if not self.held:
            return super().step(scl_m, sda_m)
        if self.scl and not scl_m:
            self.held -= self.held > 0
        self.scl, self.sda_out = scl_m, 0 if self.held else 1
        self.sda = sda_m & self.sda_out
        return self.sda_out


class StretchScl(DdcMonitor):
    """A monitor that stretches the clock (I2C-bus specification, clock synchronisation): at every
    `every`-th rise the master asks for, it holds SCL LOW for `reads` reads of the lines, then lets the
    rise happen; reads < 0: it never lets go. stretched counts the reads it held SCL LOW for."""

    def __init__(self, edid: bytes, every: int, reads: int) -> None:
        super().__init__(edid)
        self.every, self.reads, self.rises, self.left, self.stretched = every, reads, 0, 0, 0
        self.pend: int | None = None                   # the master's SDA of the rise being held

    def step(self, scl_m: int, sda_m: int) -> int:
        if self.pend is not None:                       # SCL held: the master's writes wait
            self.pend = sda_m
            return self.sda_out
        if scl_m and not self.scl:
            self.rises += 1
            if self.rises % self.every == 0:
                self.pend, self.scl_out, self.left = sda_m, 0, self.reads
                return self.sda_out
        return super().step(scl_m, sda_m)

    def on_read(self) -> None:
        if self.pend is None:
            return
        self.stretched += 1
        self.left -= self.left > 0
        if self.left == 0:
            sda, self.pend, self.scl_out = self.pend, None, 1
            super().step(1, sda)


def t_vbe_ddc_more(c: Ctx) -> str:
    """(emulator only) 4F15h paths t_vbe_ddc does not reach (issue #331). On the Trio64V+ model with
    86c765.vbi: a monitor that stretches the clock at every ninth rise for 5 reads of the lines (well
    inside DDC_STRETCH, VBE-104) still gives the 128 bytes with AX = 004Fh; one that holds SCL LOW for
    good makes BL = 01h fail (AX other than 004Fh, the buffer as it was, the lines released) without
    hanging. On a Trio64 model (no MMFF20, VBE-84) the same image answers BL = 00h with AX = 004Fh and
    BX = 0000h (no DDC level) and BL = 01h with AX other than 004Fh, nothing written."""
    if Machine.chip != 'vplus':
        raise Skip('the Trio64V+ model with 86c765.vbi (--chip 765)')
    edid = ddc_edid()
    m = c.machine()
    mon = StretchScl(edid, 9, 5)
    d = m.attach_ddc(mon)
    ax = vbe_ddc_read(m, d, 'stretching monitor', ddc_found(m), edid, 1)
    check(mon.stretched > 0, 'the monitor never held SCL LOW while the master read the lines')
    m = c.machine()
    stuck = StretchScl(edid, 9, -1)
    d = m.attach_ddc(stuck)
    r, buf = vbe_ddc_call(m, d, 'SCL held', ddc_found(m), 1, 0, 0)
    check(r['ax'] != 0x004F and buf == b'\x55' * 128, 'SCL held LOW for good: AX=%04Xh, buffer %s'
          % (r['ax'], 'kept' if buf == b'\x55' * 128 else 'written'))
    saved = Machine.chip
    try:
        Machine.chip = 'trio64'
        m = c.machine()
        r0 = m.int10(0x4F15, bx=0x0000, es=0x3000, di=0)
        m.mu.mem_write(0x30000, b'\x55' * 128)
        r1 = m.int10(0x4F15, bx=0x0001, es=0x3000, di=0)
        check((r0['ax'], r0['bx']) == (0x004F, 0) and r1['ax'] != 0x004F and m.mem(0x30000, 128) == b'\x55' * 128,
              'Trio64 model: BL=00h AX=%04Xh BX=%04Xh, BL=01h AX=%04Xh, buffer %s (VBE-84)'
              % (r0['ax'], r0['bx'], r1['ax'], 'kept' if m.mem(0x30000, 128) == b'\x55' * 128 else 'written'))
    finally:
        Machine.chip = saved
    return 'stretched %d reads: AX=%04X; SCL held: AX=%04X; Trio64: BL=00h BX=0000h' % (mon.stretched, ax, r['ax'])


def vbe_ddc_read(m: Machine, d: Any, name: str, found: dict[str, int], edid: bytes, reads: int) -> int:
    """t_vbe_ddc with a device that answers at A0h: BL = 01h with the caller's IF set and clear. reads > 0:
    the 128 bytes come back with AX = 004Fh, the device addressed as A0h, then A1h, once; reads = 0 (a
    bad sum): AX = 014Fh after three reads (VBE-102). Then BL = 01h with DX = 0001h and BL = 02h: AX =
    014Fh, nothing written, MMFF20 not touched. Returns the AX of the first BL = 01h."""
    mon = d.monitor
    ax = []
    for cli in (False, True):
        mon.acks.clear()
        r1, b1 = vbe_ddc_call(m, d, name, found, 1, 0, 0, cli)
        ax.append(r1['ax'])
        if reads:
            check(r1['ax'] == 0x004F, '%s, BL=01h: AX=%04Xh, expected 004Fh' % (name, r1['ax']))
            check(b1 == edid, '%s, BL=01h: the 128 bytes at ES:DI differ from the device\'s, first at offset '
                  '%02Xh' % (name, next((i for i in range(128) if b1[i] != edid[i]), 0)))
        else:
            check(r1['ax'] == 0x014F, '%s, BL=01h: AX=%04Xh with a bad sum, expected 014Fh' % (name, r1['ax']))
        want = [0xA0, 0xA1] * (reads or 3)
        check(mon.acks == want, '%s, BL=01h: the device was addressed as %s, expected %s' % (
            name, ' '.join('%02Xh' % a for a in mon.acks), ' '.join('%02Xh' % a for a in want)))
    for bl, dx in ((1, 1), (2, 0)):
        rx, bx_ = vbe_ddc_call(m, d, name, found, bl, 0, dx)
        check(rx['ax'] == 0x014F and bx_ == b'\x55' * 128 and not d.writes,
              '%s, BL=%02Xh DX=%04Xh: AX=%04Xh, %d MMFF20 writes, expected 014Fh and none'
              % (name, bl, dx, rx['ax'], len(d.writes)))
    return ax[0]


def t_vbe_ddc(c: Ctx) -> str:
    """(emulator only) VBE/DDC 4F15h with the emulator's MMFF20 and DDC2 monitor model (attach_ddc,
    DdcMonitor holding ddc_edid) on the Trio64V+, V2 and UV+ models: part C VBE-100 to VBE-106 and
    VBE-110 to VBE-113, VBE-131 (Trio64V+), VBE-121 to VBE-127 (Trio64V2), the rows the emulator can
    judge (issue #282, for #136). The devices on the lines: the monitor; one that holds SDA LOW for
    three clock pulses first (the bus clear of VBE-104 frees it); one whose EDID has a bad sum; none;
    and one that holds SDA LOW for good (the bus clear fails). With a device that answers, BL = 00h
    returns AX = 004Fh with BL bit 1 = 1 (DDC2; a BIOS whose BL = 00h does not return 004Fh with the
    monitor offers no VBE/DDC: SKIP), and vbe_ddc_read's checks of BL = 01h (the 128 bytes, the
    retries after a bad sum, the caller's IF clear too, the refused CX/DX and BL). With none, BL = 00h
    reports no DDC level (AX other than 004Fh, or BL bits 1-0 = 00b) and BL = 01h returns an AX other
    than 004Fh with the buffer as it was. After every call vbe_ddc_call's checks: the registers that
    are not outputs, MMFF20's lines released, CR38, CR39, CR53, CR5C, CR6F, SR08, SR0D, SR1C and the
    index registers as found (SR0D set to 03h first, so that its restore is seen), interrupts off at
    each MMFF20 access and on between them with the MMIO window closed, SR0D bits 1-0 = 0 during the
    transfer. Not judged here (project design choices of part C, reported in the result only): the
    answer of VBE-84 without a device (AX = 004Fh, BX = 0000h), and the bus times of VBE-104
    (vbe_ddc_call). The Trio32 and Trio64 models have no MMFF20 (their boards' DDC lines through the
    General Output and Input Ports are not modelled): SKIP. The image with VBE/DDC is 86c765.vbi (make
    check runs this test with it, suite.py --rom765); 86c764.vbi answers as VBE-84 and fails here on
    the Trio64V+ model."""
    if not CHIPS[Machine.chip]['mmff20']:
        raise Skip('no serial port register MMFF20 on the %s model (DDC through the General Output and '
                   'Input Ports is not modelled)' % CHIPS[Machine.chip]['name'])
    edid = ddc_edid()
    bad = edid[:0x7F] + bytes(((edid[0x7F] + 1) & 0xFF,))
    res = []
    devices: tuple[tuple[str, DdcMonitor | None, bytes, int], ...] = (
        ('monitor', DdcMonitor(edid), edid, 1), ('SDA held', HeldSda(edid, 3), edid, 1),
        ('bad sum', DdcMonitor(bad), bad, 0), ('none', None, edid, -1), ('SDA stuck', HeldSda(edid, -1), edid, -1))
    for name, mon, data, reads in devices:
        m = c.machine()
        d = m.attach_ddc(mon)
        m.r['seq'][0x0D] = 0x03                         # the feature connector on: VBE-131 turns it off
        found = ddc_found(m)
        r0, b0 = vbe_ddc_call(m, d, name, found, 0, 0x1234, 0x5678)
        check(b0 == b'\x55' * 128, '%s, BL=00h: wrote to ES:DI' % name)
        if reads >= 0:
            if r0['ax'] != 0x004F and name == 'monitor':
                raise Skip('4F15h BL=00h returns AX=%04Xh with a DDC2 monitor attached: the BIOS offers '
                           'no VBE/DDC' % r0['ax'])
            check(r0['ax'] == 0x004F and r0['bx'] & 2, '%s, BL=00h: AX=%04Xh BX=%04Xh, DDC2 (BL bit 1) not '
                  'reported although the device answers at A0h' % (name, r0['ax'], r0['bx']))
            ax1 = vbe_ddc_read(m, d, name, found, data, reads)
        else:
            check(r0['ax'] != 0x004F or not r0['bx'] & 3,
                  '%s, BL=00h: AX=004Fh BX=%04Xh reports a DDC level with no device answering' % (name, r0['bx']))
            r1, b1 = vbe_ddc_call(m, d, name, found, 1, 0, 0)
            check(r1['ax'] != 0x004F, '%s, BL=01h: AX=004Fh with no device answering' % name)
            check(b1 == b'\x55' * 128, '%s, BL=01h: the buffer at ES:DI was changed' % name)
            ax1 = r1['ax']
        res.append('%s: BL=00h AX=%04X BX=%04X, BL=01h AX=%04X' % (name, r0['ax'], r0['bx'], ax1))
    return '; '.join(res)


def check_ddcprobe(dl: list[str]) -> str:
    """S3TESTS /V's DDC wiring probe (ddcprobe, issue #282): on a Trio32, Trio64 or Trio64V+ model one
    D:DDC record with the values found (no CR6F: #267), eight D:DDCGOP records (bit n toggled in the
    value found, the GIP read at once, after about 20 us, 1 ms and 10 ms and after the restore) and a
    D:DDC end record whose CR55, CR5C and DAC write index equal the values found (the probe leaves
    them as found); on the other chips one D:DDC skip record and nothing else."""
    rec = [l.split() for l in dl if l.startswith('D:DDC')]
    if Machine.chip not in ('trio32', 'trio64', 'vplus'):
        check(len(rec) == 1 and rec[0][1] == 'skip', 'D:DDC: expected one skip record, got %r' % rec)
        return 'skip record'

    def kv(r: list[str]) -> dict[str, str]:
        return dict(f.split('=', 1) for f in r if '=' in f)
    first = [kv(r) for r in rec if r[0] == 'D:DDC' and r[1].startswith('chip=')]
    end = [kv(r) for r in rec if r[0] == 'D:DDC' and r[1] == 'end']
    gop = [kv(r) for r in rec if r[0] == 'D:DDCGOP']
    check(len(first) == 1 and len(end) == 1 and len(gop) == 8, 'D:DDC records: %r' % rec)
    f, e = first[0], end[0]
    check('cr6f' not in f, 'D:DDC reads CR6F (#267): %r' % f)
    for k in ('cr55', 'cr5c', 'idx'):
        check(f[k] == e[k], 'D:DDC end %s=%s, found %s' % (k, e[k], f[k]))
    for n, g in enumerate(gop):
        check(int(g['b'], 16) == n and int(g['gop'], 16) == int(f['cr5c'], 16) ^ (1 << n),
              'D:DDCGOP %d: %r' % (n, g))
        check(all(k in g for k in ('g0', 'gip', 'g1m', 'g10m', 'back')),
              'D:DDCGOP %d: the GIP read times g0, gip, g1m, g10m, back: %r' % (n, g))
    return '%d D:DDCGOP records' % len(gop)


def t_s3tests_ddcprobe(c: Ctx) -> str:
    """S3TESTS /V's DDC wiring probe (issue #282, from VALIDATE of cleanroom export 94d83ea): the D:DDC
    records of check_ddcprobe, CR55, CR5C and the 3D4h index as found after the run, and the same
    output as without /V (the probe writes nothing to the log)."""
    com = c.tool('S3TESTS.COM')
    m = c.machine()
    cr = m.r['crtc']
    before = {k: cr.get(k, 0) for k in (0x55, 0x5C)}
    r = m.run_com(com, '/S /V /G post')
    c.save('S3DDC', r)
    check(r.exit is not None and r.exit[0] == 'exit', 'S3TESTS /V did not end: %s' % (r.exit,))
    res = check_ddcprobe(check_dbg(r.files.get('S3TESTS.DBG'), 'S3TESTS.DBG'))
    after = {k: cr.get(k, 0) for k in before}
    check(after == before, 'S3TESTS /V left CR55/CR5C %s, found %s' % (after, before))
    r0 = c.machine().run_com(com, '/S /G post')
    check(no_time(r0.stdout) == no_time(r.stdout), 'S3TESTS output differs with /V (the DDC probe)')
    return res


def build_s3tests_map(tmp: str) -> tuple[bytes, dict[str, int]]:
    """S3TESTS as built, with a NASM symbol map, for t_s3tests_override. Returns the program and
    {symbol: offset in its segment}."""
    com = build_validate_cut(tmp, 's3over', [('bits 16\norg 0x100\n', '[map symbols s3over.map]\nbits 16\norg 0x100\n')],
                             's3tests')
    syms = {}
    for l in open(os.path.join(tmp, 's3over.map')):
        f = l.split()
        if len(f) == 3 and re.fullmatch('[0-9A-F]+', f[0]) and re.fullmatch('[0-9A-F]+', f[1]):
            syms[f[2]] = int(f[1], 16)
    return com, syms


def t_s3tests_override(c: Ctx) -> str:
    """S3TESTS /O (issue #282, from VALIDATE of cleanroom export 94d83ea), with /G vesamodes (its VESA
    mode sets and the S3 modes through AH=00h): the overrides are applied after every VESA mode set
    that returns 004Fh and every S3 mode set through AH=00h (AL bits 6-0 above 13h), when the outermost
    mode set returns, and never after a standard mode set, a refused 4F02h or a mode set the BIOS makes
    inside another one. Code hooks on the hook's own labels (from a NASM map): at ovi10.go the call
    must be one of those mode sets; at ovi10.na ovapply must have run exactly when the depth is 0 and
    the call succeeded, and then CR54 = A7h (=), CR31 bit 2 = 1 (+) and SR15 bit 7 = 0 (-). The run
    ends cleanly with the INT 10h vector the BIOS had, the log names the overrides once, and at least
    one S3 mode set went through AH=00h (6Ah on the Trio64V2, 49h and 4Bh on the others, #280)."""
    with tempfile.TemporaryDirectory() as tmp:
        com, syms = build_s3tests_map(tmp)
    m = c.machine()
    seg = 0x2000
    ivt10 = bytes(m.mem(0x40, 4))
    go, na, ap, dep = (seg * 16 + syms[k] for k in ('ovi10.go', 'ovi10.na', 'ovapply', 'ovdepth'))
    ev: dict[str, Any] = {'go': [], 'na': [], 'applied': 0}

    def at_go(uc: Any, addr: int, size: int, ud: Any) -> None:
        ev['go'].append((uc.reg_read(UC_X86_REG_AX), uc.reg_read(UC_X86_REG_BX)))

    def at_ap(uc: Any, addr: int, size: int, ud: Any) -> None:
        ev['applied'] += 1

    def at_na(uc: Any, addr: int, size: int, ud: Any) -> None:
        ss, bp = uc.reg_read(UC_X86_REG_SS), uc.reg_read(UC_X86_REG_BP)
        fn = struct.unpack('<H', uc.mem_read(ss * 16 + ((bp + 2) & 0xFFFF), 2))[0]
        cr, sr = m.r['crtc'], m.r['seq']
        ev['na'].append((fn, uc.reg_read(UC_X86_REG_AX), uc.mem_read(dep, 1)[0], ev['applied'],
                         cr.get(0x54, 0), cr.get(0x31, 0), sr.get(0x15, 0)))
        ev['applied'] = 0
    for a, f in ((go, at_go), (na, at_na), (ap, at_ap)):
        m.mu.hook_add(UC_HOOK_CODE, f, None, a, a)
    r = m.run_com(com, '/O CR54=A7 /O CR31+04 /O SR15-80 /V /S /G vesamodes', seg=seg)
    c.save('S3OVER', r)
    check(r.exit is not None and r.exit[0] == 'exit', 'S3TESTS /O did not end: %s' % (r.exit,))
    lines = [l for l in r.stdout.decode('latin1').split('\r\n') if l.startswith('Register overrides')]
    check(lines == ['Register overrides after every VESA and S3 mode set (/O): CR54=A7 CR31+04 SR15-80'],
          '/O log line: %r' % lines)
    check(bytes(m.mem(0x40, 4)) == ivt10, 'INT 10h vector after the run %s, the BIOS had %s'
          % (bytes(m.mem(0x40, 4)).hex(), ivt10.hex()))
    for ax, bx in ev['go']:
        ok = (ax == 0x4F02 and (bx & 0x1FF) >= 0x100) or (ax >> 8 == 0 and (ax & 0x7F) > 0x13)
        check(ok, 'ovi10 took AX=%04X BX=%04X as a mode set to override' % (ax, bx))
    check(len(ev['na']) == len(ev['go']), '%d mode sets entered, %d left' % (len(ev['go']), len(ev['na'])))
    done = 0
    for fn, ax, depth, applied, cr54, cr31, sr15 in ev['na']:
        want = depth == 0 and (fn != 0x4F02 or ax == 0x004F)
        check(applied == (1 if want else 0), 'function %04X returned AX=%04X at depth %d: ovapply ran %d times'
              % (fn, ax, depth, applied))
        if want:
            done += 1
            check(cr54 == 0xA7 and cr31 & 0x04 and not sr15 & 0x80,
                  'after function %04X: CR54=%02X CR31=%02X SR15=%02X, expected A7, bit 2 set, bit 7 clear'
                  % (fn, cr54, cr31, sr15))
    check(done > 0, 'no mode set was overridden')
    s3 = sum(1 for fn, *_ in ev['na'] if fn >> 8 == 0)
    check(s3 > 0, 'no S3 mode set through AH=00h (6Ah, 49h, 4Bh)')
    bad = c.machine().run_com(com, '/O AR10+01 /S /G post')
    check(bad.exit == ('exit', 1), "S3TESTS /O AR10+01: '+' on AR not refused (%s)" % (bad.exit,))
    return '%d mode sets overridden (%d through AH=00h), %d not' % (done, s3, len(ev['na']) - done)


def t_dos_exe(c: Ctx) -> str:
    """The emulated DOS runs an MZ program: relocation, 62h/4Ah/48h with MCBs, and an INT 21h hook that
    sees the program's own AH=4Ch (how S3VBE20 and other TSR kits stay resident)."""
    with tempfile.TemporaryDirectory() as tmp:
        exe = build_exe(tmp)
    m = c.machine()
    r = m.run_exe(exe, '', seg=0x1000)
    check(bytes(r.stdout) == b'MZ OK\r\n', 'output %r (relocation or AH=09h)' % bytes(r.stdout))
    check(r.exit == ('tsr', 0, 0x60), 'ended with %s, expected the hook to turn AH=4Ch into AH=31h' % (r.exit,))
    check(m.mem(0x1000 * 16 - 16, 3) == b'M\x00\x10' and m.mem((0x1000 + 0x60) * 16, 1) == b'Z',
          'no MCB in front of the PSP, or the resident block not shrunk to 60h paragraphs with a free block after')
    seg = struct.unpack('<H', m.mem(0x86, 2))[0]
    check(seg == 0x1010, 'INT 21h vector %04X, expected the hook in the program (1010)' % seg)
    return 'MZ program ran, hooked INT 21h, stayed resident'


def t_vgatest(c: Ctx) -> str:
    """VGATEST.EXE, the shipped EXE of standards/VGATEST2.ZIP (allowlisted public material), runs in
    the emulator with its IBM reference tables (.COL/.MON) on the disk: all
    18 tests with -f, error file OUT.TXT. Only test 13 may have error lines, those that are the model's
    (the 3C2h read, which the model keeps at 10h where IBM reads 70h, the ISR1 bits and the retrace/interrupt counts: the model delivers no INT 8 and
    a tick read moves the virtual clock only 40 counts), one check per test (vgatest.01-18). The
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
        c.sub('vgatest.%02d' % n, 'FAIL' if bad else 'PASS',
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


def t_vgalog_mem(c: Ctx) -> str:
    """VGALOG /M keeps INT 10h calls in its ring buffer (text output skipped but counted, nested BIOS
    calls with their depth, registers in and out, SR10/SR11 and CR58-5A/6D after); /D writes them in call
    order plus the VGALOGC1 counter part and the VGALOGX1 part (the calls in an extended mode, the
    first of them kept as records: AH=0Eh in 101h, not in 03h) at the end, and with
    no call yet it writes no file and says so. /D commits the file and resets the disk before it reports
    success; a program's mode sets (M7.COM) at the segment /D runs at next are in it.
    With another INT 10h hook after it (Windows in a DOS box)
    /D and the install check still find it, /U refuses."""
    com = c.tool('VGALOG.COM')
    m = c.machine()
    # AX=1130h BH=2 on this ROM without VGALOG: VGALOG must not change the result (a self-comparison)
    m0 = c.machine()
    for ax, kw in ((0x0003, {}), (0x0E41, dict(bx=7)), (0x4F02, dict(bx=0x0101)), (0x4F05, dict(bx=0, dx=2)),
                   (0x0E42, dict(bx=7))):
        m0.int10(ax, **kw)                          # the calls before AX=1130h below
    f0 = m0.int10(0x1130, bx=0x0200)
    r = m.run_com(com, '/M', seg=0x2000)
    check(r.exit and r.exit[0] == 'tsr', 'VGALOG /M did not stay resident: %s' % (r.exit,))
    r0 = m.run_com(com, '/D', seg=0x4000)           # no call yet: no file, a message instead
    check(r0.exit == ('exit', 0) and 'VGALOG.BIN' not in r0.files
          and b'No events registered, not writing output file' in r0.stdout,
          '/D with no calls: exit %s, files %s, output %r' % (r0.exit, sorted(r0.files), r0.stdout[-80:]))
    calls = [(0x0003, {}), (0x0E41, dict(bx=7)), (0x4F02, dict(bx=0x0101)), (0x4F05, dict(bx=0, dx=2)),
             (0x0E42, dict(bx=7)), (0x1130, dict(bx=0x0200)), (0x0007, {}), (0x0003, {}), (0x0E43, dict(bx=7))]
    ret = {}
    for ax, kw in calls:
        res = m.int10(ax, **kw)
        ret[ax] = res
        check(res['flags'] & 0x200, 'AX=%04X returned with interrupts disabled' % ax)
        if ax == 0x4F02:                # what the record of this call must hold: the registers after it
            sr, cr = m.r['seq'], m.r['crtc']
            after = bytes([sr.get(0x10, 0), sr.get(0x11, 0), cr.get(0x58, 0), cr.get(0x59, 0), cr.get(0x5A, 0)])
        if ax == 0x0007:                # mono: the CRTC is at 3B4h now, VGALOG must follow MISC bit 0
            sr, cr = m.r['seq'], m.r['crtc']
            after7 = bytes([sr.get(0x10, 0), sr.get(0x11, 0), cr.get(0x58, 0), cr.get(0x59, 0), cr.get(0x5A, 0)])
    check(all(ret[0x1130][k] == f0[k] for k in ('es', 'bp', 'cx', 'dx')),
          'AX=1130h result changed by VGALOG: %s, without it %s' % (ret[0x1130], f0))
    rd, b, total, n, flags = vgalog_dump(m, com)
    check(flags == 0, 'header flags %04X without /T' % flags)
    vgalog_info(c, m, bytes(b[16:48]), '/M')
    recs = [b[48 + 32 * i:80 + 32 * i] for i in range(n)]
    check(len(b) == 48 + 32 * n + 88, 'VGALOG.BIN is %d bytes for %d records' % (len(b), n))
    c1 = 48 + 32 * n
    check(b[c1:c1 + 8] == b'VGALOGC1', 'no text-call counter part after the %d records' % n)
    cntr = struct.unpack_from('<9I', b, c1 + 8)
    check(cntr[7] >= 3, "the counters missed the caller's AH=0Eh calls: %s" % (list(cntr),))
    check(b[c1 + 44:c1 + 52] == b'VGALOGX1', 'no extended-mode counter part after the VGALOGC1 part')
    cntx = struct.unpack_from('<9I', b, c1 + 52)
    check(1 <= cntx[7] < cntr[7], 'extended-mode counters %s: the AH=0Eh in 101h only' % (list(cntx),))
    top = [struct.unpack_from('<H', x, 2)[0] for x in recs if x[23] == 0]
    check(top == [0x0003, 0x4F02, 0x4F05, 0x0E42, 0x1130, 0x0007, 0x0003],
          'calls at depth 0: %s (AH=0Eh kept in 101h only)' % ['%04X' % a for a in top])
    nested = [x for x in recs if x[23] > 0]
    # a BIOS may make INT 10h calls of its own inside a call (VGALOG records them with their depth);
    # which calls, if any, is the BIOS's choice: a nested record comes after a depth-0 record
    check(not recs or recs[0][23] == 0, 'the first record is nested (depth %d)' % (recs[0][23] if recs else 0))
    vendor_checks(c, 'vgalog_mem', nested=nested)
    r101 = next(x for x in recs if x[23] == 0 and struct.unpack_from('<HH', x, 2) == (0x4F02, 0x0101))
    check(struct.unpack_from('<H', r101, 14)[0] == 0x004F and r101[26:31] == after,
          '4F02 101h record: AX out, SR10/11 or CR58/59/5A wrong: %s (registers %s)' % (r101.hex(), after.hex()))
    r07 = [x for x in recs if x[23] == 0 and struct.unpack_from('<H', x, 2)[0] == 0x0007][0]
    check(r07[26:31] == after7, 'mode 07h record: SR10/11 or CR58/59/5A wrong (CRTC read at the colour '
          'address?): %s (registers %s)' % (r07[26:31].hex(), after7.hex()))
    check(m.r['crtc'].get(0x38) != 0x48 or m.r['seq'].get(8, 0) & 0x0F != 0x06,
          'S3 registers left unlocked (SR8 key %s)' % (m.r['seq'].get(8, 0) & 0x0F))  # key bits 3-0 only (#237)
    check('VGALOG.BIN' in rd.synced, '/D closed VGALOG.BIN without a commit (AH=68h) or disk reset (AH=0Dh): '
          'a reset right after it lost the file')
    # A program's own mode sets (M7.COM: AX=0007h, AX=0003h, INT 20h), loaded at the segment /D
    # runs at next, as DOS does: /D must run its own code there and log both calls
    rp = m.run_com(bytes.fromhex('b80700cd10b80300cd10cd20'), seg=0x4000, name='M7.COM')
    check(rp.exit == ('exit', 0), 'M7.COM ended with %s' % (rp.exit,))
    r7 = m.run_com(com, '/D', seg=0x4000)
    b7 = r7.files.get('VGALOG.BIN')
    check(r7.exit == ('exit', 0) and b7 is not None and b'ring buffer written' in r7.stdout,
          '/D after M7.COM: exit %s, files %s, output %r' % (r7.exit, sorted(r7.files), bytes(r7.stdout)[-80:]))
    assert b7 is not None
    n7 = struct.unpack_from('<H', b7, 12)[0]
    top7 = [struct.unpack_from('<H', b7, 50 + 32 * i)[0] for i in range(n7) if b7[48 + 32 * i + 23] == 0]
    check(top7[-2:] == [0x0007, 0x0003], 'M7.COM calls at depth 0 not last in VGALOG.BIN: %s'
          % ['%04X' % a for a in top7[-4:]])
    # 70 more AH=0Eh calls in 101h: all counted in VGALOGX1, but only XMAX (64) in all kept as records
    m.int10(0x4F02, bx=0x0101)
    for _ in range(70):
        m.int10(0x0E2E, bx=7)
    m.int10(0x0003)
    _, bx, _, nx, _ = vgalog_dump(m, com)
    kept = sum(1 for i in range(nx) if bx[48 + 32 * i + 23] == 0 and bx[48 + 32 * i + 3] == 0x0E)
    x1 = 48 + 32 * nx + 44
    cx7 = struct.unpack_from('<9I', bx, x1 + 8)[7] if bx[x1:x1 + 8] == b'VGALOGX1' else -1
    check(kept == 64 and cx7 == 71, 'AH=0Eh in 101h: %d records kept (64 expected), %d counted (71 expected)'
          % (kept, cx7))
    # Another program hooks INT 10h after VGALOG, as Windows 9x does in a DOS box: /D and the install
    # check find the resident copy through the MCB chain, /U (only as the last hook) refuses
    vec = m.mem(0x40, 4)
    m.mu.mem_write(0x0600, b'\xEA' + vec)              # 0060:0000 jmp far to VGALOG
    m.mu.mem_write(0x40, struct.pack('<HH', 0, 0x0060))
    rw = m.run_com(com, '/D', seg=0x4000)
    bw = rw.files.get('VGALOG.BIN')
    check(rw.exit == ('exit', 0) and bw is not None and bw[:8] == b'VGALOGM2',
          '/D behind another INT 10h hook: exit %s, output %r' % (rw.exit, bytes(rw.stdout)[-100:]))
    assert bw is not None
    rt = m.run_com(com, '/M', seg=0x4000)
    check(rt.exit == ('exit', 1), 'second /M behind another hook not refused: %s' % (rt.exit,))
    rn = m.run_com(com, '/U', seg=0x4000)
    check(rn.exit == ('exit', 1), '/U behind another INT 10h hook not refused: %s' % (rn.exit,))
    m.mu.mem_write(0x40, vec)
    ru = m.run_com(com, '/U', seg=0x4000)
    check(ru.exit == ('exit', 0), '/U ended with %s' % (ru.exit,))
    rd2 = m.run_com(com, '/D', seg=0x4000)
    check(rd2.exit == ('exit', 1), '/D after /U not refused')
    c.save('VGALOGM', rd)
    return '%d calls, %d of them nested' % (n, len(nested))


def t_vgalog_xl(c: Ctx) -> str:
    """VGALOG /M /XL installs with a 128 KB ring (4096 slots): the install message says 4096 and 128 KB,
    and /D writes more than 1024 records when more than 1024 calls were made (the default /M ring caps at
    1024). The ring starts at its own 16-aligned segment and spans two 64 KB segments with /XL, so the
    test logs 2600 calls - past slot 2048, where a 16-bit ring offset from the PSP used to wrap into the
    resident code and hang the machine (the /XL lockup on the card) - and checks a record from the
    second segment; then 2000 calls more wrap it, and /D writes the last 4096 calls oldest first. The
    default ring after 1500 calls holds the last 1024, oldest first. /XL without a memory mode is
    refused with exit code 1."""
    com = c.tool('VGALOG.COM')
    m = c.machine()
    rx = m.run_com(com, '/XL', seg=0x2000)
    check(rx.exit == ('exit', 1), '/XL without /M not refused: %s' % (rx.exit,))
    r = m.run_com(com, '/M /XL', seg=0x2000)
    check(r.exit and r.exit[0] == 'tsr', 'VGALOG /M /XL did not stay resident: %s' % (r.exit,))
    check(b'4096' in r.stdout and b'128 KB' in r.stdout,
          '/XL install message without 4096/128 KB: %r' % bytes(r.stdout)[-120:])
    for i in range(2600):
        m.int10(0x0F00)                 # AH=0Fh: logged in memory mode, cheap
    rd, b, total, n, flags = vgalog_dump(m, com, 'no memory-mode VGALOG.BIN after /M /XL', seg=0x6000)
    check(total == 2600 and n == 2600, '/XL ring did not keep all 2600 calls: total=%d n=%d' % (total, n))
    check(len(b) == 48 + 32 * n + 88, 'VGALOG.BIN is %d bytes for %d records' % (len(b), n))
    # record k = slot k (2600 < 4096, nothing wrapped yet): call number k, AX=0F00h; 2500 is in the
    # ring's second 64 KB segment
    bad = [k for k in (0, 1, 1000, 2047, 2048, 2500, 2599)
           if struct.unpack_from('<H', b, 48 + k * 32)[0] != k or
              struct.unpack_from('<H', b, 48 + k * 32 + 2)[0] != 0x0F00]
    check(not bad, 'records wrong (call number/AX) at slots %s' % bad)
    vgalog_info(c, m, bytes(b[16:48]), '/M /XL')
    # 2000 calls more: 4600 in all, past the 4096 slots, so the ring wraps; /D writes the last 4096,
    # oldest first: call numbers 504-4599
    for i in range(2000):
        m.int10(0x0F00)
    _, bw, totalw, nw, _ = vgalog_dump(m, com, 'no VGALOG.BIN after the /XL ring wrapped', seg=0x6000)
    nums = [struct.unpack_from('<H', bw, 48 + k * 32)[0] for k in range(nw)]
    check(totalw == 4600 and nw == 4096 and nums == list(range(504, 4600)),
          '/XL ring after it wrapped: total=%d n=%d, call numbers %s ... %s, expected 504 ... 4599'
          % (totalw, nw, nums[:3], nums[-3:]))
    ru = m.run_com(com, '/U', seg=0x6000)
    check(ru.exit == ('exit', 0), '/U ended with %s' % (ru.exit,))
    r = m.run_com(com, '/M', seg=0x2000)
    check(r.exit and r.exit[0] == 'tsr', 'VGALOG /M did not stay resident: %s' % (r.exit,))
    check(b'1024' in r.stdout and b'4096' not in r.stdout,
          'default /M install message: %r' % bytes(r.stdout)[-120:])
    for i in range(1500):
        m.int10(0x0F00)
    rd2 = m.run_com(com, '/D', seg=0x4000)
    b2 = rd2.files.get('VGALOG.BIN')
    check(b2 is not None, 'default /M: /D wrote no VGALOG.BIN')
    assert b2 is not None
    total2, n2, _ = struct.unpack_from('<IHH', b2, 8)
    check(total2 == 1500 and n2 == 1024, 'default /M ring did not cap at 1024: total=%d n=%d' % (total2, n2))
    nums2 = [struct.unpack_from('<H', b2, 48 + k * 32)[0] for k in range(n2)]
    check(nums2 == list(range(476, 1500)), 'default /M ring after it wrapped: call numbers %s ... %s, expected '
          '476 ... 1499, oldest first' % (nums2[:3], nums2[-3:]))
    c.save('VGALOGXL', rd)
    return '/XL kept %d of %d calls, /M caps at %d' % (n, total, n2)


def t_vgalog_trace(c: Ctx) -> str:
    """VGALOG /T traces the port accesses of the mode sets: every OUT the BIOS makes during AX=0003h and
    4F02h 101h is in the trace, in order and with its value (the model's own record of the OUTs as the
    reference), behind a marker that names the call's record; the reads are there (kind 1), polling loops
    take one event with repeats (a long one saturates at 63), other calls (AH=0Eh, 4F05h) are not traced, INT 1 is put back after each
    mode set and /U unloads."""
    com = c.tool('VGALOG.COM')
    m = c.machine()
    i1 = m.mem(4, 4)
    r = m.run_com(com, '/T', seg=0x2000)
    check(r.exit and r.exit[0] == 'tsr', 'VGALOG /T did not stay resident: %s' % (r.exit,))
    check(b'port trace' in bytes(r.stdout), '/T install message: %r' % bytes(r.stdout)[-120:])

    def want(port: int) -> bool:
        return 0x3B0 <= port <= 0x3DF or 0xCF8 <= port <= 0xCFF or port & 0x3FD == 0x2E8
    seen: dict[int, list[tuple[int, int, int]]] = {}   # call -> the BIOS's OUTs as (port, value, kind), not VGALOG's own
    cur: list[int | None] = [None]

    def out(uc: Any, port: int, size: int, val: int, ud: Any) -> None:
        if cur[0] is None or uc.reg_read(UC_X86_REG_CS) == 0x2000:
            return
        ev = seen.setdefault(cur[0], [])
        if want(port):
            ev.append((port, val & 0xFF, 0))
        if size >= 2 and want(port + 1):
            ev.append((port + 1, (val >> 8) & 0xFF, 2))
    h = m.mu.hook_add(UC_HOOK_INSN, out, None, 1, 0, UC_X86_INS_OUT)
    calls = [(0x0003, {}), (0x0E41, dict(bx=7)), (0x4F02, dict(bx=0x0101)), (0x4F05, dict(bx=0, dx=1))]
    # VGALOG single-steps every call (INT 1 after each instruction, each REP iteration too), so 4F02's
    # clear of 4 MB takes more than the 50 million of --call-limit (stopped at VGALOG's trap handler);
    # 400 million passes with 4 MB
    limit = Machine.call_limit
    Machine.call_limit = max(limit, 400_000_000)
    try:
        for ax, kw in calls:
            cur[0] = ax
            res = m.int10(ax, **kw)
            check(not res['flags'] & 0x100, 'AX=%04X returned with the trap flag set' % ax)
            check(m.mem(4, 4) == i1, 'AX=%04X: INT 1 not put back after the call' % ax)
    finally:
        Machine.call_limit = limit
    cur[0] = None
    m.mu.hook_del(h)
    rd, b, total, n, flags = vgalog_dump(m, com)
    check(flags == 1, 'header flags %04X with /T, expected 0001 (trace part follows)' % flags)
    vgalog_info(c, m, bytes(b[16:48]), '/T')
    recs = [b[48 + 32 * i:80 + 32 * i] for i in range(n)]
    t = 48 + 32 * n
    check(b[t:t + 8] == b'VGALOGT1', 'no trace part after the %d calls' % n)
    ttot, tn = struct.unpack_from('<II', b, t + 8)
    check(len(b) == t + 16 + 4 * tn + 88 and tn == ttot, 'trace part: %d events in total, %d in the file, %d bytes'
          % (ttot, tn, len(b) - t - 16))
    check(b[t + 16 + 4 * tn:t + 16 + 4 * tn + 8] == b'VGALOGC1', 'no counter part after the trace part')
    evs = [struct.unpack_from('<HBB', b, t + 16 + 4 * i) for i in range(tn)]
    # split at the markers: call number -> events (repeats expanded)
    bycall: dict[int, list[tuple[int, int, int]]] = {}
    num: int | None = None
    reads, reps = 0, 0
    for port, val, k in evs:
        if k & 3 == 3:
            num = port
            continue
        check(num is not None, 'trace events before the first marker')
        assert num is not None
        # a read may saturate (63 = 63 or more, vgalog.asm): the engine clear polls 9AE8h for longer
        # (hw/engine.inc engine_idle), and reads are only counted here; an OUT may not, its events
        # are compared one by one below
        check(k & 3 == 1 or k >> 2 < 63, 'a repeat count of an OUT saturated (%04X)' % port)
        reps += k >> 2
        if k & 3 == 1:
            reads += 1 + (k >> 2)
            continue
        bycall.setdefault(num, []).extend([(port, val, k & 3)] * (1 + (k >> 2)))
    marked = {struct.unpack_from('<H', x, 0)[0]: struct.unpack_from('<H', x, 2)[0] for x in recs}
    top = {struct.unpack_from('<H', x, 2)[0]: struct.unpack_from('<H', x, 0)[0] for x in recs if x[23] == 0}
    check(set(bycall) <= set(marked), 'markers name no logged call: %s' % sorted(set(bycall) - set(marked)))
    traced = sorted('%04X' % marked[k] for k in bycall if marked[k] in (0x0E41, 0x4F05))
    check(not traced, 'calls traced that are no mode set: %s' % traced)
    for ax in (0x0003, 0x4F02):
        # the call's own events and those of the calls the BIOS made from inside it, in program order
        got, on = [], False
        for port, val, k in evs:
            if k & 3 == 3:
                on = port == top[ax] or (on and port != top[ax] and marked.get(port) not in (0x0003, 0x4F02, 0x0E41, 0x4F05))
                continue
            if on and k & 3 != 1:
                got.extend([(port, val, k & 3)] * (1 + (k >> 2)))
        exp = seen.get(ax, [])
        first = next((i for i, (a, e) in enumerate(zip(got, exp)) if a != e), None)
        check(got == exp and exp, 'AX=%04X: %d OUT events traced, %d made by the BIOS; first difference at %s: '
              '%s / %s' % (ax, len(got), len(exp), first, got[first] if first is not None and first < len(got) else '-',
                           exp[first] if first is not None and first < len(exp) else '-'))
    ru = m.run_com(com, '/U', seg=0x4000)
    check(ru.exit == ('exit', 0), '/U ended with %s' % (ru.exit,))
    c.save('VGALOGT', rd)
    return '%d events: %d OUTs in 0003h, %d in 4F02h 101h, %d reads, %d repeats merged' % (
        tn, len(seen.get(0x0003, [])), len(seen.get(0x4F02, [])), reads, reps)


def vgalog_trace_part(b: bytes | bytearray) -> tuple[list[bytes | bytearray], list[tuple[int, int, int]]]:
    """The records and the trace events of a VGALOG.BIN with a trace part: (records, [(port, value,
    kind byte)])."""
    n = struct.unpack_from('<H', b, 12)[0]
    recs = [b[48 + 32 * i:80 + 32 * i] for i in range(n)]
    t = 48 + 32 * n
    check(b[t:t + 8] == b'VGALOGT1', 'no trace part after the %d calls' % n)
    tn = struct.unpack_from('<I', b, t + 12)[0]
    return recs, [struct.unpack_from('<HBB', b, t + 16 + 4 * i) for i in range(tn)]


def t_vgalog_post(c: Ctx) -> str:
    """VGALOG /P traces the program after its 4F02h: the program's own OUTs (CR6A through 3D4h/3D5h, the
    DAC index 3C8h) follow the 4F02h's events in the trace, also after an INT 21h; its next mode set ends
    it (OUTs after mode 03h are not traced), INT 1 is put back and the trap flag clear when the program
    ends; the trace stops by itself after 12288 new events and before an instruction that would switch
    to protected mode (0F 01h)."""
    com = c.tool('VGALOG.COM')
    m = c.machine()
    i1 = m.mem(4, 4)
    r = m.run_com(com, '/P', seg=0x2000)
    check(r.exit and r.exit[0] == 'tsr', 'VGALOG /P did not stay resident: %s' % (r.exit,))
    check(b'of the program after 4F02h' in bytes(r.stdout), '/P install message: %r' % bytes(r.stdout)[-140:])
    head = bytes.fromhex('b8024fbb0101cd10 90')            # AX=4F02h BX=0101h, INT 10h; NOP (runs untrapped)
    tail = bytes.fromhex('b80300cd10')                     # AX=0003h, INT 10h
    p1 = head + bytes.fromhex('bad403b86a01ef b86a02ef bac803b005ee b430cd21 bad403b86a03ef') + tail + \
        bytes.fromhex('bad403b86a04ef cd20')
    p2 = head + bytes.fromhex('b9c832bac803 88c8ee e2fb') + tail + bytes.fromhex('cd20')  # 13000 OUTs to 3C8h
    p3 = head + bytes.fromhex('bac803b007ee 0f01e0 b008ee') + tail + bytes.fromhex('cd20')  # SMSW AX between
    limit = 2_000_000_000
    res = []
    for name, prog in (('P1.COM', p1), ('P2.COM', p2), ('P3.COM', p3)):
        rp = m.run_com(prog, seg=0x5000, name=name, max_insn=limit)
        check(rp.exit == ('exit', 0), '%s ended with %s' % (name, rp.exit))
        check(m.mem(4, 4) == i1, '%s: INT 1 not put back after the program' % name)
        rd = m.run_com(com, '/D', seg=0x4000)
        check(rd.exit == ('exit', 0), '/D after %s ended with %s' % (name, rd.exit))
        b = rd.files.get('VGALOG.BIN')
        check(b is not None, '/D after %s wrote no VGALOG.BIN' % name)
        assert b is not None
        flags = struct.unpack_from('<H', b, 14)[0]
        check(flags == 5, 'header flags %04X with /P, expected 0005' % flags)
        recs, evs = vgalog_trace_part(b)
        num = {struct.unpack_from('<H', x, 2)[0]: struct.unpack_from('<H', x, 0)[0] for x in recs if x[23] == 0}
        # the events from the program's last 4F02h marker to the marker of its mode 03h
        start = max(i for i, e in enumerate(evs) if e[2] & 3 == 3 and e[0] == num[0x4F02])
        end = max(i for i, e in enumerate(evs) if e[2] & 3 == 3 and e[0] == num[0x0003])
        outs = [(p, v, k & 3) for p, v, k in evs[start + 1:end] if k & 3 in (0, 2) for _ in range(1 + (k >> 2))]
        after = [(p, v, k & 3) for p, v, k in evs[end + 1:] if k & 3 in (0, 2)]
        res.append((name, outs, after, evs, start))
    _, o1, a1, _, _ = res[0]
    want = [(0x3D4, 0x6A, 0), (0x3D5, 1, 2), (0x3D4, 0x6A, 0), (0x3D5, 2, 2), (0x3C8, 5, 0), (0x3D4, 0x6A, 0), (0x3D5, 3, 2)]
    check(o1[-len(want):] == want, 'P1: the program\'s OUTs after 4F02h not traced in order: %s' % o1[-10:])
    check(a1[-2:] != [(0x3D4, 0x6A, 0), (0x3D5, 4, 2)], 'P1: the OUT after mode 03h was traced')
    _, o2, _, _, _ = res[1]
    dac = [x for x in o2 if x[0] == 0x3C8]
    check(len(dac) > 1000 and len(dac) < 13000, 'P2: %d OUTs to 3C8h traced of 13000, expected the trace to stop '
          'after 12288 events' % len(dac))
    _, o3, _, _, _ = res[2]
    check(o3[-1:] == [(0x3C8, 7, 0)], 'P3: the trace did not stop before 0F 01h (the program\'s last OUTs '
          'traced: %s)' % o3[-4:])
    ru = m.run_com(com, '/U', seg=0x4000)
    check(ru.exit == ('exit', 0), '/U ended with %s' % (ru.exit,))
    return 'P1 %d OUTs, P2 %d of 13000 DAC OUTs before the stop, P3 stopped at 0F 01h' % (len(o1), len(dac))


def t_vgalog_win(c: Ctx) -> str:
    """VGALOG /W hooks the window function: the WinFuncPtr a 4F01h returns points to VGALOG, a far call
    through it reaches the BIOS's routine (the bank 4F05h BH=1 then reads back is the one set) and
    returns to the caller with the stack as it was; the first 64 far calls are records (AX=4F05h, BX,
    DX, the return address, depth byte 80h), all are counted in the chip and ROM block with the BIOS's
    routine; the INT 10h calls before them stay in the ring, and after /U 4F01h returns the BIOS's own
    address again. /M and /W together are refused with exit code 1 and nothing installed, in either
    order and with /XL between them (the first used to install and the other was lost)."""
    com = c.tool('VGALOG.COM')
    m = c.machine()
    vec = m.mem(0x40, 4)
    for args in ('/M /W', '/W /M', '/M /XL /W', '-w -m'):
        rx = m.run_com(com, args, seg=0x2000)
        check(rx.exit == ('exit', 1), 'VGALOG %s not refused: %s' % (args, rx.exit))
        check(b'choose one of the two' in bytes(rx.stdout), 'VGALOG %s message: %r' % (args, bytes(rx.stdout)[-120:]))
        check(m.mem(0x40, 4) == vec, 'VGALOG %s hooked INT 10h' % args)
    rom = m.int10(0x4F01, cx=0x0101, es=0x3000, di=0)
    rof, rsg = struct.unpack('<HH', m.mem(0x3000C, 4))
    if rom['ax'] != 0x004F or not (rof or rsg):
        raise Skip('4F01h 101h gives no window function on this BIOS')
    r = m.run_com(com, '/W', seg=0x2000)
    check(r.exit and r.exit[0] == 'tsr', 'VGALOG /W did not stay resident: %s' % (r.exit,))
    check(b'window function hook' in bytes(r.stdout), '/W install message: %r' % bytes(r.stdout)[-120:])
    m.int10(0x4F02, bx=0x0101)
    m.int10(0x4F01, cx=0x0101, es=0x3000, di=0)
    off, seg = struct.unpack('<HH', m.mem(0x3000C, 4))
    check(seg == 0x2000 and (off, seg) != (rof, rsg), 'WinFuncPtr after 4F01h %04X:%04X, expected VGALOG '
          '(2000:xxxx; the BIOS gives %04X:%04X)' % (seg, off, rsg, rof))
    m.int10(0x4F01, cx=0x0101, es=0x3000, di=0x100)     # a second 4F01h: the same BIOS routine, hooked too
    check(m.mem(0x3010C, 4) == m.mem(0x3000C, 4), 'second 4F01h: WinFuncPtr %s, expected %s'
          % (m.mem(0x3010C, 4).hex(), m.mem(0x3000C, 4).hex()))
    m.mu.mem_write(0x7D10, b'\x9A' + struct.pack('<HH', off, seg) + b'\xF4')
    n = 70
    for i in range(n):
        bank = (i % 4) + 1
        m.mu.reg_write(UC_X86_REG_BX, 0)
        m.mu.reg_write(UC_X86_REG_DX, bank)
        m.mu.reg_write(UC_X86_REG_CS, 0)
        m.mu.reg_write(UC_X86_REG_SS, 0)
        m.mu.reg_write(UC_X86_REG_SP, 0x7000)
        m.mu.emu_start(0x7D10, 0x7D15, count=100000)
        ip, sp = m.mu.reg_read(UC_X86_REG_IP), m.mu.reg_read(UC_X86_REG_SP)
        check(ip == 0x7D15 and sp == 0x7000, 'far call %d did not return to the caller: IP %04X SP %04X' % (i, ip, sp))
        got = m.int10(0x4F05, bx=0x0100, dx=0xFFFF)
        check(got['ax'] == 0x004F and got['dx'] == bank, 'far call %d BX=0 DX=%d: 4F05h get AX=%04X DX=%04X'
              % (i, bank, got['ax'], got['dx']))
    rd, b, total, nrec, flags = vgalog_dump(m, com)
    check(flags == 2, 'header flags %04X with /W, expected 0002' % flags)
    vgalog_info(c, m, bytes(b[16:48]), '/W', struct.pack('<IHH', n, rof, rsg))
    recs = [b[48 + 32 * i:80 + 32 * i] for i in range(nrec)]
    far = [x for x in recs if x[23] & 0x80]
    check(len(far) == 64, '%d far call records, expected the first 64 of %d' % (len(far), n))
    for i, x in enumerate(far):
        ax, bx, cx, dx, cs, ip = struct.unpack_from('<6H', x, 2)
        check((ax, bx, dx, cs, ip, x[23]) == (0x4F05, 0, (i % 4) + 1, 0, 0x7D15, 0x80) and not any(x[14:23])
              and not any(x[26:32]), 'far call record %d: %s' % (i, x.hex(' ')))
    top = [struct.unpack_from('<H', x, 2)[0] for x in recs if x[23] == 0]
    check(top[:3] == [0x4F02, 0x4F01, 0x4F01], 'INT 10h calls before the far calls: %s' % ['%04X' % a for a in top[:3]])
    ru = m.run_com(com, '/U', seg=0x4000)
    check(ru.exit == ('exit', 0), '/U ended with %s' % (ru.exit,))
    m.int10(0x4F01, cx=0x0101, es=0x3000, di=0)
    check(struct.unpack('<HH', m.mem(0x3000C, 4)) == (rof, rsg), 'after /U 4F01h WinFuncPtr is not the BIOS\'s')
    c.save('VGALOGW', rd)
    return '%d far calls through %04X:%04X, %d records' % (n, rsg, rof, len(far))


def t_vgaregsw_index_race(c: Ctx) -> str:
    """Issue #344: on the Windows desktop the display driver uses the index ports too. A driver that
    moves the index between VGAREGSW's index write and its data read (here once each for SR0D, CR54,
    CRD4 and GR05, to another register with another value) must not put that register's value into the
    snapshot: the tool reads the index back and reads again. The snapshot holds the model's values,
    and a /W watch over the same moves logs no change."""
    exe = c.tool('VGAREGSW.EXE')
    m = c.machine()
    m.int10(0x4F02, bx=0x0101)
    r = m.r
    r['seq'][0x0D], r['crtc'][0x54], r['gc'][5] = 0x00, 0x5C, 0x40
    moves = {0x3C5: ('si', 0x0D, 0x01), 0x3CF: ('gi', 0x05, 0x06)}
    crtc_moves = [0x54, 0xD4]
    pending: list[tuple[int, str, int, int]] = []
    plain_in = m._in

    def arm() -> None:
        pending[:] = [(p, k, i, j) for p, (k, i, j) in moves.items()] + [(0x3D5, 'ci', i, 0x30) for i in crtc_moves]

    def racing_in(uc: Any, port: int, size: int, ud: Any) -> int:
        for n, (p, key, idx, other) in enumerate(pending):
            if port == p and r[key] == idx:
                r[key] = other                  # the driver's index write, between the tool's two accesses
                del pending[n]
                break
        return plain_in(uc, port, size, ud)
    m._in = racing_in                           # type: ignore[method-assign]
    want = {'SR00:': ('seq', 0x00), 'CR50:': ('crtc', 0x50), 'CRD0:': ('crtc', 0x50 if Machine.chip in ('trio64', 'trio32') else 0xD0),
            'GR00:': ('gc', 0x00)}
    arm()
    res = m.run_pe32(exe, 'VGAREGSW.EXE race')
    check(res.exit == ('exit', 0), 'VGAREGSW ended with %s' % (res.exit,))
    check(not pending, 'the driver moves were not all made: %s' % pending)
    lines = res.files['VGAREGS.TXT'].decode('latin1').split('\r\n')
    for row, (bank, base) in want.items():
        got = [l for l in lines if l.startswith(row)][0].split()[1:]
        exp = ['%02X' % r[bank].get(base + i, 0) for i in range(len(got))]
        bad = [(i, g, e) for i, (g, e) in enumerate(zip(got, exp)) if g != e and g != '--']
        check(not bad, '%s (index, read, model) differ: %s' % (row, bad))

    def hook(ms: int) -> None:
        if ms == 300:
            arm()
    res = m.run_pe32(exe, 'VGAREGSW.EXE /W 1 race', sleep_hook=hook)
    text = res.files['VGAREGS.TXT'].decode('latin1')
    ch = text[text.index('WATCH'):text.index('END OF WATCH')].split('\r\n')[1:-1]
    check(not pending and ch == [], 'watch over the moves: %s (moves left %s)' % (ch, pending))
    return 'SR0D, CR54, CRD4, GR05 read again after the index moved; watch logs no change'


def t_vgaregsw_engine(c: Ctx) -> str:
    """VGAREGSW /E (issue #342): an ENGINE line with GP_STAT, SUBSYS_STAT and SR09 as found, and a BEE8RD
    line with the eleven READ_SEL reads of BEE8h (index 0-4, A, E, 9AE8h, 42E8h, 46E8h, D; T32/64 and V+
    READ_SEL), as the Windows 98 driver leaves the card: CR40 bit 0 = 1, the new MMIO on (CR53 = 08h)
    and SR09 = 80h (MMIO only on the V+ family, so the reads need SR09 bit 7 cleared; vgaemu
    _mmio_only). The expected values are the ones the model holds. SR09, CR40, the locks and the
    indexes are as found afterwards. A busy engine: GP_STAT, no BEE8h read; CR40 bit 0 = 0: "closed",
    no engine port touched. Without /E no ENGINE line."""
    exe = c.tool('VGAREGSW.EXE')
    m = c.machine()
    m.int10(0x4F02, bx=0x0101)
    vals = {0: 0x05A, 1: 0x000, 2: 0x000, 3: 0x257, 4: 0x31F, 0xA: 0x000, 0xE: 0x003, 0xD: 0x011}
    m.engine.bee8.update(vals)
    m.r['crtc'][0x40] = m.r['crtc'].get(0x40, 0) | 1
    m.r['crtc'][0x53], m.r['seq'][9] = 0x08, 0x80
    key8 = lambda mm: mm.r['seq'].get(8, 0) & 0x0F
    state = lambda mm: (mm.r['si'], mm.r['gi'], mm.r['ci'], mm.r['crtc'].get(0x38), mm.r['crtc'].get(0x39),
                        key8(mm), mm.r['seq'].get(9), mm.r['crtc'].get(0x40))
    before = state(m)

    def eng(r: Any) -> list[str]:
        check(r.exit == ('exit', 0), 'VGAREGSW ended with %s' % (r.exit,))
        return [l for l in r.files['VGAREGS.TXT'].decode('latin1').split('\r\n') if l.startswith(('ENGINE:', 'BEE8RD:'))]
    got = eng(m.run_pe32(exe, 'VGAREGSW.EXE /E idle'))
    check(state(m) == before, 'indexes, locks, SR09 or CR40 changed: %s -> %s' % (before, state(m)))
    rd = ' '.join('%s=%04X' % (n, v) for n, v in zip(('0', '1', '2', '3', '4', 'A', 'E', '9AE8', '42E8', '46E8', 'D'),
                  [i << 12 | vals[i] for i in (0, 1, 2, 3, 4, 0xA, 0xE)] + [m.engine.last_cmd & 0x1FFF, 0, 0, 0xD000 | vals[0xD]]))
    want = ['ENGINE: GP_STAT=0400 SUBSYS_STAT=0470 SR09=80', 'BEE8RD: ' + rd]
    check(got == want, 'idle engine: %s, expected %s' % (got, want))
    m.engine.stuck = True
    got = eng(m.run_pe32(exe, 'VGAREGSW.EXE /e busy'))
    want = ['ENGINE: GP_STAT=FAFF SUBSYS_STAT=0470 SR09=80',
            'BEE8RD: not read, the engine busy (GP_STAT=FAFF after 1000 reads)']
    check(got == want, 'busy engine: %s, expected %s' % (got, want))
    check(m.engine.bee8.get(0xF) is None or m.engine.bee8[0xF] == 0xB, 'busy engine: READ_SEL written')
    m.engine.stuck = False
    m.r['crtc'][0x40] &= 0xFE
    m.engine.bee8.pop(0xF, None)
    got = eng(m.run_pe32(exe, 'VGAREGSW.EXE /W 1 /E closed'))
    want = ['ENGINE: closed (CR40 bit 0 = 0), not read'] * 2
    check(got == want, 'closed engine (/W 1 /E, two snapshots): %s, expected %s' % (got, want))
    check(0xF not in m.engine.bee8, 'closed engine: READ_SEL written')
    check(eng(m.run_pe32(exe, 'VGAREGSW.EXE plain')) == [], 'without /E: an ENGINE line')
    return 'idle: 11 BEE8h reads; busy: GP_STAT only; closed: not read'


def t_vgaregs_streams(c: Ctx) -> str:
    """VGAREGS /M reads the Trio64V+ Streams Processor registers of table A-6 (issue #314) through the
    new MMIO (V+ 15.3.2, table 15-2: BAR0 + 01000000h + offset) by INT 15h AH=87h copies (vgaemu
    _streams_move), in VESA mode 101h, and prints an MMSRC line with the address, then four lines
    MM8180/MM81A0/MM81C0/MM81E0 of eight dwords after PCI00, "--------" for the dwords between the
    registers, which are not read. The expected values are those the model holds (a pattern unlike any
    register's reset value). After it: mode 03h, CR53 bits 4-3 and CR58 bit 4 = 0 (mode 03h's own
    values), the locks and the indexes as found. Without /M, or on a chip without the Streams
    Processor, no MMSRC or MM81xx line and no copy. When nothing answers at the new MMIO (every
    register reads FFFFFFFFh, issue #316): the MMSRC line ends in ', no answer (MM81EC FFFFFFFFh)' and
    every MM81xx dword prints '--------'."""
    com = c.tool('VGAREGS.COM')
    m = c.machine()
    vplus = Machine.chip == 'vplus'
    want = {o: 0x1000_0000 * (o >> 2 & 7) + 0x0101_0101 * (o >> 2 & 0x1F) + o for o in range(0x8180, 0x8200, 4)}
    if vplus:
        m.attach_streams(want)
    plain = m.run_com(com, 'no streams')
    check(plain.exit == ('exit', 0) and b'\r\nMM' not in plain.files['VGAREGS.TXT'] and b'MM8180' not in bytes(plain.stdout),
          'VGAREGS without /M: exit %s, MM lines or the reading line' % (plain.exit,))
    before = (m.r['si'], m.r['gi'], m.r['ci'], m.r['crtc'].get(0x38), m.r['crtc'].get(0x39))
    r = m.run_com(com, '/M streams')
    check(r.exit == ('exit', 0), 'VGAREGS /M ended with %s' % (r.exit,))
    lines = r.files['VGAREGS.TXT'].decode('latin1').split('\r\n')
    open(os.path.join(c.logs, 'VGAREGS-STREAMS.TXT'), 'wb').write(r.files['VGAREGS.TXT'])
    after = (m.r['si'], m.r['gi'], m.r['ci'], m.r['crtc'].get(0x38), m.r['crtc'].get(0x39))
    check(before == after, 'indexes or locks changed: %s -> %s' % (before, after))
    check(lines[0].endswith('[streams] DOS'), 'label with /M: %r' % lines[0])
    mm = [l for l in lines if l.startswith('MM')]
    if not vplus:
        check(not mm, 'MM lines on the %s: %s' % (Machine.chip, mm[:1]))
        return 'no MM line on the %s' % CHIPS[Machine.chip]['name']
    def cell(o: int) -> str:
        return '%08X' % want[o] if o in STREAMS_REGS else '--------'
    exp = ['MM81%02X: ' % (0x80 + 0x20 * k) + ' '.join(cell(0x8180 + 0x20 * k + 4 * i) for i in range(8))
           for k in range(4)]
    pci = next(i for i, l in enumerate(lines) if l.startswith('PCI00:'))
    src = 'MMSRC: new MMIO %08X by INT 15h AH=87h' % ((int(lines[pci].split()[5], 16) & 0xFFFFFFF0) + 0x01008180)
    check(lines[pci + 1] == src and lines[pci + 2:pci + 6] == exp and lines[pci + 6] == '',
          'MMSRC and MM81xx lines after PCI00:\n%s\nexpected\n%s' % ('\n'.join(lines[pci + 1:pci + 7]),
                                                                    '\n'.join([src] + exp)))
    check(m.streams == want, 'VGAREGS wrote a Streams Processor register')
    check(m.streams_undef == 0, 'VGAREGS read %d times between the registers of table A-6' % m.streams_undef)
    check(b'reading MM8180-MM81FC' in bytes(r.stdout), 'VGAREGS /M printed no "reading MM8180-MM81FC" line')
    check(m.r['crtc'].get(0x53, 0) & 0x18 == 0 and m.r['crtc'].get(0x58, 0) & 0x10 == 0 and m.mem(0x449, 1) == b'\x03',
          'after /M: CR53 %02Xh, CR58 %02Xh (MMIO or linear addressing left on), mode %s' % (
              m.r['crtc'].get(0x53, 0), m.r['crtc'].get(0x58, 0), m.mem(0x449, 1).hex()))
    # nothing answers at the new MMIO (#316): every copy works, every register reads FFFFFFFFh
    m = c.machine()
    m.attach_streams({o: 0xFFFF_FFFF for o in range(0x8180, 0x8200, 4)})
    r = m.run_com(com, '/M')
    lines = r.files['VGAREGS.TXT'].decode('latin1').split('\r\n')
    pci = next(i for i, l in enumerate(lines) if l.startswith('PCI00:'))
    exp = [src + ', no answer (MM81EC FFFFFFFFh)'] + ['MM81%02X: ' % (0x80 + 0x20 * k) + ' '.join(['--------'] * 8)
                                                   for k in range(4)]
    check(r.exit == ('exit', 0) and lines[pci + 1:pci + 6] == exp,
          'VGAREGS /M with no answer: exit %s, lines after PCI00:\n%s\nexpected\n%s' % (
              r.exit, '\n'.join(lines[pci + 1:pci + 6]), '\n'.join(exp)))
    return 'MMSRC and 4 MM81xx lines as the model holds them, mode 03h after; no answer: no values'


def t_streams_kept(c: Ctx) -> str:
    """(emulator only) The Trio64V+ Streams Processor registers MM8180-MM81FC after POST and after the
    mode sets of DOS and of a display driver (issue #314). POST-49 and MODE-153 have POST and a mode set
    leave MM81EC unwritten; for the others no rule yet (Q-2026-12-06-1), and our ROM writes none
    (bios.md). The model holds a pattern unlike any power-on value from before POST (attach_streams,
    which also sees writes through the Trio64-type window); after POST and after AH=00h 03h, 12h, 13h,
    4F02h 101h, 8111h, 8114h and AH=00h 03h again every register holds it, no byte went through the
    window, and CR53 = 00h (POST-50 (a), MODE-152: the MMIO window and the new MMIO off)."""
    if not CHIPS[Machine.chip]['mmff20']:
        raise Skip('no Streams Processor on the %s model' % CHIPS[Machine.chip]['name'])
    want = {o: 0x1000_0000 * (o >> 2 & 7) + 0x0101_0101 * (o >> 2 & 0x1F) + o for o in range(0x8180, 0x8200, 4)}
    m = Machine(c.rom)
    st = m.attach_streams(want)
    m.post()
    steps = [('POST', 0, 0)] + [('AH=00h %02Xh' % a, a, 0) for a in (3, 0x12, 0x13)] + [
        ('4F02h %04Xh' % b, 0x4F02, b) for b in (0x101, 0x8111, 0x8114)] + [('AH=00h 03h again', 3, 0)]
    for name, ax, bx in steps:
        if ax:
            r = m.int10(ax, bx)
            check(ax != 0x4F02 or r['ax'] & 0xFFFF == 0x004F, '%s returned AX = %04Xh' % (name, r['ax'] & 0xFFFF))
        diff = ['MM%04X=%08X(%08X)' % (o, st[o], v) for o, v in want.items() if st[o] != v]
        check(not diff, 'after %s the Streams Processor registers changed: %s' % (name, ' '.join(diff[:4])))
        check(m.streams_win_writes == 0, 'after %s %d bytes written through the Trio64-type window at 8180h-81FFh'
              % (name, m.streams_win_writes))
        check(m.r['crtc'].get(0x53, 0) == 0, 'after %s CR53 = %02Xh' % (name, m.r['crtc'].get(0x53, 0)))
    return 'MM8180-MM81FC as found after POST and %d mode sets, none written, CR53 = 00h' % (len(steps) - 1)


def t_s3tests_streams_drift(c: Ctx) -> str:
    """S3TESTS group 765 when a Streams Processor register changes between its reads with no write (issue
    #325), on the Trio64V+ model from STREAMS_STB_POWER_ON (vgaemu streams_on_copy changes it after a
    whole read). As on the STB (765_016): MM81C0 bit 4, without a power-on value (V+ 21), 0 in the first
    read, 1 in the next five and 0 in the last: every line PASS and the INFO line 'Streams without a
    power-on value' gives 5 of 6 reads changed, first after mode 03h, MM81C0=003FD050(003FD040). The
    same with MM8180 bit 24 (power-on value 0): the five mode lines between WARN 02 with
    MM8180=01000000(00000000), the last PASS, and the INFO line 0 of 6."""
    if Machine.chip != 'vplus':
        raise Skip('no Streams Processor lines on the %s model (group 765)' % CHIPS[Machine.chip]['name'])
    com = c.tool('S3TESTS.COM')

    def run(reg: int, bit: int) -> list[str]:
        m = c.machine()
        st = m.attach_streams(STREAMS_STB_POWER_ON)
        st[reg] &= ~bit
        reads = [0]

        def on_copy(off: int) -> None:          # MM81FC is the last register of a read (mmstab)
            if off == 0x81FC:
                reads[0] += 1
                st[reg] = st[reg] | bit if 1 <= reads[0] <= 5 else st[reg] & ~bit
        m.streams_on_copy = on_copy
        r = m.run_com(com, '/S /G 765', max_insn=6_000_000_000)
        c.save('S3TESTS-DRIFT-%04X' % reg, r)
        check(r.exit is not None and r.exit[0] == 'exit', 'S3TESTS did not end: %s' % (r.exit,))
        check(reads[0] == 7, 'S3TESTS read the Streams registers %d times, not 7' % reads[0])
        return [l for _, l in tagged(r.stdout.decode('latin1'), 'S3TESTS') if l.startswith('Streams ')]
    sp = run(0x81C0, 0x10)
    check(len(sp) == 8 and all(l.endswith('  PASS') for l in sp[:7]),
          'MM81C0 drifting: Streams lines not all PASS: %s' % [l for l in sp[:7] if not l.endswith('  PASS')])
    check(re.match(STREAMS_UNDEF_RE % (5, 6) + r', first after mode 03h: MM81C0=003FD050\(003FD040\)  INFO$', sp[7])
          is not None, 'MM81C0 drifting: the INFO line: %r' % sp[7])
    sp = run(0x8180, 0x0100_0000)
    want = ['WARN 02'] * 5 + ['PASS']
    got = [l.rsplit('  ', 1)[1] for l in sp[1:7]]
    check(len(sp) == 8 and sp[0].endswith('  PASS') and got == want
          and all('MM8180=01000000(00000000) 1 changed' in l for l in sp[1:6]),
          'MM8180 changed: the mode lines: %s' % sp[1:7])
    check(re.match(STREAMS_UNDEF_RE % (0, 6) + r'  INFO$', sp[7]) is not None, 'MM8180 changed: the INFO line: %r' % sp[7])
    return 'MM81C0 bit 4 drifting: PASS and INFO 5 of 6; MM8180 bit 24: WARN 02 on 5 mode lines'


def t_s3tests_streams_none(c: Ctx) -> str:
    """S3TESTS group 765 when nothing answers at the new MMIO (issue #316): every copy works and every
    Streams Processor register reads FFFFFFFFh, as on the STB after "Restart in MS-DOS mode" from
    Windows 98. MM81EC = FFFFFFFFh has the reserved FIFO allocation 11111b (V+ 21-13), so it is no
    register value: the first line is INFO 'no answer at the new MMIO (MM81EC FFFFFFFFh)', not a
    WARN or FAIL against the power-on value, and the mode lines are one SKIP line."""
    if Machine.chip != 'vplus':
        raise Skip('no Streams Processor lines on the %s model (group 765)' % CHIPS[Machine.chip]['name'])
    m = c.machine()
    m.attach_streams({o: 0xFFFF_FFFF for o in range(0x8180, 0x8200, 4)})
    r = m.run_com(c.tool('S3TESTS.COM'), '/S /G 765', max_insn=6_000_000_000)
    c.save('S3TESTS-NONE', r)
    check(r.exit is not None and r.exit[0] == 'exit', 'S3TESTS did not end: %s' % (r.exit,))
    out = r.stdout.decode('latin1')
    sp = [l for _, l in tagged(out, 'S3TESTS') if l.startswith('Streams ')]
    check(len(sp) == 1 and re.match(r'Streams as found, in 101h +no answer at the new MMIO \(MM81EC FFFFFFFFh\)  INFO$',
                                    sp[0]) is not None, 'the Streams lines with no answer: %s' % sp)
    check(re.search(r'Streams after the mode sets +SKIP: no first read', out) is not None, 'no SKIP line for the mode lines')
    return 'INFO no answer, the mode lines one SKIP line'


def t_vgaregs(c: Ctx) -> str:
    """VGAREGS (DOS) and VGAREGSW (Win32, run on the same register model) write the same snapshot of SR, CR,
    GR and PCI, leave indexes and locks as found, and VGAREGSW /W logs register changes."""
    com, exe = c.tool('VGAREGS.COM'), c.tool('VGAREGSW.EXE')
    m = c.machine()
    m.int10(0x4F02, bx=0x0101)
    # SR8 by its key bits 3-0 only: bits 7-4 are reserved and read 40h on the 86C764X model
    # (T64-REG-1, #237), so a read-modify-write of SR8 latches them; the lock is the key
    key8 = lambda mm: mm.r['seq'].get(8, 0) & 0x0F
    before = (m.r['si'], m.r['gi'], m.r['ci'], m.r['crtc'].get(0x38), m.r['crtc'].get(0x39), key8(m))
    r = m.run_com(com, 'test label')
    check(r.exit == ('exit', 0), 'VGAREGS ended with %s' % (r.exit,))
    dos = r.files['VGAREGS.TXT'].decode('latin1').split('\r\n')
    r32 = m.run_pe32(exe, 'VGAREGSW.EXE test label')
    check(r32.exit == ('exit', 0), 'VGAREGSW ended with %s' % (r32.exit,))
    win = r32.files['VGAREGS.TXT'].decode('latin1').split('\r\n')
    check('VGAREGS.TXT' in r.synced and 'VGAREGS.TXT' in r32.synced, 'VGAREGS.TXT closed without a commit: '
          'DOS (AH=68h or AH=0Dh) %s, Win32 (FlushFileBuffers) %s' % ('VGAREGS.TXT' in r.synced, 'VGAREGS.TXT' in r32.synced))
    after = (m.r['si'], m.r['gi'], m.r['ci'], m.r['crtc'].get(0x38), m.r['crtc'].get(0x39), key8(m))
    check(before == after, 'indexes or locks changed: %s -> %s' % (before, after))
    check(dos[0].startswith('VGAREGS ') and dos[0].endswith('[test label] DOS') and win[0].endswith('[test label] Win32'),
          'header lines: %r %r' % (dos[0], win[0]))
    def rows(ls: list[str]) -> list[str]:                       # SR17 (the clock synthesizer test counter) runs: not compared
        out = [l for l in ls if l[:2] in ('SR', 'CR', 'GR') or l.startswith('PCI00:')]
        return [l[:6 + 3 * 7] + 'xx' + l[6 + 3 * 7 + 2:] if l.startswith('SR10:') else l for l in out]
    check(rows(dos) == rows(win) and len(rows(dos)) == 2 + 16 + 1 + 1, 'DOS and Win32 snapshots differ:\n%s\n%s'
          % ('\n'.join(rows(dos)), '\n'.join(rows(win))))
    sr, cr = dict(m.r['seq']), dict(m.r['crtc'])   # the values the model holds (the BIOS set them)
    want = ['SR10: %02X %02X' % (sr.get(0x10, 0), sr.get(0x11, 0)),
            'CR50: ' + ' '.join('%02X' % cr.get(0x50 + i, 0) for i in range(11))]
    check(all(w in '\n'.join(dos) for w in want), 'snapshot values (SR10/11, CR50-5A in 101h) not as the '
          'registers hold them: %s' % want)
    for snap in (dos, win):                     # CRC5, CRCA, CRCB: CR45, CR4A, CR4B on a Trio64 (#74)
        crc0 = [l for l in snap if l.startswith('CRC0:')][0].split()[1:]
        check([crc0[i] for i in (5, 10, 11)] == ['--'] * 3, 'CRC5, CRCA, CRCB read: %s' % crc0)

    def hook(ms: int) -> None:
        if ms == 300:
            m.r['seq'][0x10], m.r['seq'][0x11] = 0x41, 0x28
        if ms == 500:
            m.r['crtc'][0x54], m.r['crtc'][0x47] = 0x10, 0x05
    rw = m.run_pe32(exe, '"C:\\TOOLS\\VGAREGSW.EXE" /W 1 watch', sleep_hook=hook)
    text = rw.files['VGAREGS.TXT'].decode('latin1')
    ch = text[text.index('WATCH'):text.index('END OF WATCH')].split('\r\n')[1:-1]
    exp = ['+300 SR10 %02X->41' % sr.get(0x10, 0), '+300 SR11 %02X->28' % sr.get(0x11, 0),
           '+500 CR54 %02X->10' % cr.get(0x54, 0)]
    if Machine.chip in ('trio64', 'trio32'):    # CR80-CRFF mirror CR00-CR7F there: CRD4 is CR54; CRC7 (CR47,
        exp += ['+500 CRD4 %02X->10' % cr.get(0x54, 0)]  # the cursor) is ignored like CR47 (#74)
    exp = [e for e in exp if e[10:12] != e[14:16]]  # a register that already held the value: no line
    check(ch == exp, 'watch lines: %s, expected %s' % (ch, exp))
    rh = m.run_pe32(exe, 'VGAREGSW /?')
    check(b'/W n' in rh.stdout, 'VGAREGSW /? shows no parameter list')
    open(os.path.join(c.logs, 'VGAREGS.TXT'), 'wb').write(r.files['VGAREGS.TXT'] + r32.files['VGAREGS.TXT'] + rw.files['VGAREGS.TXT'])
    return 'DOS and Win32 snapshots equal, watch logs 3 changes'


# ---------------------------------------------------------------- emulator-only suites
# These change the equipment word, switch between the monochrome and the colour adapter addressing
# and feed the BIOS invalid input: harmless on the model, not something to do to the test machine.
# Expected values from the IBM PC AT and PS/2 BIOS interface (INT 10h) and the VBE 2.0 specification.

def vesa_listed(m: Machine, limit: int) -> list[int]:
    """The 4F00h mode list, its first `limit` entries (up to the FFFFh end), in list order and with
    repeats; uses 3000:0000-01FF."""
    m.mu.mem_write(0x30000, b'VBE2' + bytes(508))
    m.int10(0x4F00, es=0x3000, di=0)
    loff, lseg = struct.unpack('<HH', m.mem(0x3000E, 4))
    out = []
    for k in range(limit):
        v = word(m, lseg * 16 + loff + 2 * k)
        if v == 0xFFFF:
            break
        out.append(v)
    return out


def vbe_fixture(m: Machine, fn: Callable[[Machine, dict[str, int]], dict[str, int] | None]) -> None:
    """A test fixture on the INT 10h entry of machine m (after POST): fn(m, regs) sees each call
    (regs: 'ax', 'bx', 'cx', 'es', 'di') and returns None to let the BIOS run it, or a dict of
    registers ('ax' ...) to return at once with those set, as if the BIOS had done so."""
    seg, off = m.post_entry
    entry = seg * 16 + off
    def hit(uc: Any, addr: int, size: int, ud: Any) -> None:
        g = lambda n: uc.reg_read(n)
        regs = {'ax': g(UC_X86_REG_AX), 'bx': g(UC_X86_REG_BX), 'cx': g(UC_X86_REG_CX),
                'es': g(UC_X86_REG_ES), 'di': g(UC_X86_REG_DI)}
        ret = fn(m, regs)
        if ret is None:
            return
        for k, v in ret.items():
            uc.reg_write({'ax': UC_X86_REG_AX, 'bx': UC_X86_REG_BX}[k], v)
        ss, sp = g(UC_X86_REG_SS), g(UC_X86_REG_SP)
        ip, cs, fl = struct.unpack('<HHH', uc.mem_read(ss * 16 + sp, 6))
        uc.reg_write(UC_X86_REG_SP, (sp + 6) & 0xFFFF)
        uc.reg_write(UC_X86_REG_EFLAGS, (g(UC_X86_REG_EFLAGS) & ~0xFFFF) | fl)
        uc.reg_write(UC_X86_REG_CS, cs)
        uc.reg_write(UC_X86_REG_IP, ip)
    m.mu.hook_add(UC_HOOK_CODE, hit, None, entry, entry)
    m.mu.ctl_remove_cache(entry, entry + 1)


def vesa_supported(m: Machine) -> list[int]:
    """The modes of the 4F00h list that 4F01h marks as supported; uses 3000:0000-05FF."""
    m.mu.mem_write(0x30000, b'VBE2' + bytes(508))
    m.int10(0x4F00, es=0x3000, di=0)
    loff, lseg = struct.unpack('<HH', m.mem(0x3000E, 4))
    out = []
    for k in range(120):
        v = word(m, lseg * 16 + loff + 2 * k)
        if v == 0xFFFF:
            break
        r = m.int10(0x4F01, cx=v, es=0x3000, di=0x400)
        if r['ax'] == 0x004F and m.mem(0x30400, 1)[0] & 1:
            out.append(v)
    return out


def vesa_fit(m: Machine, mode: int) -> tuple[bool, int | None, str]:
    """Why a VESA mode does or does not fit: 'WxHxBPP needs N KB (bytes per line x lines[ x 4 planes]),
    the BIOS reports M KB' from 4F01h and 4F00h's TotalMemory; uses 3000:0000-05FF. Also returns whether it
    fits and 4F01h's attributes (None when 4F01h does not know the mode)."""
    m.mu.mem_write(0x30000, b'VBE2' + bytes(508))
    m.int10(0x4F00, es=0x3000, di=0)
    mem = word(m, 0x30012) * 0x10000
    r = m.int10(0x4F01, cx=mode, es=0x3000, di=0x400)
    if r['ax'] != 0x004F:
        return False, None, '4F01h does not know %03Xh (AX=%04Xh)' % (mode, r['ax'])
    mi = m.mem(0x30400, 0x20)
    planes = 4 if mi[0x1B] == 3 else 1
    bpl, x, y, bpp = word(m, 0x30410), word(m, 0x30412), word(m, 0x30414), mi[0x19]
    need = bpl * y * planes
    return need <= mem, mi[0], '%03Xh, %dx%dx%d, needs %d KB (%d bytes x %d lines%s), the BIOS reports %d KB' % (
        mode, x, y, bpp, -(-need // 1024), bpl, y, ' x 4 planes' if planes == 4 else '', mem // 1024)


def refusal(m: Machine, mode: int, ax: int) -> str:
    """One line saying why 4F02h refused a VESA mode, for the test output: the return code, then the
    memory arithmetic (vesa_fit), then whether 4F01h marks the mode as not supported."""
    fit, attr, why = vesa_fit(m, mode)
    if attr is None:
        return '4F02h refused %03Xh with AX=%04Xh: %s' % (mode, ax, why)
    cause = 'too large for the memory' if not fit else 'not for lack of memory'
    mark = '4F01h marks it not supported' if not attr & 1 else '4F01h marks it supported'
    return '4F02h refused %s with AX=%04Xh: %s; %s (attributes %02Xh)' % (why, ax, cause, mark, attr)


def vbe_version(m: Machine) -> int:
    """The VBE version 4F00h reports (0 when it fails); uses 3000:0000-01FF."""
    m.mu.mem_write(0x30000, b'VBE2' + bytes(508))
    r = m.int10(0x4F00, es=0x3000, di=0)
    return word(m, 0x30004) if r['ax'] == 0x004F else 0


def int10x(m: Machine, ax: int, bx: int = 0, cx: int = 0, dx: int = 0, si: int = 0, di: int = 0, bp: int = 0, es: int = 0,
           std: bool = False, cli: bool = False) -> dict[str, int]:
    """INT 10h like Machine.int10, optionally with DF set or IF clear by the caller; returns all 16-bit
    registers."""
    mu = m.mu
    mu.mem_write(0x7D00, (b'\xFD' if std else b'\xFC') + b'\xCD\x10\xF4')
    for reg, v in ((UC_X86_REG_AX, ax), (UC_X86_REG_BX, bx), (UC_X86_REG_CX, cx), (UC_X86_REG_DX, dx),
                   (UC_X86_REG_SI, si), (UC_X86_REG_DI, di), (UC_X86_REG_BP, bp)):
        mu.reg_write(reg, v)
    for reg, v in ((UC_X86_REG_CS, 0), (UC_X86_REG_SS, 0), (UC_X86_REG_SP, 0x7000), (UC_X86_REG_DS, 0),
                   (UC_X86_REG_ES, es), (UC_X86_REG_EFLAGS, 0x002 if cli else 0x202)):
        mu.reg_write(reg, v)
    mu.emu_start(0x7D00, 0x7D03, count=Machine.call_limit)
    if mu.reg_read(UC_X86_REG_IP) != 0x7D03:
        raise AssertionError(budget_msg('INT 10h AX=%04X' % ax, Machine.call_limit, '--call-limit',
                                        '%04X:%04X' % (mu.reg_read(UC_X86_REG_CS), mu.reg_read(UC_X86_REG_IP))))
    return {k: mu.reg_read(r) for k, r in (('ax', UC_X86_REG_AX), ('bx', UC_X86_REG_BX), ('cx', UC_X86_REG_CX),
                                            ('dx', UC_X86_REG_DX), ('si', UC_X86_REG_SI), ('di', UC_X86_REG_DI),
                                            ('bp', UC_X86_REG_BP), ('es', UC_X86_REG_ES))}


def word(m: Machine, a: int) -> int:
    return struct.unpack('<H', m.mem(a, 2))[0]


def vga_state(m: Machine) -> tuple[Any, ...]:
    """Standard VGA registers, BIOS data area, video memory and DAC (to see that nothing changed)."""
    r = m.r
    return (r['misc'], tuple(r['seq'].get(i, 0) for i in range(5)), tuple(r['crtc'].get(i, 0) for i in range(0x19)),
            tuple(r['gc'].get(i, 0) for i in range(9)), tuple(r['atc'].get(i, 0) for i in range(0x15)),
            m.mem(0x400, 0x100), m.mem(0xA0000, 0x20000), tuple(bytes(p) for p in m.planes), tuple(map(tuple, m.dac)))


def text_pattern(r: int, c: int) -> int:
    return ((7 * c + 13 * r) & 0xFF) | ((((5 * c + 11 * r) & 0x7F) | 0) << 8)


def _mono_dcc(m: Machine, chk: Callable[[str, object, str], None]) -> list[tuple[int, int]]:
    """Part 5 of t_mono, the display combination code; returns the DCC table's (active, alternate) pairs."""
    # each pair of the BIOS's DCC table (save pointer table, secondary table, DCC table; 4-byte header,
    # then 2 bytes an entry: the alternate, then the active display) set with AX=1A01h reads back with
    # AX=1A00h as the same pair, and BDA 48Ah holds the index of that table entry (B1A01-1). The table
    # is IBM's 16 entries in IBM's order (TAB-22), and POST leaves 48Ah at 0Bh, the VGA with a colour
    # display (BDA-18): a game reads the byte itself and stops below 07h (issue #176)
    chk('dcc_post', m.mem(0x48A, 1)[0] == 0x0B, 'BDA 48Ah after POST %02X (expected 0Bh)' % m.mem(0x48A, 1)[0])
    sp = struct.unpack('<HH', m.mem(0x4A8, 4))
    sec = struct.unpack('<HH', m.mem(sp[1] * 16 + sp[0] + 16, 4))
    pairs = []
    head = b''
    if sec != (0, 0):
        dcc = struct.unpack('<HH', m.mem(sec[1] * 16 + sec[0] + 2, 4))
        t = m.mem(dcc[1] * 16 + dcc[0], 4 + 2 * 16)
        head = bytes(t[:4])
        pairs = [(t[5 + 2 * k], t[4 + 2 * k]) for k in range(min(t[0], 16))]    # (active, alternate)
    ibm = [(0, 0), (1, 0), (2, 0), (1, 2), (4, 0), (1, 4), (5, 0), (5, 2), (6, 0), (6, 1), (6, 5), (8, 0),
           (8, 1), (7, 0), (7, 2), (6, 2)]
    chk('dcc', head == b'\x10\x01\x08\x00' and pairs == ibm, 'DCC table header %s, pairs %s (expected IBM\'s 16)'
        % (head.hex(), pairs))
    for k, (a, b) in enumerate(pairs):
        r1 = m.int10(0x1A01, bx=(b << 8) | a)
        r2 = m.int10(0x1A00)
        chk('dcc', r1['ax'] & 0xFF == 0x1A and r2['bx'] == (b << 8) | a and m.mem(0x48A, 1)[0] == k,
            'AX=1A01h BX=%04X: read back %04X, index %d (expected %d)' % ((b << 8) | a, r2['bx'], m.mem(0x48A, 1)[0], k))
    m.int10(0x1A01, bx=0x0008)
    # a pair no entry holds (active CGA, alternate MDA, 0102h; the table has only the other order)
    # returns AL = 1Ah and records nothing (B1A01-1)
    idx = m.mem(0x48A, 1)[0]
    r1 = m.int10(0x1A01, bx=0x0102)
    chk('dcc_unknown', r1['ax'] == 0x1A1A and m.mem(0x48A, 1)[0] == idx and m.int10(0x1A00)['bx'] == 0x0008,
        'AX=1A01h BX=0102h: AX %04X, index %d (was %d)' % (r1['ax'], m.mem(0x48A, 1)[0], idx))
    # the pair is matched in its order only: BX = 0108h (VGA colour, MDA alternate) is entry 0Ch, the
    # same displays the other way round, BX = 0801h, are in no entry and leave 0108h (B1A01-1's example)
    m.int10(0x1A01, bx=0x0108)
    r1 = m.int10(0x1A01, bx=0x0801)
    r2 = m.int10(0x1A00)
    chk('dcc_order', r1['ax'] == 0x1A1A and m.mem(0x48A, 1)[0] == 0x0C and r2['bx'] == 0x0108,
        'AX=1A01h BX=0801h after 0108h: AX %04X, index %d (expected 12), AX=1A00h BX %04X (expected 0108h)'
        % (r1['ax'], m.mem(0x48A, 1)[0], r2['bx']))
    m.int10(0x1A01, bx=0x0008)
    return pairs


def t_mono(c: Ctx) -> str:
    """Monochrome addressing (mode 07h at B000, CRTC at 3B4h, mode 0Fh) and the equipment word, one
    check per part (mono.07h_text, mono.0fh_pixels, mono.sequence.0fh, ...)."""
    m = c.machine()
    chk, report = c.checks('mono')

    def setequip(bits: int) -> None:
        m.mu.mem_write(0x410, struct.pack('<H', (word(m, 0x410) & ~0x30) | bits))
    # 1. mode 07h from colour, mode 03h back: CRTC port, MISC bit 0, equipment bits 4-5 (IBM VGA BIOS:
    #    30h for the monochrome modes, 20h for 80-column colour), geometry
    for eq in (0x20, 0x30):
        setequip(eq)
        m.int10(0x07)
        chk('07h_from_colour', word(m, 0x463) == 0x3B4 and m.r['misc'] & 1 == 0, 'mode 07h (equipment %02X): CRTC %04X MISC %02X'
            % (eq, word(m, 0x463), m.r['misc']))
        chk('07h_from_colour', word(m, 0x410) & 0x30 == 0x30, 'mode 07h: equipment video bits %02X, expected 30h' % (word(m, 0x410) & 0x30))
        chk('07h_from_colour', (m.mem(0x449, 1)[0], m.mem(0x44A, 1)[0], m.mem(0x484, 1)[0], m.mem(0x485, 1)[0]) == (7, 80, 24, 16),
            'mode 07h: BDA mode/columns/rows/height %s' % m.mem(0x449, 1).hex())
        m.int10(0x03)
        chk('07h_from_colour', word(m, 0x463) == 0x3D4 and m.r['misc'] & 1 == 1 and word(m, 0x410) & 0x30 == 0x20,
            'mode 03h after 07h: CRTC %04X MISC %02X equipment %02X' % (word(m, 0x463), m.r['misc'], word(m, 0x410) & 0x30))
    # 1b. the grey an MDA attribute shows as in mode 07h: attribute colour -> palette register -> DAC
    #    entry. Ferraro Table 6.3: 07h normal, 0Fh intense, 00h black, 70h reverse (background 7);
    #    normal = 2Ah, the light grey of attribute 07h in mode 03h, intense = 3Fh (modepal.inc
    #    dac_mono). CT770R CT 7 showed normal text at 0Eh, intense at 1Ch with VGATEST's DAC.MON.
    m.int10(0x07)
    grey = lambda colour: m.dac[m.r['atc'].get(colour, 0)][1]
    shown = {a: grey(a) for a in (0x00, 0x07, 0x0F)}
    chk('07h_brightness', shown == {0x00: 0, 0x07: 0x2A, 0x0F: 0x3F}, 'mode 07h attribute colours 00h/07h/0Fh show as'
        ' grey %02X/%02X/%02X, expected 00/2A/3F' % (shown[0], shown[7], shown[0x0F]))
    # 2. text in mode 07h: B000, cursor in the 3B4h CRTC
    m.int10(0x07)
    m.mu.mem_write(0xB0000, b''.join(struct.pack('<H', text_pattern(r, k)) for r in range(25) for k in range(80)))
    m.int10(0x0200, bx=0, dx=0x0102)
    m.int10(0x0951, bx=0x0070, cx=3)
    chk('07h_text', m.mem(0xB0000 + (80 + 2) * 2, 6) == b'\x51\x70' * 3, 'mode 07h AH=09h: B000 cells %s' % m.mem(0xB0000 + 164, 6).hex())
    cr = m.r['crtc']
    chk('07h_text', (cr.get(0x0E, 0) << 8 | cr.get(0x0F, 0)) == 80 + 2, 'mode 07h cursor in CR0E/CR0F (3B4h): %04X'
        % (cr.get(0x0E, 0) << 8 | cr.get(0x0F, 0)))
    r = m.int10(0x0800, bx=0)
    chk('07h_text', r['ax'] == 0x7051, 'mode 07h AH=08h: %04X' % r['ax'])
    m.int10(0x0E5A, bx=0)
    chk('07h_text', m.mem(0xB0000 + (80 + 2) * 2, 2) == b'\x5A\x70', 'mode 07h AH=0Eh did not write at the cursor')
    # scroll up 2 in a window, down 1 full screen: every cell against the pattern
    m.mu.mem_write(0xB0000, b''.join(struct.pack('<H', text_pattern(r, k)) for r in range(25) for k in range(80)))
    m.int10(0x0602, bx=0x0700, cx=0x0305, dx=0x0A14)
    exp = [[text_pattern(r, k) for k in range(80)] for r in range(25)]
    for row in range(3, 11):
        for k in range(5, 21):
            exp[row][k] = text_pattern(row + 2, k) if row <= 8 else 0x0720
    m.int10(0x0701, bx=0x0F00, cx=0, dx=0x184F)
    exp = [[0x0F20] * 80] + exp[:24]
    got = struct.unpack('<2000H', m.mem(0xB0000, 4000))
    bad = [(r, k) for r in range(25) for k in range(80) if got[r * 80 + k] != exp[r][k]]
    chk('07h_scroll', not bad, 'mode 07h AH=06h/07h: %d cells differ, first %s' % (len(bad), bad[:3]))
    # 3. 350 lines: 14-line characters (IBM: AH=12h BL=30h AL=1 then the mode set)
    m.int10(0x1201, bx=0x30)
    m.int10(0x07)
    chk('07h_350', m.mem(0x485, 1)[0] == 14 and m.mem(0x484, 1)[0] == 24, 'mode 07h at 350 lines: height %d rows %d'
        % (m.mem(0x485, 1)[0], m.mem(0x484, 1)[0] + 1))
    m.int10(0x1202, bx=0x30)
    # 4. mode 0Fh (640x350 monochrome graphics, planes 0 and 2): pixel values 0, 1, 4, 5 read back,
    #    a character reads back, CRTC at 3B4h
    m.int10(0x0F)
    chk('0fh_crtc', word(m, 0x463) == 0x3B4 and word(m, 0x410) & 0x30 == 0x30, 'mode 0Fh: CRTC %04X equipment %02X'
        % (word(m, 0x463), word(m, 0x410) & 0x30))
    for k, v in enumerate((0, 1, 4, 5, 1, 0)):
        m.int10(0x0C00 | v, bx=0, cx=100 + k * 37, dx=50 + k * 41)
        r = m.int10(0x0D00, bx=0, cx=100 + k * 37, dx=50 + k * 41)
        chk('0fh_pixels', r['ax'] & 0xFF == v, 'mode 0Fh AH=0Ch/0Dh pixel %d: read %d' % (v, r['ax'] & 0xFF))
    m.int10(0x0200, bx=0, dx=0x0304)
    m.int10(0x0941, bx=0x0001, cx=1)
    r = m.int10(0x0800, bx=0)
    chk('0fh_chars', r['ax'] & 0xFF == 0x41, "mode 0Fh AH=09h/08h: read %02X, expected 'A'" % (r['ax'] & 0xFF))
    m.int10(0x0601, bx=0, cx=0, dx=0x184F)       # up one row: the 'A' is now in row 2
    m.int10(0x0200, bx=0, dx=0x0204)
    r = m.int10(0x0800, bx=0)
    chk('0fh_chars', r['ax'] & 0xFF == 0x41, "mode 0Fh AH=06h: 'A' not one row up (read %02X)" % (r['ax'] & 0xFF))
    # 5. display combination code
    pairs = _mono_dcc(m, chk)
    # 6. mono and colour modes in turn: every switch leaves the BIOS data and MISC consistent;
    #    0040:0087h bit 1 is 1 after 07h and 0Fh and 0 after any other mode (BDA-14, decision MONO-BIT)
    for mode in (0x07, 0x12, 0x0F, 0x03, 0x07, 0x07, 0x01, 0x0F, 0x13, 0x07):
        m.int10(mode)
        mono = mode in (0x07, 0x0F)
        chk('sequence.%02xh' % mode, m.mem(0x449, 1)[0] == mode and word(m, 0x463) == (0x3B4 if mono else 0x3D4) and
            (m.r['misc'] & 1) == (0 if mono else 1) and word(m, 0x410) & 0x30 == (0x30 if mono else 0x20) and
            m.mem(0x487, 1)[0] & 0x02 == (0x02 if mono else 0),
            'mode %02X in the sequence: BDA %02X, CRTC %04X, MISC %02X, equipment %02X, 0087h %02X'
            % (mode, m.mem(0x449, 1)[0], word(m, 0x463), m.r['misc'], word(m, 0x410) & 0x30, m.mem(0x487, 1)[0]))
    m.int10(0x4F02, bx=0x101)                   # a VESA mode after 07h: bit 1 = 0 too (4F02h sets through set_mode)
    chk('sequence.101h', m.mem(0x487, 1)[0] & 0x02 == 0, '4F02h 101h after mode 07h: 0087h %02X' % m.mem(0x487, 1)[0])
    m.int10(0x03)
    report()
    return 'mode 07h/0Fh, equipment word, %d DCC pairs' % len(pairs)


TABLE_9_6 = os.path.join(REPO, 'cleanroom-facts/s3/cleanroom/primary-extracts/'
                         'ferraro-table-9-6-control-register-initial-values.md')


def table_9_6() -> dict[str, dict[int, dict[int, int]]]:
    """Ferraro Table 9.6 from the cleared extract: {group: {mode: {index: value}}}, the groups
    general, sequence, crtc, graphics and attribute (the extract's ### headings)."""
    out: dict[str, dict[int, dict[int, int]]] = {}
    group: str | None = None
    modes: list[int] | None = None
    for line in open(TABLE_9_6):
        if line.startswith('### '):
            group = line[4:].split()[0].lower()
            out[group] = {}
        elif group and line.startswith('| '):
            cells = [s.strip() for s in line.strip().strip('|').split('|')]
            if cells[0] == 'Index':
                modes = [int(s, 16) for s in cells[1:]]
            elif cells[0] != '---':
                assert modes is not None                # the Index row comes first
                for mode, v in zip(modes, cells[1:]):
                    out[group].setdefault(mode, {})[int(cells[0], 16)] = int(v, 16)
    return out


def t_lines200(c: Ctx) -> str:
    """Modes 00h-03h at 200 lines (AH=12h BL=30h AL=00h, then AH=00h), one check per mode
    (lines200.<mode>h): the registers of Ferraro Table 9.6's 200-line columns (MISC, SR01-04,
    CR00-18 but CR0C-0F, which the mode set's page and cursor set, AR00-13, GR00-08); the BIOS data
    (columns, rows 25, character height 8 (MODE-3), page length as at 400 lines); the CGA palette in
    DAC entries 00h-3Fh (B00-11; the project's choice for 200 lines, modeset.inc load_palette); the
    8x8 font in plane 2 (B00-14), against Gil's VGA-ROM.F08 in build/fonts when it is there.
    lines200.font_recalc: AX=1112h and 1111h in mode 03h at 200 lines give 25 and 14 rows and the
    vertical display end rows x H x 2 - 1 (B1110-6, double scan). Then
    AL=02h (400 lines) gives mode 03h at 16 lines a character again, and 07h has no 200-line form
    (B12.30-4): it is set at 400 lines."""
    t96 = table_9_6()
    m = c.machine()
    f08 = os.path.join(REPO, 'build', 'fonts', 'VGA-ROM.F08')
    font = open(f08, 'rb').read() if os.path.isfile(f08) else None
    for mode in range(4):
        m.int10(0x1200, bx=0x30)
        m.int10(mode)
        err = []
        r = m.r
        if r['misc'] != t96['general'][mode][0]:
            err.append('MISC %02X (%02X)' % (r['misc'], t96['general'][mode][0]))
        for name, regs, group, idx in (('SR', r['seq'], 'sequence', range(1, 5)),
                                       ('CR', r['crtc'], 'crtc', [i for i in range(0x19) if not 0x0C <= i <= 0x0F]),
                                       ('AR', r['atc'], 'attribute', range(0x14)),
                                       ('GR', r['gc'], 'graphics', range(9))):
            for i in idx:
                if regs.get(i, 0) != t96[group][mode][i]:
                    err.append('%s%02X %02X (%02X)' % (name, i, regs.get(i, 0), t96[group][mode][i]))
        cols = 40 if mode < 2 else 80
        got = (m.mem(0x44A, 1)[0], m.mem(0x484, 1)[0], m.mem(0x485, 1)[0], word(m, 0x44C))
        if got != (cols, 24, 8, 0x800 if mode < 2 else 0x1000):
            err.append('BDA columns/rows-1/height/page %s' % (got,))
        d = m.dac_bytes()
        bad = [i for i in range(64) if tuple(d[3 * i:3 * i + 3]) != cga(i)]
        if bad:
            err.append('DAC %02X %s, not the CGA palette' % (bad[0], d[3 * bad[0]:3 * bad[0] + 3].hex()))
        if font:
            bad = [ch for ch in range(256) if bytes(m.vram[4 * (ch * 32 + k) + 2] for k in range(8)) != font[ch * 8:ch * 8 + 8]]
            if bad:
                err.append('plane 2 glyph %02X not the 8x8 font' % bad[0])
        c.sub('lines200.%02xh' % mode, 'FAIL' if err else 'PASS', '; '.join(err))
    # AH=11h text font loads at 200 lines (B1110-6): the vertical display end is rows x H x 2 - 1
    err = []
    for ax, h in ((0x1112, 8), (0x1111, 14)):
        m.int10(0x1200, bx=0x30)
        m.int10(0x03)
        m.int10(ax, bx=0)
        cr = m.r['crtc']
        rows = 200 // h
        end = cr.get(0x12, 0) | (cr.get(0x07, 0) & 0x02) << 7 | (cr.get(0x07, 0) & 0x40) << 3
        if (m.mem(0x485, 1)[0], m.mem(0x484, 1)[0], end) != (h, rows - 1, rows * h * 2 - 1):
            err.append('AX=%04Xh: height %d rows %d display end %d, expected %d %d %d' % (
                ax, m.mem(0x485, 1)[0], m.mem(0x484, 1)[0] + 1, end, h, rows, rows * h * 2 - 1))
    c.sub('lines200.font_recalc', 'FAIL' if err else 'PASS', '; '.join(err))
    m.int10(0x1200, bx=0x30)
    m.int10(0x07)
    back = '' if m.mem(0x485, 1)[0] == 16 else '07h after AL=00h: height %d, expected 16 (400 lines)' % m.mem(0x485, 1)[0]
    m.int10(0x1202, bx=0x30)
    m.int10(0x03)
    if m.mem(0x485, 1)[0] != 16 or m.r['crtc'].get(9, 0) & 0x1F != 0x0F:
        back += ' 03h after AL=02h: height %d CR09 %02X' % (m.mem(0x485, 1)[0], m.r['crtc'].get(9, 0))
    c.sub('lines200.back', 'FAIL' if back else 'PASS', back.strip())
    return 'modes 00h-03h at 200 lines%s' % ('' if font else ' (no build/fonts/VGA-ROM.F08: font not checked)')


def t_display_switch(c: Ctx) -> str:
    """AH=12h BL=35h display switch (VALIDATE's 'AH=12 BL=35 display switch' on the card). B12.35-1:
    AL=02h switches the active video off and saves its state in the 128-byte buffer at ES:DX, AL=03h
    switches it on again from there, AL = 12h when supported; B12.35-2: no more than 128 bytes written.
    B12.35-4: the decoders off and on around them, as BL=32h does (46E8h and 3C3h); the state is the AH=1Ch hardware and BIOS data
    blocks (so mode 13h set while switched off is undone by AL=03h, a valid choice); AL=01h (planar video
    on) and 80h have nothing to switch and return as they came, as AL=04h does (B12-1)."""
    m = c.machine()
    m.int10(0x03)
    m.int10(0x0200, bx=0, dx=0x0A05)
    before, bda = m.snapshot(), m.mem(0x449, 0x1E)
    m.mu.mem_write(0x30000, b'\x55' * 256)
    r = m.int10(0x1202, bx=0x35, es=0x3000, dx=0)
    check(r['ax'] & 0xFF == 0x12, 'AX=1202h BL=35h: AL=%02X, expected 12h (supported)' % (r['ax'] & 0xFF))
    check(m.mem(0x30000, 128) != b'\x55' * 128, 'AX=1202h BL=35h: nothing saved in the switch state buffer')
    check(m.mem(0x30080, 128) == b'\x55' * 128, 'AX=1202h BL=35h: wrote past the 128-byte buffer (B12.35-2)')
    m.int10(0x13)                                       # what the other video's program may leave
    r = m.int10(0x1203, bx=0x35, es=0x3000, dx=0)
    check(r['ax'] & 0xFF == 0x12, 'AX=1203h BL=35h: AL=%02X, expected 12h' % (r['ax'] & 0xFF))
    after = m.snapshot()
    diff = [k for k in range(len(before)) if before[k] != after[k] and k != 7 + 25 + 20]    # AR14: the DAC class
    check(not diff and m.mem(0x449, 0x1E) == bda, 'AX=1203h BL=35h: mode 03h state not back: registers %s, BDA %s'
          % (diff, m.mem(0x449, 0x1E).hex()))
    for al in (0x01, 0x04, 0x80):
        snap, buf = m.snapshot(), m.mem(0x30000, 256)
        r = m.int10(0x1200 | al, bx=0x35, es=0x3000, dx=0)
        check(r['ax'] & 0xFF == al and m.snapshot() == snap and m.mem(0x30000, 256) == buf,
              'AX=12%02Xh BL=35h: not a no-op (AL=%02X)' % (al, r['ax'] & 0xFF))
    m.int10(0x03)
    return 'AL=02h saves 128 bytes at most, AL=03h restores, AL=01h/04h/80h no-ops'


def video_state_misc_cx0(m: Machine, chk: Callable[[str, object, str], None], setup: Callable[[], None],
                         state: Callable[[], dict[str, Any]]) -> None:
    """t_video_state's cases of B1C-2 (MISC and the CRTC port of 07h back after a 03h set) and B1C-1
    (CX = 0000h saves, restores and writes nothing)."""
    # MISC (bit 0, the CRTC port, included) comes back with the hardware class (B1C-2)
    m.int10(0x07)
    misc7 = m.r['misc']
    m.int10(0x1C01, cx=1, es=0x3000, bx=0)
    m.int10(0x03)
    m.int10(0x1C02, cx=1, es=0x3000, bx=0)
    m.sync()
    chk('restore.misc', m.r['misc'] == misc7 and misc7 & 1 == 0,
        'save in 07h, 03h, restore: MISC %02X, 07h had %02X' % (m.r['misc'], misc7))
    # CX = 0000h: AL = 1Ch, nothing saved, restored or written (B1C-1)
    setup()
    st = state()
    m.mu.mem_write(0x30000, b'\xEE' * 0x400)
    r1 = m.int10(0x1C01, cx=0, es=0x3000, bx=0)
    m.int10(0x13)
    m13 = state()
    r2 = m.int10(0x1C02, cx=0, es=0x3000, bx=0)
    chk('cx0', r1['ax'] & 0xFF == 0x1C and r2['ax'] & 0xFF == 0x1C and state() == m13 and st != m13
        and m.mem(0x30000, 0x400) == b'\xEE' * 0x400,
        'CX=0000h: AL %02X/%02X, the buffer or the state changed' % (r1['ax'] & 0xFF, r2['ax'] & 0xFF))


def t_video_state(c: Ctx) -> str:
    """AH=1Ch save/restore video state (B1C-1 to B1C-8; state.inc), the cases VALIDATE's 'AH=1C' line
    does not reach: AX=1C00h sizes per class (46h, 32h, 304h bytes: 2, 1, 13 and 14 blocks for all),
    reserved CX bits ignored; for every CX 1-7 a save in mode 03h (cursor, DAC entry 1, palette, feature,
    indexes, latches changed) never writes past BX x 64 bytes (B1C00-2), changes nothing (no register,
    index, latch, DAC state or video memory byte: project choice), and after mode 13h the restore
    gives back what its classes hold and leaves the others as mode 13h set them; the restore keeps
    video memory and the BIOS data outside the video fields (B1C-4: the timer 0040:006Ch and the
    keyboard pointers 001Ah-001Dh, 0080h-0083h keep their new values); a save in 07h restored after a
    03h set gives MISC and the CRTC port of 07h back (B1C-2); CX = 0000h saves, restores and writes
    nothing (B1C-1); a buffer that wraps at FFFFh; AX=1C03h a no-op (B1C-8)."""
    m = c.machine()
    chk, report = c.checks('video_state')

    sizes = {}
    for cx in range(8):
        r = m.int10(0x1C00, cx=cx)
        sizes[cx] = r['bx']
        chk('size', r['ax'] & 0xFF == 0x1C, 'AX=1C00h CX=%d: AL=%02X' % (cx, r['ax'] & 0xFF))
    want = {cx: (((0x46 if cx & 1 else 0) + (0x32 if cx & 2 else 0) + (0x304 if cx & 4 else 0)) + 63) // 64
            for cx in range(8)}
    chk('size', sizes == want, 'BX per CX %s, expected %s' % (sizes, want))
    chk('size', m.int10(0x1C00, cx=0xFFFF)['bx'] == want[7], 'AX=1C00h CX=FFFFh: reserved bits counted')

    def setup() -> None:
        m.int10(0x03)
        m.int10(0x0200, bx=0, dx=0x0505)
        m.int10(0x1010, bx=1, dx=0x0100, cx=0x0203)
        m.int10(0x1000, bx=0x2A03)                      # palette register 3
        m.int10(0x1018, bx=0x7F)                        # pixel mask
        m.r['feat'] = 0x08
        m.latch = [0x11, 0x22, 0x33, 0x44]
        m.r['si'], m.r['ci'], m.r['gi'], m.r['ai'] = 0x02, 0x0E, 0x05, 0x23
        m.r['dac_w'], m.r['dac_st'] = 0x40, 0

    def state() -> dict[str, Any]:
        m.sync()
        return dict(regs=m.snapshot(), idx=(m.r['si'], m.r['ci'], m.r['gi'], m.r['ai']), latch=list(m.latch),
                    dac=m.dac_bytes(), dacst=(m.r['dac_w'], m.r.get('dac_st'), m.r.get('pel', 0xFF)),
                    bda=m.mem(0x449, 0x1E) + m.mem(0x484, 7) + m.mem(0x4A8, 4) + m.mem(0x7C, 4) + m.mem(0x10C, 4),
                    equip=(m.mem(0x410, 1)[0] & 0x30,), vram=bytes(m.vram))

    for cx in range(1, 8):
        setup()
        st = state()
        m.mu.mem_write(0x30000, b'\xEE' * 0x500)
        r = m.int10(0x1C01, cx=cx, es=0x3000, bx=0)
        chk('save.al', r['ax'] & 0xFF == 0x1C, 'AX=1C01h CX=%d: AL=%02X' % (cx, r['ax'] & 0xFF))
        used = want[cx] * 64
        chk('save.size', m.mem(0x30000 + used, 0x500 - used) == b'\xEE' * (0x500 - used),
            'AX=1C01h CX=%d wrote past BX x 64 = %d bytes' % (cx, used))
        now = state()
        chk('save.no_change', now == st, 'AX=1C01h CX=%d changed %s' % (cx, [k for k in st if st[k] != now[k]]))
        m.int10(0x13)
        m.latch = [0, 0, 0, 0]
        m.r['dac_w'] = 0
        m13 = state()
        m.mu.mem_write(0x46C, b'\x34\x12')            # the timer count goes on after the save
        keys = (0x41A, b'\x2C\x00\x2E\x00'), (0x480, b'\x1E\x00\x3E\x00')
        for a, v in keys:                               # and keys are typed (B1C-4)
            m.mu.mem_write(a, v)
        r = m.int10(0x1C02, cx=cx, es=0x3000, bx=0)
        chk('restore.al', r['ax'] & 0xFF == 0x1C, 'AX=1C02h CX=%d: AL=%02X' % (cx, r['ax'] & 0xFF))
        got = state()
        chk('restore.timer', m.mem(0x46C, 2) == b'\x34\x12', 'AX=1C02h CX=%d: 0040:006Ch changed' % cx)
        chk('restore.keyboard', all(m.mem(a, 4) == v for a, v in keys),
            'AX=1C02h CX=%d: the keyboard pointers changed' % cx)
        chk('restore.vram', got['vram'] == m13['vram'], 'AX=1C02h CX=%d: video memory changed' % cx)
        for key, cls in (('regs', 1), ('idx', 1), ('latch', 1), ('bda', 2), ('equip', 2), ('dac', 4), ('dacst', 4)):
            exp, other = (st, m13) if cx & cls else (m13, st)
            g = list(got[key]) if key != 'regs' else got['regs'][:]
            e = list(exp[key]) if key != 'regs' else exp['regs'][:]
            if key == 'regs':                           # AR14 belongs to the DAC class
                ar14 = 7 + 25 + 20
                chk('restore.ar14', g[ar14] == (st if cx & 4 else m13)['regs'][ar14], 'CX=%d: AR14 %02X' % (cx, g[ar14]))
                g[ar14] = e[ar14] = 0
            if key == 'idx' and not cx & 1:
                continue                                # the indexes are where the other classes left them
            chk('restore.' + key, g == e, 'AX=1C02h CX=%d: %s %s, expected %s' % (cx, key, g if key != 'dac' else
                '%d entries differ' % sum(1 for k in range(768) if g[k] != e[k]), e if key != 'dac' else ''))
    video_state_misc_cx0(m, chk, setup, state)
    # a buffer that wraps at FFFFh: ES:BX = 2000:FE00h, 896 bytes
    setup()
    st = state()
    m.mu.mem_write(0x20000, b'\xEE' * 0x10000)
    m.int10(0x1C01, cx=7, es=0x2000, bx=0xFE00)
    inside = m.mem(0x2FE00, 0x200) + m.mem(0x20000, 0x380 - 0x200)
    chk('wrap', b'\xEE' * 16 not in inside[:0x78] and m.mem(0x20000 + 0x180, 0xFC80) == b'\xEE' * 0xFC80,
        'AX=1C01h at 2000:FE00h: the block did not wrap within the segment')
    m.int10(0x13)
    m.int10(0x1C02, cx=7, es=0x2000, bx=0xFE00)
    got = state()
    chk('wrap', all(got[k] == st[k] for k in ('regs', 'bda', 'dac')), 'AX=1C02h at 2000:FE00h: %s differ'
        % [k for k in ('regs', 'bda', 'dac') if got[k] != st[k]])
    # AX=1C03h: no change at all (B1C-8)
    setup()
    st = state()
    m.mu.mem_write(0x30000, b'\xEE' * 0x400)
    r = m.int10(0x1C03, cx=7, es=0x3000, bx=0)
    chk('1c03', r['ax'] == 0x1C03 and state() == st and m.mem(0x30000, 0x400) == b'\xEE' * 0x400,
        'AX=1C03h: AX=%04X, state or buffer changed' % r['ax'])
    m.int10(0x03)
    report()
    return 'sizes, CX 1-7 save/restore, MISC, CX 0, wrap, 1C03h'


def _s3_regs(m: Machine) -> dict[str, Any]:
    """The S3 registers (CR30 and up, SR08 and up) and 4AE8h, for t_vbe_state."""
    r = m.r
    return dict(cr={i: v for i, v in r['crtc'].items() if i >= 0x30}, sr={i: v for i, v in r['seq'].items() if i >= 8},
                adv=m.advfunc)


def t_vbe_state(c: Ctx) -> str:
    """VBE 4F04h save/restore state (VBE12 6.6; state/svga.inc, the owner's decision of 24 November
    2026): DL=00h sizes per CX 0-0Fh (the AH=1Ch blocks and 1Fh bytes for the S3 class), reserved CX bits
    ignored; DL=03h refused with nothing changed (VBE-2); for 101h, 103h, 102h (planar), 03h, 107h (CR67
    10h) and the direct colour modes 10Dh, 112h and 117h (CR67, SR15, SR18; those that fit), with a
    bank, a DAC entry and the cursor of its own, a CX=0Fh save writes no more than BX x 64 bytes and
    changes nothing (registers, S3 registers and keys, indexes, 4AE8h), and after another mode set
    the restore gives the state back: the VGA registers, the S3 registers, 4AE8h, the DAC, the BIOS
    data, the frame timing, the S3 keys as they were at the restore call, SR15 bit 5 pulsed and left
    0; CX=08h alone puts back the S3 registers and leaves the VGA ones of the mode set."""
    m = c.machine()
    chk, report = c.checks('vbe_state')

    sizes = {cx: m.int10(0x4F04, cx=cx, dx=0) for cx in range(16)}
    want = {cx: ((0x46 if cx & 1 else 0) + (0x32 if cx & 2 else 0) + (0x304 if cx & 4 else 0) +
                 (0x1F if cx & 8 else 0) + 63) // 64 for cx in range(16)}
    chk('size', all(r['ax'] == 0x004F for r in sizes.values()), 'DL=00h: AX %s' % [hex(r['ax']) for r in sizes.values()])
    chk('size', {cx: r['bx'] for cx, r in sizes.items()} == want,
        'BX per CX %s, expected %s' % ({cx: r['bx'] for cx, r in sizes.items()}, want))
    chk('size', m.int10(0x4F04, cx=0xFFFF, dx=0)['bx'] == want[15], 'CX=FFFFh: reserved bits counted')

    def state() -> dict[str, Any]:
        m.sync()
        return dict(regs=m.snapshot(), s3=_s3_regs(m), idx=(m.r['si'], m.r['ci'], m.r['gi']),
                    dac=m.dac_bytes(), bda=m.mem(0x449, 0x1E) + m.mem(0x484, 7), frame=m.frame())

    before = vga_state(m)
    r = m.int10(0x4F04, cx=0x0F, dx=3, es=0x3000, bx=0)
    chk('dl3', r['ax'] == 0x014F and vga_state(m) == before, 'DL=03h: AX %04X or the state changed' % r['ax'])

    keys = ((0x08, 'seq'), (0x38, 'crtc'), (0x39, 'crtc'))
    for mode, other in ((0x101, 0x03), (0x103, 0x03), (0x102, 0x101), (0x03, 0x101), (0x107, 0x03), (0x10D, 0x101),
                        (0x112, 0x03), (0x117, 0x101)):
        x, y, _, bpp, _, _ = VBE12_MODES.get(mode, (0, 0, 0, 0, 0, 0))
        if x * y * bpp // 8 > Machine.vram << 20:
            continue                                    # does not fit this memory size
        if mode == 0x03:
            m.int10(0x03)
        elif m.int10(0x4F02, bx=mode)['ax'] != 0x004F:
            chk('modes', False, '4F02h %03Xh refused' % mode)
            continue
        if mode != 0x03:
            m.int10(0x4F05, bx=0, dx=3)
        m.int10(0x1010, bx=7, dx=0x0100, cx=0x0203)
        m.int10(0x0200, bx=0, dx=0x0305)
        m.r['si'], m.r['ci'], m.r['gi'] = 0x02, 0x0E, 0x05
        st = state()
        m.mu.mem_write(0x30000, b'\xEE' * 0x500)
        r = m.int10(0x4F04, cx=0x0F, dx=1, es=0x3000, bx=0)
        chk('save', r['ax'] == 0x004F, '%03Xh: save AX %04X' % (mode, r['ax']))
        used = want[15] * 64
        chk('save.size', m.mem(0x30000 + used, 0x500 - used) == b'\xEE' * (0x500 - used),
            '%03Xh: the save wrote past %d bytes' % (mode, used))
        now = state()
        chk('save.no_change', now == st, '%03Xh: the save changed %s' % (mode, [k for k in st if st[k] != now[k]]))
        m.int10(other) if other == 0x03 else m.int10(0x4F02, bx=other)
        for i, reg in keys:                             # a program's own keys at the restore call
            m.r[reg][i] = 0
        m.wlog = []
        r = m.int10(0x4F04, cx=0x0F, dx=2, es=0x3000, bx=0)
        log, m.wlog = m.wlog, None
        chk('restore', r['ax'] == 0x004F, '%03Xh: restore AX %04X' % (mode, r['ax']))
        found = [m.r[reg][i] & (0x0F if i == 8 else 0xFF) for i, reg in keys]   # SR08: key bits 3-0 only (#237)
        chk('restore.keys', found == [0, 0, 0], '%03Xh: the S3 keys not as found: %s' % (mode, found))
        for i, reg in keys:                             # the keys back for the comparison below
            m.r[reg][i] = st['s3']['sr' if reg == 'seq' else 'cr'].get(i, 0)
        got = state()
        for k in ('regs', 's3', 'dac', 'bda', 'frame', 'idx'):
            g, e = got[k], st[k]
            if k == 's3':
                diff = {f'{p}{i:02X}': (g[p].get(i), e[p].get(i)) for p in ('cr', 'sr')
                        for i in set(g[p]) | set(e[p]) if g[p].get(i) != e[p].get(i)}
                if g['adv'] != e['adv']:
                    diff['4AE8h'] = (g['adv'], e['adv'])
                chk('restore.s3', not diff, '%03Xh: (got, saved) %s' % (mode, diff))
                continue
            chk('restore.' + k, g == e, '%03Xh: %s differs' % (mode, k))
        sr15 = [v for reg, i, v, *_ in log if reg == 'SR' and i == 0x15]
        chk('restore.clock', any(v & 0x20 for v in sr15) and not m.r['seq'].get(0x15, 0) & 0x20,
            '%03Xh: SR15 writes %s' % (mode, [hex(v) for v in sr15]))
    # CX=08h alone: the S3 registers of 101h over mode 03h's VGA registers
    m.int10(0x4F02, bx=0x101)
    s101 = state()
    m.int10(0x4F04, cx=0x08, dx=1, es=0x3000, bx=0)
    m.int10(0x03)
    m03 = state()
    m.int10(0x4F04, cx=0x08, dx=2, es=0x3000, bx=0)
    got = state()
    chk('s3_only', got['s3'] == s101['s3'] and got['regs'] == m03['regs'] and got['bda'] == m03['bda'],
        'CX=08h: S3 %s, VGA registers %s, BIOS data %s' % (got['s3'] == s101['s3'], got['regs'] == m03['regs'],
                                                           got['bda'] == m03['bda']))
    m.int10(0x03)
    report()
    return ('sizes, DL=03h, CX=0Fh round trips in 101h, 103h, 102h, 03h, 107h, 10Dh, 112h, 117h (those that fit), '
            'CX=08h alone')


def t_v2_writes(c: Ctx) -> str:
    """Trio64V2 datasheet rules about writes, which only the model can see (docs/chip-rules.md):
    V2-REG-5: the BIOS writes 00h to CR26 on each mode set, with A5h in CR39 first ('Synchronization 2',
    section 4.2), and CR23 must be 00h when CR26 is written: CR23 is set to 5Ah before each mode set (a
    driver may leave it set after vertical interpolation, section 3.2.2), so the BIOS has to clear it
    first; V2-REG-6: CR40 bit 0 and CR66 bit 0 change only with the screen off (SR01 bit 5) or in
    vertical retrace (section 4.1). Checked for VGA modes 03h, 12h, 13h and the VESA modes 101h, 111h
    and 112h; a VESA mode 4F02h refuses (112h with 1 MB: it needs 1.2 MB) is skipped and named. Only on
    the Trio64V2 model (--chip 775)."""
    if Machine.chip != 'v2':
        raise Skip('Trio64V2 rules (--chip 775)')
    m = c.machine()
    errs = []
    sets = [('03h', lambda: m.int10(0x03)), ('12h', lambda: m.int10(0x12)), ('13h', lambda: m.int10(0x13)),
            ('101h', lambda: m.int10(0x4F02, bx=0x101)), ('111h', lambda: m.int10(0x4F02, bx=0x111)),
            ('112h', lambda: m.int10(0x4F02, bx=0x112))]
    skipped = []
    for name, fn in sets:
        m.r['crtc'][0x23] = 0x5A                # as a driver may leave it (vertical interpolation)
        m.wlog = []
        res = fn()
        log, m.wlog = m.wlog, None
        if name.endswith('h') and len(name) == 4 and res['ax'] != 0x004F:
            skipped.append(refusal(m, int(name[:-1], 16), res['ax']))   # 112h with 1 MB: needs 1200 KB
            continue
        if not any(reg == 'CR' and i == 0x26 and v == 0 and cr39 == 0xA5
                   for reg, i, v, old, sr01, vr, cr39 in log):
            errs.append('%s: no CR26 = 00h with CR39 = A5h (V2-REG-5)' % name)
        cr23 = 0x5A
        for reg, i, v, old, sr01, vr, cr39 in log:
            if reg == 'CR' and i == 0x23 and cr39 == 0xA5:
                cr23 = v
            elif reg == 'CR' and i == 0x26 and cr23:
                errs.append('%s: CR26 written with CR23 = %02Xh (V2-REG-5)' % (name, cr23))
                break
        for reg, i, v, old, sr01, vr, cr39 in log:
            if reg == 'CR' and i in (0x40, 0x66) and (v ^ old) & 1 and not sr01 & 0x20 and not vr:
                errs.append('%s: CR%02X bit 0 %d->%d with the screen on outside retrace (V2-REG-6)'
                            % (name, i, old & 1, v & 1))
    m.int10(0x03)
    check(not errs, '%d: %s' % (len(errs), '; '.join(errs[:8])))
    return '%d mode sets%s' % (len(sets) - len(skipped), ''.join('; skipped: ' + t for t in skipped))


def t_engine_init(c: Ctx) -> str:
    """ENG-1 (docs/chip-rules.md): the power-on values of BEE8h index D and E are undefined, so software
    writes both before the first graphics engine command (Trio64UV+ update ER010-B item 4, about the
    Trio64V+ data book; Trio64V2 section 4.1). Through POST, mode 03h and the VESA modes 101h, 103h,
    105h, 111h, 112h: when the BIOS issues an engine command (9AE8h), BEE8h index D and E were written
    before the first one. Trio64V+, Trio64UV+ and Trio64V2 models; skipped when the BIOS uses no engine."""
    if Machine.chip not in ('vplus', 'uvplus', 'v2'):
        raise Skip('Trio64V+ family rule (--chip 765, 767 or 775)')
    m = c.machine()
    m.int10(0x03)
    for mode in (0x101, 0x103, 0x105, 0x111, 0x112):
        m.int10(0x4F02, bx=mode)
    m.int10(0x03)
    if not m.ge_cmds:
        raise Skip('the BIOS issues no graphics engine command')
    assert m.ge_first is not None                   # set at the first command
    missing = {0xD, 0xE} - m.ge_first
    check(not missing, 'first engine command without BEE8h index %s written before (ENG-1)'
          % ' and '.join('%X' % i for i in sorted(missing)))
    return '%d engine commands, BEE8h D and E written first' % m.ge_cmds


def engine_io(m: Machine, writes: list[tuple[int, int]], reads: int = 0) -> list[int]:
    """Run OUT DX, AX for each (port, word) through the CPU, then IN AX, DX from 9AE8h reads times;
    returns the words read. CRTC writes are (3D4h, index | value << 8)."""
    code = b''
    for port, val in writes:
        code += b'\xBA' + struct.pack('<H', port) + b'\xB8' + struct.pack('<H', val) + b'\xEF'
    code += b'\xBA\xE8\x9A' + b'\xED\xAB' * reads + b'\xF4'     # IN AX, DX; STOSW to 0000:7F00
    m.mu.mem_write(0x7E00 - len(code), code)
    m.mu.ctl_remove_cache(0x7E00 - len(code), 0x7E00)  # Unicorn would run the last code translated there
    m.mu.reg_write(UC_X86_REG_EDI, 0x7F00)
    m.mu.mem_write(0x400 * 0 + 0x7F00, b'\0' * 2 * reads)
    m._start(0, 0x7E00 - len(code), 0x7E00 - 1, 100000)
    return list(struct.unpack('<%dH' % reads, m.mu.mem_read(0x7F00, 2 * reads)))


def engine_setup(mix: int = 0x0027, colour: int = 0, wmask: int = 0xFFFF) -> list[tuple[int, int]]:
    """The register writes a fill needs (as ENGPOC's eng_common): scissors 0-4095, PIX_CNTL 0,
    MULT_MISC 0, the masks, FRGD_MIX and FRGD_COLOR."""
    return [(0xBEE8, 0x1000), (0xBEE8, 0x2000), (0xBEE8, 0x3FFF), (0xBEE8, 0x4FFF), (0xBEE8, 0xA000),
            (0xBEE8, 0xE000), (0xAAE8, wmask), (0xAEE8, 0xFFFF), (0xBAE8, mix), (0xA6E8, colour)]


def engine_rect(x: int, y: int, w: int, h: int, cmd: int = 0x40B1) -> list[tuple[int, int]]:
    """A rectangle fill at x, y, w x h pixels (T32/64 13.3.3.3)."""
    return [(0x86E8, x), (0x82E8, y), (0x96E8, w - 1), (0xBEE8, h - 1), (0x9AE8, cmd)]


def t_engine_model(c: Ctx) -> str:
    """The graphics engine model (engine.py, issue #71), driven through the CPU's OUT and IN as a ROM
    would, in 101h with its memory kept (4AE8h = 1 and CR40 bit 0 = 1 as the mode leaves them)."""
    m = c.machine()
    m.int10(0x4F02, bx=0x8101)
    check(m.advfunc & 1 and m.r['crtc'].get(0x40, 0) & 1, '101h: 4AE8h bit 0 or CR40 bit 0 is 0')
    engine_clear_all(m)
    engine_shapes(m)
    engine_16bpp(m)
    engine_stuck(m)
    engine_errors(m)
    engine_bitblt(m)
    engine_expand(m)
    return '%d commands, %d MB' % (len(m.engine.done), Machine.vram)


def engine_clear_all(m: Machine) -> None:
    """A5h in all of video memory, then one fill 1024 wide (CR50 = 00h) of all its lines, 1024 a MB,
    as on the card (engine.py, ENGMB): all zero, the packed window too; GP_STAT busy right after the
    command, idle later. A fill with MULT_MISC2's destination MB set is an EngineError."""
    m.sync()
    m.vram[:] = b'\xA5' * len(m.vram)
    m.reload_window()
    engine_io(m, [(0x3D4, 0x0050)] + engine_setup())
    st = engine_io(m, engine_rect(0, 0, 1024, 1024 * Machine.vram), reads=1)
    check(st[0] & 0x0200, 'GP_STAT %04Xh right after the fill: not busy' % st[0])
    for _ in range(Machine.vram):
        st = engine_io(m, [], reads=5000)
    check(st[-1] == 0x0400, 'GP_STAT %04Xh %d reads after the fill: not idle' % (st[-1], 5000 * Machine.vram))
    nz = len(m.vram) - m.vram.count(0)
    check(nz == 0, '%d bytes of video memory not 0 after the fills' % nz)
    check(m.mu.mem_read(0xA0000, 0x10000) == b'\0' * 0x10000, 'the window at A0000h still shows A5h')
    try:
        engine_io(m, [(0xBEE8, 0xD001)] + engine_rect(0, 0, 4, 1))
        check(False, 'a fill with MULT_MISC2 = D001h: no EngineError')
    except EngineError:
        pass
    engine_io(m, [(0xBEE8, 0xD000)])


def engine_shapes(m: Machine) -> None:
    """At 640 wide (CR50 = 40h): scissors, the -X -Y direction and XOR through the write mask."""
    w = [(0x3D4, 0x4050)] + engine_setup(colour=0x5A)
    w += [(0xBEE8, 0x1009), (0xBEE8, 0x200A), (0xBEE8, 0x300C), (0xBEE8, 0x4014)]   # t 9 l 10 b 12 r 20
    w += engine_rect(8, 8, 16, 16)
    engine_io(m, w, reads=3000)
    want = bytearray(640 * 30)
    for y in range(9, 13):
        want[y * 640 + 10:y * 640 + 21] = b'\x5A' * 11
    check(m.vram[:640 * 30] == want, 'clipped fill: the scissors 10-20 x 9-12 not as expected')
    # -X -Y (CMD bits 7-5 = 000b) from 100, 50 back to 91, 47; XOR 0Fh through write mask 3Ch
    w = engine_setup(mix=0x0025, colour=0x0F, wmask=0x3C) + engine_rect(100, 50, 10, 4, cmd=0x4011)
    m.sync()
    m.vram[47 * 640 + 91] = 0xFF
    m.reload_window()
    engine_io(m, w, reads=3000)
    got = [m.vram[y * 640 + x] for y in (46, 47, 50, 51) for x in (90, 91, 100, 101)]
    check(got == [0, 0, 0, 0, 0, 0xF3, 0x0C, 0, 0, 0x0C, 0x0C, 0, 0, 0, 0, 0],
          '-X -Y XOR fill: %s' % ' '.join('%02X' % v for v in got))
    engine_io(m, engine_setup() + engine_rect(0, 0, 640, 60), reads=3000)


def engine_16bpp(m: Machine) -> None:
    """CR50 = 50h (640 wide, 2 bytes a pixel): a fill of 1234h at 3, 2."""
    engine_io(m, [(0x3D4, 0x5050)] + engine_setup(colour=0x1234) + engine_rect(3, 2, 2, 1), reads=3000)
    a = (2 * 640 + 3) * 2
    check(m.vram[a - 2:a + 6] == bytes.fromhex('0000341234120000'),
          '16 bpp fill: %s' % m.vram[a - 2:a + 6].hex())
    engine_io(m, [(0x3D4, 0x4050)] + engine_setup() + engine_rect(0, 0, 640, 4), reads=3000)


def engine_stuck(m: Machine) -> None:
    """A stuck engine: busy for ever and no memory written; 42E8h reset makes it idle."""
    engine_io(m, [(0x3D4, 0x0050)] + engine_setup(colour=0xEE))
    m.engine.stuck = True
    st = engine_io(m, engine_rect(0, 0, 4, 1), reads=3000)
    check(all(v & 0x0200 for v in st), 'stuck engine: GP_STAT read idle')
    check(m.vram[:4] == bytes(4), 'stuck engine: the fill wrote memory')
    st = engine_io(m, [(0x42E8, 0x800F), (0x42E8, 0x400F)], reads=1)
    check(st == [0x0400] and not m.engine.stuck, 'after the 42E8h reset: GP_STAT %04Xh' % st[0])


def engine_errors(m: Machine) -> None:
    """CR40 bit 0 = 0 closes the ports (writes dropped, 9AE8h FFFFh); what engine.py does not model
    raises EngineError: CMD bit 0 = 0 (T64-ENG-1), a byte write, a line draw, 4AE8h bit 0 = 0, and on
    the Trio64V+ family a command before BEE8h index D is written (ENG-1)."""
    n = len(m.engine.done)
    engine_io(m, [(0x3D4, 0x2040)])                     # CR40 = 20h: closed
    st = engine_io(m, engine_setup(colour=0x77) + engine_rect(0, 0, 4, 1), reads=1)
    check(st == [0xFFFF] and len(m.engine.done) == n and m.vram[:4] == bytes(4),
          'CR40 bit 0 = 0: GP_STAT %04Xh, %d fills ran' % (st[0], len(m.engine.done) - n))
    engine_io(m, [(0x3D4, 0x2140)])
    bad = [('CMD bit 0 = 0', engine_rect(0, 0, 4, 1, cmd=0x40B0)),
           ('a line draw', engine_rect(0, 0, 4, 1, cmd=0x20B1)),
           ('4AE8h = 0', [(0x4AE8, 0)] + engine_rect(0, 0, 4, 1))]
    for what, w in bad:
        try:
            engine_io(m, engine_setup() + w)
            check(False, '%s: no EngineError' % what)
        except EngineError:
            pass
        engine_io(m, [(0x4AE8, 1)])
    try:
        m.mu.mem_write(0x7D00, b'\xBA\xE8\x9A\xB0\x01\xEE\xF4')       # OUT DX, AL to 9AE8h
        m.mu.ctl_remove_cache(0x7D00, 0x7D07)
        m._start(0, 0x7D00, 0x7D06, 1000)
        check(False, 'a byte write to 9AE8h: no EngineError')
    except EngineError:
        pass
    eng = Engine('vplus')
    eng.regs = dict(m.engine.regs)
    eng.bee8 = {i: v for i, v in m.engine.bee8.items() if i != 0xD}
    try:
        eng.write(m, 0x9AE8, 2, 0x40B1)
        check(False, 'Trio64V+ model: a command with BEE8h index D unset ran (ENG-1)')
    except EngineError:
        pass


def engine_pattern(m: Machine, lines: int, w: int = 640) -> bytearray:
    """The first lines x w bytes of video memory to a pattern of distinct rows; returns a copy."""
    m.sync()
    for y in range(lines):
        m.vram[y * w:(y + 1) * w] = bytes(((x * 7 + y * 13) ^ (y >> 3)) & 0xFF for x in range(w))
    m.reload_window()
    return bytearray(m.vram[:lines * w])


def blt_ref(mem: bytearray, w: int, sx: int, sy: int, dx: int, dy: int, n: int, h: int, cmd: int) -> None:
    """What the chip's BitBLT does to mem (8 bits a pixel, NEW, no clipping), pixel by pixel in the
    order CMD bits 5 and 7 give, from the left/right and top/bottom edges (T32/64 13.3.3.6)."""
    xs = range(n) if cmd & 0x20 else range(0, -n, -1)
    ys = range(h) if cmd & 0x80 else range(0, -h, -1)
    for j in ys:
        for i in xs:
            mem[(dy + j) * w + dx + i] = mem[(sy + j) * w + sx + i]


def engine_bitblt(m: Machine) -> None:
    """BitBLT at 640 wide (CR50 = 40h), 8 bits a pixel, against blt_ref: up 16 lines (+Y), down 16 lines
    from the bottom edge (-Y), right 5 pixels on the same lines from the right edge (-X), and down 16
    lines with +Y, against the overlap, which smears; then XOR through write mask 0Fh."""
    cases = [(0, 16, 0, 0, 640, 100, 0xC0B1), (0, 99, 0, 115, 640, 100, 0xC031),
             (300, 30, 305, 30, 200, 10, 0xC091), (0, 0, 0, 16, 64, 40, 0xC0B1)]
    for sx, sy, dx, dy, n, h, cmd in cases:
        want = engine_pattern(m, 140)
        blt_ref(want, 640, sx, sy, dx, dy, n, h, cmd)
        w = [(0x3D4, 0x4050)] + engine_setup(mix=0x0067) + [(0x8EE8, dx), (0x8AE8, dy)]
        engine_io(m, w + engine_rect(sx, sy, n, h, cmd=cmd), reads=3000)
        bad = [i for i in range(len(want)) if m.vram[i] != want[i]]
        check(not bad, 'BitBLT %d,%d -> %d,%d %dx%d CMD %04Xh: %d bytes differ, the first at line %d'
              % (sx, sy, dx, dy, n, h, cmd, len(bad), bad[0] // 640 if bad else 0))
        check(m.mu.mem_read(0xA0000, 640 * 100) == m.vram[:640 * 100], 'BitBLT: the window not updated')
    old = engine_pattern(m, 20)
    engine_io(m, engine_setup(mix=0x0065, wmask=0x0F) + [(0x8EE8, 0), (0x8AE8, 10)]
              + engine_rect(0, 0, 640, 5, cmd=0xC0B1), reads=3000)
    got = m.vram[10 * 640:15 * 640]
    xor = bytes(d ^ (s & 0x0F) for d, s in zip(old[10 * 640:15 * 640], old[:5 * 640]))
    check(got == xor, 'BitBLT XOR through write mask 0Fh: wrong bytes')
    engine_io(m, engine_setup() + engine_rect(0, 0, 640, 140), reads=3000)


def engine_expand(m: Machine) -> None:
    """Colour expansion (T32/64 13.3.3.5) at 640 wide: an 8x2 glyph in 8-bit transfers, a 12x2 one in
    16-bit transfers with byte swap on and off (the bits past 12 dropped), BKGD_MIX 'leave current'
    (transparent), the scissors cutting the right edge; GP_STAT busy until the last write; a register
    write during the transfer and a PIX_TRANS with nothing waiting raise EngineError."""
    base = [(0x3D4, 0x4050)] + engine_setup(colour=0x0F) + [(0xA2E8, 0x01), (0xB6E8, 0x0007), (0xBEE8, 0xA080)]
    st = engine_io(m, base + engine_rect(10, 20, 8, 2, cmd=0x41B3), reads=1)
    check(st == [0xFAFF], 'colour expansion waiting for data: GP_STAT %04Xh, not busy' % st[0])
    engine_pix_bytes(m, [0xA5, 0x3C])
    st = engine_io(m, [], reads=3000)
    check(st[-1] == 0x0400, 'after the last PIX_TRANS write: GP_STAT %04Xh, not idle' % st[-1])
    got = [m.vram[(20 + y) * 640 + 10 + x] for y in range(2) for x in range(8)]
    want = [0x0F if (b >> (7 - x)) & 1 else 0x01 for b in (0xA5, 0x3C) for x in range(8)]
    check(got == want, '8-bit expansion: %s' % ' '.join('%02X' % v for v in got))
    for swap, words in ((0x1000, [0xF0AB, 0x0FCD]), (0, [0xABF0, 0xCD0F])):
        engine_io(m, base + [(0xB6E8, 0x0003), (0xBEE8, 0x4000 | 18)]
                  + engine_rect(10, 30, 12, 2, cmd=0x43B3 | swap) + [(0xE2E8, v) for v in words], reads=3000)
        got = [m.vram[(30 + y) * 640 + 10 + x] for y in range(2) for x in range(12)]
        bits = [(b >> (7 - i)) & 1 for b in (0xAB, 0xF0, 0xCD, 0x0F) for i in range(8)]
        # a 1 bit left of the right scissors (x 18) is 0Fh, the rest keeps the 0 a fill left there
        want = [0x0F if bits[16 * y + x] and 10 + x <= 18 else 0 for y in range(2) for x in range(12)]
        check(got == want, '16-bit expansion, swap %d: %s' % (bool(swap), ' '.join('%02X' % v for v in got)))
        engine_io(m, engine_setup() + [(0xBEE8, 0x4FFF)] + engine_rect(0, 30, 40, 2), reads=3000)
    engine_expand_errors(m, base)


def engine_pix_bytes(m: Machine, data: list[int]) -> None:
    """OUT DX, AL to PIX_TRANS (E2E8h) for each byte, through the CPU."""
    code = b''.join(b'\xBA\xE8\xE2\xB0' + bytes((v,)) + b'\xEE' for v in data) + b'\xF4'
    m.mu.mem_write(0x7D00, code)
    m.mu.ctl_remove_cache(0x7D00, 0x7D00 + len(code))
    m._start(0, 0x7D00, 0x7D00 + len(code) - 1, 10000)


def engine_expand_errors(m: Machine, base: list[tuple[int, int]]) -> None:
    """A register write while a colour expansion waits for data, and PIX_TRANS with nothing waiting."""
    for what, w in (('a register write during the transfer', base + engine_rect(0, 0, 8, 2, cmd=0x41B3)
                     + [(0xA6E8, 1)]), ('PIX_TRANS with no transfer', [(0xE2E8, 0)])):
        try:
            engine_io(m, w)
            check(False, '%s: no EngineError' % what)
        except EngineError:
            pass
        engine_io(m, [(0x42E8, 0x800F), (0x42E8, 0x400F)])


def vram_a5(m: Machine) -> None:
    """All of video memory to A5h, the packed window too."""
    m.sync()
    m.vram[:] = b'\xA5' * len(m.vram)
    m.reload_window()


def engine_state(m: Machine) -> tuple[int, int, int]:
    """CR50, 4AE8h and CR40 bit 0: what the engine clear changes and must put back."""
    return m.r['crtc'].get(0x50, 0), m.advfunc, m.r['crtc'].get(0x40, 0) & 1


def t_engine_clear(c: Ctx) -> str:
    """MODE-151, issue #72: 4F02h clears video memory with one graphics engine fill. For every VESA
    graphics mode of VBE12_LISTED, with 1, 2 and 4 MB, from A5h in all of memory: a set that clears
    leaves memory all 0 after exactly one fill, and CR50, 4AE8h and CR40 bit 0 as a set of the same
    mode with bit 15 (keep memory) leaves them, which runs no fill and keeps the A5h. Then with the
    engine stuck (engine.py; engine_clear_stuck): the set returns, memory is 0 all the same (the CPU
    clear), the engine was reset (42E8h), and CR6A, CR50, 4AE8h and CR40 bit 0 are as with it working,
    in 101h, 111h, 102h and 104h with 1, 2 and 4 MB."""
    saved = Machine.vram
    sets = 0
    try:
        for mb in (1, 2, 4):
            Machine.vram = mb
            m = c.machine()
            for mode in VBE12_LISTED:
                if VBE12_MODES[mode][2] == 0:
                    continue                            # a text mode: the 32 KB buffer, by the CPU
                vram_a5(m)
                n = len(m.engine.done)
                if m.int10(0x4F02, bx=mode)['ax'] != 0x004F:
                    continue                            # does not fit in mb MB
                sets += 1
                m.sync()
                nz = len(m.vram) - m.vram.count(0)
                check(nz == 0 and len(m.engine.done) == n + 1, '%d MB %03Xh: %d bytes not 0, %d fills'
                      % (mb, mode, nz, len(m.engine.done) - n))
                after = engine_state(m)
                vram_a5(m)
                m.int10(0x4F02, bx=mode | 0x8000)
                m.sync()
                kept = m.vram.count(0xA5) == len(m.vram)
                check(kept and len(m.engine.done) == n + 1 and engine_state(m) == after,
                      '%d MB %03Xh: CR50, 4AE8h, CR40 bit 0 %s after the clear, %s with bit 15 (memory kept: %s)'
                      % (mb, mode, after, engine_state(m), kept))
            m.int10(0x0003)
        stuck = engine_clear_stuck(c)
    finally:
        Machine.vram = saved
    return '%d mode sets, each one fill; stuck engine: the CPU clear in %d' % (sets, stuck)


def engine_clear_stuck(c: Ctx) -> int:
    """t_engine_clear with the engine stuck: in 101h, 111h and the planar 102h and 104h, with 1, 2
    and 4 MB, 4F02h returns with all of memory 0 (the CPU clear), no fill done, the engine reset, and
    CR6A, CR50, 4AE8h and CR40 bit 0 as a set of the same mode with the engine working leaves them.
    Returns the mode sets."""
    sets = 0
    for mb in (1, 2, 4):
        Machine.vram = mb
        m = c.machine()
        for mode in (0x101, 0x102, 0x104, 0x111):
            if m.int10(0x4F02, bx=mode)['ax'] != 0x004F:
                continue
            want = engine_state(m) + (m.r['crtc'].get(0x6A, 0),)
            m.int10(0x0003)
            vram_a5(m)
            m.engine.stuck = True
            n = len(m.engine.done)
            m.int10(0x4F02, bx=mode)
            m.sync()
            nz = len(m.vram) - m.vram.count(0)
            got = engine_state(m) + (m.r['crtc'].get(0x6A, 0),)
            check(nz == 0 and not m.engine.stuck and len(m.engine.done) == n and got == want,
                  'stuck engine, %d MB %03Xh: %d bytes not 0, engine still stuck: %s; CR50, 4AE8h, CR40 bit 0, '
                  'CR6A %s, with the engine working %s' % (mb, mode, nz, m.engine.stuck, got, want))
            sets += 1
            m.int10(0x0003)
    return sets


def t_driver_putback(c: Ctx) -> str:
    """A display driver that writes its own MISC and CR58 back when the mode set touches the graphics
    engine (Machine._putback; Windows 98 on the Trio64V+, the full-screen DOS box switch, issue #220):
    from 800x600 in 64K colours (the driver's desktop, 4F02h 114h; MISC 2Fh with its clock in
    SR12/SR13, CR58 12h with linear addressing), AX=0083h with the put-back armed must still give mode
    03h: MISC 67h, CR58 bit 4 = 0 and 70 Hz. The mode set's engine step comes first, before MISC
    (load_engine, mode/s3regs.inc), so the registers after it are the ROM's."""
    m = c.machine()
    m.int10(0x4F02, bx=0x8114)
    m.r['misc'] = 0x2F
    m.r['crtc'][0x58] = 0x12
    m.r['putback'] = {'misc': 0x2F, 'crtc': {0x58: 0x12}}
    m.int10(0x0083)
    check('putback' not in m.r, 'AX=0083h touched neither 4AE8h nor 9AE8h')
    hz = m.frame()[0]
    check(m.r['misc'] == 0x67, 'MISC %02Xh after AX=0083h, expected 67h' % m.r['misc'])
    check(not m.r['crtc'].get(0x58, 0) & 0x10, 'CR58 %02Xh after AX=0083h: linear addressing on'
          % m.r['crtc'].get(0x58, 0))
    check(hz is not None and abs(hz - 70.1) < 0.5, 'mode 03h at %s Hz, expected 70.1' % hz)
    return 'MISC 67h, CR58 %02Xh, %.1f Hz' % (m.r['crtc'].get(0x58, 0), hz)


def t_csel2(c: Ctx) -> str:
    """Clock select 2 (MISC bits 3-2 = 10b) has no defined clock source: frame() returns all None for it
    (VALIDATE's predict answers AX=0 "unknown" there, src/tools/validate/validate.asm) and the retrace
    bit of 3DAh never asserts - the model does not invent a frame rate where the clock is unknown.
    With a defined clock (mode 03h's clock select) the retrace bit does assert while 3DAh is polled."""
    m = c.machine()
    m.int10(0x03)
    f0 = m.frame()
    check(f0[0] is not None, 'mode 03h: frame() has no clock source: %r' % (f0,))
    check(any(m._in(None, 0x3DA, 1, None) & 0x08 for _ in range(3000)),
          'mode 03h: the retrace bit never asserted while polling 3DAh')
    misc0 = m.r['misc']
    m.r['misc'] = (misc0 & ~0x0C) | 0x08                     # clock select 2
    m._frame_cache = None                                   # a 3C2h write would clear it (_out)
    check(m.frame() == (None, None, None, None),
          'csel 2: frame() %r, expected (None, None, None, None)' % (m.frame(),))
    st = [m._in(None, 0x3DA, 1, None) for _ in range(3000)]
    check(not any(v & 0x08 for v in st), 'csel 2: the retrace bit asserted in 3DAh reads')
    m.r['misc'] = misc0                                     # back to the mode's clock select
    m._frame_cache = None
    check(m.frame() == f0, 'csel back: frame() %r, expected %r' % (m.frame(), f0))
    return 'csel 2: frame() all None, no retrace; csel %d %.1f Hz with retrace' % ((misc0 >> 2) & 3, f0[0])


def t_v2_subsys(c: Ctx) -> str:
    """V2-PCI-1 (docs/chip-rules.md): on the Trio64V2, CR37 bit 2 powers up 1, and while it is 1 a PCI
    config read of 2Ch makes the chip return the ROM bytes C000:0040-0043 itself, not CR81-CR84; the
    video BIOS copies C0040-C0043 to CR81-CR84 and clears the bit during POST, and from then on 2Ch
    returns the latched CR81-CR84. Model check on a fresh machine (pre-POST): CR37 bit 2 is set and an
    INT 1A B10A read of 2Ch returns the ROM bytes even with CR81-CR84 changed; with the bit cleared,
    2Ch is CR81-CR84; after POST the ROM has made the copy and cleared the bit.
    Trio64V2 model only (--chip 775)."""
    if Machine.chip != 'v2':
        raise Skip('Trio64V2 PCI rule V2-PCI-1 (--chip 775)')
    rom = c.rom
    want_rom = struct.unpack('<I', rom[0x40:0x44])[0]
    m = Machine(rom)                                    # no POST: the power-up state
    check(m.r['crtc'].get(0x37, 0) & 0x04,
          'pre-POST CR37 = %02Xh, bit 2 must power up 1 (V2-PCI-1)' % m.r['crtc'].get(0x37, 0))
    for i, v in enumerate((0x11, 0x22, 0x33, 0x44)):
        m.r['crtc'][0x81 + i] = v                       # CR81-CR84 differ from the ROM bytes
    m.mu.reg_write(UC_X86_REG_AX, 0xB10A)               # PCI BIOS: read config dword at DI
    m.mu.reg_write(UC_X86_REG_DI, 0x2C)
    m._intr(m.mu, 0x1A, None)
    ecx = m.mu.reg_read(UC_X86_REG_ECX)
    check(ecx == want_rom,
          'pre-POST INT 1A B10A 2Ch: ECX = %08X, expected the ROM bytes C000:0040-0043 = %08X (V2-PCI-1)'
          % (ecx, want_rom))
    m.r['crtc'][0x37] &= ~0x04                          # as the video BIOS clears it
    check(m._pci_cfg(0x2C) == 0x44332211,
          'PCI 2Ch with CR37 bit 2 = 0: %08X, expected CR81-CR84 = 44332211h (V2-PCI-1)' % m._pci_cfg(0x2C))
    m.post()
    check(not m.r['crtc'].get(0x37, 0) & 0x04,
          'POST left CR37 bit 2 set: %02Xh (the BIOS must clear it, V2-PCI-1)' % m.r['crtc'].get(0x37, 0))
    cr = bytes(m.r['crtc'].get(0x81 + i, 0) for i in range(4))
    check(m._pci_cfg(0x2C) == struct.unpack('<I', cr)[0],
          'post-POST PCI 2Ch = %08X, CR81-CR84 = %s' % (m._pci_cfg(0x2C), cr.hex()))
    check(cr == rom[0x40:0x44],
          'POST copied %s to CR81-CR84, ROM C0040-C0043 = %s' % (cr.hex(), rom[0x40:0x44].hex()))
    return 'pre-POST 2Ch = ROM 40h-43h %s, post-POST = CR81-CR84 %s' % (rom[0x40:0x44].hex(), cr.hex())


def t_tool_locks(c: Ctx) -> str:
    """Issue #225: a viewer run with /V leaves the S3 locks as it found them. The /V register dump
    (common/vdebug.inc vregs) unlocks SR08, CR38 and CR39 for its reads; it puts them back with the
    index registers. Each viewer runs once on the card as POST leaves it (locked) and once with the
    keys open (SR08 = 06h, CR38 = 48h, CR39 = A5h); after it SR08 bits 3-0 (the key; bits 7-4 are
    not stored on the card, T40 bench run on the 764-P) and CR38, CR39 are as before the run. VALIDATE
    and S3TESTS (/G post, with /V) too: VALIDATE unlocks nothing, S3TESTS puts the locks back at its
    end (CONV-8, issue #253)."""
    runs = (('VBESHOW', '101 /S /V'), ('VGASHOW', '03 /S /V'), ('EGASHOW', '10 /S /V'), ('CGASHOW', '04 /S /V'),
            ('VALIDATE', '/S /V /G post'), ('S3TESTS', '/S /V /G post'))
    for tool, args in runs:
        for keys in ((None, None, None), (0x06, 0x48, 0xA5)):
            m = c.machine()
            if keys[0] is not None:
                m.r['seq'][8], m.r['crtc'][0x38], m.r['crtc'][0x39] = keys
            before = (m.r['seq'].get(8, 0) & 0x0F, m.r['crtc'].get(0x38, 0), m.r['crtc'].get(0x39, 0))
            r = m.run_com(c.tool(tool + '.COM'), args)
            check(r.exit == ('exit', 0), '%s %s ended with %s' % (tool, args, r.exit))
            after = (m.r['seq'].get(8, 0) & 0x0F, m.r['crtc'].get(0x38, 0), m.r['crtc'].get(0x39, 0))
            check(after == before, '%s %s: SR08 key, CR38, CR39 %02X %02X %02X after the run, %02X %02X %02X '
                  'before (issue #225)' % ((tool, args) + after + before))
    return '%d tools, locked and open: the S3 locks as found' % len(runs)


def t_tool_cr6f(c: Ctx) -> str:
    """Issue #267: on the STB Powergraph 64 (Trio64V+, CR2F 41h) a read of CR6F leaves CR38 = CR39 = 10h
    until the next POST, whatever is written to them (DEBUG probes T38E and T38F on the card). On the
    Trio64V+ model no tool reads CR6F: VGAREGS and the /V D:REG dump show it as "--". On the other models
    the dumps read it (VGAREGS, and VALIDATE, S3TESTS, VBESHOW with /V), and chipfind (NEXTNAME, DDCREAD)
    only on the Trio64V2, for the DX/GX split. The model counts the CR6F reads."""
    vp, v2 = Machine.chip == 'vplus', Machine.chip == 'v2'
    runs = (('NEXTNAME', '', v2), ('DDCREAD', '', v2), ('VGAREGS', 'T', True), ('S3TESTS', '/S /V /G post', True),
            ('VALIDATE', '/S /V /G post', True), ('VBESHOW', '101 /S /V', True))
    for tool, args, reads in runs:
        m = c.machine()
        m.r['cr6f_reads'] = 0                           # counted from here on: the tools' reads alone
        r = m.run_com(c.tool(tool + '.COM'), args, name=tool + '.COM')
        n = m.r.get('cr6f_reads', 0)
        want = reads and not vp
        check(r.exit is not None and r.exit[0] == 'exit' and (n > 0) == want,
              '%s %s: %d CR6F reads, expected %s (exit %s)' % (tool, args, n, 'some' if want else 'none', r.exit))
        if tool == 'VGAREGS':
            dump = bytes(r.files.get('VGAREGS.TXT', b'')).decode('latin1')
            rows = [l.split() for l in dump.splitlines() if l.startswith(('CR60:', 'CRE0:'))]
            check(len(rows) == 2 and all((row[16] == '--') == vp for row in rows),
                  'VGAREGS: CR6F and CREF %r, expected "--" only on the Trio64V+' % rows)
    return '%d tools: CR6F %s' % (len(runs), 'read by none (V+)' if vp else 'read by the dumps'
                                  + (' and chipfind' if v2 else ''))


def t_sr8_readback(c: Ctx) -> str:
    """T64-REG-1 / #237: on the 86C764X, SR8 bits 7-4 are reserved and do not read back as written
    (06h written reads 46h); the lock key, bits 3-0, reads back as written. The Trio64 model returns
    bits 3-0 as written and bits 7-4 as the card shows them (the observation is from the 764X,
    CR2F 20h, and is applied to the whole trio64 model; a 764P card run can confirm the other CR2F).
    The lock check uses bits 3-0 only, so the lock itself is unaffected (test sr8_lock).
    Trio64 model only (--chip 764, 764x or 764p)."""
    if Machine.chip != 'trio64':
        raise Skip('Trio64 SR8 readback (--chip 764, 764x or 764p)')
    m = c.machine()

    def sr8(v: int) -> int:                                         # write SR8 = v, read it back at 3C5h
        m.r['si'] = 8
        m._out(None, 0x3C5, 1, v, None)
        return m._in(None, 0x3C5, 1, None)

    for v in (0x00, 0x02, 0x06, 0x46, 0xA6, 0xFF):
        rb = sr8(v)
        check(rb & 0x0F == v & 0x0F and rb & 0xF0 == 0x40,
              'SR8 %02Xh reads %02Xh: bits 3-0 must read as written, bits 7-4 as 40h (#237)' % (v, rb))
    check(sr8(0x06) == 0x46, 'SR8 06h reads 46h on the 86C764X (#237)')
    return 'SR8: key bits 3-0 as written, bits 7-4 = 40h (06h -> 46h, #237)'


def t_sr8_lock(c: Ctx) -> str:
    """REG-4: while SR8 does not hold the unlock code xxxx0110b (06h), writes to the extended
    sequencer registers (SR9 and above) are ignored - on every chip model, the Trio64V2 included
    (CLK-3 lists the V2 among the chips whose SR15/SR18 writes need the unlock, and the V2 data
    book does not redefine SR8, so the inherited rule stands). Only bits 3-0 of SR8 are the
    key (bits 7-4 are reserved, T64-REG-1). The model drops a locked write to SR9+ and latches an
    unlocked one, whatever the chip."""
    m = c.machine()

    def sr(i: int, v: int | None = None) -> int:                       # sequencer index i; write v when given, then read back
        m.r['si'] = i
        if v is not None:
            m._out(None, 0x3C5, 1, v, None)
        return m._in(None, 0x3C5, 1, None)

    sr(8, 0x06)                             # unlock
    sr(0x15, 0x5A)                          # SR15 = 5Ah latches while unlocked
    check(sr(0x15) == 0x5A, 'SR15 = 5Ah did not latch with SR8 key 06h')
    sr(8, 0x00)                             # relock (a key bit changed)
    sr(0x15, 0xA5)                          # dropped
    check(sr(0x15) == 0x5A, 'a locked SR15 write latched on the %s model: SR15 = %02Xh (REG-4)'
          % (Machine.chip, sr(0x15)))
    sr(8, 0xF6)                             # bits 7-4 are don't-care: the key is bits 3-0 only
    sr(0x15, 0xA5)
    check(sr(0x15) == 0xA5, 'SR8 = F6h did not unlock (key bits 3-0 only, REG-4)')
    sr(8, 0x00)
    sr(0x15, 0x00)
    return 'locked SR9+ write dropped, unlocked latched, key = bits 3-0 (%s model)' % Machine.chip


# ---------------------------------------------------------------- the ROM's calls one by one
# (from run_tests.py, the former full suite, merged here on 22 November 2026)
import rom_test  # noqa: E402


def _rom_test(fn: Callable[[rom_test.Ctx], object]) -> TestFn:
    """A test of rom_test.py (make vbios-test), on a machine of its own."""
    def run(c: Ctx) -> str:
        rc = rom_test.Ctx(c.rom, None if POST_CACHE_OFF else ROM_POST_CACHE)
        try:
            fn(rc)
        except rom_test.Skip as e:
            raise Skip(str(e))
        return '; '.join(rc.notes)
    return run


def bda(m: Machine, off: int, n: int = 1) -> int:
    """The byte (n=1) or word (n=2) at 0040:off."""
    return int.from_bytes(m.mem(0x400 + off, n), 'little')


# mode: text or graphics, columns, rows, character height, width, height, buffer, refresh (Hz);
# IBM VGA BIOS (the PS/2 modes; 200-line modes double scanned to 400 lines at 70 Hz)
MODES = {
    0x00: ('text', 40, 25, 16, 360, 400, 0xB8000, 70),
    0x01: ('text', 40, 25, 16, 360, 400, 0xB8000, 70),
    0x02: ('text', 80, 25, 16, 720, 400, 0xB8000, 70),
    0x03: ('text', 80, 25, 16, 720, 400, 0xB8000, 70),
    0x04: ('gfx', 40, 25, 8, 320, 200, 0xB8000, 70),
    0x05: ('gfx', 40, 25, 8, 320, 200, 0xB8000, 70),
    0x06: ('gfx', 80, 25, 8, 640, 200, 0xB8000, 70),
    0x07: ('text', 80, 25, 16, 720, 400, 0xB0000, 70),
    0x0D: ('gfx', 40, 25, 8, 320, 200, 0xA0000, 70),
    0x0E: ('gfx', 80, 25, 8, 640, 200, 0xA0000, 70),
    0x0F: ('gfx', 80, 25, 14, 640, 350, 0xA0000, 70),
    0x10: ('gfx', 80, 25, 14, 640, 350, 0xA0000, 70),
    0x11: ('gfx', 80, 30, 16, 640, 480, 0xA0000, 60),
    0x12: ('gfx', 80, 30, 16, 640, 480, 0xA0000, 60),
    0x13: ('gfx', 40, 25, 8, 320, 200, 0xA0000, 70),
}
GR06_BUF = {0: 0xA0000, 1: 0xA0000, 2: 0xB0000, 3: 0xB8000}   # GR06 bits 3-2, the memory map


def geometry(m: Machine) -> tuple[int, int]:
    """The displayed width and height in pixels (text: character cells x dots) the registers give."""
    cr, sr, ar, gr = m.r['crtc'], m.r['seq'], m.r['atc'], m.r['gc']
    gfx = gr.get(6, 0) & 1
    dots = 8 if gfx or sr.get(1, 0) & 1 else 9
    width = (cr.get(1, 0) + 1) * dots // (2 if gfx and ar.get(0x10, 0) & 0x40 else 1)
    ov = cr.get(7, 0)
    vdisp = cr.get(0x12, 0) + ((ov >> 1) & 1) * 256 + ((ov >> 6) & 1) * 512 + 1
    if not gfx:
        return width, vdisp
    msl = cr.get(9, 0)
    rows = vdisp // (2 if msl & 0x80 else 1)
    if cr.get(0x17, 0) & 1:                     # no CGA interleave: every scan line of a row repeats
        rows //= (msl & 0x1F) + 1
    return width, rows


def _mode_test(mode: int) -> TestFn:
    """INT 10h AH=00h for one standard mode: AH=0Fh, the BIOS data area (0040:0049h, 4Ah, 84h,
    85h), text or graphics and the buffer address (GR06, AR10), the resolution the CRTC, sequencer
    and attribute registers give, and the refresh rate of the IBM VGA modes (70 Hz; 60 Hz for the
    480-line modes 11h and 12h)."""
    def run(c: Ctx) -> str:
        kind, cols, rows, ch, width, height, buf, hz = MODES[mode]
        m = c.machine()
        m.int10(mode)
        ax = m.int10(0x0F00)['ax']
        check(ax & 0x7F == mode and ax >> 8 & 0xFF == cols,
              'AH=0Fh: AL %02Xh AH %d, expected mode %02Xh, %d columns' % (ax & 0xFF, ax >> 8 & 0xFF, mode, cols))
        got = (bda(m, 0x49), bda(m, 0x4A, 2), bda(m, 0x84) + 1, bda(m, 0x85, 2))
        check(got == (mode, cols, rows, ch), 'BIOS data: mode %02Xh, %d columns, %d rows, %d scan lines '
              '(expected %02Xh, %d, %d, %d)' % (*got, mode, cols, rows, ch))
        gr6, ar10 = m.r['gc'].get(6, 0), m.r['atc'].get(0x10, 0)
        check(gr6 & 1 == (kind == 'gfx') and ar10 & 1 == (kind == 'gfx'),
              'GR06 %02Xh, AR10 %02Xh: not a %s mode' % (gr6, ar10, kind))
        check(GR06_BUF[gr6 >> 2 & 3] == buf, 'GR06 %02Xh maps %05Xh, expected %05Xh' % (gr6, GR06_BUF[gr6 >> 2 & 3], buf))
        g = geometry(m)
        check(g == (width, height), 'the registers give %dx%d, expected %dx%d' % (*g, width, height))
        f = m.frame()
        check(f[0] is not None and abs(f[0] - hz) < 1.0, 'refresh %s Hz, expected about %d'
              % ('unknown' if f[0] is None else '%.2f' % f[0], hz))
        return '%dx%d %s, %.2f Hz' % (width, height, kind, f[0])
    return run


def ega64(i: int) -> list[int]:
    """The EGA colour i (bits rgbRGB): primary bits add 2Ah, secondary bits 15h."""
    return [(i >> b & 1) * 0x2A + (i >> (b + 3) & 1) * 0x15 for b in (2, 1, 0)]


CGA16 = [ega64(i) for i in (0, 1, 2, 3, 4, 5, 0x14, 7, 0x38, 0x39, 0x3A, 0x3B, 0x3C, 0x3D, 0x3E, 0x3F)]
GREYS = [0x00, 0x05, 0x08, 0x0B, 0x0E, 0x11, 0x14, 0x18, 0x1C, 0x20, 0x24, 0x28, 0x2D, 0x32, 0x38, 0x3F]


def t_dac_mode03(c: Ctx) -> None:
    """A mode 03h set loads the 64 EGA colours into DAC entries 00h-3Fh (each of rgbRGB adds 15h or 2Ah)."""
    m = c.machine()
    m.int10(0x0003)
    bad = ['%02X: %s' % (i, bytes(m.dac[i]).hex()) for i in range(64) if list(m.dac[i]) != ega64(i)]
    check(not bad, '%d entries differ: %s' % (len(bad), ', '.join(bad[:4])))


def t_dac_mode13(c: Ctx) -> None:
    """A mode 13h set loads the 16 CGA colours (00h-0Fh) and 16 greys (10h-1Fh)."""
    m = c.machine()
    m.int10(0x0013)
    want = CGA16 + [[g, g, g] for g in GREYS]
    bad = ['%02X: %s' % (i, bytes(m.dac[i]).hex()) for i in range(32) if list(m.dac[i]) != want[i]]
    check(not bad, '%d entries differ: %s' % (len(bad), ', '.join(bad[:4])))


def t_int10_save_tables(c: Ctx) -> str:
    """The optional tables of the save pointer table at 0040:00A8h, through a RAM copy (B00-12,
    B00-13, B00-15, B00-16; TAB-17 to TAB-25): the dynamic save area gets the mode's AR00-0Fh and
    AR11, the alphanumeric override and the second one (512 characters, SR03) load in mode 03h,
    the graphics override sets INT 43h in mode 12h, the user palette profile overrides AR0Fh, the
    overscan, a DAC entry and the underline; an unlisted mode and default palette loading off
    leave them out."""
    m = c.machine()
    seg, lin = 0x0900, 0x9000
    spt_old = m.mem(0x4A8, 4)
    off, sg = struct.unpack('<HH', spt_old)
    spt = bytearray(m.mem(sg * 16 + off, 0x1C))
    off2, sg2 = struct.unpack_from('<HH', spt, 0x10)
    sec = bytearray(m.mem(sg2 * 16 + off2, 0x1A))
    struct.pack_into('<HHHHHH', spt, 4, 0x100, seg, 0x200, seg, 0x260, seg)
    struct.pack_into('<HH', spt, 0x10, 0x20, seg)
    struct.pack_into('<HHHH', sec, 6, 0x220, seg, 0x240, seg)
    glyph = bytes([0x81, 0x42, 0x24, 0x18] * 4)
    font2 = bytes((k ^ (i * 0x11)) & 0xFF for k in range(256) for i in range(16))
    alpha = struct.pack('<BBHHHHB', 16, 0, 1, 0x41, 0x400, seg, 20) + b'\x03\xFF'
    alpha2 = struct.pack('<BBBHH', 16, 1, 0, 0x1000, seg) + b'\x03\xFF'
    gfx = struct.pack('<BHHH', 30, 16, 0x400, seg) + b'\x12\xFF'
    profile = struct.pack('<B3xHHHHHHHH', 1, 2, 15, 0x300, seg, 1, 5, 0x310, seg) + b'\x03\xFF'
    for a, b in ((0, spt), (0x20, sec), (0x100, b'\xEE' * 256), (0x200, alpha), (0x220, alpha2),
                 (0x240, profile), (0x260, gfx), (0x300, b'\x3A\x05'), (0x310, b'\x11\x22\x33'),
                 (0x400, glyph), (0x1000, font2)):
        m.mu.mem_write(lin + a, bytes(b))
    m.mu.mem_write(0x4A8, struct.pack('<HH', 0, seg))
    m.int10(0x0003)
    cr, sr, ar = m.r['crtc'], m.r['seq'], m.r['atc']
    ibm03 = bytes([0, 1, 2, 3, 4, 5, 0x14, 7, 0x38, 0x39, 0x3A, 0x3B, 0x3C, 0x3D, 0x3E, 0x3F, 0])
    area = m.mem(lin + 0x100, 17)
    check(area == ibm03, 'mode 03h: dynamic save area %s, expected the defaults %s' % (area.hex(), ibm03.hex()))
    p2 = bytes(m.planes[2])
    check(p2[0x41 * 32:0x41 * 32 + 16] == glyph, 'mode 03h: the alphanumeric override glyph is not in block 0')
    check(p2[0x40 * 32:0x40 * 32 + 16] != glyph, 'mode 03h: the override glyph went to code 40h')
    check((bda(m, 0x84), bda(m, 0x85, 2)) == (19, 16), 'mode 03h: 0040:0084h %d, 0085h %d, expected 19, 16'
          % (bda(m, 0x84), bda(m, 0x85, 2)))
    bad = [k for k in range(256) if p2[0x4000 + k * 32:0x4000 + k * 32 + 16] != font2[k * 16:k * 16 + 16]]
    check(not bad, 'mode 03h: %d glyphs of the second override are not in block 1 (first %s)' % (len(bad), bad[:1]))
    check(sr.get(3) == 0x04, 'mode 03h: SR03 %s, expected 04h (block 1 for attribute bit 3)' % sr.get(3))
    check((ar.get(0x0F), ar.get(0x11)) == (0x3A, 0x05), 'mode 03h: profile AR0F %s, AR11 %s, expected 3Ah, 05h'
          % (ar.get(0x0F), ar.get(0x11)))
    check(list(m.dac[5]) == [0x11, 0x22, 0x33], 'mode 03h: profile DAC 05h %s' % list(m.dac[5]))
    check(cr.get(0x14, 0) & 0x1F == 15, 'mode 03h: profile underline CR14 %02Xh, expected line 15' % cr.get(0x14, 0))
    m.int10(0x0012)
    vec = struct.unpack('<HH', m.mem(0x10C, 4))
    check(vec == (0x400, seg), 'mode 12h: INT 43h %04X:%04X, expected the override %04X:0400' % (vec[1], vec[0], seg))
    check((bda(m, 0x84), bda(m, 0x85, 2)) == (29, 16), 'mode 12h: 0040:0084h %d, 0085h %d, expected 29, 16'
          % (bda(m, 0x84), bda(m, 0x85, 2)))
    check(list(m.dac[5]) == ega64(5) and ar.get(0x0F) == 0x3F, 'mode 12h (not listed): the profile was applied')
    m.int10(0x1201, bx=0x31)                    # default palette loading off
    m.mu.mem_write(lin + 0x100, b'\xEE' * 17)
    m.int10(0x0003)
    check(m.mem(lin + 0x100, 17) == b'\xEE' * 17, 'palette loading off: the dynamic save area was written')
    check(list(m.dac[5]) == ega64(5) and ar.get(0x0F) == 0x3F, 'palette loading off: the profile was applied')
    m.int10(0x1200, bx=0x31)
    m.int10(0x0001)
    check(sr.get(3) == 0 and bda(m, 0x84) == 24, 'mode 01h (not listed): SR03 %s, 0040:0084h %d'
          % (sr.get(3), bda(m, 0x84)))
    m.mu.mem_write(0x4A8, spt_old)
    return 'dynamic save area, both text overrides, the graphics override and the profile'


def t_int10_state(c: Ctx) -> None:
    """AH=1Bh in mode 03h: AL = 1Bh and the state block (Ralf Brown's list, table 00040; offset 22h
    holds the rows, 25, as IBM's state blocks do: bios-rules B1B-4)."""
    m = c.machine()
    m.int10(0x0003)
    r = m.int10(0x1B00, bx=0, es=0x0800, di=0)
    check(r['ax'] & 0xFF == 0x1B, 'AH=1Bh: AL %02Xh, not supported' % (r['ax'] & 0xFF))
    b = m.mem(0x8000, 64)
    got = {'mode': b[4], 'columns': struct.unpack_from('<H', b, 5)[0], 'rows': b[0x22],
           'char height': struct.unpack_from('<H', b, 0x23)[0], 'DCC': b[0x25],
           'alternate DCC': b[0x26], 'colours': struct.unpack_from('<H', b, 0x27)[0], 'pages': b[0x29], 'scan lines code': b[0x2A]}
    want = {'mode': 3, 'columns': 80, 'rows': 25, 'char height': 16, 'DCC': 8, 'alternate DCC': 0, 'colours': 16,
            'pages': 8, 'scan lines code': 2}
    bad = ['%s %d (expected %d)' % (k, got[k], v) for k, v in want.items() if got[k] != v]
    check(not bad, 'state block: ' + ', '.join(bad))
    off, seg = struct.unpack_from('<HH', b, 0)
    check(m.mem(seg * 16 + off, 1)[0] & 0x08, 'static functionality table %04X:%04X: mode 03h not listed' % (seg, off))


def t_int10_state_cases(c: Ctx) -> str:
    """AH=1Bh beyond mode 03h (bios-rules B1B-1 to B1B-14, TAB-1 to TAB-7, CONV-9): the static
    functionality table; BX other than 0000h returns as it came; exactly 64 bytes are written; a buffer
    at offset FFF0h wraps in its segment; the scan line code of mode 03h at 200, 350 and 400 lines
    (2Ah); the character blocks after AX=1103h (2Bh, 2Ch, 32h bit 0); the save pointer state with a
    RAM save pointer table (32h); the sequencer and CRTC indexes as found."""
    m = c.machine()

    def state(es: int = 0x0800, di: int = 0, bx: int = 0) -> tuple[int, bytes]:
        for k in range(80):
            m.mu.mem_write(es * 16 + ((di + k) & 0xFFFF), b'\xEE')
        r = m.int10(0x1B00, bx=bx, es=es, di=di)
        return r['ax'] & 0xFF, bytes(m.mem(es * 16 + ((di + k) & 0xFFFF), 1)[0] for k in range(80))

    def chk(name: str, ok: object, detail: str = '') -> None:
        c.sub('int10.state_cases.' + name, 'PASS' if ok else 'FAIL', '' if ok else detail)

    m.int10(0x0003)
    m.r['si'], m.r['ci'] = 0x02, 0x0E
    al, b = state()
    chk('indexes', (m.r['si'], m.r['ci']) == (0x02, 0x0E),
        'SR index %02Xh, CR index %02Xh (02h, 0Eh before)' % (m.r['si'], m.r['ci']))
    chk('64_bytes', al == 0x1B and b[64:] == b'\xEE' * 16, 'AL %02Xh, bytes 40h-4Fh %s' % (al, b[64:].hex(' ')))
    off, seg = struct.unpack_from('<HH', b, 0)
    sft = m.mem(seg * 16 + off, 16)
    want = bytes([0xFF, 0xE0, 0x0F, 0, 0, 0, 0, 0x07, 8, 2, 0xFF, 0x0E, 0, 0, 0x3F, 0])
    chk('static_table', seg == 0xC000 and sft == want, '%04X:%04X %s (%s)' % (seg, off, sft.hex(' '), want.hex(' ')))
    chk('rest', b[0x2B:0x40] == bytes([0, 0, 0x21 | (0x10 if not m.mem(0x487, 1)[0] & 1 else 0)]) + bytes(3) +
        bytes([(m.mem(0x487, 1)[0] >> 5) & 3]) + bytes(14), '2Bh-3Fh %s' % b[0x2B:0x40].hex(' '))
    al1, b1 = state(bx=0x0001)
    chk('bx_not_0', al1 == 0x00 and b1 == b'\xEE' * 80, 'AL %02Xh, %s' % (al1, b1[:8].hex(' ')))
    _, bw = state(di=0xFFF0)
    chk('wrap', bw[:64] == b[:64], 'at FFF0h: %s' % bw[:64].hex(' '))
    codes = {}
    for al_lines, name in ((0x00, 200), (0x01, 350), (0x02, 400)):
        m.int10(0x1200 | al_lines, bx=0x30)
        m.int10(0x0003)
        codes[name] = state()[1][0x2A]
    chk('scan_lines', codes == {200: 0, 350: 1, 400: 2}, 'mode 03h lines: code %s' % codes)
    m.int10(0x1103, bx=0x0004)
    _, bb = state()
    chk('blocks', m.r['seq'].get(3) != 0x04 or (bb[0x2B], bb[0x2C], bb[0x32]) == (0, 1, 1),
        'SR03 %02Xh: 2Bh %02Xh 2Ch %02Xh 32h %02Xh (00h 01h 01h)' % (m.r['seq'].get(3, 0), bb[0x2B], bb[0x2C], bb[0x32]))
    m.int10(0x0003)
    spt_old = m.mem(0x4A8, 4)
    off, seg = struct.unpack_from('<HH', spt_old)
    spt = bytearray(m.mem(seg * 16 + off, 28))
    struct.pack_into('<HH', spt, 0x04, 0x0000, 0x0A00)   # a dynamic save area
    struct.pack_into('<HH', spt, 0x0C, 0x0000, 0x0A10)   # a graphics font override
    m.mu.mem_write(0x9000, bytes(spt))
    m.mu.mem_write(0x4A8, struct.pack('<HH', 0x0000, 0x0900))
    _, bs = state()
    m.mu.mem_write(0x4A8, spt_old)
    chk('save_ptr_state', bs[0x32] == 0x0A and b[0x32] == 0x00, '32h %02Xh with the RAM table (0Ah), %02Xh with the ROM\'s (00h)'
        % (bs[0x32], b[0x32]))
    return '64 bytes, static table, scan lines, blocks, save pointer state'


# the graphics modes: their colours (the highest colour value), pages, and the colour bits AH=0Dh
# returns of a value written (2 bits in 04h/05h, 1 in 06h, 4 planes in 0Dh-12h, 8 bits in 13h)
GFX_MODES = {0x04: (3, 1, 0x03), 0x05: (3, 1, 0x03), 0x06: (1, 1, 0x01), 0x0D: (15, 8, 0x0F),
             0x0E: (15, 4, 0x0F), 0x0F: (5, 2, 0x0F), 0x10: (15, 2, 0x0F), 0x11: (1, 1, 0x0F),
             0x12: (15, 1, 0x0F), 0x13: (255, 1, 0xFF)}


def t_int10_pixel(c: Ctx) -> None:
    """AH=0Ch writes and AH=0Dh reads pixels in every graphics mode (B0C-1 to B0C-6, B0D-1, B0D-2):
    at three places, the colour bits the mode keeps (0Dh-12h: 4 planes, B0C-4; 04h/05h: 2 bits,
    06h: 1 bit, B0C-3; 13h: 8 bits, B0C-2), AL bit 7 XORing the colour in (B0C-5, not in 13h), the
    neighbours of a pixel unchanged, and page BH in mode 0Dh (B0C-6, B0D-2). In mode 03h both do
    nothing (B0C-7: not defined there; the project's choice is no change)."""
    m = c.machine()
    for mode, (top, pages, bits) in GFX_MODES.items():
        _, _, _, _, w, h, _, _ = MODES[mode]
        m.int10(mode)
        check(bda(m, 0x49) == mode, 'mode %02Xh was not set' % mode)
        for x, y, col in ((0, 0, 1), (w // 2 + 1, h // 3, top), (w - 1, h - 1, 2), (5, 7, 0xFE)):
            m.int10(0x0C00 | (col & 0x7F if mode != 0x13 else col), cx=x, dx=y)
            got = m.int10(0x0D00, cx=x, dx=y)['ax'] & 0xFF
            want = (col & 0x7F if mode != 0x13 else col) & bits
            check(got == want, 'mode %02Xh pixel %d,%d: wrote %02Xh, read %02Xh, not %02Xh' % (mode, x, y, col, got, want))
        for x in (4, 6):
            check(m.int10(0x0D00, cx=x, dx=7)['ax'] & 0xFF == 0, 'mode %02Xh: AH=0Ch at 5,7 changed %d,7' % (mode, x))
        if mode != 0x13:
            m.int10(0x0C00 | 0x80 | (3 & bits), cx=5, dx=7)
            got = m.int10(0x0D00, cx=5, dx=7)['ax'] & 0xFF
            want = (0x7E & bits) ^ (3 & bits)
            check(got == want, 'mode %02Xh XOR: read %02Xh, not %02Xh' % (mode, got, want))
    m.int10(0x0D)
    m.int10(0x0C05, bx=0x0100, cx=3, dx=4)
    check(m.int10(0x0D00, bx=0x0100, cx=3, dx=4)['ax'] & 0xFF == 5, 'mode 0Dh: the pixel of page 1 does not read back')
    check(m.int10(0x0D00, bx=0, cx=3, dx=4)['ax'] & 0xFF == 0, 'mode 0Dh: AH=0Ch on page 1 wrote page 0')
    m.int10(0x03)
    before = m.mem(0xB8000, 4000)
    r = m.int10(0x0D00, cx=3, dx=4)
    m.int10(0x0C0F, cx=3, dx=4)
    check(m.mem(0xB8000, 4000) == before and r['ax'] & 0xFFFF == 0x0D00, 'mode 03h: AH=0Ch/0Dh changed something')


def t_int10_gfx_text(c: Ctx) -> None:
    """The text calls in every graphics mode (gfx.inc, gfx_cga.inc, gfx_planar.inc, gfx_256.inc): AH=0Eh
    draws at the cursor and moves it (B0E-1, B0E-4), and AH=08h reads the characters back (B08-2);
    AH=09h with a count draws to the right and leaves the cursor (B09-1, B09-9); written twice with
    BL bit 7 the cell is blank again (B09-7, not in 13h); AH=06h/07h move a character up and down a
    row (B06-6) and blank what comes in (AH=08h reads 00h, B08-4); AH=0Eh at the end of the last row
    wraps and scrolls (B0E-5, B0E-10); AH=13h writes a string and leaves the cursor after it (B13-6,
    B13-7). CGA: a glyph's 8 lines go to both halves of B800h (Ferraro 7.4.3), and codes 80h-FFh come
    from INT 1Fh (B09-5, B08-3: a pattern of our own installed there). Pages: in 0Dh, 0Eh and 10h
    AH=09h and 08h use page BH (B09-10), and AH=05h sets the active page, 0040:004Eh and the start
    address in bytes (B05-1), where AH=0Eh then writes (B0E-2)."""
    m = c.machine()
    for mode, (top, pages, bits) in GFX_MODES.items():
        m.int10(mode)
        cols, last = bda(m, 0x4A, 2), bda(m, 0x84)
        col = 0x0F if mode == 0x13 else top
        def at(row: int, column: int, page: int = 0) -> int:
            m.int10(0x0200, bx=page << 8, dx=(row << 8) | column)
            return m.int10(0x0800, bx=page << 8)['ax'] & 0xFF
        for ch in b'Hi':
            m.int10(0x0E00 | ch, bx=col)
        check(bda(m, 0x50, 2) == 0x0002, 'mode %02Xh AH=0Eh: cursor %04X, not 0002' % (mode, bda(m, 0x50, 2)))
        check((at(0, 0), at(0, 1)) == (0x48, 0x69), 'mode %02Xh AH=0Eh, 08h: read %02Xh %02Xh, not H i' % (mode, at(0, 0), at(0, 1)))
        m.int10(0x0200, dx=0x0203)
        m.int10(0x0941, bx=col, cx=3)
        check(bda(m, 0x50, 2) == 0x0203, 'mode %02Xh AH=09h moved the cursor' % mode)
        check([at(2, k) for k in (2, 3, 4, 5, 6)] == [0, 0x41, 0x41, 0x41, 0], 'mode %02Xh AH=09h CX=3: row 2 reads %s'
              % (mode, [hex(at(2, k)) for k in range(2, 7)]))
        if mode != 0x13:
            m.int10(0x0200, dx=0x0300)
            for _ in range(2):
                m.int10(0x0A5A, bx=0x80 | col, cx=1)
            check(at(3, 0) == 0, 'mode %02Xh AH=0Ah XOR twice: the cell reads %02Xh, not 00h' % (mode, at(3, 0)))
        m.int10(0x0200, dx=0x0405)
        m.int10(0x0958, bx=col, cx=1)
        m.int10(0x0601, cx=0, dx=(last << 8) | (cols - 1))
        check((at(3, 5), at(4, 5)) == (0x58, 0), 'mode %02Xh AH=06h: X read %02Xh %02Xh' % (mode, at(3, 5), at(4, 5)))
        m.int10(0x0702, cx=0, dx=(last << 8) | (cols - 1))
        got = (at(1, 5), at(3, 5), at(5, 5), at(0, 0))      # rows 0-1 come in blank; A (row 1) and X down 2
        check(got == (0, 0x41, 0x58, 0), 'mode %02Xh AH=07h: read %s' % (mode, ' '.join('%02Xh' % x for x in got)))
        m.int10(0x0200, dx=(last << 8) | (cols - 1))
        m.int10(0x0E51, bx=col)
        m.int10(0x0E52, bx=col)
        check(bda(m, 0x50, 2) == (last << 8) | 1 and at(last, 0) == 0x52 and at(last - 1, cols - 1) == 0x51,
              'mode %02Xh AH=0Eh at the end of the last row: no wrap and scroll' % mode)
        m.mu.mem_write(0x7000, b'AB\r\nC')
        m.int10(0x1301, bx=col, cx=5, dx=0x0700, es=0x0700, bp=0)
        cursor = bda(m, 0x50, 2)                            # before at() moves it
        got13 = (at(7, 0), at(7, 1), at(8, 0))
        check(got13 == (0x41, 0x42, 0x43) and cursor == 0x0801,
              'mode %02Xh AH=13h: read %02Xh %02Xh %02Xh, cursor %04X' % ((mode,) + got13 + (cursor,)))
        if mode in (0x04, 0x05, 0x06):
            glyph = bytes([0x81, 0x42, 0x24, 0x18, 0x18, 0x24, 0x42, 0x81])
            m.mu.mem_write(0x7800, glyph)
            old1f = m.mem(0x7C, 4)
            m.mu.mem_write(0x7C, struct.pack('<HH', 0x7800, 0))     # INT 1Fh: code 80h is the glyph
            m.int10(mode)
            m.int10(0x0980, bx=1, cx=1)
            lines = [m.mem(0xB8000 + (k & 1) * 0x2000 + (k >> 1) * 80, 1 if mode == 6 else 2) for k in range(8)]
            if mode == 6:
                want = [bytes([g]) for g in glyph]
            else:
                def spread(n: int) -> int:
                    return sum(((n >> b) & 1) << (2 * b) for b in range(4))
                want = [bytes([spread(g >> 4), spread(g & 15)]) for g in glyph]
            check(lines == want, 'mode %02Xh code 80h from INT 1Fh in colour 1: lines %s, not %s'
                  % (mode, ' '.join(x.hex() for x in lines), ' '.join(x.hex() for x in want)))
            check(at(0, 0) == 0x80, 'mode %02Xh AH=08h: the INT 1Fh glyph reads %02Xh, not 80h' % (mode, at(0, 0)))
            m.mu.mem_write(0x7C, old1f)
        if pages > 1:
            m.int10(mode)
            m.int10(0x0200, bx=0x0100, dx=0x0102)
            m.int10(0x0950, bx=0x0100 | col, cx=1)
            check((at(1, 2, 1), at(1, 2, 0)) == (0x50, 0), 'mode %02Xh AH=09h BH=1: pages read %02Xh %02Xh'
                  % (mode, at(1, 2, 1), at(1, 2, 0)))
            m.int10(0x0501)
            size = bda(m, 0x4C, 2)
            cr = m.r['crtc']
            check((bda(m, 0x62), bda(m, 0x4E, 2), cr.get(0x0C, 0) << 8 | cr.get(0x0D, 0)) == (1, size, size),
                  'mode %02Xh AH=05h 1: page %d start %04X CR0C/0D %04X, page length %04X'
                  % (mode, bda(m, 0x62), bda(m, 0x4E, 2), cr.get(0x0C, 0) << 8 | cr.get(0x0D, 0), size))
            m.int10(0x0200, bx=0x0100, dx=0x0300)
            m.int10(0x0E54, bx=col)
            check((at(3, 0, 1), at(3, 0, 0)) == (0x54, 0), 'mode %02Xh AH=0Eh on active page 1: pages read %02Xh %02Xh'
                  % (mode, at(3, 0, 1), at(3, 0, 0)))


def t_int10_mono_colour(c: Ctx) -> None:
    """AH=09h in the 2-colour modes 06h and 11h (B09-12): BL bits 6-0 do not change the drawing, so a
    character written with BL = 00h, 01h or 02h shows and AH=08h reads it back; its pixels (AH=0Dh)
    are the foreground, 1 in 06h and 0Fh in 11h (every plane), or 0. BL = 81h at the same cell XORs
    the same foreground away (B09-7), and AH=0Ah draws as AH=09h (B0A-2). Issue #88."""
    m = c.machine()
    for mode, fg in ((0x06, 0x01), (0x11, 0x0F)):
        height = 8 if mode == 0x06 else 16
        for ah, bl in ((0x09, 0x00), (0x09, 0x01), (0x09, 0x02), (0x0A, 0x00), (0x09, 0x7E)):
            m.int10(mode)
            m.int10(0x0200, dx=0)
            m.int10((ah << 8) | 0x41, bx=bl, cx=1)
            m.int10(0x0200, dx=0)
            got = m.int10(0x0800)['ax'] & 0xFF
            check(got == 0x41, 'mode %02Xh AH=%02Xh BL=%02Xh: AH=08h reads %02Xh, not 41h' % (mode, ah, bl, got))
            pix = {m.int10(0x0D00, cx=x, dx=y)['ax'] & 0xFF for y in range(height) for x in range(8)}
            check(pix == {0, fg}, 'mode %02Xh AH=%02Xh BL=%02Xh: pixel values %s, not 00h and %02Xh'
                  % (mode, ah, bl, ' '.join('%02Xh' % v for v in sorted(pix)), fg))
            m.int10(0x0941, bx=0x81, cx=1)
            m.int10(0x0200, dx=0)
            got = m.int10(0x0800)['ax'] & 0xFF
            check(got == 0, 'mode %02Xh BL=%02Xh then 81h: AH=08h reads %02Xh, not 00h' % (mode, bl, got))


def t_int10_gfx_page0(c: Ctx) -> None:
    """AH=09h in the one-page graphics modes 04h, 05h, 06h, 11h, 12h and 13h writes at the cursor of
    page 0 whatever BH holds, and nowhere else (B09-1, B09-10): with page 0's cursor at row 2 column 3,
    page 1's at 5/7 and page 2's at 10/11, BH = 01h and 02h draw the cell at 2/3 only, and AH=08h with
    the same BH reads it back there (project choice, gfx_cursor). Mode 13h: the background pixels take
    colour BH (01h, 05h), the glyph's colour BL (B09-13); AH=0Eh still draws its background in colour 0.
    Issue #189 group F."""
    m = c.machine()
    for mode in (0x04, 0x05, 0x06, 0x11, 0x12, 0x13):
        for bh in (0x01, 0x02, 0x05):
            m.int10(mode)
            for page, pos in ((0, 0x0203), (1, 0x0507), (2, 0x0A0B)):
                m.int10(0x0200, bx=page << 8, dx=pos)
            before = m.mem(0xA0000, 0x10000) + m.mem(0xB8000, 0x4000)
            m.int10(0x0941, bx=bh << 8 | 0x03, cx=1)
            after = m.mem(0xA0000, 0x10000) + m.mem(0xB8000, 0x4000)
            if mode == 0x13:
                seg, off = struct.unpack('<HH', m.mem(0x10C, 4))[::-1]
                glyph = m.mem(seg * 16 + off + 0x41 * 8, 8)
                want = bytes(0x03 if g << b & 0x80 else bh for g in glyph for b in range(8))
                cell = b''.join(m.mem(0xA0000 + (2 * 8 + k) * 320 + 3 * 8, 8) for k in range(8))
                check(cell == want, 'mode 13h AH=09h BL=03h BH=%02Xh: the cell at 2/3 is %s, not %s (B09-13)'
                      % (bh, cell.hex(), want.hex()))
                changed = [k for k in range(0x10000) if before[k] != after[k]]
                inside = all(2 * 8 <= k // 320 < 3 * 8 and 3 * 8 <= k % 320 < 4 * 8 for k in changed)
                check(inside, 'mode 13h AH=09h BH=%02Xh wrote outside the cell at 2/3 (B09-10)' % bh)
                continue
            m.int10(0x0200, dx=0x0203)
            read = m.int10(0x0800, bx=bh << 8)['ax'] & 0xFF
            m.int10(mode)
            m.int10(0x0200, dx=0x0203)
            m.int10(0x0941, bx=0x0003, cx=1)
            page0 = m.mem(0xA0000, 0x10000) + m.mem(0xB8000, 0x4000)
            check(after == page0, 'mode %02Xh AH=09h BH=%02Xh: not the cell at the cursor of page 0 only (B09-10)'
                  % (mode, bh))
            check(read == 0x41, 'mode %02Xh AH=08h BH=%02Xh at 2/3: %02Xh, not 41h' % (mode, bh, read))
    m.int10(0x13)
    m.int10(0x0E41, bx=0x0003)
    cell = b''.join(m.mem(0xA0000 + k * 320, 8) for k in range(8))
    check(set(cell) == {0x00, 0x03}, 'mode 13h AH=0Eh BL=03h: the cell holds %s, not colours 00h and 03h'
          % sorted(set(cell)))

def t_int10_cursor_off(c: Ctx) -> None:
    """AH=01h with CH bits 6-5 = 01b hides the cursor with CR0Ah/CR0Bh = 1Eh/00h whatever the rest of CX,
    with cursor emulation on and off, in modes 03h and 07h; 10b and 11b go to CR0Ah/CR0Bh as given, not
    scaled; 0040:0060h keeps CX as given (B01-7, B01-2). 0607h is still scaled with emulation on
    (B01-4). Issue #89."""
    m = c.machine()
    for emul in (0x00, 0x01):
        for mode in (0x03, 0x07):
            m.int10(0x1200 | emul, bx=0x34)
            m.int10(mode)
            cr = m.r['crtc']
            cases = [(cx, 0x1E00) for cx in (0x2000, 0x2607, 0x2F0F, 0x3F00)]
            cases += [(cx, cx) for cx in (0x4607, 0x6000, 0x7F1F)]
            for cx, want in cases:
                m.int10(0x0100, cx=cx)
                got = cr.get(0x0A, 0) << 8 | cr.get(0x0B, 0)
                check(got == want and bda(m, 0x60, 2) == cx, 'emulation %s, mode %02Xh, CX=%04X: CR0A/0B %04X, '
                      '0040:0060h %04X; expected %04X and %04X' % ('off' if emul else 'on', mode, cx, got,
                                                                    bda(m, 0x60, 2), want, cx))
            m.int10(0x0100, cx=0x0607)
            got = cr.get(0x0A, 0) << 8 | cr.get(0x0B, 0)
            h = bda(m, 0x85)
            want = 0x0607 if emul else (h - 3) << 8 | (h - 2)
            check(got == want, 'emulation %s, mode %02Xh, CX=0607h: CR0A/0B %04X, expected %04X'
                  % ('off' if emul else 'on', mode, got, want))
    m.int10(0x1200, bx=0x34)



def t_int10_cursor_emulate(c: Ctx) -> None:
    """AH=01h with cursor emulation on (AX=1200h BL=34h) in mode 03h at 200, 350 and 400 lines, in
    80x50 (AX=1112h, 8 lines) and in mode 07h at 400 lines: CR0Ah/CR0Bh get the adjustments of B01-5 in
    an 8-line cell too, a shape ending on the last line of an 8- or 16-line cell is kept (B01-9), a
    start above a non-zero end becomes CL / the last line (B01-10), and 0607h stays 0D0Eh at 16 lines
    and 0B0Ch at 14 (B00-18). 0040:0060h keeps CX as given (B01-2). Issue #189 group B."""
    m = c.machine()
    keep = [0x0E0F, 0x0F0F] + [ch << 8 | 0x0F for ch in (*range(0x03, 0x08), *range(0x09, 0x0D))]
    eight = [(0x0104, 0x0107), (0x0005, 0x0007), (0x0306, 0x0407), (0x0D0E, 0x0607), (0x0E0F, 0x0607),
             (0x0004, 0x0007), (0x0506, 0x0607), (0x0607, 0x0607), (0x0307, 0x0307), (0x0201, 0x0107)]
    sixteen = [(cx, cx) for cx in keep] + [(0x0201, 0x010F), (0x0706, 0x060F), (0x0F08, 0x080F),
                                            (0x1F10, 0x100F), (0x0607, 0x0D0E), (0x0500, 0x0500)]
    setups = [('mode 03h, 200 lines', 0x00, 0x03, False, eight),
              ('mode 03h, 80x50', 0x02, 0x03, True, eight),
              ('mode 03h, 350 lines', 0x01, 0x03, False, [(0x0201, 0x010D), (0x0607, 0x0B0C), (0x0103, 0x0103)]),
              ('mode 03h, 400 lines', 0x02, 0x03, False, sixteen),
              ('mode 07h, 400 lines', 0x02, 0x07, False, [(cx, cx) for cx in keep] + [(0x0201, 0x010F)])]
    m.int10(0x1200, bx=0x34)
    for name, lines, mode, font8, cases in setups:
        m.int10(0x1200 | lines, bx=0x30)
        m.int10(mode)
        if font8:
            m.int10(0x1112, bx=0x0000)
        cr = m.r['crtc']
        for cx, want in cases:
            m.int10(0x0100, cx=cx)
            got = cr.get(0x0A, 0) << 8 | cr.get(0x0B, 0)
            check(got == want and bda(m, 0x60, 2) == cx, '%s (cell %d), CX=%04X: CR0A/0B %04X, 0040:0060h %04X; '
                  'expected %04X and %04X' % (name, bda(m, 0x85), cx, got, bda(m, 0x60, 2), want, cx))
    m.int10(0x1202, bx=0x30)
    m.int10(0x03)

def t_int10_cga_palette(c: Ctx) -> None:
    """AH=0Bh (B0B-1 to B0B-7): 0040:0066h takes BL bits 4-0 (BH=00h) or bit 0 as bit 5 (BH=01h);
    mode 03h: the border AR11 only, in RGBI coding (B0B-2, B0B-3); mode 04h: after the mode set
    palette 1 with intensity, BH=01h BL=00h gives AR01-03 = 12h/14h/16h (B0B-6), BH=00h BL=01h the
    background AR00 and the border AR11 = 01h and AR01-03 without intensity, 02h/04h/06h (B0B-4,
    B0B-5), BH=01h BL=01h palette 1, 03h/05h/07h; mode 06h: BH=00h sets the foreground AR01 only;
    mode 0Dh: BH=00h sets AR00 and AR11 and BH=01h no attribute register (project choices,
    palette.inc); BH=02h changes nothing; mode 05h: the same palettes as 04h (B0B-13)."""
    m = c.machine()
    def regs(*ns: int) -> tuple[int, ...]:
        return tuple(m.r['atc'].get(n, 0) for n in ns)
    m.int10(0x03)
    ar00 = regs(0)
    m.int10(0x0B00, bx=0x000C)
    check(regs(0x11) == (0x14,) and regs(0) == ar00 and bda(m, 0x66) & 0x1F == 0x0C,
          'mode 03h BH=00h BL=0Ch: AR11 %02Xh AR00 %02Xh 0066h %02Xh' % (regs(0x11)[0], regs(0)[0], bda(m, 0x66)))
    m.int10(0x04)
    m.int10(0x0B00, bx=0x0100)
    check(regs(1, 2, 3) == (0x12, 0x14, 0x16) and bda(m, 0x66) == 0x10, 'mode 04h BH=01h BL=00h: AR01-03 %s 0066h %02Xh'
          % (regs(1, 2, 3), bda(m, 0x66)))
    m.int10(0x0B00, bx=0x0001)
    check(regs(0, 0x11, 1, 2, 3) == (0x01, 0x01, 0x02, 0x04, 0x06) and bda(m, 0x66) == 0x01,
          'mode 04h BH=00h BL=01h: AR00 AR11 AR01-03 %s 0066h %02Xh' % (regs(0, 0x11, 1, 2, 3), bda(m, 0x66)))
    m.int10(0x0B00, bx=0x0101)
    check(regs(0, 0x11, 1, 2, 3) == (0x01, 0x01, 0x03, 0x05, 0x07) and bda(m, 0x66) == 0x21,
          'mode 04h BH=01h BL=01h: AR00 AR11 AR01-03 %s 0066h %02Xh' % (regs(0, 0x11, 1, 2, 3), bda(m, 0x66)))
    m.int10(0x05)                                       # B0B-13: 05h acts exactly as 04h
    got5 = [regs(1, 2, 3)]
    for bx in (0x0100, 0x0001, 0x0101, 0x0010):
        m.int10(0x0B00, bx=bx)
        got5.append(regs(1, 2, 3))
    want5 = [(0x13, 0x15, 0x17), (0x12, 0x14, 0x16), (0x02, 0x04, 0x06), (0x03, 0x05, 0x07), (0x13, 0x15, 0x17)]
    check(got5 == want5, 'mode 05h (B0B-13): AR01-03 after the mode set, BH=01h BL=00h, BH=00h BL=01h, '
          'BH=01h BL=01h, BH=00h BL=10h: %s, expected %s as in 04h' % (got5, want5))
    m.int10(0x04)
    m.int10(0x0B00, bx=0x0101)
    before = (regs(*range(0x15)), bda(m, 0x66))
    m.int10(0x0B00, bx=0x0207)
    check((regs(*range(0x15)), bda(m, 0x66)) == before, 'mode 04h BH=02h changed something')
    m.int10(0x06)
    a00, a11 = regs(0, 0x11)
    m.int10(0x0B00, bx=0x000A)
    check(regs(1) == (0x12,) and regs(0, 0x11) == (a00, a11),
          'mode 06h BH=00h BL=0Ah: AR01 %02Xh (not 12h), AR00 AR11 %s (were %s)' % (regs(1)[0], regs(0, 0x11), (a00, a11)))
    m.int10(0x0D)
    a01 = regs(1)
    m.int10(0x0B00, bx=0x0009)
    m.int10(0x0B00, bx=0x0101)
    check(regs(0, 0x11) == (0x11, 0x11) and regs(1) == a01 and bda(m, 0x66) & 0x3F == 0x29,
          'mode 0Dh: AR00 AR11 %s AR01 %02Xh 0066h %02Xh' % (regs(0, 0x11), regs(1)[0], bda(m, 0x66)))


def vbe_far(m: Machine, ptr: tuple[int, int], bx: int, dx: int, ds: int = 0x1234, es: int = 0x5678) -> dict[str, int]:
    """A far CALL to the VBE window function at ptr (segment, offset) from a stub at 0000:7D60, with
    BX, DX and odd DS and ES; returns the registers after it (VBE-56)."""
    mu = m.mu
    seg, off = ptr
    mu.mem_write(0x7D60, bytes([0x9A]) + struct.pack('<HH', off, seg) + b'\xF4')
    for reg, v in ((UC_X86_REG_EAX, 0xA5A50000), (UC_X86_REG_EBX, 0x11110000 | bx), (UC_X86_REG_ECX, 0x22223333),
                   (UC_X86_REG_EDX, 0x44440000 | dx), (UC_X86_REG_ESI, 0x55556666), (UC_X86_REG_EDI, 0x77778888),
                   (UC_X86_REG_EBP, 0x9999AAAA), (UC_X86_REG_CS, 0), (UC_X86_REG_SS, 0), (UC_X86_REG_SP, 0x7000),
                   (UC_X86_REG_DS, ds), (UC_X86_REG_ES, es), (UC_X86_REG_EFLAGS, 0x002)):
        mu.reg_write(reg, v)
    mu.emu_start(0x7D60, 0x7D65, count=Machine.call_limit)
    check(mu.reg_read(UC_X86_REG_IP) == 0x7D65, 'window function: did not return to the caller')
    return {k: mu.reg_read(v) for k, v in (('eax', UC_X86_REG_EAX), ('ebx', UC_X86_REG_EBX), ('ecx', UC_X86_REG_ECX),
                                            ('edx', UC_X86_REG_EDX), ('esi', UC_X86_REG_ESI), ('edi', UC_X86_REG_EDI),
                                            ('ebp', UC_X86_REG_EBP), ('ds', UC_X86_REG_DS), ('es', UC_X86_REG_ES),
                                            ('flags', UC_X86_REG_EFLAGS))}


def outw(m: Machine, port: int, val: int) -> None:
    """A program's own 16-bit OUT, from a stub at 0000:7D70 (the model sees it as the card would)."""
    mu = m.mu
    mu.mem_write(0x7D70, bytes([0xEF, 0xF4]))
    mu.reg_write(UC_X86_REG_DX, port)
    mu.reg_write(UC_X86_REG_AX, val)
    for reg, v in ((UC_X86_REG_CS, 0), (UC_X86_REG_SS, 0), (UC_X86_REG_SP, 0x7000), (UC_X86_REG_EFLAGS, 0x202)):
        mu.reg_write(reg, v)
    mu.emu_start(0x7D70, 0x7D71, count=10)


def vbe_bank(m: Machine) -> int:
    """The effective 64 KB bank in the window: CR6A bits 5-0, else CR35 bits 3-0 and CR51 bits 3-2
    (T32/64 CR31/35/51/6A; spec C VBE-55)."""
    cr = m.r['crtc']
    return cr.get(0x6A, 0) & 0x3F or (cr.get(0x35, 0) & 0x0F) | ((cr.get(0x51, 0) >> 2) & 3) << 4


def s3_keys(m: Machine) -> tuple[int, int, int, int, int]:
    """SR08, CR38, CR39, the sequencer and CRTC indexes (CONV-8, CONV-9, VBE-5)."""
    return (m.r['seq'].get(8, 0), m.r['crtc'].get(0x38, 0), m.r['crtc'].get(0x39, 0), m.r['si'], m.r['ci'])


def _vbe_4f00(m: Machine, blocks: int) -> None:
    """VBE-20 to VBE-27 and VBE-10 for t_vbe: the 4F00h block."""
    # VBE-20 to VBE-27: 4F00h, a buffer that crosses FFFFh and holds 'VBE2' (no 512-byte block)
    m.mu.mem_write(0x8000 + 0xFF80, b'VBE2' + b'\xEE' * 0x17C)      # the block, and past FFFFh unwrapped
    m.mu.mem_write(0x8000, b'\xEE' * 0x200)                          # the wrapped part and past it
    before = vga_state(m)
    r = m.int10(0x4F00, es=0x0800, di=0xFF80)
    check(r['ax'] == 0x004F and r['es'] == 0x0800, 'VBE-20: 4F00h AX %04X ES %04X' % (r['ax'], r['es']))
    b = m.mem(0x8000 + 0xFF80, 0x80) + m.mem(0x8000, 0x80)
    check(m.mem(0x8000 + 0x80, 0x180) == b'\xEE' * 0x180 and m.mem(0x18000, 0x100) == b'\xEE' * 0x100,
          'VBE-21: 4F00h wrote past 256 bytes, or did not wrap at FFFFh')
    check(b[:4] == b'VESA' and struct.unpack_from('<H', b, 4)[0] == 0x0102, 'VBE-22: %r version %04X' % (b[:4], struct.unpack_from('<H', b, 4)[0]))
    off, seg = struct.unpack_from('<HH', b, 6)
    oem = m.mem(seg * 16 + off, 64).split(b'\0')[0]
    check(seg == 0xC000 and b'Trio64' in oem and b'S3' in oem, 'VBE-23: OEM string %04X:%04X %r' % (seg, off, oem))
    check(struct.unpack_from('<I', b, 0x0A)[0] == 0, 'VBE-24: capabilities %08X' % struct.unpack_from('<I', b, 0x0A)[0])
    off, seg = struct.unpack_from('<HH', b, 0x0E)
    lst = tuple(vesa_listed(m, 64))
    check(seg == 0xC000 and lst == tuple(VBE12_LISTED), 'VBE-10, VBE-25: mode list at %04X:%04X %s' % (
        seg, off, ' '.join('%03X' % v for v in lst)))
    check(struct.unpack_from('<H', b, 0x12)[0] == blocks, 'VBE-26: TotalMemory %d, expected %d' % (struct.unpack_from('<H', b, 0x12)[0], blocks))
    check(b[0x14:] == bytes(0xEC), 'VBE-21: reserved bytes 14h-FFh not 00h')
    check(vga_state(m) == before, 'VBE-27: 4F00h changed the video state')


def _vbe_4f01(m: Machine, mb: int) -> tuple[int, int]:
    """VBE-30 to VBE-37 for t_vbe: the 4F01h blocks and the refused numbers; returns the
    window function pointer (segment, offset)."""
    # VBE-30 to VBE-37: 4F01h
    pages = {0x100: (mb << 20) // 256000 - 1, 0x101: (mb << 20) // 307200 - 1}
    for cx, attr, y in ((0x101, 0x1F, 480), (0x100, 0x1F, 400), (0x8101, 0x1F, 480)):  # D2 = 1 (issue #74)
        m.mu.mem_write(0x9000, b'\xEE' * 0x200)
        r = m.int10(0x4F01, cx=cx, es=0x0900, di=0)
        i = m.mem(0x9000, 0x200)
        check(r['ax'] == 0x004F and (r['cx'], r['es']) == (cx, 0x0900), 'VBE-30: 4F01h CX=%04X AX %04X' % (cx, r['ax']))
        check(i[0x100:] == b'\xEE' * 0x100, 'VBE-30: 4F01h CX=%04X wrote past 256 bytes' % cx)
        check(struct.unpack_from('<H', i, 0)[0] == attr, 'VBE-31: %04Xh ModeAttributes %04X, expected %04X' % (cx, struct.unpack_from('<H', i, 0)[0], attr))
        wa, wb, gran, size, sa, sb = struct.unpack_from('<BBHHHH', i, 2)
        check((wa, wb, gran, size, sa, sb) == (7, 0, 64, 64, 0xA000, 0), 'VBE-32: %04Xh window fields %s' % (cx, (wa, wb, gran, size, hex(sa), sb)))
        check(struct.unpack_from('<HHH', i, 0x10) == (640, 640, y) and tuple(i[0x16:0x1D]) == (8, 16, 1, 8, 1, 4, 0),
              '%04Xh: geometry %s %s' % (cx, struct.unpack_from('<HHH', i, 0x10), tuple(i[0x16:0x1D])))
        check(i[0x17] == 16, 'VBE-33: %04Xh YCharSize %d' % (cx, i[0x17]))
        check(i[0x1D] == min(255, pages[cx & 0x1FF]), 'VBE-34: %04Xh pages %d, expected %d' % (cx, i[0x1D], pages[cx & 0x1FF]))
        check(i[0x1E] == 1 and i[0x1F:0x27] == bytes(8), 'VBE-35: %04Xh colour fields %s' % (cx, i[0x1E:0x27].hex()))
        check(i[0x27] == 0 and i[0x28:0x100] == bytes(0xD8), 'VBE-36: %04Xh DirectColorModeInfo / reserved not 0' % cx)
        off, seg = struct.unpack_from('<HH', i, 0x0C)
        check(seg == 0xC000 and off, 'VBE-37: %04Xh WinFuncPtr %04X:%04X' % (cx, seg, off))
        winfunc = (seg, off)
    for cx in (0x0106, 0x0118, 0x0119, 0x011B, 0x0000, 0x0013, 0x017F, 0x0301, 0x4101):
        m.mu.mem_write(0x9000, b'\xEE' * 0x100)
        r = m.int10(0x4F01, cx=cx, es=0x0900, di=0)
        check(r['ax'] == 0x014F and m.mem(0x9000, 0x100) == b'\xEE' * 0x100, 'VBE-30: 4F01h CX=%04X AX %04X or the buffer changed' % (cx, r['ax']))
    return winfunc


def _vbe_refused(m: Machine, winfunc: tuple[int, int]) -> None:
    """VBE-1, VBE-2, VBE-3, VBE-41, VBE-6 and VBE-57 for t_vbe: the calls refused in modes 03h and 13h change nothing."""
    # VBE-1, VBE-3: functions outside 00h-08h (4F03h, 4F04h, 4F06h and 4F07h by the owner's decisions
    # of 24 November 2026, 4F08h by that of 25 November 2026)
    before = vga_state(m)
    for ax in (0x4F09, 0x4F0A, 0x4F10, 0x4F14, 0x4F16, 0x4F4F, 0x4FFF):
        r = m.int10(ax, bx=0x0101, cx=0, dx=0)
        check(r['ax'] & 0xFF != 0x4F, 'VBE-3: AX=%04Xh returned AX %04X (AL 4Fh: supported)' % (ax, r['ax']))
    check(vga_state(m) == before, 'VBE-3: an unsupported function changed the video state')
    # VBE-84: 4F15h (VBE/DDC, the owner's decision of 25 November 2026) on a board without DDC lines:
    # BL=00h AX 004Fh, BX 0000h (no DDC level, BH 0 whatever it was); BL=01h (read EDID) and 02h-FFh
    # AX 014Fh, BX as given; every other register as given, the EDID buffer and the video state
    # untouched (issue #189 group H: BL=00h gave 014Fh)
    for bx in (0x5A00, 0x0000, 0x5A01, 0x0001, 0x0002, 0x0080, 0x00FF):
        m.mu.mem_write(0x9000, b'\xEE' * 0x80)
        r = int10x(m, 0x4F15, bx=bx, cx=0x1234, dx=0x5678, si=0x9ABC, di=0x0010, bp=0xDEF0, es=0x0900)
        want = dict(ax=0x014F, bx=bx, cx=0x1234, dx=0x5678, si=0x9ABC, di=0x0010, bp=0xDEF0, es=0x0900)
        if bx & 0xFF == 0:
            want.update(ax=0x004F, bx=0x0000)
        wrong = ['%s %04X not %04X' % (k, r[k], v) for k, v in want.items() if r[k] != v]
        check(not wrong, 'VBE-84: 4F15h BX=%04X returned %s' % (bx, ', '.join(wrong)))
        check(m.mem(0x9000, 0x80) == b'\xEE' * 0x80, 'VBE-84: 4F15h BX=%04X wrote the EDID buffer' % bx)
    check(vga_state(m) == before, 'VBE-84: 4F15h changed the video state')
    # VBE-41, VBE-2: refused numbers change nothing
    # (0083h, 00E9h: BL bit 7, open question 5; 0008h, 000Ch: no AH=00h mode; 0014h, 0057h, 007Fh: no
    # mode of this ROM has the number, S3M-6; the ROM's own numbers are set, S3M-4, t_vbe_s3_numbers)
    for bx in (0x0106, 0x8106, 0x0118, 0x011A, 0x017F, 0x01FF, 0x0200, 0x4101, 0x4100, 0x0083, 0x00E9, 0x8083,
               0x0008, 0x000C, 0x0014, 0x0057, 0x007F, 0x00FF):
        r = m.int10(0x4F02, bx=bx, cx=0x1234, dx=0x5678)
        check((r['ax'], r['bx'], r['cx'], r['dx']) == (0x014F, bx, 0x1234, 0x5678), 'VBE-41: 4F02h BX=%04X: AX %04X' % (bx, r['ax']))
        check(vga_state(m) == before, 'VBE-2: refused 4F02h BX=%04X changed the video state' % bx)
    # VBE-6/57: 4F05h-4F07h and the window function refuse in a standard mode, 03h and 13h (VALIDATE
    # 'VBE window B, 4F05-4F07 in std modes' makes the same calls on the card)
    for mode in (0x03, 0x13):
        if mode != 0x03:
            m.int10(mode)
            before = vga_state(m)
        cr6a = m.r['crtc'].get(0x6A, 0)
        for ax, bx in ((0x4F05, 0x0000), (0x4F05, 0x0100), (0x4F06, 0x0000), (0x4F06, 0x0001), (0x4F07, 0x0000), (0x4F07, 0x0001)):
            check(m.int10(ax, bx=bx, cx=640, dx=1)['ax'] == 0x014F, 'VBE-6: %04Xh BX=%04X in mode %02Xh not refused' % (ax, bx, mode))
        check(vga_state(m) == before, 'VBE-6: 4F05h-4F07h changed mode %02Xh' % mode)
        vbe_far(m, winfunc, 0, 1)
        check(m.r['crtc'].get(0x6A, 0) == cr6a and vga_state(m) == before, 'VBE-57: the window function changed mode %02Xh' % mode)
    m.int10(0x0003)


def _vbe_set_101(c: Ctx, m: Machine) -> None:
    """VBE-43 to VBE-45, MODE-104 to MODE-136 and VBE-31 D2 for t_vbe: 4F02h 101h."""
    # VBE-43: the clear of all M bytes; VBE-44: the registers; VBE-45: BIOS data
    m.r['crtc'][0x35] = (m.r['crtc'].get(0x35, 0) & 0xF0) | 5      # a program's own bank (VBE-53)
    m.vram[:] = b'\x5A' * len(m.vram)
    keys = s3_keys(m)
    r = m.int10(0x4F02, bx=0x0101, cx=0x1234, dx=0x5678)
    check((r['ax'], r['bx'], r['cx'], r['dx']) == (0x004F, 0x0101, 0x1234, 0x5678), 'VBE-40: 4F02h 0101h AX %04X' % r['ax'])
    check(s3_keys(m) == keys, 'VBE-5: locks and indexes %s, expected as found %s' % (s3_keys(m), keys))
    m.sync()
    left = sum(1 for x in m.vram if x)
    check(not left, 'VBE-43: %d of %d bytes of video memory not cleared' % (left, len(m.vram)))
    cr, sr = m.r['crtc'], m.r['seq']
    # CR54: MODE-136's D8h (M = 27) is for 50.11 MHz; by MODE-137 the default build's 54.89 MHz gives M = 30
    # with 2 MB and 14 with 1 MB (rom_test.FIFO_M; issue #331); the Trio64V+ image counts M in MCLKs
    # (rom_test.FIFO_M_VPLUS, issue #293): 63 with 1 or 2 MB, CR54 FCh
    fifo_m = (rom_test.FIFO_M_VPLUS if Machine.chip == 'vplus' else rom_test.FIFO_M)[0x101][0 if Machine.vram == 1 else 1]
    cr54 = rom_test.fifo_cr54(fifo_m or 0)
    # CR31: MODE-127's 09h with bit 2, the 16-bit path (decision CR31-2, Q-2026-12-01-3, issue #186)
    want = {0x31: 0x0D, 0x32: 0x00, 0x13: 0x50, 0x0C: 0, 0x0D: 0, 0x69: 0, 0x6A: 0, 0x50: 0x40, 0x43: 0, 0x67: 0, 0x54: cr54,
            0x60: 0xFF, 0x42: 0, 0x5D: 0, 0x5E: 0x40, 0x3B: 0x5A, 0x18: 0xFF}
    bad = ['CR%02X %02X (%02X)' % (k, cr.get(k, 0), v) for k, v in want.items() if cr.get(k, 0) != v]
    bad += ['CR35 bits 3-0 %X' % (cr.get(0x35, 0) & 15)] if cr.get(0x35, 0) & 15 else []
    bad += ['CR51 %02X' % cr.get(0x51, 0)] if cr.get(0x51, 0) else []
    bad += ['CR3A %02X' % cr.get(0x3A, 0)] if cr.get(0x3A, 0) & 0xBF != 0x17 else []
    bad += ['CR34 bit 4'] if not cr.get(0x34, 0) & 0x10 else []
    bad += ['CR58 bit 4'] if cr.get(0x58, 0) & 0x10 else []
    bad += ['SR12/13 %02X %02X' % (sr.get(0x12, 0), sr.get(0x13, 0))] if (sr.get(0x12, 0), sr.get(0x13, 0)) != (0x61, 0x28) else []
    bad += ['SR15 %02X' % sr.get(0x15, 0)] if sr.get(0x15, 0) & 0x71 or not sr.get(0x15, 0) & 2 else []
    bad += ['SR18 bit 7'] if sr.get(0x18, 0) & 0x80 else []
    bad += ['MISC %02X' % m.r['misc']] if m.r['misc'] != 0xEF else []
    check(not bad, 'VBE-44 / MODE-124 to MODE-136: %s' % ', '.join(bad))
    # the blank ends at HT - 2 as in the standard modes, not HT - 1 (issue #50: the 764-P card blanked
    # the left 280 pixels with HT - 1); 6 bits: CR05 bit 7 and CR03 bits 4-0, no CR5D bit 3
    ebl = (cr.get(0x03, 0) & 0x1F) | (cr.get(0x05, 0) & 0x80) >> 2
    check(ebl == (cr.get(0x00, 0) + 5 - 2) & 0x3F and not cr.get(0x5D, 0) & 8,
          'MODE-112: blank end %02Xh (CR5D %02X), expected HT - 2 = %02Xh' % (ebl, cr.get(0x5D, 0), (cr.get(0x00, 0) + 3) & 0x3F))
    check(vbe_bank(m) == 0, 'VBE-53: bank %d after 4F02h, expected 0 (CR35 was 5)' % vbe_bank(m))
    hz, _, _, vtot = m.frame()
    check(abs(hz - 59.66) < 0.05 and vtot == 525, 'MODE-104/119: %.2f Hz %d lines, expected 59.66 Hz 525' % (hz, vtot))
    ref = c.machine()
    ref.int10(0x0013)
    check(m.dac_bytes() == ref.dac_bytes(), 'VBE-44: the DAC is not the palette of a mode 13h set')
    bdaw = (bda(m, 0x49), bda(m, 0x4A, 2), bda(m, 0x84), bda(m, 0x85, 2), bda(m, 0x4E, 2), m.mem(0x450, 16), bda(m, 0x62),
            bda(m, 0x63, 2), bda(m, 0x87) & 0x80)
    check(bdaw == (0x40, 80, 29, 16, 0, bytes(16), 0, 0x3D4, 0), 'VBE-45: BIOS data %s' % (bdaw,))
    off, seg = struct.unpack('<HH', m.mem(0x43 * 4, 4))
    fi = m.int10(0x1130, bx=0x0600)
    check((seg, off) == (fi['es'], fi['bp']), 'VBE-45: INT 43h %04X:%04X is not the 8x16 font' % (seg, off))
    r = m.int10(0x0F00)
    check(r['ax'] == 0x5040 and r['bx'] >> 8 == 0, 'VBE-45: AH=0Fh AX %04X, expected 5040h' % r['ax'])
    # VBE-31 D2 = 1: each BIOS output function draws in 101h (gfx/vesa.inc, issue #74; in detail in
    # int10.vesa_output)
    m.mu.mem_write(0x8000, b'AB')
    for ax, kw in ((0x0C0F, dict(cx=10, dx=10)), (0x0941, dict(bx=0x000F, cx=5)),
                   (0x0601, dict(bx=0x0F00, cx=0, dx=0x1D4F)), (0x1300, dict(bx=0x000F, cx=2, es=0x0800, bp=0))):
        m.sync()
        vbefore = bytes(m.vram)
        m.int10(ax, **kw)
        m.sync()
        check(bytes(m.vram) != vbefore, 'VBE-31: AX=%04Xh drew nothing in 101h, where D2 = 1 says it does' % ax)


def _vbe_banks(m: Machine, winfunc: tuple[int, int], blocks: int) -> None:
    """VBE-50 to VBE-56 for t_vbe: 4F05h and the window function on every bank."""
    # VBE-50 to VBE-56: 4F05h and the window function, every bank, wrong windows, out of range
    for bank in (1, blocks - 1, 0):
        m.mu.mem_write(0xA0000, bytes([bank]) * 16)
    m.sync()
    for bank in range(blocks):
        r = m.int10(0x4F05, bx=0, dx=bank)
        check(r['ax'] == 0x004F and r['dx'] == bank and vbe_bank(m) == bank, 'VBE-51: 4F05h set %d: AX %04X bank %d' % (bank, r['ax'], vbe_bank(m)))
        r = m.int10(0x4F05, bx=0x0100, dx=0xFFFF)
        check(r['ax'] == 0x004F and r['dx'] == bank, 'VBE-55: 4F05h get %d: AX %04X DX %04X' % (bank, r['ax'], r['dx']))
    for bx, dx in ((0x0001, 0), (0x0101, 0), (0x0200, 0), (0x0000, blocks), (0x0000, 0xFFFF)):
        r = m.int10(0x4F05, bx=bx, dx=dx)
        check(r['ax'] == 0x014F and vbe_bank(m) == blocks - 1, 'VBE-50/54: 4F05h BX=%04X DX=%04X: AX %04X bank %d' % (bx, dx, r['ax'], vbe_bank(m)))
    m.r['crtc'][0x6A] = 0
    m.r['crtc'][0x35] = (m.r['crtc'].get(0x35, 0) & 0xF0) | 3
    m.r['crtc'][0x51] = 0x04
    r = m.int10(0x4F05, bx=0x0100)
    check(r['dx'] == 0x13, 'VBE-55: get with CR35 = 3, CR51 bits 3-2 = 1: %X, expected 13h' % r['dx'])
    m.int10(0x4F05, bx=0, dx=0)
    check(vbe_bank(m) == 0 and not m.r['crtc'].get(0x35, 0) & 15 and not m.r['crtc'].get(0x51, 0) & 0x0C, 'VBE-53: 4F05h bank 0 left the old fields')
    keys = s3_keys(m)
    for bank in (2 % blocks, 0):
        r = vbe_far(m, winfunc, 0, bank)
        check(vbe_bank(m) == bank and r['eax'] >> 16 == 0xA5A5, 'VBE-56: far set %d: bank %d' % (bank, vbe_bank(m)))
        check((r['ebx'], r['ecx'], r['esi'], r['edi'], r['ebp'], r['ds'], r['es']) == (0x11110000, 0x22223333, 0x55556666, 0x77778888, 0x9999AAAA, 0x1234, 0x5678)
              and r['edx'] >> 16 == 0x4444 and not r['flags'] & 0x200,
              'VBE-56: far set changed registers: %s' % {k: hex(v) for k, v in r.items()})
        r = vbe_far(m, winfunc, 0x0100, 0xFFFF)
        check(r['edx'] & 0xFFFF == bank and r['ebx'] == 0x11110100, 'VBE-56: far get %X, expected %X' % (r['edx'] & 0xFFFF, bank))
    vbe_far(m, winfunc, 0, blocks)
    check(vbe_bank(m) == 0, 'VBE-54 (open question 9): far set out of range changed the bank')
    vbe_far(m, winfunc, 0x0001, 1)
    check(vbe_bank(m) == 0, 'VBE-50/56: far set of window B (BL = 1) changed the bank')
    check(s3_keys(m) == keys, 'VBE-5: locks and indexes after the window calls %s, expected %s' % (s3_keys(m), keys))
    m.sync()


def _vbe_std(m: Machine) -> None:
    """4F02h with a standard VGA mode for t_vbe (VBE12 4: "regular VGA modes may be initialized through
    VESA BIOS function 02h ... simply by placing the mode number in BL and clearing the upper byte
    (BH)"; VBE12 7 step 6, issue #223): from 10Eh, BX = 00h-07h and 0Dh-13h returns AX = 004Fh with
    BX, CX, DX kept, and leaves the registers (the S3 ones too), video memory, the DAC and the BIOS
    data as AH=00h with the same mode does; BX = 8003h keeps video memory and sets 0040:0087h bit 7
    (VBE-43)."""
    def state(m: Machine) -> tuple[Any, ...]:
        m.sync()
        return (vga_state(m), {k: v for k, v in m.r['crtc'].items() if k >= 0x30 and k not in (0x38, 0x39)},
                dict(m.r['seq']), bytes(m.vram))
    for mode in list(range(0x08)) + list(range(0x0D, 0x14)):
        m.int10(0x4F02, bx=0x010E)
        m.int10(mode)
        want = state(m)
        m.int10(0x4F02, bx=0x010E)
        r = m.int10(0x4F02, bx=mode, cx=0x1234, dx=0x5678)
        check((r['ax'], r['bx'], r['cx'], r['dx']) == (0x004F, mode, 0x1234, 0x5678),
              'VBE12 4: 4F02h BX=%04X after 10Eh: AX %04X BX %04X' % (mode, r['ax'], r['bx']))
        check(state(m) == want, 'VBE12 4: 4F02h BX=%04X after 10Eh is not AH=00h AL=%02Xh' % (mode, mode))
    m.int10(0x0003)
    m.mu.mem_write(0xB8000, b'\x5A\x1E' * 8)
    r = m.int10(0x4F02, bx=0x8003)
    check(r['ax'] == 0x004F and m.mem(0xB8000, 16) == b'\x5A\x1E' * 8, 'VBE-43: 4F02h 8003h did not keep memory')
    check(bda(m, 0x87) & 0x80 and m.int10(0x0F00)['ax'] & 0xFF == 0x83, 'VBE-43: 0087h bit 7 / AH=0Fh AL=83h after 8003h')
    m.int10(0x0003)


def _vbe_current(m: Machine) -> None:
    """4F03h (VBE12 6.5) for t_vbe: BX = the standard number in a standard mode, the VESA number in a
    VESA mode however it was set (4F02h, 4F02h with bit 15, AH=00h with its own number), never the
    memory clear bit; AX = 014Fh and BX kept when 0040:0049h holds a mode this ROM does not set;
    every other register kept and the video state unchanged. The direct colour mode is 117h, with 1 MB
    111h (117h needs 2 MB, issue #331)."""
    direct = 0x0111 if Machine.vram == 1 else 0x0117
    for set_ax, set_bx, want in ((0x0003, 0, 0x0003), (0x0013, 0, 0x0013), (0x0083, 0, 0x0003), (0x4F02, 0x0012, 0x0012),
                                 (0x4F02, 0x8003, 0x0003), (0x4F02, 0x0101, 0x0101),
                                 (0x4F02, 0x8101, 0x0101), (0x00C0, 0, 0x0101), (0x4F02, 0x0108, 0x0108), (0x4F02, direct, direct)):
        m.int10(set_ax, bx=set_bx)
        before = vga_state(m)
        r = m.int10(0x4F03, bx=0xAAAA, cx=0x1234, dx=0x5678)
        check((r['ax'], r['bx'], r['cx'], r['dx']) == (0x004F, want, 0x1234, 0x5678),
              'VBE12 6.5: 4F03h after AX=%04X BX=%04X: AX %04X BX %04X, expected BX %04X' % (set_ax, set_bx, r['ax'], r['bx'], want))
        check(vga_state(m) == before, '4F03h changed the video state after AX=%04X BX=%04X' % (set_ax, set_bx))
    m.int10(0x0003)
    mode = bda(m, 0x49)
    m.mu.mem_write(0x449, b'\x0A')          # 0Ah: a mode this ROM does not set (PCjr, RBIL)
    r = m.int10(0x4F03, bx=0xAAAA)
    m.mu.mem_write(0x449, bytes([mode]))
    check((r['ax'], r['bx']) == (0x014F, 0xAAAA), 'VBE-2: 4F03h with mode 0Ah in 0040:0049h: AX %04X BX %04X' % (r['ax'], r['bx']))


def _vbe_line_start(m: Machine) -> None:
    """4F06h and 4F07h in 101h for t_vbe, what vbe_line_start_check does not cover: the keys and
    the CRTC index come back as found (CONV-8, CONV-9, VBE-5), every register the function does not
    name is kept, a 4F07h get reads the old start bits (CR31 bits 5-4, CR51 bits 1-0) when CR69 is
    0 and a set clears them, line 3000 is set with any memory (VBE-65, issue #278), and CR43 bit 2 counts as offset bit 8 while CR51 bits 5-4 are 0 (T32/64 CR13, CR31, CR51,
    CR69); offset 0, which a program may write, makes both refuse."""
    m.int10(0x4F02, bx=0x0101)
    cr = m.r['crtc']
    m.r['crtc'][0x38] = m.r['crtc'][0x39] = 0
    m.r['ci'] = 0x11
    keys = s3_keys(m)
    for ax, bx, cx, dx in ((0x4F06, 0x0000, 1024, 0x5678), (0x4F06, 0x0001, 0, 0), (0x4F07, 0x0000, 8, 100), (0x4F07, 0x0001, 0, 0)):
        r = m.int10(ax, bx=bx, cx=cx, dx=dx, si=0x1111, di=0x2222, bp=0x3333)
        check(s3_keys(m) == keys, 'VBE-5: %04Xh BX=%04X: locks and indexes %s, expected %s' % (ax, bx, s3_keys(m), keys))
        check((r['bp'], r['es']) == (0x3333, 0), '%04Xh BX=%04X changed BP or ES' % (ax, bx))
        if ax == 0x4F07 and bx == 0:
            check((r['bx'], r['cx'], r['dx']) == (0, 8, 100), '4F07h set changed BX, CX or DX')
    m.int10(0x4F06, bx=0x0000, cx=640)
    # VBE-65 (issue #278): line 3000, offset 1,920,000, past 1 MB but inside the 20 bits, is set
    r = m.int10(0x4F07, bx=0x0000, cx=0, dx=3000)
    g = m.int10(0x4F07, bx=0x0001, cx=0xEEEE, dx=0xEEEE)
    got = (r['ax'], cr.get(0x0C, 0), cr.get(0x0D, 0), cr.get(0x69, 0) & 0x0F, g['cx'], g['dx'])
    check(got == (0x004F, 0x53, 0x00, 0x7, 0, 3000),
          'VBE-65: 4F07h (0, 3000) with %d MB: AX %04X CR0C %02X CR0D %02X CR69 bits 3-0 %X, get (%d, %d); '
          'expected 004F 53 00 7, (0, 3000)' % ((Machine.vram,) + got))
    cr[0x0C], cr[0x0D], cr[0x69] = 0x00, 0x10, 0
    cr[0x31] = (cr.get(0x31, 0) & ~0x30) | 0x10
    cr[0x51] = (cr.get(0x51, 0) & ~0x03) | 0x01
    want = ((1 << 18 | 1 << 16 | 0x10) * 4) // 640, ((1 << 18 | 1 << 16 | 0x10) * 4) % 640
    r = m.int10(0x4F07, bx=0x0001)
    check((r['dx'], r['cx']) == want, '4F07h get with CR69 = 0, CR31 bits 5-4 = 1, CR51 bits 1-0 = 1: (%d, %d), expected %s' % (r['dx'], r['cx'], want))
    m.int10(0x4F07, bx=0x0000, cx=0, dx=1)
    start = cr.get(0x0D, 0) | cr.get(0x0C, 0) << 8 | (cr.get(0x69, 0) & 0x0F) << 16
    check(start == 640 // 4 and not cr[0x31] & 0x30 and not cr[0x51] & 0x03,
          '4F07h set over the old start bits: start %05X, CR31 %02X, CR51 %02X; expected 000A0h with the old bits 0' % (start, cr[0x31], cr[0x51]))
    cr[0x13], cr[0x43] = 0x10, cr.get(0x43, 0) | 0x04
    cr[0x51] = cr.get(0x51, 0) & ~0x30
    r = m.int10(0x4F06, bx=0x0001)
    check(r['bx'] == 0x110 * 8, '4F06h get with CR13 = 10h, CR43 bit 2 = 1: BX %d, expected %d' % (r['bx'], 0x110 * 8))
    cr[0x13], cr[0x43] = 0, cr[0x43] & ~0x04
    before = vga_state(m)
    for ax, bx in ((0x4F06, 0x0001), (0x4F07, 0x0001), (0x4F07, 0x0000)):
        r = m.int10(ax, bx=bx, cx=0, dx=0)
        check(r['ax'] == 0x014F and vga_state(m) == before, '%04Xh BX=%04X with offset 0: AX %04X' % (ax, bx, r['ax']))
    m.int10(0x0003)


def _vbe_dac(m: Machine) -> None:
    """4F08h for t_vbe (VBE12 6.10): the Trio64's DAC is 6 bits wide (T32/64 8), so a set of any
    width and a get give BH = 6 with AX = 004Fh, in a standard, an 8-bit and a direct colour mode
    (VBE 2.0's AH = 03h there is past VBE 1.2); BL above 01h is 014Fh with BH kept (VBE-2); every
    other register comes back as given and nothing in the video state changes."""
    for ax, bx in ((0x0003, 0), (0x4F02, 0x0101), (0x4F02, 0x010E)):
        m.int10(ax, bx=bx)
        mode = bx or ax
        before = vga_state(m)
        for bx, want in ((0x0800, 0x0600), (0x0600, 0x0600), (0x0400, 0x0600), (0x0001, 0x0601), (0xFF01, 0x0601),
                         (0x0802, None), (0x0880, None), (0x08FF, None)):
            r = int10x(m, 0x4F08, bx=bx, cx=0x1234, dx=0x5678, si=0x1111, di=0x2222, bp=0x3333)
            ax = 0x014F if want is None else 0x004F
            want = bx if want is None else want
            check((r['ax'], r['bx']) == (ax, want), '4F08h BX=%04X in mode %03Xh: AX %04X BX %04X, expected %04X %04X'
                  % (bx, mode, r['ax'], r['bx'], ax, want))
            check((r['cx'], r['dx'], r['si'], r['di'], r['bp'], r['es']) == (0x1234, 0x5678, 0x1111, 0x2222, 0x3333, 0),
                  '4F08h BX=%04X in mode %03Xh changed a register it does not name' % (bx, mode))
        check(vga_state(m) == before, '4F08h changed the video state in mode %03Xh' % mode)
    m.int10(0x0003)


def t_vbe(c: Ctx) -> str:
    """VBE 1.2 as milestone 4 needs it (spec C; cleanroom/milestone-calls.md, Chris's 3D Benchmark at
    640x480), one check per rule: VBE-1/3 status and the unsupported functions (4F09h,
    4F4Fh: AL not 4Fh, nothing changed); VBE-10 the list (VBE12_MODES); VBE-20 to VBE-27 the 4F00h
    block; VBE-30 to VBE-37 the 4F01h blocks of 101h and 100h (settable since the owner's decision of
    24 November 2026), the refused numbers (106h, 118h-11Bh and malformed ones);
    VBE-41 refused 4F02h numbers change nothing; 4F02h of a standard VGA mode is AH=00h (VBE12 4,
    _vbe_std, issue #223); VBE-43 the clear of all memory and the bit 15 keep;
    VBE-44 and MODE-124 to MODE-136 the registers after 4F02h 101h; VBE-45 the BIOS data, AH=0Fh =
    40h and AH=00h AL=40h; VBE-47 the same result after another mode; VBE-50 to VBE-57 4F05h and
    the window function; 4F03h in standard and VESA modes (VBE12 6.5); 4F06h and 4F07h (_vbe_line_start,
    VBE12 6.8, 6.9); 4F08h, a 6-bit DAC (_vbe_dac, VBE12 6.10). The timing (MODE-104, MODE-119)
    is the model's frame(): 59.66 Hz."""
    mb = Machine.vram
    blocks = mb * 16
    m = c.machine()
    m.int10(0x0003)
    _vbe_4f00(m, blocks)
    winfunc = _vbe_4f01(m, mb)
    _vbe_refused(m, winfunc)
    _vbe_set_101(c, m)
    _vbe_banks(m, winfunc, blocks)
    # VBE-43: bit 15 keeps memory, AH=0Fh bit 7; VBE-45: AH=00h AL=40h / C0h the same mode
    m.int10(0x4F05, bx=0, dx=blocks - 1)                # marks in the last bank and in bank 0
    m.mu.mem_write(0xAFFF0, b'\x66' * 16)
    m.int10(0x4F05, bx=0, dx=0)
    m.mu.mem_write(0xA0000, b'\x77' * 16)
    m.sync()
    snap = m.snapshot()
    r = m.int10(0x4F02, bx=0x8101)
    m.sync()
    check(r['ax'] == 0x004F and m.vram[:16] == b'\x77' * 16 and m.vram[-16:] == b'\x66' * 16, 'VBE-43: 4F02h 8101h did not keep memory')
    check(bda(m, 0x87) & 0x80 and m.int10(0x0F00)['ax'] == 0x50C0, 'VBE-43/45: 0087h bit 7 / AH=0Fh AL=C0h after 8101h')
    m.int10(0x00C0)
    m.sync()
    check(m.vram[-16:] == b'\x66' * 16 and bda(m, 0x49) == 0x40 and m.snapshot() == snap, 'VBE-45: AH=00h AL=C0h is not 101h keeping memory')
    m.int10(0x0040)
    m.sync()
    check(not any(m.vram[-16:]) and m.snapshot() == snap and bda(m, 0x87) & 0x80 == 0, 'VBE-45: AH=00h AL=40h is not 101h with the clear')
    # VBE-47: the same state from mode 13h, from 03h, from 101h
    states = []
    for prev in (0x0013, 0x0003, None):
        if prev:
            m.int10(prev)
        m.int10(0x4F02, bx=0x0101)
        states.append((m.snapshot(), {k: v for k, v in m.r['crtc'].items() if k >= 0x30 and k not in (0x38, 0x39)},
                       dict(m.r['seq']), m.mem(0x449, 0x40)))
    check(states[0] == states[1] == states[2], 'VBE-47: 4F02h 101h depends on the mode before')
    _vbe_std(m)
    _vbe_current(m)
    _vbe_line_start(m)
    _vbe_dac(m)
    return '4F00h, 4F01h 100h/101h, 4F02h 101h, 4F03h, 4F05h and the window function, 4F06h, 4F07h, 4F08h, %d banks' % blocks


# The VBE 1.2 modes this ROM lists (VBE12 4, standards/vesa/vbe12.txt), in the order of the list,
# and what each must be, from the public sources and the project's choices, not from the ROM's
# generator (src/rom/vesaparm.py): XResolution, YResolution (characters in a text mode), the memory
# model, BitsPerPixel, the timing (pixel clock in MHz, pixels and lines a frame, the polarities of
# HSYNC and VSYNC) and the cell height. Timings: DMT 1.0 rev. 13 at 60 Hz (checked against dmt113.py by
# dmt_timings), the
# IBM 400- and 350-line timings (VGATEST, bios-rules MODE-11), the 320x200 modes as the 400-line
# timing at half the pixel clock, double-scanned, and the 132-column text modes on a line of 1240
# pixels at the pixel clock for spec C's measured 70.53 Hz at 449 lines (open question 1; 132
# character clocks, front porch 3, sync 12, back porch 8, project choice), at most 40 MHz (open
# question 18, issue #232). Not listed: 106h, 118h and 119h-11Bh (their DMT pixel clocks are above
# the data book's limits, T32/64 table 8-1, CLK-1). VBE12_HELD: none now; 109h-10Ch were held back
# from ROM 0.1.16 (issue #98: at 41.5 MHz they locked up the DSP-3364P with CR31 bit 6 on and showed
# a garbled picture without it) until issue #232.
_T480 = (25.175, 800, 525, '-', '-')
_T400 = (25.175, 800, 449, '-', '+')
_T600 = (40.000, 1056, 628, '+', '+')
_T768 = (65.000, 1344, 806, '-', '-')
_T1024 = (108.000, 1688, 1066, '+', '+')
_T132 = 1240 * 449 * 70.53 / 1e6
_T320 = (25.175 / 2, 400, 449, '-', '+')
VBE12_MODES = {
    0x100: (640, 400, 4, 8, _T400, 16), 0x101: (640, 480, 4, 8, _T480, 16),
    0x102: (800, 600, 3, 4, _T600, 16), 0x103: (800, 600, 4, 8, _T600, 16),
    0x104: (1024, 768, 3, 4, _T768, 16), 0x105: (1024, 768, 4, 8, _T768, 16),
    0x107: (1280, 1024, 4, 8, _T1024, 16),
    0x108: (80, 60, 0, 4, _T480, 8), 0x109: (132, 25, 0, 4, (_T132, 1240, 449, '-', '+'), 16),
    0x10A: (132, 43, 0, 4, (_T132, 1240, 449, '+', '-'), 8), 0x10B: (132, 50, 0, 4, (_T132, 1240, 449, '-', '+'), 8),
    0x10C: (132, 60, 0, 4, (_T132, 1240, 525, '-', '-'), 8),
    0x10D: (320, 200, 6, 15, _T320, 8), 0x10E: (320, 200, 6, 16, _T320, 8), 0x10F: (320, 200, 6, 32, _T320, 8),
    0x110: (640, 480, 6, 15, _T480, 16), 0x111: (640, 480, 6, 16, _T480, 16), 0x112: (640, 480, 6, 32, _T480, 16),
    0x113: (800, 600, 6, 15, _T600, 16), 0x114: (800, 600, 6, 16, _T600, 16), 0x115: (800, 600, 6, 32, _T600, 16),
    0x116: (1024, 768, 6, 15, _T768, 16), 0x117: (1024, 768, 6, 16, _T768, 16),
}
VBE12_HELD: tuple[int, ...] = ()
VBE12_LISTED = sorted(set(VBE12_MODES) - set(VBE12_HELD))
# the colour fields 1Fh-26h (VBE12 6.3): 1:5:5:5, 5:6:5, 8:8:8 with a reserved byte at the top
VBE12_MASKS = {15: (5, 10, 5, 5, 5, 0, 1, 15), 16: (5, 11, 6, 5, 5, 0, 0, 0), 32: (8, 16, 8, 8, 8, 0, 8, 24)}


def t_dmt_timings(c: Ctx) -> str:
    """The DMT timings are typed in twice, in the ROM's generator (src/rom/vesaparm.py, DMT_*) and in
    the tests' table (VBE12_MODES: _T480, _T600, _T768, _T1024); both against dmt113.py, the fixture
    from VESA DMT 1.13 (issue #331). First the fixture's own sums, each value as DMT prints it, so a
    value typed wrong breaks one; then vesaparm's pixel clock, porches, sync and polarities (DMT's
    borders counted in the porches) and every graphics mode of vesaparm.modes() of that resolution;
    then the pixel clock, totals and polarities of every graphics mode of VBE12_MODES of that
    resolution. Each DMT entry must be used by both."""
    sys.path.insert(0, os.path.join(REPO, 'src', 'rom'))
    import vesaparm
    fixed = {}
    for (x, y, hz), d in DMT.items():
        what = 'DMT %dx%d at %d Hz (DMT 1.13 page %d)' % (x, y, hz, d.page)
        for axis, a, n in (('horizontal', d.h, x), ('vertical', d.v, y)):
            check(a.addr == n and a.pol in '+-', '%s %s: addressable %d, polarity %r' % (what, axis, a.addr, a.pol))
            check(a.total == a.addr + a.border_end + a.front + a.sync + a.back + a.border_start,
                  '%s %s: the total %d is not the sum of its parts %s' % (what, axis, a.total, a[1:7]))
            check((a.blank_start, a.blank_time, a.sync_start) == (a.addr + a.border_end, a.total - a.addr - a.border_end
                  - a.border_start, a.addr + a.border_end + a.front), '%s %s: blank start, blank time, sync start '
                  '%s do not follow from the parts' % (what, axis, (a.blank_start, a.blank_time, a.sync_start)))
        check(abs(d.clock * 1e3 / d.h.total - d.hfreq) < 0.0006 and abs(d.clock * 1e6 / d.h.total / d.v.total - d.vfreq)
              < 0.0006, '%s: %.3f kHz, %.3f Hz do not follow from %.3f MHz' % (what, d.hfreq, d.vfreq, d.clock))
        fixed[(x, y)] = (d.clock, (x, d.h.border_end + d.h.front, d.h.sync, d.h.back + d.h.border_start), d.h.pol,
                         (y, d.v.border_end + d.v.front, d.v.sync, d.v.back + d.v.border_start), d.v.pol)
        got = getattr(vesaparm, 'DMT_%d_%d' % (x, y))
        check(got == fixed[(x, y)], '%s: vesaparm.py DMT_%d_%d is %s, DMT gives %s' % (what, x, y, got, fixed[(x, y)]))
    rows = [r for r in vesaparm.modes(vesaparm.vgaparm.Sources(vesaparm.vgaparm.VGAREF)) if r[2] != 'text' and (r[3], r[4]) in fixed]
    for r in rows:
        check(r[6] == fixed[(r[3], r[4])], 'vesaparm.py %03Xh: timing %s, DMT gives %s' % (r[0], r[6], fixed[(r[3], r[4])]))
    tab = [(mode, row) for mode, row in VBE12_MODES.items() if row[2] != 0 and (row[0], row[1]) in fixed]
    for mode, row in tab:
        d = DMT[(row[0], row[1], 60)]
        want = (d.clock, d.h.total, d.v.total, d.h.pol, d.v.pol)
        check(row[4] == want, 'VBE12_MODES %03Xh: timing %s, DMT gives %s' % (mode, row[4], want))
    for xy in fixed:
        check(any((r[3], r[4]) == xy for r in rows) and any(row[:2] == xy for _, row in tab),
              'DMT %dx%d: no graphics mode of vesaparm.py and VBE12_MODES uses it' % xy)
    return '%d DMT entries; vesaparm.py: %d modes, VBE12_MODES: %d modes' % (len(DMT), len(rows), len(tab))


# The horizontal values of spec B's "Later milestones" table (MODE-109 to MODE-114, MODE-112 and
# MODE-113 (all modes), issue #90), in character clocks: HT, active, sync start, sync end, blank width.
# 116h and 117h reach MODE-113's limits: the blank 64 for 78, the sync 32 for DMT's 34.
VBE12_HPULSE = {
    0x100: (100, 80, 82, 94, 18), 0x101: (100, 80, 82, 94, 18), 0x103: (132, 100, 105, 121, 30),
    0x105: (168, 128, 131, 148, 38), 0x107: (211, 160, 166, 180, 49),
    0x110: (200, 160, 164, 188, 38), 0x111: (200, 160, 164, 188, 38), 0x112: (100, 80, 82, 94, 18),
    0x113: (264, 200, 210, 242, 62), 0x114: (264, 200, 210, 242, 62), 0x115: (132, 100, 105, 121, 30),
    0x116: (336, 256, 262, 294, 64), 0x117: (336, 256, 262, 294, 64),
}


def vbe12_info(mode: int, mb: int) -> tuple[int | None, ...]:
    """The 40 bytes 00h-27h of mode's ModeInfoBlock with mb MB, as VBE12_MODES and VBE12 6.3 give
    them (the text modes after VBE 2.0's examples of text modes: window B800h of 32 KB with D0 = 0,
    no window function, one plane of 4 bits, the pages counted in the 32 KB of B800h); the window
    function pointer, which only the ROM knows, is None in a graphics mode."""
    x, y, model, bpp, timing, cell = VBE12_MODES[mode]
    text, planar = model == 0, model == 3
    if text:
        pitch = 2 * x
        page = -(-pitch * y // 256) * 256
        fits, pages = True, min(8, 0x8000 // page) - 1
    else:
        pitch = x // 8 if planar else x * {4: 1, 8: 1, 15: 2, 16: 2, 32: 4}[bpp]
        need = pitch * y * (4 if planar else 1)
        fits = need <= mb << 20
        pages = min(255, (mb << 20) // need - 1) if fits else 0
    # D2 (BIOS output, VBE-31): every mode but 104h (gfx/vesa.inc, issue #74; 104h is issue #75)
    attr = 0x02 | 0x08 | (0x01 if fits else 0) | (0x04 if mode != 0x104 else 0) | (0 if text else 0x10)
    win = (0x06, 0, 32, 32, 0xB800, 0, 0, 0) if text else (0x07, 0, 64, 64, 0xA000, 0, None, None)
    masks = VBE12_MASKS[bpp] if model == 6 else (0,) * 8
    return (attr,) + win + (pitch, x, y, 8, cell, 4 if planar else 1, bpp, 1, model, 0, pages, 1) + masks + (0,)


def t_vbe_modes(c: Ctx) -> str:
    """Every VBE 1.2 mode of the list (VBE12_MODES), with 1, 2 and 4 MB, one check per mode
    (vbe_modes.<mode>): the list itself (VBE-10); 4F01h's block against vbe12_info (VBE-30 to VBE-37,
    D0 from the memory: VBE-11, VBE-12; the pages: VBE-34; D2 in the text modes and 102h); a mode
    that fits: 4F02h sets it, its rate within 0.5 % of the timing's (MODE-107) with its pixels and
    lines a frame and the sync polarities in MISC (MODE-106), the blank end not at HT - 1 nor past
    HT - 2, CR5D bits 3 and 5 clear (issue #50, MODE-112, MODE-113), the vertical blank end CR16 at
    VT - 2 (issue #152), the FIFO fetch start CR3B at CR00 - 5 but at least CR02 + 4 where CR34
    bit 4 enables it (MODE-134, issue #165) and, in the modes of spec B's
    table (VBE12_HPULSE), HT, the active line, the sync and the blank as it gives them: the blank
    at most 64 and the sync at most 32 character clocks (MODE-113 (all modes), issue #90), all of
    video memory cleared (VBE-43; the 32 KB text buffer to 0720h in a
    text mode), the BIOS data (VBE-45: AH=0Fh, columns, rows, cell), AH=00h with AH=0Fh's number
    setting the same state (VBE12 3; 6Ah for 102h, VBE12 4; 40h for 101h, VBE-45), 4F05h on every
    bank (CR6A = the bank, 4 x the bank in a planar mode; each bank its own memory, a tag written
    and read through the window, issue #99) and its refusals (VBE-50 to VBE-55; text
    modes refuse, VBE-57), the text calls in the text modes and 102h, none in the other graphics
    modes (VBE-31 D2); a mode that does not fit: 4F02h and AH=00h refuse it and change nothing
    (VBE-2, VBE-12). After each, AH=00h 03h gives the registers of a fresh mode 03h (MODE-144).
    A text mode runs at a pixel clock of 40 MHz or below with CR31 bit 6 and CR3A bit 5 (the high
    speed text font fetch and writing) at 0 (T64-CLK-2, spec C open question 18; issue #98: 41.5 MHz
    with bit 6 locked up the DSP-3364P; issue #232). The held-back modes (VBE12_HELD, none now):
    4F01h and 4F02h refuse them (AX = 014Fh) and change nothing. 4F01h of 112h and 108h into a buffer at ES:FF80h writes the same block, wrapped to
    ES:0000h."""
    saved = Machine.vram
    bad: dict[str, list[str]] = {}
    try:
        for mb in (1, 2, 4):
            Machine.vram = mb
            ref = c.machine()
            ref.int10(0x0003)
            fresh = vga_fresh(ref)
            m = c.machine()
            lst = vesa_listed(m, 64)
            if lst != VBE12_LISTED:
                bad.setdefault('list', []).append('%d MB: %s' % (mb, ' '.join('%03X' % v for v in lst)))
            for mode in VBE12_LISTED:
                err = bad.setdefault('%03Xh' % mode, [])
                vbe_mode_check(m, mode, mb, fresh, err)
            for mode in VBE12_HELD:
                before = vga_state(m)
                r1 = m.int10(0x4F01, cx=mode, es=0x0900, di=0)
                r2 = m.int10(0x4F02, bx=mode)
                if (r1['ax'], r2['ax']) != (0x014F, 0x014F) or vga_state(m) != before:
                    bad.setdefault('%03Xh' % mode, []).append('%d MB: held back, but 4F01h AX %04X, 4F02h AX %04X%s' % (
                        mb, r1['ax'], r2['ax'], '' if vga_state(m) == before else ', the state changed'))
                else:
                    bad.setdefault('%03Xh' % mode, [])
            # a 256-byte buffer at ES:FF80h goes on at ES:0000h (vbe.inc: byte writes; D0 and the
            # pages are patched into it): the same block as at an offset that does not wrap
            for mode in (0x112, 0x108):
                m.mu.mem_write(0x8000, b'\xEE' * 0x10000)
                m.mu.mem_write(0x18000, b'\xEE' * 0x100)
                m.int10(0x4F01, cx=mode, es=0x0800, di=0xFF80)
                m.int10(0x4F01, cx=mode, es=0x2000, di=0)
                wrapped = m.mem(0x8000 + 0xFF80, 0x80) + m.mem(0x8000, 0x80)
                if wrapped != m.mem(0x20000, 0x100) or m.mem(0x8080, 0x10) != b'\xEE' * 16 or m.mem(0x18000, 0x10) != b'\xEE' * 16:
                    bad.setdefault('%03Xh' % mode, []).append('%d MB: 4F01h into a buffer that wraps at FFFFh' % mb)
    finally:
        Machine.vram = saved
    for name, err in bad.items():
        c.sub('vbe_modes.' + name, 'FAIL' if err else 'PASS', '; '.join(err[:4]))
    return '%d modes with 1, 2 and 4 MB' % len(VBE12_LISTED)


def mode_state(m: Machine) -> tuple[Any, ...]:
    """vga_state and the S3 registers (CR30 up but the locks CR38/CR39, the extended sequencer
    registers): what a mode set leaves, to compare two ways of setting one mode."""
    s3cr = tuple(sorted((k, v) for k, v in m.r['crtc'].items() if k >= 0x30 and k not in (0x38, 0x39)))
    s3sr = tuple(sorted((k, v) for k, v in m.r['seq'].items() if k >= 0x08))
    return vga_state(m), s3cr, s3sr


def _s3_numbers_ah00(c: Ctx, chk: Callable[[str, object, str], None]) -> None:
    """t_vbe_s3_numbers, the 7-bit numbers: with 4 MB every listed mode's AH=0Fh number (S3M-1),
    then with 1, 2 and 4 MB that number through AH=00h and 4F02h with BH = 0 against the VESA number
    (S3M-4, S3M-3), and the S3 numbers 49h and 4Bh (S3M-2)."""
    saved = Machine.vram
    try:
        Machine.vram = 4
        m = c.machine()
        num = {}
        for mode in VBE12_LISTED:
            m.int10(0x4F02, bx=mode)
            num[mode] = m.int10(0x0F00)['ax'] & 0x7F
        nums = list(num.values())
        chk('numbers', len(set(nums)) == len(nums) and all(0x14 <= n <= 0x7F for n in nums)
            and not set(nums) & {0x14, 0x15, 0x16, 0x17, 0x18, 0x1B, 0x1F, 0x20, 0x60, 0x7F},
            'S3M-1/S3M-6: AH=0Fh numbers %s' % ' '.join('%03X=%02X' % kv for kv in num.items()))
        chk('numbers', (num[0x101], num[0x102], num[0x103]) == (0x40, 0x6A, 0x4B),
            'VBE-45/S3M-2: 101h 102h 103h have %02Xh %02Xh %02Xh' % (num[0x101], num[0x102], num[0x103]))
        for mb in (1, 2, 4):
            Machine.vram = mb
            m = c.machine()
            for mode, n in sorted(num.items()) + [(0x101, 0x49), (0x103, 0x4B)]:
                name = 's3m2' if n in (0x49, 0x4B) else 'ah00'
                m.int10(0x0003)
                r = m.int10(0x4F02, bx=mode)
                fits = r['ax'] == 0x004F
                want = mode_state(m) if fits else None
                cur = m.int10(0x4F03)['bx'] if fits else None
                for how in ('AH=00h', '4F02h'):
                    m.int10(0x0003)
                    before = mode_state(m)
                    r = m.int10(n) if how == 'AH=00h' else m.int10(0x4F02, bx=n)
                    got = mode_state(m)
                    what = '%d MB: %s %02Xh against 4F02h %03Xh' % (mb, how, n, mode)
                    if not fits:
                        chk('s3m3', got == before and (how == 'AH=00h' or r['ax'] == 0x014F), what + ': not refused')
                        continue
                    chk(name if how == 'AH=00h' else 's3m4', (how == 'AH=00h' or r['ax'] == 0x004F) and got == want
                        and m.int10(0x4F03)['bx'] == cur, what + ': another state or 4F03h')
    finally:
        Machine.vram = saved


def _s3_numbers_2xx(m: Machine, chk: Callable[[str, object, str], None]) -> None:
    """t_vbe_s3_numbers, S3M-7: 0201h and 0203h are 0101h and 0103h through 4F01h and 4F02h, bit
    15 keeps memory; 4F03h then returns the number set; every other 02xxh is refused."""
    for s3, mode in ((0x0201, 0x0101), (0x0203, 0x0103)):
        m.mu.mem_write(0x8000, b'\xEE' * 0x200)
        r1 = m.int10(0x4F01, cx=mode, es=0x0800, di=0)
        r2 = m.int10(0x4F01, cx=s3, es=0x0800, di=0x100)
        chk('s3m7', (r1['ax'], r2['ax']) == (0x004F, 0x004F) and m.mem(0x8000, 0x100) == m.mem(0x8100, 0x100),
            '4F01h %04X: AX %04X, not the block of %04X' % (s3, r2['ax'], mode))
        m.int10(0x0003)
        m.int10(0x4F02, bx=mode)
        want = mode_state(m)
        m.int10(0x0003)
        r = m.int10(0x4F02, bx=s3)
        chk('s3m7', r['ax'] == 0x004F and mode_state(m) == want, '4F02h %04X: AX %04X or not the state of %04X' % (s3, r['ax'], mode))
        cur = m.int10(0x4F03)
        chk('s3m7_4f03', cur['bx'] == s3, '4F03h after 4F02h %04X: BX %04X' % (s3, cur['bx']))
        m.mu.mem_write(0xA0000, b'\x77' * 16)
        m.sync()
        r = m.int10(0x4F02, bx=s3 | 0x8000)
        m.sync()
        chk('s3m7', r['ax'] == 0x004F and m.vram[:16] == b'\x77' * 16 and m.int10(0x0F00)['ax'] & 0xFF == 0x80 | (bda(m, 0x49) & 0x7F),
            '4F02h %04X: memory not kept or AH=0Fh bit 7 clear' % (s3 | 0x8000))
    before = mode_state(m)
    for bx in (0x0200, 0x0202, 0x0204, 0x0211, 0x02FF, 0x8202):
        m.mu.mem_write(0x8000, b'\xEE' * 0x100)
        r1 = m.int10(0x4F02, bx=bx)
        r2 = m.int10(0x4F01, cx=bx, es=0x0800, di=0)
        chk('s3m7_refused', (r1['ax'], r2['ax']) == (0x014F, 0x014F) and mode_state(m) == before and m.mem(0x8000, 0x100) == b'\xEE' * 0x100,
            '%04X: 4F02h AX %04X, 4F01h AX %04X, or something changed' % (bx, r1['ax'], r2['ax']))


def t_vbe_s3_numbers(c: Ctx) -> str:
    """The S3 mode numbers (spec C "S3 mode numbers through INT 10h AH=00h", issue #280), one check
    each: every listed mode has its own AH=0Fh number in 14h-7Fh outside the numbers t_errors
    refuses, 40h 101h, 6Ah 102h and 4Bh 103h (numbers; S3M-1, S3M-6, VBE-45, VBE12 4); AH=00h with
    that number sets the state 4F02h with the VESA number sets, the registers, the S3 registers,
    video memory, the DAC and the BIOS data (ah00; S3M-1), and so does 4F02h with BH = 0 and the
    number in BL (s3m4; S3M-4, VBE-42), with 1, 2 and 4 MB; a mode that does not fit is refused both
    ways and nothing changes (s3m3; S3M-3); 49h and 4Bh set 101h and 103h (s3m2; S3M-2, 49h a second
    number of 101h, S3M-5); 4F01h and 4F02h take 0201h and 0203h as 0101h and 0103h, 8201h keeps
    memory (s3m7; S3M-7), and 0200h, 0202h and the other 02xxh are refused (s3m7_refused). After
    0201h 4F03h returns 0101h by owner decision S3-2XX-2 of 5 December 2026 (issue #280; asked back as
    Q-2026-12-05-1), not the 0201h S3M-7 asks for: s3m7_4f03 is in EXPECTED_FAIL."""
    chk, report = c.checks('vbe_s3_numbers')
    _s3_numbers_ah00(c, chk)
    m = c.machine()
    _s3_numbers_2xx(m, chk)
    report()
    return 'S3M-1 to S3M-7'


def hpulse(start: int, field: int, mask: int) -> int:
    """The width of a horizontal pulse in character clocks: it ends at the first character clock
    after its start whose low bits (mask 3Fh for the blank, 1Fh for the sync) equal field, so a field
    equal to the start's low bits gives the full 64 or 32 (MODE-113 (all modes))."""
    return ((field - start - 1) & mask) + 1


def vbe_text_clock(m: Machine, mhz: float) -> tuple[bool, str]:
    """A VESA text mode's pixel clock mhz (measured) is 40 MHz or below and CR31 bit 6 and CR3A bit 5
    (high speed text font fetch and writing) are 0 (T64-CLK-2, spec C open question 18; issue #98:
    41.5 MHz with bit 6 locked up the DSP-3364P; issue #232): (passed, message) for chk."""
    cr31, cr3a = m.r['crtc'].get(0x31, 0), m.r['crtc'].get(0x3A, 0)
    return (0 < mhz <= 40.0 * 1.001 and not cr31 & 0x40 and not cr3a & 0x20,
            'text at %.2f MHz, CR31 %02X, CR3A %02X: expected 40 MHz or below with CR31 bit 6 and CR3A bit 5 '
            'at 0 (T64-CLK-2, issues #98, #232)' % (mhz, cr31, cr3a))


def vbe_mode_check(m: Machine, mode: int, mb: int, fresh: dict[str, int], err: list[str]) -> None:
    """The checks of t_vbe_modes for one mode on machine m (in mode 03h), problems appended to err."""
    def chk(cond: object, msg: str) -> None:
        if not cond:
            err.append('%d MB: %s' % (mb, msg))
    x, y, model, bpp, (mhz, htot, vtot, hpol, vpol), cell = VBE12_MODES[mode]
    text, planar = model == 0, model == 3
    want = vbe12_info(mode, mb)
    m.mu.mem_write(0x9000, b'\xEE' * 0x100)
    r = m.int10(0x4F01, cx=mode, es=0x0900, di=0)
    blk = m.mem(0x9000, 0x100)
    got = struct.unpack_from('<HBBHHHHHHHHHBBBBBBBBB8BB', blk, 0)
    chk(r['ax'] == 0x004F, '4F01h AX %04X' % r['ax'])
    exp = list(want)
    if exp[7] is None:                      # the window function: a ROM address in C000h, not 0
        chk(got[8] == 0xC000 and got[7], 'WinFuncPtr %04X:%04X' % (got[8], got[7]))
        exp[7], exp[8] = got[7], got[8]
    chk(tuple(got) == tuple(exp), '4F01h block %s, expected %s' % (got, tuple(exp)))
    chk(blk[0x28:] == bytes(0xD8), '4F01h bytes 28h-FFh not 00h')
    assert want[0] is not None                      # the attributes
    fits = want[0] & 1
    before = vga_state(m)
    if not fits:
        r = m.int10(0x4F02, bx=mode)
        chk(r['ax'] == 0x014F and vga_state(m) == before, '4F02h of a mode too large: AX %04X or the state changed' % r['ax'])
        return
    m.vram[:] = b'\x5A' * len(m.vram)
    m.mu.mem_write(0xB8000, b'\x5A' * 0x8000)
    r = m.int10(0x4F02, bx=mode)
    chk(r['ax'] == 0x004F, '4F02h AX %04X' % r['ax'])
    m.sync()
    if text:
        chk(m.mem(0xB8000, 0x8000) == b'\x20\x07' * 0x4000, 'the text buffer not cleared to 0720h')
    else:
        chk(not any(m.vram), 'video memory not cleared (VBE-43)')
    hz, pix, _, lines = m.frame(x * 8 if text else x)
    rate = mhz * 1e6 / (htot * vtot)
    chk(hz and abs(hz - rate) <= rate * 0.005 and pix == htot and lines == vtot,
        'timing %.2f Hz %s x %s, expected %.2f Hz %d x %d' % (hz or 0, pix, lines, rate, htot, vtot))
    if text:
        chk(*vbe_text_clock(m, (hz or 0) * (pix or 0) * (lines or 0) / 1e6))
    misc = m.r['misc']
    chk(((misc >> 6) & 1, misc >> 7) == (hpol == '-', vpol == '-'), 'MISC %02X: sync polarities, expected H%s V%s' % (misc, hpol, vpol))
    cr = m.r['crtc']
    ht = cr.get(0, 0) + ((cr.get(0x5D, 0) & 1) << 8) + 5
    ha = cr.get(2, 0) + ((cr.get(0x5D, 0) >> 2 & 1) << 8)
    hss = cr.get(4, 0) + ((cr.get(0x5D, 0) >> 4 & 1) << 8)
    ebl = (cr.get(3, 0) & 0x1F) | (cr.get(5, 0) & 0x80) >> 2
    blank, sync = hpulse(ha, ebl, 0x3F), hpulse(hss, cr.get(5, 0) & 0x1F, 0x1F)
    chk(ebl != (ht - 1) & 0x3F and ha + blank <= ht - 2 and not cr.get(0x5D, 0) & 0x28,
        'horizontal blank %d (end %02Xh, HT %d) or sync %d, CR5D %02X' % (blank, ebl, ht, sync, cr.get(0x5D, 0)))
    # the vertical blank ends at VT - 2, not VT - 1 (issue #152: on the DSP-3364P a blank end of VT - 1
    # was not met and blanking ran on into the next frame, a black band at the top)
    vt = (cr.get(6, 0) + ((cr.get(7, 0) & 1) << 8) + ((cr.get(7, 0) >> 5 & 1) << 9)
          + ((cr.get(0x5E, 0) & 1) << 10) + 2)
    chk(cr.get(0x16, 0) == (vt - 2) & 0xFF, 'vertical blank end CR16 %02Xh, expected VT - 2 = %02Xh (VT %d, issue #152)'
        % (cr.get(0x16, 0), (vt - 2) & 0xFF, vt))
    # the FIFO fetch start CR3B (CR34 bit 4 on): CR00 - 5 (MODE-134), but at least 4 character clocks
    # past the blank start (issue #165: in 10Fh CR00 - 5 = CR02 showed the first FIFO's worth of each
    # line again and again on the cards)
    if cr.get(0x34, 0) & 0x10:
        fetch = cr.get(0x3B, 0) + ((cr.get(0x5D, 0) >> 6 & 1) << 8)
        chk(fetch == max(ht - 10, ha + 4), 'FIFO fetch start CR3B %d, expected max(CR00 - 5, CR02 + 4) = %d '
            '(HT %d, blank start %d, MODE-134, issue #165)' % (fetch, max(ht - 10, ha + 4), ht, ha))
    if mode in VBE12_HPULSE:
        got = (ht, ha, hss, hss + sync, blank)
        chk(got == VBE12_HPULSE[mode], 'HT, active, sync start-end, blank %s, expected %s (MODE-113, issue #90)'
            % (got, VBE12_HPULSE[mode]))
    f = m.int10(0x0F00)
    num = f['ax'] & 0x7F
    chk(f['ax'] >> 8 == (x if text else x // 8) and bda(m, 0x4A, 2) == f['ax'] >> 8, 'AH=0Fh columns %d' % (f['ax'] >> 8))
    chk(bda(m, 0x84) == (y if text else y // cell) - 1 and bda(m, 0x85, 2) == cell, 'rows - 1 %d, cell %d' % (bda(m, 0x84), bda(m, 0x85, 2)))
    chk(num == {0x101: 0x40, 0x102: 0x6A}.get(mode, num) and num > 0x13, 'AH=0Fh mode %02Xh' % num)
    r = m.int10(0x4F03, bx=0)
    chk((r['ax'], r['bx']) == (0x004F, mode), '4F03h AX %04X BX %04X (VBE12 6.5)' % (r['ax'], r['bx']))
    snap = (m.snapshot(), dict(m.r['crtc']), dict(m.r['seq']), m.mem(0x449, 0x40))
    m.int10(num)
    chk((m.snapshot(), dict(m.r['crtc']), dict(m.r['seq']), m.mem(0x449, 0x40)) == snap,
        'AH=00h %02Xh is not the state 4F02h %03Xh gave' % (num, mode))
    # 4F05h (VBE-50 to VBE-55): a bank is 64 KB of the window; 4 CR6A pages in a planar mode
    banks = (mb * 16) // (4 if planar else 1)
    if text:
        chk(m.int10(0x4F05, bx=0, dx=0)['ax'] == 0x014F, '4F05h not refused in a text mode (VBE-57)')
    else:
        for bank in range(banks):
            r = m.int10(0x4F05, bx=0, dx=bank)
            g = m.int10(0x4F05, bx=0x0100, dx=0xFFFF)
            page = bank * (4 if planar else 1)
            if r['ax'] != 0x004F or g['dx'] != bank or m.r['crtc'].get(0x6A, 0) & 0x3F != page:
                chk(False, '4F05h bank %d: AX %04X, get %X, CR6A %02X' % (bank, r['ax'], g['dx'], m.r['crtc'].get(0x6A, 0)))
                break
        chk(m.int10(0x4F05, bx=0, dx=banks)['ax'] == 0x014F, '4F05h bank %d (one past the memory) not refused' % banks)
        aliased = vbe_bank_aliases(m, banks)
        chk(not aliased, '4F05h banks %s do not reach their own memory (issue #99)' % ' '.join(map(str, aliased[:8])))
        m.int10(0x4F05, bx=0, dx=0)
    vbe_line_start_check(m, mode, mb, chk)
    # the BIOS output: the text calls in the text modes, 102h and the packed and direct colour modes
    # (D2 = 1, gfx/vesa.inc), nothing in 104h (D2 = 0)
    m.int10(0x0200, dx=0)
    m.int10(0x0E41, bx=0x000F)
    m.sync()
    if text:
        chk(m.mem(0xB8000, 2) == b'A\x07', 'AH=0Eh did not write at B800:0000 (%r)' % m.mem(0xB8000, 2))
        m.int10(0x0200, dx=(y - 1) << 8 | (x - 1))
        m.int10(0x0942, bx=0x001E, cx=1)
        at = 0xB8000 + ((y - 1) * x + x - 1) * 2
        chk(m.mem(at, 2) == b'B\x1E', 'AH=09h at the last cell (%d, %d) not at B800:%04X' % (y - 1, x - 1, at - 0xB8000))
    elif mode == 0x102 or mode in TTY_MODES:            # issues #74, #77 for the packed and direct ones
        chk(any(m.vram), 'AH=0Eh drew nothing (D2 = 1)')
        m.int10(0x0C0F, cx=x - 1, dx=y - 1)
        chk(m.int10(0x0D00, cx=x - 1, dx=y - 1)['ax'] & 0xFF == 0x0F, 'AH=0Ch/0Dh at the last pixel (D2 = 1)')
    else:
        chk(not any(m.vram), 'AH=0Eh drew in a mode with D2 = 0')
    m.int10(0x0003)
    now = vga_fresh(m)
    chk(now == fresh, 'mode 03h after it is not a fresh mode 03h (MODE-144): %s' % ', '.join(
        '%s %s (%s)' % (k, now[k], fresh.get(k)) for k in sorted(now) if now[k] != fresh.get(k))[:200])


def string_gfx(m: Machine, mode: int, al: int, read: Callable[[int, int], int], h: int) -> list[str]:
    """t_int10_edges, AH=13h in graphics mode: the string 'A' 0Ch 'B' 0Eh CR LF 'C' 0Ah (CX = 5) at
    row 2, column 3 with AL (2 or 3); read(x, y) gives a pixel. Each cell holds its glyph of the
    INT 43h font in its attribute's colour (B13-2, B13-3, B13-9), and the cursor is after 'C' (AL =
    3) or where it was (AL = 2; B13-7)."""
    m.int10(mode)
    m.int10(0x0200, dx=0x0101)
    m.mu.mem_write(0x6000, b'A\x0CB\x0E\r\nC\x0A')
    m.int10(0x1300 | al, bx=0x0000, cx=5, dx=0x0203, es=0x0000, bp=0x6000)
    off, seg = struct.unpack('<HH', m.mem(0x43 * 4, 4))
    font = m.mem(seg * 16 + off, 256 * h)
    m.sync()
    err = []
    for ch, colour, row, col in ((0x41, 0x0C, 2, 3), (0x42, 0x0E, 2, 4), (0x43, 0x0A, 3, 0)):
        for y in range(h):
            bits = font[ch * h + y]
            got = [read(col * 8 + x, row * h + y) for x in range(8)]
            want = [colour if bits & (0x80 >> x) else 0 for x in range(8)]
            if got != want:
                err.append('mode %02Xh AL=%d: %r line %d %s, expected %s' % (mode, al, chr(ch), y, got, want))
                break
    cur = bda(m, 0x50, 2)
    if cur != (0x0301 if al == 3 else 0x0101):
        err.append('mode %02Xh AL=%d: cursor %04X' % (mode, al, cur))
    return err


def dac_wrap(m: Machine) -> list[str]:
    """t_int10_edges, AX=1012h past entry FFh (B1012-2): 32 entries from F0h in one run go on at 00h
    after FFh; 272 entries from 00h (the entry by entry path, CX > 256) leave entries 00h-0Fh with the
    last 16 triples; with grey summing on, the 16 entries after FFh are grey."""
    m.int10(0x0003)
    err = []
    tab = bytes(((i * 3 + k) * 5 + 1) & 0x3F for i in range(272) for k in range(3))
    m.mu.mem_write(0x6000, tab)
    m.int10(0x1012, bx=0xF0, cx=32, dx=0x6000)
    want = {(0xF0 + i) & 0xFF: list(tab[3 * i:3 * i + 3]) for i in range(32)}
    bad = [e for e, v in want.items() if m.dac[e] != v]
    if bad:
        err.append('AX=1012h BX=F0h CX=32: entries %s not the table\'s' % ' '.join('%02X' % e for e in bad[:6]))
    m.int10(0x1012, bx=0, cx=272, dx=0x6000)
    want = {i & 0xFF: list(tab[3 * i:3 * i + 3]) for i in range(16, 272)}
    bad = [e for e, v in want.items() if m.dac[e] != v]
    if bad:
        err.append('AX=1012h BX=0 CX=272: entries %s not the table\'s' % ' '.join('%02X' % e for e in bad[:6]))
    m.int10(0x1200, bx=0x33)                            # grey summing on
    m.int10(0x1012, bx=0xF0, cx=32, dx=0x6000)
    m.int10(0x1201, bx=0x33)
    bad = [e for e in range(16) if len(set(m.dac[e])) != 1]
    if bad:
        err.append('AX=1012h with grey summing past FFh: entries %s not grey' % ' '.join('%02X' % e for e in bad))
    m.int10(0x0003)
    return err


def t_int10_edges(c: Ctx) -> str:
    """Paths no other test runs (issue #331): AH=13h with attribute bytes in the string (AL = 2, 3) in
    the graphics modes 12h and 13h (string_gfx), and AX=1012h with a count past entry FFh (dac_wrap)."""
    m = c.machine()
    err = []
    for al in (2, 3):
        err += string_gfx(m, 0x13, al, lambda x, y: m.vram[y * 320 + x], 8)
        err += string_gfx(m, 0x12, al, lambda x, y: m.int10(0x0D00, cx=x, dx=y)['ax'] & 0xFF, 16)
    err += dac_wrap(m)
    check(not err, '; '.join(err[:4]))
    return 'AH=13h AL=2, 3 in 12h and 13h; AX=1012h past FFh'


def t_vbe_winfunc(c: Ctx) -> str:
    """The far window function (WinFuncPtr of 4F01h, VBE-37, VBE-56) beyond 101h: in the planar 102h and
    104h (a window position is 64 KB of each plane, 4 CR6A pages, VBE-51) and the direct colour 111h
    and 112h, with 1, 2 and 4 MB: a far set of the first, second and last position puts it in CR6A
    (x 4 in the planar modes), a far get returns it, BX, CX, SI, DI, BP, DS, ES and the high halves
    are kept, IF is left alone; a position past the last leaves the bank (VBE-54)."""
    saved = Machine.vram
    calls = 0
    try:
        for mb in (1, 2, 4):
            Machine.vram = mb
            m = c.machine()
            for mode in (0x102, 0x104, 0x111, 0x112):
                if m.int10(0x4F02, bx=mode)['ax'] != 0x004F:
                    continue
                m.int10(0x4F01, cx=mode, es=0x3000)
                off, seg = struct.unpack('<HH', m.mem(0x3000C, 4))
                planar = VBE12_MODES[mode][2] == 3
                n = (mb << 4) // (4 if planar else 1)       # 64 KB window positions
                for bank in (1, n - 1, 0):
                    r = vbe_far(m, (seg, off), 0, bank)
                    page = m.r['crtc'].get(0x6A, 0) & 0x3F
                    check(page == bank * (4 if planar else 1) and r['eax'] >> 16 == 0xA5A5,
                          '%d MB %03Xh: far set %d: CR6A page %d' % (mb, mode, bank, page))
                    check((r['ebx'], r['ecx'], r['esi'], r['edi'], r['ebp'], r['ds'], r['es']) ==
                          (0x11110000, 0x22223333, 0x55556666, 0x77778888, 0x9999AAAA, 0x1234, 0x5678)
                          and r['edx'] >> 16 == 0x4444 and not r['flags'] & 0x200,
                          '%d MB %03Xh: far set changed registers: %s' % (mb, mode, {k: hex(v) for k, v in r.items()}))
                    r = vbe_far(m, (seg, off), 0x0100, 0xFFFF)
                    check(r['edx'] & 0xFFFF == bank, '%d MB %03Xh: far get %X, expected %X'
                          % (mb, mode, r['edx'] & 0xFFFF, bank))
                    calls += 2
                vbe_far(m, (seg, off), 0, n)
                check(m.r['crtc'].get(0x6A, 0) & 0x3F == 0, '%d MB %03Xh: far set %d (past the last) changed the '
                      'bank (VBE-54)' % (mb, mode, n))
            m.int10(0x0003)
    finally:
        Machine.vram = saved
    return '%d far calls' % calls


def vbe_bank_aliases(m: Machine, banks: int) -> list[int]:
    """The banks of the current VESA graphics mode that do not hold their own memory: through 4F05h,
    a CPU byte write of a tag at A000:0000h in every bank, then a CPU read of each, which puts 00h
    back (as VALIDATE's planar pages test, issue #99; in a planar mode the write reaches all four
    planes and the read gives plane 0)."""
    mu = m.mu
    # mov ax,0A000h / mov es,ax / mov [es:0],bl / hlt; the read: mov bl,[es:0] / mov [es:0],bh
    write = bytes.fromhex('b800a08ec026881e0000f4')
    read = bytes.fromhex('b800a08ec0268a1e000026883e0000f4')

    def run(code: bytes, bx: int) -> int:
        mu.mem_write(0x7D80, code)
        mu.reg_write(UC_X86_REG_BX, bx)
        mu.reg_write(UC_X86_REG_CS, 0)
        mu.reg_write(UC_X86_REG_EFLAGS, 0x202)
        mu.emu_start(0x7D80, 0x7D80 + len(code) - 1, count=100)
        return mu.reg_read(UC_X86_REG_BX) & 0xFF
    for bank in range(banks):
        m.int10(0x4F05, bx=0, dx=bank)
        run(write, 0x80 | bank)
    bad = []
    for bank in range(banks):
        m.int10(0x4F05, bx=0, dx=bank)
        if run(read, 0) != 0x80 | bank:
            bad.append(bank)
    return bad


def vbe_line_start_check(m: Machine, mode: int, mb: int, chk: Callable[[object, str], None]) -> None:
    """4F06h and 4F07h (VBE12 6.8, 6.9) in VESA mode `mode` with mb MB, for vbe_mode_check. In a text
    mode both refuse (VBE-6, project choice). In a graphics mode: the get after the mode set gives
    4F01h's BytesPerScanLine, the screen width and the lines of the memory (of a plane in a planar
    mode); a set of 2 x width + 1 pixels takes the next offset (CR13, CR51 bits 5-4; 8 bytes a unit,
    2 in a planar mode) or, past 10 bits, refuses; widths below the screen and BL = 02h refuse; in
    102h 0040:004Ah follows. 4F07h at pixel 13 of line 3: CR0D, CR0C and CR69 bits 3-0 hold the start
    in 4-byte units (bytes of a plane in a planar mode), the old fields are cleared, the get gives the
    pixel at or before 13; a start inside the 20 bits is set and read back, past the memory too (the
    last line inside them and the first line past the memory; VBE-65, issue #278), while the first line above them, DX = FFFFh and BX = 0080h refuse. Then the mode's own line
    and start come back, and the next 4F02h of the mode gives the default line again."""
    x, y, model, bpp, _, _ = VBE12_MODES[mode]
    if model == 0:
        before = vga_state(m)
        for ax, bx in ((0x4F06, 0x0001), (0x4F07, 0x0001), (0x4F07, 0x0000)):
            chk(m.int10(ax, bx=bx, cx=x * 8)['ax'] == 0x014F, '%04Xh BX=%04X not refused in a text mode (VBE-6)' % (ax, bx))
        chk(vga_state(m) == before, '4F06h/4F07h changed a text mode')
        return
    planar = model == 3
    bits = 1 if planar else {8: 8, 15: 16, 16: 16, 32: 32}[bpp]   # the bits of a pixel in one plane
    unit, start_unit = (2, 1) if planar else (8, 4)
    plane = (mb << 20) // (4 if planar else 1)
    cr = m.r['crtc']

    def line_get() -> tuple[int, int, int, int]:
        r = m.int10(0x4F06, bx=0x0001, cx=0xEEEE, dx=0xEEEE)
        return r['ax'], r['bx'], r['cx'], r['dx']

    def want(nbytes: int) -> tuple[int, int, int, int]:
        return 0x004F, nbytes, nbytes * 8 // bits, min(0xFFFF, plane // nbytes)

    pitch = x * bits // 8
    chk(line_get() == want(pitch), '4F06h get %s, expected %s' % (line_get(), want(pitch)))
    units = -(-(2 * x + 1) * bits // (8 * unit))
    r = m.int10(0x4F06, bx=0x0000, cx=2 * x + 1)
    if units > 0x3FF:
        chk(r['ax'] == 0x014F and line_get() == want(pitch), '4F06h set %d pixels (offset %d) not refused' % (2 * x + 1, units))
    else:
        wide = units * unit
        got = (r['ax'], r['bx'], r['cx'], r['dx'])
        reg = cr.get(0x13, 0) | (cr.get(0x51, 0) >> 4 & 3) << 8
        chk(got == want(wide) and line_get() == want(wide) and reg == units and not cr.get(0x43, 0) & 4,
            '4F06h set %d pixels: %s, offset %d, expected %s, offset %d' % (2 * x + 1, got, reg, want(wide), units))
        chk(mode != 0x102 or bda(m, 0x4A, 2) == wide, '4F06h set in 102h: 0040:004Ah %d, expected %d' % (bda(m, 0x4A, 2), wide))
        pitch = wide
    before = vga_state(m)
    for bx, cx in ((0x0000, x - 1), (0x0002, 2 * x), (0x0000, 0xFFFF)):
        r = m.int10(0x4F06, bx=bx, cx=cx)
        chk(r['ax'] == 0x014F and vga_state(m) == before, '4F06h BX=%04X CX=%d not refused, or the state changed' % (bx, cx))
    nbytes = 3 * pitch + 13 * bits // 8
    addr = nbytes // start_unit
    r = m.int10(0x4F07, bx=0x0000, cx=13, dx=3)
    reg = cr.get(0x0D, 0) | cr.get(0x0C, 0) << 8 | (cr.get(0x69, 0) & 0x0F) << 16
    chk(r['ax'] == 0x004F and reg == addr and not cr.get(0x31, 0) & 0x30 and not cr.get(0x51, 0) & 0x03,
        '4F07h (13, 3): AX %04X, start %05X, expected %05X; CR31 %02X CR51 %02X' % (r['ax'], reg, addr, cr.get(0x31, 0), cr.get(0x51, 0)))
    g = m.int10(0x4F07, bx=0xFF01, cx=0xEEEE, dx=0xEEEE)
    pix = (addr * start_unit - 3 * pitch) * 8 // bits
    chk((g['ax'], g['bx'], g['cx'], g['dx']) == (0x004F, 0x0001, pix, 3),
        '4F07h get %04X %04X %d %d, expected BX 0001h, pixel %d, line 3' % (g['ax'], g['bx'], g['cx'], g['dx'], pix))
    # VBE-65 (issue #278): a start inside the 20-bit register is set, past the memory too; the first
    # line whose start is above FFFFFh is refused
    top = 0xFFFFF * start_unit // pitch
    for dx in (top, -(-plane // pitch)):
        if dx * pitch // start_unit > 0xFFFFF:
            continue
        r = m.int10(0x4F07, bx=0x0000, cx=0, dx=dx)
        g = m.int10(0x4F07, bx=0x0001, cx=0xEEEE, dx=0xEEEE)
        reg = cr.get(0x0D, 0) | cr.get(0x0C, 0) << 8 | (cr.get(0x69, 0) & 0x0F) << 16
        chk(r['ax'] == 0x004F and (g['ax'], g['cx'], g['dx']) == (0x004F, 0, dx) and reg == dx * pitch // start_unit,
            '4F07h (0, %d) with %d MB (VBE-65): AX %04X, start %05X, get %04X (%d, %d)' % (dx, mb, r['ax'], reg, g['ax'], g['cx'], g['dx']))
    m.int10(0x4F07, bx=0x0000, cx=13, dx=3)
    before = vga_state(m)
    for bx, dx in ((0x0000, -(-(0x100000 * start_unit) // pitch)), (0x0000, 0xFFFF), (0x0080, 0), (0x0100, 0), (0x0002, 0)):
        r = m.int10(0x4F07, bx=bx, cx=0, dx=dx)
        chk(r['ax'] == 0x014F and vga_state(m) == before, '4F07h BX=%04X DX=%d not refused, or the state changed' % (bx, dx))
    m.int10(0x4F06, bx=0x0000, cx=x)
    m.int10(0x4F07, bx=0x0000, cx=0, dx=0)
    chk(line_get() == want(x * bits // 8) and not any(cr.get(i, 0) for i in (0x0C, 0x0D, 0x69)),
        '4F06h/4F07h back to the mode\'s own line and start 0')
    if units <= 0x3FF:
        m.int10(0x4F06, bx=0x0000, cx=2 * x)
        m.int10(0x4F02, bx=mode)
        chk(line_get() == want(x * bits // 8), '4F02h after 4F06h: the line not back to the default')


# the modes the text and pixel calls draw in through the banks (gfx/vesa.inc, issues #74 and #77):
# packed at 8 bits and direct colour
TTY_MODES = [mode for mode in VBE12_LISTED if VBE12_MODES[mode][2] == 6 or VBE12_MODES[mode][2:4] == (4, 8)]


def tty_engine_k(line: int) -> int:
    """The engine lines a scan line of line bytes is at 1 byte a pixel (gfx/vesascroll.inc): line / the
    widest CR50 width (1600, 1280, 1152, 1024, 800, 640) that divides it; 1 is one BitBLT for a whole
    window, more one BitBLT a line and piece."""
    return line // next(w for w in (1600, 1280, 1152, 1024, 800, 640) if line % w == 0)


def tty_bytes(bpp: int) -> int:
    """The bytes of a pixel at bpp bits in a TTY_MODES mode."""
    return {8: 1, 15: 2, 16: 2, 32: 4}[bpp]


def tty_pixel(m: Machine, index: int, bpp: int) -> int:
    """The pixel of DAC entry index in a TTY_MODES mode of bpp bits: at 8 bits the entry itself (issue
    #74); in a direct colour mode (issue #77) each 6-bit DAC value (AH=10h AL=15h: DH red, CH green, CL
    blue) widened to 8 bits with its top bits repeated below, its top MaskSize bits at FieldPosition
    (VBE12 6.3, VBE12_MASKS)."""
    if bpp == 8:
        return index
    r = m.int10(0x1015, bx=index)
    rgb = (r['dx'] >> 8 & 0x3F, r['cx'] >> 8 & 0x3F, r['cx'] & 0x3F)
    masks = VBE12_MASKS[bpp]
    pixel = 0
    for k, v in enumerate(rgb):
        size, pos = masks[2 * k], masks[2 * k + 1]
        pixel |= ((v << 2 | v >> 4) >> (8 - size)) << pos
    return pixel


def tty_cell(m: Machine, mode: int, row: int, col: int, code: int, pixel: int, bg: int = 0) -> str:
    """'' when the cell at row, col of TTY_MODES mode mode holds the INT 43h glyph of code, its 1
    bits pixel and its 0 bits bg, else what differs (the lines from video memory offset 0, 4F06h's
    bytes a line as the mode set leaves them). Code 0, the blank glyph, checks a cell filled with bg."""
    x, _, _, bpp, _, cell = VBE12_MODES[mode]
    pb = tty_bytes(bpp)
    off, seg = struct.unpack('<HH', m.mem(0x43 * 4, 4))
    glyph = m.mem(seg * 16 + off + code * cell, cell)
    m.sync()
    for line in range(cell):
        for i in range(8):
            a = ((row * cell + line) * x + col * 8 + i) * pb
            got = int.from_bytes(m.vram[a:a + pb], 'little')
            want = pixel if glyph[line] & (0x80 >> i) else bg
            if got != want:
                return 'cell %d,%d (%02Xh): line %d pixel %d is %X, not %X' % (row, col, code, line, i, got, want)
    return ''


def tty_regs(m: Machine) -> tuple[int, ...]:
    """What AH=0Eh keeps in a TTY_MODES mode (issues #74, #77): the bank (CR6A, CR35, CR51), CR50,
    CR40 and the S3 keys and indexes."""
    cr = m.r['crtc']
    return tuple(cr.get(i, 0) for i in (0x6A, 0x35, 0x51, 0x50, 0x40)) + s3_keys(m)


def tty_text_mode(m: Machine, mode: int) -> list[str]:
    """The checks of t_int10_vesa_text in one TTY_MODES mode, set on m."""
    err = []
    x, y, _, bpp, _, cell = VBE12_MODES[mode]
    cols, last = bda(m, 0x4A, 2), bda(m, 0x84)
    white, grey = tty_pixel(m, 0x0F, bpp), tty_pixel(m, 0x07, bpp)
    m.int10(0x4F05, bx=0, dx=1)                         # the caller's bank 1
    regs = tty_regs(m)
    for ch in b'Hi':
        m.int10(0x0E00 | ch, bx=0x0F)
    err += [e for e in (tty_cell(m, mode, 0, 0, 0x48, white), tty_cell(m, mode, 0, 1, 0x69, white)) if e]
    if bda(m, 0x50, 2) != 0x0002:
        err.append('cursor %04X after "Hi", not 0002' % bda(m, 0x50, 2))
    if tty_regs(m) != regs:
        err.append('registers %s after AH=0Eh, not %s' % (tty_regs(m), regs))
    row = 0x10000 // (cell * x * tty_bytes(bpp))        # the row that crosses into bank 1
    m.int10(0x0200, dx=row << 8 | (cols - 1))
    m.int10(0x0E5A, bx=0x07)
    err += [e for e in [tty_cell(m, mode, row, cols - 1, 0x5A, grey)] if e]
    if bda(m, 0x50, 2) != (row + 1) << 8:
        err.append('cursor %04X after the last column of row %d' % (bda(m, 0x50, 2), row))
    m.int10(0x0200, dx=last << 8 | 5)
    m.int10(0x0E58, bx=0x0F)
    m.int10(0x0200, dx=last << 8 | (cols - 1))
    n = len(m.engine.done)
    m.int10(0x0E51, bx=0x0F)
    m.int10(0x0E52, bx=0x0F)                            # wraps below the last row: the scroll
    done = [k for k, _ in m.engine.done[n:]]
    k = tty_engine_k(x * tty_bytes(bpp))
    want_blt = ['BitBLT'] * (1 if k == 1 else last * cell * k)
    if done != want_blt:
        err.append('the scroll ran %s, not %d BitBLT (the CPU fills the last row)' % (done[:3], len(want_blt)))
    for at in ((row - 1, cols - 1, 0x5A, grey), (last - 1, 5, 0x58, white), (last - 1, cols - 1, 0x51, white),
               (last, 0, 0x52, white), (last, 5, 0x20, white), (0, 0, 0x20, white)):
        err += [e + ' after the scroll' for e in [tty_cell(m, mode, *at)] if e]
    if bda(m, 0x50, 2) != last << 8 | 1:
        err.append('cursor %04X after the scroll, not %04X' % (bda(m, 0x50, 2), last << 8 | 1))
    if tty_regs(m) != regs:
        err.append('registers %s after the scroll, not %s' % (tty_regs(m), regs))
    return ['%03Xh: %s' % (mode, e) for e in err]


def t_int10_vesa_text(c: Ctx) -> str:
    """Issues #74 and #77: AH=0Eh draws in the VESA packed modes 100h, 101h, 103h, 105h, 107h and the
    direct colour modes 10Dh-117h, so DOS output is seen there (gfx/vesa.inc). In each mode that
    fits 2 MB: "Hi" at the top left in colour 0Fh, every pixel of both cells the INT 43h glyph in the
    pixel of the DAC entry (the entry at 8 bits, else its colour packed by the mode's masks, tty_pixel),
    0 elsewhere, and the cursor after it; a cell whose lines lie in two 64 KB banks, in colour 07h;
    at the end of the last row the next character wraps and the text rows scroll up one row by engine
    BitBLTs, one where a scan line is one engine line, else one a line and piece, and a CPU fill
    (every cell checked moved up a row, the last row blank, the cursor on
    it); the caller's bank (4F05h), CR50, CR40, the keys and indexes back as found. Then with the
    engine stuck a scroll returns, the engine reset, and the cursor is on the last row. The other
    output calls: int10.vesa_output."""
    m = c.machine()
    err: list[str] = []
    for mode in TTY_MODES:
        if m.int10(0x4F02, bx=mode)['ax'] != 0x004F:
            continue
        err += tty_text_mode(m, mode)
    m.int10(0x4F02, bx=0x110)
    last = bda(m, 0x84)
    m.int10(0x0200, dx=last << 8)
    m.engine.stuck = True
    m.int10(0x0E0A, bx=0x0F)
    if m.engine.stuck or bda(m, 0x50, 2) != last << 8:
        err.append('stuck engine: still stuck %s, cursor %04X' % (m.engine.stuck, bda(m, 0x50, 2)))
    m.int10(0x0003)
    check(not err, '; '.join(err[:6]))
    return '%d modes' % len(TTY_MODES)


def vesa_scroll_case(m: Machine, rows: int, cols: int, fault: Callable[[], None] | None = None) -> tuple[bool, int, bool]:
    """AX=0601h over rows x cols cells from the top left in the VESA mode set on m, video memory A5h
    first: -> (memory unchanged, engine commands it wrote, engine still stuck). fault runs just before
    the call."""
    m.sync()
    m.vram[:] = b'\xA5' * len(m.vram)
    m.reload_window()
    n = m.ge_cmds
    if fault:
        fault()
    m.int10(0x0601, bx=0x0700, cx=0, dx=(rows - 1) << 8 | (cols - 1))
    m.sync()
    return m.vram.count(0xA5) == len(m.vram), m.ge_cmds - n, m.engine.stuck


def t_int10_vesa_scroll(c: Ctx) -> str:
    """The VESA scroll where the engine does not move the lines (gfx/vesascroll.inc, issue #331). The
    window is left as it was, on purpose, when no CR50 width divides the line (4F06h 1000 pixels in
    101h: no engine command, memory unchanged) and when the window reaches past video memory (1 MB,
    4F06h 4096 pixels, 256 lines: the whole screen; a window of rows 0-9, inside it, does scroll). In
    117h (2048 bytes a line, two engine lines of 1024) an engine stuck after the first piece of the
    first line: the call returns, the engine is reset, and the bank, CR50, CR40 and the S3 keys are
    as before. features.md: the CPU does the clear's work, not the scroll's."""
    saved = Machine.vram
    try:
        Machine.vram = 2
        m = c.machine()
        m.int10(0x4F02, bx=0x101)
        r = m.int10(0x4F06, bx=0, cx=1000)
        check(r['ax'] == 0x004F and r['bx'] == 1000, '4F06h 1000 pixels in 101h: AX %04X BX %d' % (r['ax'], r['bx']))
        regs = tty_regs(m)
        kept, cmds, _ = vesa_scroll_case(m, 30, 80)
        check(kept and cmds == 0 and tty_regs(m) == regs, '1000 bytes a line (no CR50 width divides it): '
              'memory kept %s, %d engine commands, registers %s, before %s' % (kept, cmds, tty_regs(m), regs))
        m.int10(0x4F02, bx=0x117)
        regs = tty_regs(m)
        kept, cmds, _ = vesa_scroll_case(m, 48, 128)
        check(not kept and cmds > 2, '117h with the engine working: memory kept %s, %d engine commands, '
              'expected a line in pieces' % (kept, cmds))
        write = m.engine.write
        blts: list[int] = []

        def stick(mm: Any, port: int, size: int, val: int) -> None:
            write(mm, port, size, val)
            if port == 0x9AE8 and (val >> 13) == 6:     # a BitBLT: stuck after the first one
                blts.append(val)
                mm.engine.stuck = True
        m.engine.write = stick  # type: ignore[method-assign, assignment]
        kept, cmds, stuck = vesa_scroll_case(m, 48, 128)
        m.engine.write = write  # type: ignore[method-assign]
        check(len(blts) == 1 and not stuck and tty_regs(m) == regs, '117h, the engine stuck after the first '
              'piece: %d BitBLTs, still stuck %s, registers %s, before %s' % (len(blts), stuck, tty_regs(m), regs))
        Machine.vram = 1
        m = c.machine()
        m.int10(0x4F02, bx=0x101)
        r = m.int10(0x4F06, bx=0, cx=4096)
        check(r['ax'] == 0x004F and r['bx'] == 4096 and r['dx'] * 4096 <= len(m.vram),
              '4F06h 4096 pixels at 1 MB: AX %04X BX %d DX %d' % (r['ax'], r['bx'], r['dx']))
        kept, cmds, _ = vesa_scroll_case(m, 30, 80)
        check(kept and cmds == 0, 'a window past video memory (1 MB, 4096 bytes a line, 30 rows): memory kept %s, '
              '%d engine commands' % (kept, cmds))
        kept, cmds, _ = vesa_scroll_case(m, 10, 80)
        check(not kept and cmds > 0, 'rows 0-9 inside video memory (1 MB, 4096 bytes a line): memory kept %s, '
              '%d engine commands' % (kept, cmds))
    finally:
        Machine.vram = saved
    return 'no width: kept; past memory: kept; 117h stuck after one piece: reset'


def vesa_output_mode(m: Machine, mode: int) -> list[str]:
    """The checks of t_int10_vesa_output in one TTY_MODES mode, set on m."""
    err = []
    x, y, _, bpp, _, cell = VBE12_MODES[mode]
    cols, last = bda(m, 0x4A, 2), bda(m, 0x84)
    white, blue, green, yellow = (tty_pixel(m, i, bpp) for i in (0x0F, 0x01, 0x02, 0x0E))
    m.int10(0x4F05, bx=0, dx=1)                         # the caller's bank 1
    regs = tty_regs(m)
    # AH=09h: background BH; CX cells to the right, on into the next row; the cursor stays
    for r in range(8):
        m.int10(0x0200, dx=r << 8)
        m.int10(0x0941 + r, bx=0x010F, cx=cols)         # row r: 'A' + r in white on blue
    m.int10(0x0200, dx=8 << 8 | (cols - 1))
    m.int10(0x095A, bx=0x010F, cx=2)
    err += [e for e in (tty_cell(m, mode, 3, cols - 1, 0x44, white, blue), tty_cell(m, mode, 8, cols - 1, 0x5A, white, blue),
                        tty_cell(m, mode, 9, 0, 0x5A, white, blue), tty_cell(m, mode, 9, 1, 0, white)) if e]
    if bda(m, 0x50, 2) != 8 << 8 | (cols - 1):
        err.append('cursor %04X after AH=09h, not %04X' % (bda(m, 0x50, 2), 8 << 8 | (cols - 1)))
    # AH=08h: the code of the cell at the cursor, a pixel set when not 0 (B08-5: on blue every pixel is
    # set, glyph DBh); a blank cell matches glyph 00h
    m.int10(0x0200, dx=12 << 8 | 7)
    m.int10(0x0943, bx=0x000F, cx=1)
    got = m.int10(0x0800)['ax']
    m.int10(0x0200, dx=2 << 8 | 7)
    onblue = m.int10(0x0800)['ax']
    m.int10(0x0200, dx=12 << 8)
    blank = m.int10(0x0800, bx=0x0300)['ax']
    if (got, onblue, blank) != (0x0843, 0x08DB, 0x0800):
        err.append('AH=08h returned %04X on "C", %04X on "C" on blue and %04X on a blank cell, not 0843, 08DB '
                   'and 0800' % (got, onblue, blank))
    m.int10(0x0600, bx=0x0000, cx=12 << 8, dx=12 << 8 | (cols - 1))
    # AH=06h/07h on a window of rows 1-6 across the middle column, where a scan line of two engine
    # lines splits (tty_engine_k)
    left, right = cols // 2 - 2, cols // 2 + 1
    m.int10(0x0602, bx=0x0200, cx=1 << 8 | left, dx=6 << 8 | right)        # up 2, new lines green
    for row, code, fg, bg in ((1, 0x44, white, blue), (4, 0x47, white, blue), (5, 0, white, green),
                              (6, 0, white, green), (0, 0x41, white, blue), (7, 0x48, white, blue)):
        for col in (left, right):
            err += [e + ' after AH=06h' for e in [tty_cell(m, mode, row, col, code, fg, bg)] if e]
    err += [e + ' after AH=06h' for e in [tty_cell(m, mode, 1, left - 1, 0x42, white, blue),
                                          tty_cell(m, mode, 1, right + 1, 0x42, white, blue)] if e]
    m.int10(0x0701, bx=0x0E00, cx=1 << 8 | left, dx=6 << 8 | right)        # down 1, new line yellow
    for row, code, fg, bg in ((1, 0, white, yellow), (2, 0x44, white, blue), (6, 0, white, green)):
        err += [e + ' after AH=07h' for e in [tty_cell(m, mode, row, left, code, fg, bg)] if e]
    m.int10(0x0600, bx=0x0000, cx=10 << 8, dx=11 << 8 | (cols - 1))        # AL = 0: the window blank
    err += [e + ' after AH=06h AL=0' for e in [tty_cell(m, mode, 10, 0, 0, white), tty_cell(m, mode, 11, cols - 1, 0, white)] if e]
    # AH=13h: CR and LF act, the attribute bytes (AL = 3) and the cursor after the string
    m.mu.mem_write(0x8000, b'J\x0eK\x0f\r\nL\x0e')
    m.int10(0x1303, bx=0x0000, cx=5, dx=14 << 8 | 3, es=0x0800, bp=0)
    err += [e + ' after AH=13h' for e in (tty_cell(m, mode, 14, 3, 0x4A, yellow), tty_cell(m, mode, 14, 4, 0x4B, white),
                                          tty_cell(m, mode, 15, 0, 0x4C, yellow)) if e]
    if bda(m, 0x50, 2) != 15 << 8 | 1:
        err.append('cursor %04X after AH=13h, not 0F01' % bda(m, 0x50, 2))
    # AH=0Ch/0Dh: the pixel's bytes, read back; nothing past video memory
    m.int10(0x0C0E, cx=x - 1, dx=y - 1)
    a = ((y - 1) * x + x - 1) * tty_bytes(bpp)
    m.sync()
    if int.from_bytes(m.vram[a:a + tty_bytes(bpp)], 'little') != yellow:
        err.append('AH=0Ch: the last pixel is not colour 0Eh')
    for cx, dx, want in ((x - 1, y - 1, 0x0D0E), (0, 0xFFFF, 0x0D77)):
        got = m.int10(0x0D77, cx=cx, dx=dx)['ax']
        if got != want:
            err.append('AH=0Dh at %d,%d returned %04X, not %04X' % (cx, dx, got, want))
    # AH=05h: one page, the CRTC start (4F07h's) left alone
    m.int10(0x4F07, bx=0, cx=0, dx=1)
    start = tuple(m.r['crtc'].get(i, 0) for i in (0x0C, 0x0D, 0x69))
    m.int10(0x0501)
    if bda(m, 0x62) != 0 or tuple(m.r['crtc'].get(i, 0) for i in (0x0C, 0x0D, 0x69)) != start:
        err.append('AH=05h AL=1: page %d, CR0C/0D/69 %s, not 0 and %s' % (
            bda(m, 0x62), tuple(m.r['crtc'].get(i, 0) for i in (0x0C, 0x0D, 0x69)), start))
    m.int10(0x4F07, bx=0, cx=0, dx=0)
    if tty_regs(m) != regs:
        err.append('registers %s after the calls, not %s' % (tty_regs(m), regs))
    return ['%03Xh: %s' % (mode, e) for e in err]


def t_int10_vesa_output(c: Ctx) -> str:
    """Issue #74, Q-2026-11-25-6: with ModeAttributes D2 = 1 the other output calls draw in the VESA
    packed and direct colour modes as in mode 13h (gfx/vesa.inc), in each mode that fits 2 MB:
    AH=09h in colour BL on background BH, CX cells on into the next row, the cursor kept; AH=08h
    the code of a cell, 00h on a blank one; AH=06h up 2 and AH=07h down 1 on a window across the
    middle column (the engine lines split there in the modes of two engine lines a scan line), the
    new lines in colour BH, the cells beside the window kept, AL = 0 blanks the window; AH=13h with
    attribute bytes, CR and LF, the cursor after it; AH=0Ch/0Dh at the last pixel (in a direct
    colour mode the DAC entry found back from the pixel), AH=0Dh past video memory AL as given;
    AH=05h one page and the CRTC start of 4F07h kept; the caller's bank, CR50, CR40, the keys and
    indexes back as found."""
    m = c.machine()
    err: list[str] = []
    n = 0
    for mode in TTY_MODES:
        if m.int10(0x4F02, bx=mode)['ax'] != 0x004F:
            continue
        n += 1
        err += vesa_output_mode(m, mode)
    m.int10(0x0003)
    check(not err, '; '.join(err[:6]))
    return '%d modes' % n


def vga_fresh(m: Machine) -> dict[str, int]:
    """The state MODE-144 asks back after a VESA mode: the VGA registers, CR30 and up, the sequencer;
    not CR3B (no effect with CR34 bit 4 = 0, MODE-147) and not SR12/SR13 (a VGA mode never writes
    them: MISC picks the chip's own clock, MODE-145), as int10.m4_calls."""
    st = {REGNAMES[i]: v for i, v in enumerate(m.snapshot())}
    st.update({'CR%02X' % k: v for k, v in m.r['crtc'].items() if k >= 0x30 and k != 0x3B})
    st.update({'SR%02X' % k: v for k, v in m.r['seq'].items() if k not in (0x12, 0x13)})
    return {k: v for k, v in st.items() if v or k in REGNAMES}


def t_int10_m4_calls(c: Ctx) -> str:
    """The calls of milestone 4 (milestone-calls.md, Chris's 3D Benchmark, OBS-M4-320 and OBS-M4-640)
    in their order, with the outputs the contract names: AX=1A00h BL=08h; AH=12h BL=34h AL=12h;
    3 x 4F00h, 2 x 4F01h 100h and 101h, 4F02h 101h, AH=0Fh AL=40h; after the drawing through CR35
    (the program banks by hand: CR6A = 0, CR35 bits 3-0, CR51 bits 3-2 = 0 and CR31 bits 0 and 3 =
    1 after 4F02h), AH=00h AL=03h gives a fresh mode 03h (MODE-144)."""
    ref = c.machine()
    ref.int10(0x0003)
    want03 = ref.snapshot()
    want_s3 = {k: v for k, v in ref.r['crtc'].items() if k >= 0x30}
    want_sr = dict(ref.r['seq'])
    m = c.machine()
    for run in ('320', '640'):
        r = m.int10(0x1A00)
        check(r['ax'] & 0xFF == 0x1A and r['bx'] & 0xFF == 0x08, '%s: AX=1A00h AX %04X BX %04X' % (run, r['ax'], r['bx']))
        m.int10(0x0003)
        r = m.int10(0x1200, bx=0x34)
        check(r['ax'] & 0xFF == 0x12, '%s: AH=12h BL=34h AL %02X' % (run, r['ax'] & 0xFF))
        if run == '320':
            m.int10(0x0013)
            check(bda(m, 0x49) == 0x13, '320: mode 13h not set')
        else:
            check(m.int10(0x0F00)['ax'] & 0x7F == 3, '640: AH=0Fh not mode 03h')
            for _ in range(3):
                check(m.int10(0x4F00, es=0x0800, di=0)['ax'] == 0x004F, '640: 4F00h failed')
            for cx in (0x100, 0x100, 0x101, 0x101):
                r = m.int10(0x4F01, cx=cx, es=0x0900, di=0)
                check(r['ax'] == 0x004F, '640: 4F01h %04X failed' % cx)
                # D0 = 1 for both: 100h is settable since the owner's decision of 24 November 2026
                # (every VBE 1.2 mode), which replaced Q100's D0 = 0
                check(m.mem(0x9000, 1)[0] & 1, '640: 4F01h %04X D0 0' % cx)
            check(m.int10(0x4F02, bx=0x0101)['ax'] == 0x004F, '640: 4F02h 101h failed')
            cr = m.r['crtc']
            check(cr.get(0x6A, 0) == 0 and not cr.get(0x51, 0) & 0x0C and not cr.get(0x35, 0) & 0x0F and cr.get(0x31, 0) & 0x09 == 0x09,
                  '640: after 4F02h CR6A %02X CR51 %02X CR35 %02X CR31 %02X' % (cr.get(0x6A, 0), cr.get(0x51, 0), cr.get(0x35, 0), cr.get(0x31, 0)))
            check(m.int10(0x0F00)['ax'] & 0xFF == 0x40, '640: AH=0Fh after 101h not 40h')
            # the program draws: CR35 banking by hand (the keys open, as the program leaves them)
            outw(m, 0x3D4, 0x4838)
            for bank in range(5):
                outw(m, 0x3D4, ((m.r['crtc'].get(0x35, 0) & 0xF0) | bank) << 8 | 0x35)
                m.mu.mem_write(0xA0000, bytes([bank + 1]) * 0x10000)
            m.sync()
            check(m.vram[4 * 0x10000] == 5 and m.vram[0] == 1, '640: CR35 banking did not reach bank 4')
            outw(m, 0x3D4, 0x0038)
        for _ in range(2):
            m.int10(0x0003)
        m.int10(0x1200, bx=0x34)
        r = m.int10(0x0F00)
        check(r['ax'] == 0x5003, '%s: back to text: AH=0Fh AX %04X' % (run, r['ax']))
        got = m.snapshot()
        bad = ['%s %02X (%02X)' % (REGNAMES[i], g, w) for i, (g, w) in enumerate(zip(got, want03)) if g != w]
        check(not bad, '%s: AX=0003h: registers differ from a fresh mode 03h: %s' % (run, ', '.join(bad[:6])))
        s3 = {k: v for k, v in m.r['crtc'].items() if k >= 0x30}
        bad = ['CR%02X %02X (%02X)' % (k, s3.get(k, 0), want_s3.get(k, 0)) for k in sorted(set(s3) | set(want_s3))
               if s3.get(k, 0) != want_s3.get(k, 0) and k != 0x3B]
        bad += ['SR%02X %02X (%02X)' % (k, m.r['seq'].get(k, 0), v) for k, v in want_sr.items() if m.r['seq'].get(k, 0) != v]
        check(not bad, '%s: MODE-144: S3 registers differ from a fresh mode 03h: %s' % (run, ', '.join(bad[:8])))
    return 'both runs: 320x200 (13h) and 640x480 (4F02h 101h, CR35 banking), back to 03h as fresh'


# a stand-in for the system BIOS's INT 17h at 0000:7E00: each character goes to 0000:8000 on, the
# count to 0000:7FFE, and AH = the status in 0000:7FFC (90h: not busy, selected; RBIL #00631)
PRINTER = bytes.fromhex('1E 53 31DB 8EDB 8B1EFE7F 888700 80 FF06FE7F 8A26FC7F 5B 1F CF'.replace(' ', ''))


def int_call(m: Machine, n: int, ret: int = 0xF4) -> None:
    """INT n from a stub at 0000:7D40 that stops before the byte ret after the INT instruction."""
    mu = m.mu
    mu.mem_write(0x7D40, bytes([0xCD, n, ret]))
    for reg, v in ((UC_X86_REG_CS, 0), (UC_X86_REG_SS, 0), (UC_X86_REG_SP, 0x7000), (UC_X86_REG_DS, 0),
                   (UC_X86_REG_ES, 0), (UC_X86_REG_EFLAGS, 0x202)):
        mu.reg_write(reg, v)
    mu.emu_start(0x7D40, 0x7D42, count=Machine.call_limit)
    check(mu.reg_read(UC_X86_REG_IP) == 0x7D42, 'INT %02Xh did not return' % n)


def t_int10_prtsc(c: Ctx) -> None:
    """AH=12h BL=20h installs the ROM's INT 05h print screen (B12.20-1): it prints every row of the
    screen (25, and 50 after AX=1112h) to INT 17h, keeps the status in 0050:0000h (B12.20-2) and puts
    the cursor back; the project choices of prtsc.inc: control codes print as spaces, a call while
    the status is 01h or from a failed BOUND prints nothing, a printer error gives status FFh."""
    m = c.machine()
    mu = m.mu
    mu.mem_write(0x7E00, PRINTER)
    mu.mem_write(0x17 * 4, struct.pack('<HH', 0x7E00, 0))

    def prtsc(status: int = 0x90, ret: int = 0xF4) -> bytes:
        mu.mem_write(0x7FFC, bytes([status, 0, 0, 0]))
        int_call(m, 5, ret)
        return m.mem(0x8000, word(m, 0x7FFE))

    def screen(rows: int) -> bytes:
        lines = [(b'row %02d' % r).ljust(80, b'.') for r in range(rows)]
        lines[1] = b'\x00\x07\x0A\x0C\x0D\x1B\x01' + lines[1][7:]
        for r, l in enumerate(lines):
            mu.mem_write(0xB8000 + 160 * r, bytes(b for ch in l for b in (ch, 0x07)))
        return b'\r\n' + b''.join(l.replace(b'\x00', b' ')[:7].translate(
            bytes(32 if 7 <= i <= 13 or i == 0x1B else i for i in range(256))) + l[7:] + b'\r\n' for l in lines)

    m.int10(0x0003)
    r = m.int10(0x1200, bx=0x20)
    check(r['ax'] == 0x1200 and r['bx'] == 0x20, 'AH=12h BL=20h: AX %04X BX %04X, expected as given' % (r['ax'], r['bx']))
    off, seg = struct.unpack('<HH', m.mem(0x14, 4))
    check(seg == 0xC000, 'INT 05h %04X:%04X does not point into the ROM' % (seg, off))
    for rows, ax in ((25, None), (50, 0x1112)):
        if ax:
            m.int10(ax, bx=0)
        want = screen(rows)
        m.int10(0x0200, dx=0x0507)
        out = prtsc()
        check(out == want, '%d rows: printed %d bytes, expected %d; first difference at %d' % (
            rows, len(out), len(want), next((i for i, (a, b) in enumerate(zip(out, want)) if a != b), min(len(out), len(want)))))
        check(m.mem(0x500, 1)[0] == 0, '%d rows: status %02Xh after the print, expected 00h' % (rows, m.mem(0x500, 1)[0]))
        check(bda(m, 0x50, 2) == 0x0507, '%d rows: cursor %04Xh, expected 0507h (put back)' % (rows, bda(m, 0x50, 2)))
    mu.mem_write(0x500, b'\x01')
    check(prtsc() == b'', 'status 01h (printing): a second print started')
    mu.mem_write(0x500, b'\x00')
    check(prtsc(ret=0x62) == b'', 'INT 05h from a failed BOUND (return address at 62h) printed')
    out = prtsc(status=0x01)                    # timeout on the first character
    check(out == b'\r' and m.mem(0x500, 1)[0] == 0xFF,
          'printer timeout: printed %r, status %02Xh, expected one CR and FFh' % (out[:8], m.mem(0x500, 1)[0]))
    check(bda(m, 0x50, 2) == 0x0507, 'printer timeout: cursor %04Xh, expected 0507h' % bda(m, 0x50, 2))


def t_int10_m3_calls(c: Ctx) -> str:
    """The calls of milestone 3 (milestone-calls.md, Superscape 3D Bench 1.0c, OBS-M3) in their order:
    AX=0013h erases the screen (B00-5), five AX=1012h BX=0 CX=0100h load all 256 DAC entries from
    ES:DX and change neither the table nor BX, CX, DX, ES (B1012-1), and AX=0003h sets every standard
    register and the EGA colours as a mode 03h set from power-on does (B00-7, B00-11, B00-22)."""
    ref = c.machine()
    ref.int10(0x0003)
    want03 = ref.snapshot()
    m = c.machine()
    m.int10(0x0013)
    m.mu.mem_write(0xA0000, b'\x5A' * 0x10000)          # what an earlier program left in mode 13h
    m.int10(0x0003)
    m.int10(0x0013)
    ax = m.int10(0x0F00)['ax']
    check(ax & 0x7F == 0x13 and ax >> 8 == 40, 'AX=0013h: AH=0Fh gives mode %02Xh, %d columns' % (ax & 0x7F, ax >> 8))
    left = sum(b != 0 for b in m.mem(0xA0000, 64000))
    check(not left, 'AX=0013h: %d of the 64000 screen bytes not erased' % left)
    for n in range(5):
        table = bytes((i * 7 + n * 11) & 0x3F for i in range(768))  # 6-bit values, another set each time
        m.mu.mem_write(0x6000 + n * 0x400, table)
        dx = n * 0x400
        r = m.int10(0x1012, bx=0, cx=0x0100, es=0x0600, dx=dx)
        check((r['ax'], r['bx'], r['cx'], r['dx'], r['es']) == (0x1012, 0, 0x0100, dx, 0x0600),
              'load %d: AX %04X BX %04X CX %04X DX %04X ES %04X, expected as given' % (
                  n + 1, r['ax'], r['bx'], r['cx'], r['dx'], r['es']))
        bad = [i for i in range(256) if m.dac_bytes()[3 * i:3 * i + 3] != table[3 * i:3 * i + 3]]
        check(not bad, 'load %d: %d DAC entries differ from the table, first %02Xh' % (n + 1, len(bad), bad[0] if bad else 0))
        check(m.mem(0x6000 + dx, 768) == table, 'load %d: the table at ES:DX was changed' % (n + 1))
    m.int10(0x0003)
    ax = m.int10(0x0F00)['ax']
    check(ax & 0x7F == 3 and ax >> 8 == 80, 'AX=0003h: AH=0Fh gives mode %02Xh, %d columns' % (ax & 0x7F, ax >> 8))
    got = m.snapshot()
    badr = ['%s %02X (%02X)' % (REGNAMES[i], g, w) for i, (g, w) in enumerate(zip(got, want03)) if g != w]
    check(not badr, 'AX=0003h after mode 13h: %d registers differ from a fresh mode 03h: %s' % (len(badr), ', '.join(badr[:6])))
    bade = ['%02X' % i for i in range(64) if list(m.dac[i]) != ega64(i)]
    check(not bade, 'AX=0003h: %d of the 64 EGA colours not loaded, first %s' % (len(bade), bade[0] if bade else ''))
    return 'mode 13h erased, 5 x 256 DAC entries, mode 03h as from power-on'


def t_window_map(c: Ctx) -> str:
    """(emulator only) The model's A0000h window follows GR06 bits 3-2 (T32/64 GR6): in mode 03h
    (B8000h only) a write at A0000h is lost and a read gives FFh, so VALIDATE's mode memory test
    fails there as on the card (FAIL bit 10h when a mode is not set); in mode 13h (A0000h 64 KB) a
    write reads back again."""
    m = c.machine()
    mu = m.mu
    # mov ax,0A000h / mov es,ax / mov byte [es:1234h],5Ah / mov al,[es:1234h] / hlt
    mu.mem_write(0x7D80, bytes.fromhex('b800a08ec026c60634125a26a03412f4'))

    def poke_peek() -> int:
        mu.reg_write(UC_X86_REG_CS, 0)
        mu.reg_write(UC_X86_REG_EFLAGS, 0x202)
        mu.emu_start(0x7D80, 0x7D8F, count=100)
        return mu.reg_read(UC_X86_REG_AX) & 0xFF

    m.int10(0x0003)
    got = poke_peek()
    check(got == 0xFF, 'mode 03h: a CPU read of A000:1234h after writing 5Ah gives %02Xh, expected FFh (not mapped)' % got)
    m.int10(0x0013)
    got = poke_peek()
    check(got == 0x5A, 'mode 13h: a CPU read of A000:1234h after writing 5Ah gives %02Xh' % got)
    return 'A0000h off in mode 03h, on in mode 13h'


CALL_TESTS: list[tuple[str, TestFn]] = ([('rom.' + n, _rom_test(fn)) for n, fn in rom_test.TESTS] +
              [('mode.%02Xh' % mode, _mode_test(mode)) for mode in MODES] +
              [('dac.mode03', t_dac_mode03), ('dac.mode13', t_dac_mode13),
               ('int10.save_tables', t_int10_save_tables), ('int10.state', t_int10_state), ('int10.state_cases', t_int10_state_cases), ('int10.pixel', t_int10_pixel), ('int10.gfx_text', t_int10_gfx_text), ('int10.gfx_page0', t_int10_gfx_page0), ('int10.mono_colour', t_int10_mono_colour), ('int10.cursor_off', t_int10_cursor_off), ('int10.cursor_emulate', t_int10_cursor_emulate), ('int10.cga_palette', t_int10_cga_palette),
               ('int10.prtsc', t_int10_prtsc), ('int10.m3_calls', t_int10_m3_calls), ('int10.m4_calls', t_int10_m4_calls), ('int10.vesa_text', t_int10_vesa_text), ('int10.vesa_output', t_int10_vesa_output), ('int10.vesa_scroll', t_int10_vesa_scroll), ('int10.edges', t_int10_edges), ('vbe', t_vbe), ('vbe_modes', t_vbe_modes), ('vbe_s3_numbers', t_vbe_s3_numbers), ('vbe_winfunc', t_vbe_winfunc)])
CALL_TAGS = {n: ('rom emu cleanroom clean' if n.startswith('rom.') else
                 'mda cga ega vga emu cleanroom clean' if n.startswith('mode.') else
                 'vbe emu vram cleanroom clean' if n in ('vbe', 'vbe_modes', 'vbe_s3_numbers', 'vbe_winfunc', 'int10.m4_calls', 'int10.vesa_text', 'int10.vesa_output', 'int10.vesa_scroll') else 'vga emu cleanroom clean') for n, _ in CALL_TESTS}


TESTS: list[tuple[str, TestFn]] = [('post', t_post), ('mclk_build', t_mclk_build), ('dmt_timings', t_dmt_timings), ('vga_registers', t_vga_registers),
         ('vga_palettes', t_vga_palettes), ('mode_rules', t_mode_rules),
         ('tool_summary', t_tool_summary), ('memsize_bank', t_memsize_bank), ('validate_groups', t_validate_groups), ('validate_whole', lambda c: t_tool_whole(c, 'validate')), ('s3tests_whole', lambda c: t_tool_whole(c, 's3tests')), ('vbeshow', t_vbeshow), ('vbeshow_text', t_vbeshow_text), ('vbeshow_tty', t_vbeshow_tty), ('vbeshow_picture', t_vbeshow_picture), ('vbeshow_list', t_vbeshow_list), ('vgashow', t_vgashow), ('egashow', t_egashow), ('cgashow', t_cgashow), ('stdshow_gfx', t_stdshow_gfx), ('validate_vga', t_validate_vga), ('validate_dac_retry', t_validate_dac_retry), ('validate_vlog', t_validate_vlog), ('validate_vbe', t_validate_vbe), ('validate_winb', t_validate_winb), ('validate_vesa_text', t_validate_vesa_text), ('validate_bench', t_validate_bench), ('s3tests_nochip', t_s3tests_nochip), ('s3tests_engine_fill', t_s3tests_engine_fill), ('s3tests_mclk_board', t_s3tests_mclk_board), ('s3tests_cr54_reserved', t_s3tests_cr54_reserved), ('validate_pass2', t_validate_pass2), ('validate_resident_font', t_validate_resident_font), ('s3tests_vlog', t_s3tests_vlog), ('s3tests_vbe', t_s3tests_vbe), ('s3tests_winb', t_s3tests_winb), ('s3tests_s3numbers', t_s3tests_s3numbers), ('s3tests_ddcprobe', t_s3tests_ddcprobe), ('s3tests_override', t_s3tests_override),
         ('vgalog', t_vgalog), ('vgalog_mem', t_vgalog_mem), ('vgalog_xl', t_vgalog_xl), ('vgalog_trace', t_vgalog_trace), ('vgalog_win', t_vgalog_win), ('vgalog_post', t_vgalog_post),
         ('vgaregs', t_vgaregs), ('vgaregs_pci', t_vgaregs_pci), ('vgaregs_append', t_vgaregs_append), ('runtests_bat', t_runtests_bat), ('s3tests_q', t_s3tests_q), ('vgaregs_plain', t_vgaregs_plain), ('vgaregs_streams', t_vgaregs_streams), ('vgaregsw_engine', t_vgaregsw_engine), ('vgaregsw_index_race', t_vgaregsw_index_race), ('streams_kept', t_streams_kept), ('s3tests_streams_drift', t_s3tests_streams_drift), ('s3tests_streams_none', t_s3tests_streams_none), ('dacdump', t_dacdump), ('nextname', t_nextname), ('ddcread', t_ddcread), ('vbe_ddc', t_vbe_ddc), ('vbe_ddc_more', t_vbe_ddc_more), ('dos_exe', t_dos_exe), ('vgatest', t_vgatest), ('mono', t_mono), ('lines200', t_lines200), ('display_switch', t_display_switch), ('video_state', t_video_state), ('vbe_state', t_vbe_state),
         ('775_writes', t_v2_writes), ('engine_init', t_engine_init), ('engine_model', t_engine_model), ('engine_clear', t_engine_clear),
         ('csel2', t_csel2), ('driver_putback', t_driver_putback), ('v2_subsys', t_v2_subsys), ('tool_locks', t_tool_locks), ('tool_cr6f', t_tool_cr6f), ('sr8_readback', t_sr8_readback), ('sr8_lock', t_sr8_lock),
         ('window_map', t_window_map)]
TESTS += CALL_TESTS
TESTS[4:4] = VALIDATE_TESTS             # after mode_rules
TESTS += [('negctl_table', t_negctl_table)] + NEG_TESTS

# Categories of each test (tests.py -t, --list): the standard the expected values come from (mda, cga,
# ega, vga = the IBM BIOS of that adapter; vbe = VESA; s3 = the chip and its datasheet; rom = the image
# itself), patch (our changes to the BIOS; the test runs on our Trio64V+ ROM when tagged 765 too and on
# our Trio64 ROM when tagged 764), call (how the BIOS is called: registers, flags, invalid input),
# tools (our DOS tools, not the BIOS), and where it runs: card = a tool that also runs on the card,
# whose hardware log decides; emu = only in the emulator. vram: the result depends on the video
# memory size (the VESA mode list, 4F06 maximum, the mode set clear of the whole memory, the
# LFB window size in CR58); a run with --vram 4 checks these again, and VALIDATE's groups among them
# run at 1 MB as well in every run (VALIDATE_MB). The others (VGA modes and
# functions, the tools) give the same output with 2 and 4 MB.
# cleanroom / clean: every expected value comes from a public source (IBM, VESA, the data book,
# The PCI ID Repository, Microsoft's documented interfaces, the PCI 2.3 extract) or is pure observation;
# no expectation or tolerated line derives from a vendor BIOS image, so the test may cross to the
# clean side. clean is the explicit positive tag of cleanroom (kept in sync by the assert
# below): a clean-room distribution runs its tests with -t clean. vendor: the test carries
# patch expectations (tagged patch), vendor-derived tolerances or a vendor sign-on convention; the
# tests tagged vendor live in the dirty-*.py files (see the dirty-side section at the bottom of this
# file), which do not cross, and no test here is tagged both.
# The tests and checks (Ctx.sub) that are expected to fail on the current ROM level, as fnmatch
# patterns, with what they need: a FAIL they name is XFAIL, a PASS XPASS. An XPASS fails the run
# like a FAIL, so a fixed failure has its entry removed and cannot come back unseen. One now: S3M-7's 4F03h.
EXPECTED_FAIL = {
    'memsize_bank': 'issue #355: POST sizes the memory with a warm boot\'s bank still in CR35/CR51 (the old bank '
                    'fields), so a 2 MB card is found as 1 MB and a 4 MB card as 2 MB; to fix in the ROM',
    'vbe_s3_numbers.s3m7_4f03': 'S3M-7: 4F03h returns 0101h/0103h after 0201h/0203h, owner decision S3-2XX-2 of 5 December '
                                '2026 (issue #280): no register or BIOS data may tell the two sets apart, and MODE-150 '
                                'keeps the BIOS flag registers out of a mode set (asked back as Q-2026-12-05-1)',
}

# EXPECTED_FAIL entries for one chip model only (Machine.chip), merged in by main.
CHIP_EXPECTED_FAIL: dict[str, dict[str, str]] = {
    chip: {'vbe_ddc': 'VBE/DDC 4F15h on the %s model: 86c765.vbi reads the EDID on the Trio64V+ only and on any '
                      'other chip answers as a board without DDC lines (VBE-84, vbe/ddc.inc); the Trio64V2 gets '
                      'its own image (POST-51, issue #260)' % name}
    for chip, name in (('v2', 'Trio64V2'), ('uvplus', 'Trio64UV+'))
}

# The fail bits an EXPECTED_FAIL entry of a VALIDATE result line covers: such a line that fails
# another bit as well ("FAIL 00C4" where 00C0 is covered) stays a FAIL, so one entry for every VESA
# mode line hides no new failure of any of them. None now: 4F06h and 4F07h (bits 40h, 80h) are in
# the ROM, and VALIDATE runs its 4F09h check only on a VBE 2.0 BIOS.
EXPECTED_BITS: dict[str, int] = {}

# The SKIPs a run on our ROM may give, as fnmatch patterns over "<test or check>: <reason>", each with
# why. On our ROM (its sign-on has reinVGA-) any other SKIP is a FAIL (issue #331): a test left out
# because an input is missing (a tool not built, NASM, build/fonts, a file of the checkout) or because
# the ROM lost what the test needs would otherwise pass unseen; mclk_build skipped in CI for want of
# the fonts. The list covers both images on every --chip and --vram (a sweep of 8 December 2026). On
# another ROM (--stock, the dirty side's) a SKIP describes that BIOS and is not judged.
EXPECTED_SKIP = {
    # the chip model (--chip): a rule, a register or a device of other chips
    '775_writes: Trio64V2 rules (--chip 775)': 'the Trio64V2 rules',
    'v2_subsys: Trio64V2 PCI rule V2-PCI-1 (--chip 775)': 'the Trio64V2 rules',
    'engine_init: Trio64V+ family rule (--chip 765, 767 or 775)': 'the Trio64V+ family rules',
    'sr8_readback: Trio64 SR8 readback (--chip 764, 764x or 764p)': 'the Trio64 rules',
    's3tests_mclk_board: the board policy is for the Trio64 (--chip 764, 764x or 764p)': 'the Trio64 rules',
    's3tests_cr54_reserved: group 764 is the Trio64 FIFO M (--chip 764, 764x or 764p)': 'the Trio64 rules',
    's3tests_nochip: the * model is no PCI device 8811h': 'S3TESTS without the chip it knows needs a model '
                                                          'with the Trio64 PCI ID',
    'streams_kept: no Streams Processor on the * model': 'the Streams Processor is the Trio64V+ family\'s',
    's3tests_streams_drift: no Streams Processor lines on the * model (group 765)': 'group 765 is the Trio64V+\'s',
    's3tests_streams_none: no Streams Processor lines on the * model (group 765)': 'group 765 is the Trio64V+\'s',
    'vbe_ddc: no serial port register MMFF20 on the * model *': 'DDC through MMFF20 is the Trio64V+ family\'s; '
                                                                 'the other DDC lines are not modelled',
    'vbe_ddc_more: the Trio64V+ model with 86c765.vbi (--chip 765)': 'the 86c765.vbi image\'s DDC paths',
    'vgaregs_pci: no extra PCI device for the * model': 'the model has a second PCI function only on some chips',
    # the tools' own SKIP lines for another chip (src/tools/CLAUDE.md: a SKIP, not a silent gap)
    's3tests.*.group_764_the_trio64_display_fifo_m: not a Trio64 (chip)': 'S3TESTS group 764 on another chip',
    's3tests.*.group_765_the_trio64v_display_fifo_m_streams_processor: not a Trio64V+ (chip)':
        'S3TESTS group 765 on another chip',
    's3tests.post.s3.pci_subsystem_id_rom_40h_cr81_84: CR81-CR84 are Trio64V2 registers': 'a Trio64V2 rule',
    's3tests.post.s3.sr1a_bit_4_fctd_set_at_post: SR1A is a Trio64V2 register': 'a Trio64V2 rule',
    's3tests.vesamodes*.standard_modes_listed_trio64v2_rule: a Trio64V2 rule': 'a Trio64V2 rule',
    's3tests.vesamodes*.vesa_lines_rules_of_other_chips: *': 'the VESA mode registers of the chips this is not',
    # the negative controls of the chip groups (NEG_CONTROLS) run on their chip alone
    'negctl.s3tests.764: no negative control of S3TESTS group 764 on the * model': 'group 764 is the Trio64\'s',
    'negctl.s3tests.765: no negative control of S3TESTS group 765 on the * model': 'group 765 is the Trio64V+\'s',
    # the tools' own SKIP lines by design or for the memory size
    's3tests.*.fifo_m_of_the_planar_and_text_modes: the VGA memory path, not this bound':
        'the FIFO M bound is for the packed and direct colour modes',
    '*.planar_102h_pages*: no page past 256 KB/plane (4F00)': '102h has no second page with 1 MB',
    's3tests.post.s3.memory_above_totalmemory_post_sizing: no larger size on this chip and memory':
        'no larger size to probe: 4 MB, or 2 MB of EDO memory on a Trio64 (T64-MEM-3)',
    # what the ROM does not have yet
    'validate.vesafn*.banked_window_and_lfb_same_memory: no linear frame buffer in 101h (4F01)':
        'no linear frame buffer (issue #224)',
}

TAGS = {
    'post': 'rom emu cleanroom clean', 'mclk_build': 'rom s3 emu cleanroom clean', 'dmt_timings': 'vbe emu cleanroom clean',
    'vga_registers': 'mda cga ega vga emu cleanroom clean', 'mode_rules': 'vga emu cleanroom clean',
    'vga_palettes': 'cga ega vga emu cleanroom clean',
    'tool_summary': 'tools cleanroom clean', 'memsize_bank': 'rom emu vram cleanroom clean', 'validate_groups': 'rom vga tools card cleanroom clean',
    'validate_whole': 'rom vga vbe tools card vram cleanroom clean', 's3tests_whole': 'rom s3 vbe tools card vram cleanroom clean', 'vbeshow': 'vbe tools card vram cleanroom clean', 'vbeshow_text': 'vbe tools card cleanroom clean', 'vbeshow_tty': 'vbe tools card vram cleanroom clean', 'vbeshow_picture': 'vbe tools card cleanroom clean', 'vbeshow_list': 'vbe tools card vram cleanroom clean', 'vgashow': 'mda vga tools card cleanroom clean', 'egashow': 'mda ega tools card cleanroom clean', 'cgashow': 'cga tools card cleanroom clean', 'stdshow_gfx': 'cga ega vga tools card cleanroom clean',
    'validate_vga': 'cga ega vga card cleanroom clean', 'validate_dac_retry': 'vga card cleanroom clean', 'validate_vlog': 'vbe tools card vram cleanroom clean', 'validate_vbe': 'vbe card vram cleanroom clean', 'validate_winb': 'vbe card cleanroom clean',
    'validate_vesa_text': 'vbe card vram cleanroom clean',
    'validate_bench': 'vbe tools card vram cleanroom clean',
    's3tests_nochip': 's3 card cleanroom clean',
    's3tests_engine_fill': 's3 card cleanroom clean',
    's3tests_mclk_board': 's3 card cleanroom clean',
    's3tests_cr54_reserved': 's3 card cleanroom clean',
    'validate_pass2': 'vga vbe card cleanroom clean',
    'validate_resident_font': 'ega tools card cleanroom clean',
    's3tests_vlog': 'vbe s3 tools card vram cleanroom clean', 's3tests_vbe': 's3 vbe card vram cleanroom clean',
    's3tests_winb': 's3 vbe card cleanroom clean', 's3tests_s3numbers': 's3 vbe card cleanroom clean',
    's3tests_ddcprobe': 's3 tools card cleanroom clean', 's3tests_override': 'vbe s3 tools card cleanroom clean',
    'ddcread': 'vbe s3 tools card cleanroom clean', 'vbe_ddc': 'vbe s3 call emu cleanroom clean',
    'vbe_ddc_more': 'vbe s3 765 call emu cleanroom clean',
    'vgalog': 'tools card cleanroom clean', 'vgalog_mem': 'tools card cleanroom clean', 'vgalog_xl': 'tools card cleanroom clean', 'vgalog_trace': 'tools card cleanroom clean', 'vgalog_win': 'tools card cleanroom clean', 'vgalog_post': 'tools card cleanroom clean', 'vgaregs': 'tools s3 card cleanroom clean', 'vgaregs_pci': 'tools s3 cleanroom clean', 'vgaregs_append': 'tools card cleanroom clean', 'runtests_bat': 'tools card cleanroom clean', 's3tests_q': 's3 vbe tools card cleanroom clean', 'vgaregs_plain': 'tools cleanroom clean', 'vgaregs_streams': 'tools s3 card cleanroom clean', 'vgaregsw_engine': 'tools s3 cleanroom clean', 'vgaregsw_index_race': 'tools s3 cleanroom clean', 'streams_kept': 'rom s3 emu cleanroom clean', 's3tests_streams_drift': 's3 tools card cleanroom clean', 's3tests_streams_none': 's3 tools card cleanroom clean', 'dacdump': 'tools card cleanroom clean', 'nextname': 'tools s3 card cleanroom clean',
    'dos_exe': 'tools emu cleanroom clean', 'vgatest': 'mda cga ega vga emu cleanroom clean',
    'mono': 'mda emu cleanroom clean',
    'lines200': 'cga vga emu cleanroom clean',
    'display_switch': 'vga emu cleanroom clean',
    'video_state': 'vga emu cleanroom clean',
    'vbe_state': 'vbe s3 emu cleanroom clean',
    '775_writes': 's3 emu vram cleanroom clean', 'engine_init': 's3 emu cleanroom clean',
    'engine_model': 's3 emu vram cleanroom clean', 'engine_clear': 'vbe s3 emu vram cleanroom clean',
    'csel2': 'vga emu', 'driver_putback': 's3 emu cleanroom clean', 'v2_subsys': 's3 emu', 'tool_locks': 'tools s3 emu cleanroom clean', 'tool_cr6f': 'tools s3 emu cleanroom clean', 'sr8_readback': '764 emu', 'sr8_lock': 's3 emu',
    'window_map': 'vga emu cleanroom clean',
}
TAGS.update(CALL_TAGS)
# VALIDATE's and S3TESTS's groups: the categories of their checks
TAGS.update({'validate.' + g: tags + ' card cleanroom clean' for g, tags in (
    ('post', 'rom'), ('core', 'cga ega vga'), ('vgamodes', 'mda cga ega vga'), ('biosfn', 'cga ega vga'),
    ('vesamodes', 'vbe vram'), ('vesafn', 'vbe vram'), ('bench', 'vbe vram'), ('pass2', 'vga vbe'))})
TAGS.update({'s3tests.' + g: tags + ' card cleanroom clean' for g, tags in (
    ('post', 's3'), ('core', 's3'), ('vgamodes', 's3 vga'), ('vesamodes', 's3 vbe vram'),
    ('vesafn', 's3 vbe vram'), ('bench', 's3 vbe vram'), ('pass2', 's3 vga vbe'), ('764', 's3 vbe'),
    ('765', 's3 vbe'))})
TAGS.update({'%s.%s_%dmb' % (tool, g, mb): TAGS['%s.%s' % (tool, g)] for tool in TOOL_GROUPS for g, mb in VALIDATE_MB
             if g in TOOL_GROUPS[tool]})
# the negative controls of the groups (NEG_CONTROLS): the emulator's faults, so emu, not card
TAGS.update({'negctl.%s.%s' % (tool, g): TAGS['%s.%s' % (tool, g)].replace('card', 'emu')
             for tool, groups in TOOL_GROUPS.items() for g in groups})
TAGS['negctl_table'] = 'tools emu cleanroom clean'


# rough run times (s, 2 MB) to start the long tests first when they run in parallel
DURATION = {'validate.vgamodes': 50, 'validate.biosfn': 40, 'validate.vesamodes': 50, 'validate.vesafn': 40,
            'validate.pass2': 50, 'validate.bench': 20, 'validate.core': 10, 's3tests.vesamodes': 50,
            's3tests.vesafn': 60, 's3tests.pass2': 20, 's3tests.vgamodes': 10, 's3tests_vlog': 30, 's3tests_vbe': 40, 'validate_groups': 20, 'validate_bench': 30, 'validate_vlog': 20, 's3tests_nochip': 30, 's3tests_engine_fill': 10, 's3tests_mclk_board': 30, 's3tests_cr54_reserved': 10, 'validate_pass2': 120, 'validate_resident_font': 40, 'validate_vbe': 70, 'validate_winb': 10, 'vbeshow': 60, 'vgashow': 60, 'egashow': 60, 'cgashow': 60, 'stdshow_gfx': 60, 'validate_vga': 30,
            'vgatest': 40}


def base_only(c: Ctx, name: str, msg: str) -> int:
    """The number of failure lines when every one is a known failure of the base BIOS of our Trio64V+
    or Trio64 ROM, else 0. Clean default: 0 - the known-base tables (VPLUS_BASE, T64_BASE) are
    dirty-side and live in dirty-expect.py, which overrides this when the dirty-*.py files
    are present."""
    return 0


def base_label(c: Ctx) -> str:
    """The name printed for the base BIOS whose known failure lines a test passes with (when
    base_only > 0). Clean default: generic; the vendor-BIOS names live in dirty-expect.py."""
    return 'the base BIOS'


# Hooks the dirty-*.py files may replace (they are executed into this namespace below): the clean
# tests make no difference between ROMs, so these are no-ops here (leak review of 21 November 2026).
def identify_rom(ctx: Ctx) -> None:
    """Set ctx.ours/vours/tours for the dirty tests. Clean default: nothing."""


def skip_reason(c: Ctx, name: str, tags: list[str]) -> str | None:
    """A reason to skip test name on this ROM, or None. Clean default: none."""
    return None


def describe_rom(c: Ctx) -> None:
    """A note printed before the run about the ROM under test. Clean default: none."""


def vendor_checks(c: Ctx, test: str, **data: Any) -> None:
    """Extra checks of the dirty side for a clean test (test = its name, data = what it measured).
    Clean default: none."""


# --stock: read by the dirty-side hooks (the tests tagged patch also run on a ROM that is not ours)
STOCK = False
# our ROM is under test (main): a SKIP must be listed in EXPECTED_SKIP (judge)
SKIP_STRICT = False


def expected(name: str) -> str | None:
    """The reason in EXPECTED_FAIL whose fnmatch pattern names this test or check, or None."""
    for pat, why in EXPECTED_FAIL.items():
        if fnmatch.fnmatchcase(name, pat):
            return why
    return None


def judge(name: str, status: str, detail: str) -> Result:
    """A result against EXPECTED_FAIL: a FAIL it names is XFAIL, a PASS it names XPASS; a FAIL whose
    VALIDATE bit mask has a bit EXPECTED_BITS does not cover stays a FAIL. On our ROM (SKIP_STRICT) a
    SKIP that EXPECTED_SKIP does not list is a FAIL."""
    if status == 'SKIP':
        listed = any(fnmatch.fnmatchcase('%s: %s' % (name, detail), pat) for pat in EXPECTED_SKIP)
        if SKIP_STRICT and not listed:
            return name, 'FAIL', 'unexpected SKIP: %s (not in EXPECTED_SKIP)' % detail
        return name, status, detail
    why = expected(name)
    if why and status == 'FAIL':
        cover = next((b for pat, b in EXPECTED_BITS.items() if fnmatch.fnmatchcase(name, pat)), None)
        mm = re.search(r'\bFAIL ([0-9A-F]{4})\b', detail)
        if cover is not None and mm and int(mm.group(1), 16) & ~cover:
            return name, 'FAIL', '%s (fail bits %04X: only %04X expected, %s)' % (
                detail, int(mm.group(1), 16), cover, why)
        return name, 'XFAIL', '%s: %s' % (why, detail)
    if why and status == 'PASS':
        return name, 'XPASS', 'passes now, remove its EXPECTED_FAIL entry (%s)' % why
    return name, status, detail


def run_test(c: Ctx, name: str, fn: TestFn, verbose: bool) -> tuple[list[Result], float]:
    """One test: returns its results, [(name, status, detail)]: the test's own, then its checks
    (Ctx.sub), each judged against EXPECTED_FAIL; and the seconds it took."""
    t0 = time.time()
    c.subs = []
    Machine.pll_bad = []
    try:
        tags = TAGS[name].split()
        why = skip_reason(c, name, tags)
        if why:
            raise Skip(why)
        note = fn(c)
        res = judge(name, 'PASS', note or '')
    except Skip as e:
        res = judge(name, 'SKIP', str(e))
    except Exception as e:  # noqa: BLE001 - report every kind of failure as a test result
        n = base_only(c, name, str(e))
        if n:
            res = (name, 'PASS', '%d line%s as in %s' % (n, 's' if n > 1 else '', base_label(c)))
        else:
            res = judge(name, 'FAIL', str(e) or type(e).__name__)
        if verbose:
            import traceback
            traceback.print_exc()
    if Machine.pll_bad:                 # an invalid DCLK PLL load anywhere in the test (#320)
        c.subs.append(('%s pll_load' % name, 'FAIL', '%d: %s' % (len(Machine.pll_bad),
                                                                   '; '.join(Machine.pll_bad[:3]))))
    return [res] + [judge(*r) for r in c.subs], time.time() - t0


def result_text(res: list[Result], dt: float) -> str:
    """The printed result of one test, after its name: the test's status and detail with its time,
    then a line per check."""
    _, status, detail = res[0]
    first, _, rest = detail.partition('\n')
    out = '%-5s %-54s %5.0fs' % (status, first, dt) + ('\n' + rest if rest else '')
    for rname, status, detail in res[1:]:
        out += '\n  %-48s %-5s %s' % (rname, status, detail)
    return out


COUNTED = ('PASS', 'FAIL', 'XFAIL', 'XPASS', 'SKIP')


def _worker(args: tuple[Ctx, str, bool]) -> tuple[str, list[Result], float, int]:
    c, name, verbose = args
    print('%-14s started' % name, flush=True)
    res, dt = run_test(c, name, dict(TESTS)[name], verbose)
    return name, res, dt, Machine.noop_hits


def run_parallel(c: Ctx, tests: list[tuple[str, TestFn]], a: argparse.Namespace, counts: dict[str, int]) -> None:
    """Run the tests in a.j processes (fork: the Machine settings are inherited), the long ones
    first; prints each result when it is done and adds it to counts."""
    import multiprocessing
    order = sorted(tests, key=lambda t: -DURATION.get(t[0], 5))
    hits = 0
    ctx = multiprocessing.get_context('fork')
    with ctx.Pool(a.j) as pool:
        for name, res, dt, h in pool.imap_unordered(_worker, [(c, n, a.v) for n, _ in order]):
            hits += h
            for r in res:
                counts[r[1]] += 1
            print('%-14s %s' % (name, result_text(res, dt)), flush=True)
            if a.x and (counts['FAIL'] or counts['XPASS']):
                pool.terminate()
                break
    if a.noop:
        print('noop: %d INT 10h calls matched %s' % (hits, a.noop))


# ---------------------------------------------------------------- the dirty side
# The tests and expectations that derive from a reference or patched ROM live in dirty-*.py files in
# this folder and do not cross to the clean side. Each is executed here in this namespace, and its
# DIRTY_TESTS/DIRTY_TAGS/DIRTY_DURATION/DIRTY_EXPECTED_FAIL (and DIRTY_EXPECTED_SKIP) merge into ours; dirty-expect.py also
# overrides base_only above. A copy of src/emu/ without the dirty-*.py files runs the clean set standalone.
import glob as _glob
for _f in sorted(_glob.glob(os.path.join(HERE, 'dirty-*.py'))):
    _src = open(_f).read()
    if 'DIRTY_TESTS' not in _src and 'def base_only' not in _src:
        continue                      # a standalone dirty tool (dirty-refcompare.py, dirty-similarity.py),
                                      # run as a script, not a test fragment
    exec(compile(_src, _f, 'exec'), globals())
    _g = globals()                    # the fragment's names, which mypy cannot see
    if 'DIRTY_TESTS' in _g:
        TESTS += _g.pop('DIRTY_TESTS')
        TAGS.update(_g.pop('DIRTY_TAGS'))
        DURATION.update(_g.pop('DIRTY_DURATION'))
        EXPECTED_FAIL.update(_g.pop('DIRTY_EXPECTED_FAIL'))
        EXPECTED_SKIP.update(_g.pop('DIRTY_EXPECTED_SKIP', {}))

# tag invariants: clean and vendor exclude each other, and every cleanroom-tagged test is
# tagged clean too, so -t clean selects exactly the crossing set
for _n, _tags in TAGS.items():
    _s = set(_tags.split())
    assert not ('clean' in _s and 'vendor' in _s), '%s is tagged both clean and vendor' % _n
    if 'cleanroom' in _s:
        assert 'clean' in _s, '%s is tagged cleanroom but not clean' % _n


def summary(counts: dict[str, int], logs: str) -> None:
    """The last line: the results of the tests and their checks. A FAIL or an XPASS fails the run
    (exit code 1), so only a new failure, or a fixed one still listed in EXPECTED_FAIL, does."""
    print('%d passed, %d failed, %d expected failures, %d unexpected passes, %d skipped; '
          'tool output and /V debug logs in %s'
          % (counts['PASS'], counts['FAIL'], counts['XFAIL'], counts['XPASS'], counts['SKIP'], logs))


def make_parser() -> argparse.ArgumentParser:
    """The command line of main()."""
    ap = argparse.ArgumentParser(description='emulator tests for the S3 Trio64-family VBIOS and the DOS tools')
    ap.add_argument('--rom', required=True, help='64 KB VBIOS image')
    ap.add_argument('--build', default=os.path.join(SRC, 'build'), help='folder with the built .COM files')
    ap.add_argument('--nasm', default=NASM, help='NASM 3.02, executable or path, for the tests that assemble code '
                    '(default: $NASM, else nasm/nasm-3.02/nasm when unpacked, else nasm on the PATH)')
    ap.add_argument('-k', default='', help='run only tests whose name contains this text')
    ap.add_argument('-t', default='', help='run only tests with one of these categories (comma list: mda, cga, '
                    'ega, vga, vbe, s3, rom, patch, call, tools, card, emu, vram, cleanroom, clean, vendor)')
    ap.add_argument('--list', action='store_true', help='list the tests with their categories')
    ap.add_argument('-v', action='store_true', help='print tracebacks')
    ap.add_argument('--logs', default=os.path.join(HERE, 'logs'),
                    help='folder for the tool output and /V debug files (default src/emu/logs)')
    ap.add_argument('--coverage', metavar='FILE',
                    help='record which ROM bytes the tests execute and read (all machines together) into FILE '
                         '(32 KB of code flags, then 32 KB of data flags, for src/emu/codemap.py)')
    ap.add_argument('--tests', default='', help='comma list: run these tests in this order (default all)')
    ap.add_argument('--skip', default='', help='comma list: leave these tests out (CI runs the longest ones in a '
                    'job of their own)')
    ap.add_argument('-x', action='store_true', help='stop at the first failure')
    ap.add_argument('--stock', action='store_true', help='run the tests tagged patch on a ROM that is not ours '
                    '(a stock BIOS) too: failures are expected, the logs describe that BIOS')
    ap.add_argument('--noop', default='', metavar='SPEC',
                    help='mutation test: INT 10h calls matching SPEC do nothing, e.g. "ah=06" or '
                         '"ax=4F14,bl=02" (hex values; several patterns separated by ";")')
    ap.add_argument('--calls', metavar='FILE', help='write every distinct INT 10h call after POST (AX BX DL, '
                    'hex, one per line) to FILE (which functions the tests call)')
    ap.add_argument('--profile', metavar='FILE', help='write per test the INT 10h calls and the ROM bytes of the '
                    'lower 32 KB it executes or reads to FILE (JSON, which tests can see a change)')
    ap.add_argument('--call-limit', type=int, default=Machine.call_limit,
                    help='instructions an INT 10h call of a test may take before it counts as a hang (default %d; '
                         'the 4F15h EDID read of the windows test has its own 200 million)' % Machine.call_limit)
    ap.add_argument('-j', type=int, default=1, metavar='N',
                    help='run N tests at a time, each in its own process (default 1; not with --coverage, '
                         '--profile or --calls). Each test prints a line when it starts and its result when done')
    ap.add_argument('--chip', choices=sorted(CHIP_CODES), default='764p',
                    help='the chip the model is, by its S3 part number (vgaemu.CHIP_CODES): 775 = Trio64V2/DX, '
                         '765 = Trio64V+, 767 = Trio64UV+, 764 (764x, 764p) = Trio64 (764p the default), 732 = Trio32; ID registers, '
                         'PCI device and the PLL post divider follow it')
    ap.add_argument('--vram', type=int, choices=(1, 2, 4), default=2,
                    help='video memory size in MB (CR36 bits 7-5 after POST, and the size of Machine.vram): '
                         '2 (the card, default), 4 (the maximum of every Trio64-family chip but the Trio32; on '
                         'the Trio64 a run by hand only, as no 4 MB Trio64 card was built and make check and '
                         'CI stop at 2 MB there) '
                         'or 1 (the smallest configuration of every chip); seen through the banked A0000 '
                         'window (no LFB)')
    return ap


def install_recorders(a: argparse.Namespace, prof: dict[str, dict[str, Any]], cur: list[str],
                      covs: list[tuple[bytearray, bytearray]]) -> None:
    """--profile, --calls, --noop and --coverage: what every Machine of the run records or skips."""
    if a.profile:
        init0 = Machine.__init__

        def init_prof(self: Machine, *args: Any, **kw: Any) -> None:
            init0(self, *args, **kw)
            prof.setdefault(cur[0], {'cov': [], 'calls': set()})['cov'].append(self.track_coverage())
        setattr(Machine, '__init__', init_prof)
        Machine.calls = set()
    if a.calls:
        Machine.calls = set()
    if a.noop:
        Machine.noop = [{k.strip().lower(): int(v, 16) for k, v in (f.split('=') for f in pat.split(','))}
                        for pat in a.noop.split(';')]
    if a.coverage:
        init = Machine.__init__

        def init_cov(self: Machine, *args: Any, **kw: Any) -> None:
            init(self, *args, **kw)
            covs.append(self.track_coverage())
        setattr(Machine, '__init__', init_cov)


def write_profile(path: str, prof: dict[str, dict[str, Any]]) -> None:
    """--profile FILE: per test its INT 10h calls and the runs of ROM bytes it executed or read (JSON)."""
    import json
    out = {}
    for name, d in prof.items():
        touched = bytearray(0x8000)
        for cc, dd in d['cov']:
            for i in range(0x8000):
                if cc[i] or dd[i]:
                    touched[i] = 1
        runs, i = [], 0
        while i < 0x8000:
            if touched[i]:
                j = i
                while j < 0x8000 and touched[j]:
                    j += 1
                runs.append([i, j - 1])
                i = j
            else:
                i += 1
        out[name] = {'calls': sorted(d['calls']), 'rom': runs}
    with open(path, 'w') as f:
        json.dump(out, f)


def write_coverage(path: str, covs: list[tuple[bytearray, bytearray]]) -> None:
    """--coverage FILE: the ROM bytes all machines executed, then those they read (src/emu/codemap.py)."""
    code, data = bytearray(0x8000), bytearray(0x8000)
    for cc, dd in covs:
        for i in range(0x8000):
            code[i] |= cc[i]
            data[i] |= dd[i]
    open(path, 'wb').write(bytes(code) + bytes(data))
    print('coverage of %d machines in %s: %d bytes executed, %d read as data'
          % (len(covs), path, sum(code), sum(data)))


def main() -> None:
    global NASM, POST_CACHE_OFF
    ap = make_parser()
    a = ap.parse_args()
    if CHIP_CODES[a.chip] == 'trio32' and a.vram == 4:
        ap.error('--vram 4: the Trio32 takes at most 2 MB (CR36 bits 7-5 = 000b is reserved on it)')
    Machine.vram = a.vram
    Machine.chip = CHIP_CODES[a.chip]
    Machine.cr2f = CHIP_CR2F.get(a.chip)
    EXPECTED_FAIL.update(CHIP_EXPECTED_FAIL.get(Machine.chip, {}))
    assert set(TAGS) == {n for n, _ in TESTS}, 'TAGS and TESTS differ'
    if a.list:
        for n, _ in TESTS:
            print('%-15s %s' % (n, TAGS[n]))
        return
    Machine.call_limit = a.call_limit
    prof: dict[str, dict[str, Any]] = {}
    cur = ['']
    covs: list[tuple[bytearray, bytearray]] = []
    install_recorders(a, prof, cur, covs)
    NASM = os.path.abspath(a.nasm) if os.sep in a.nasm or '/' in a.nasm else a.nasm
    if shutil.which(NASM):              # without an assembler the tests that need one SKIP
        ver = subprocess.run([NASM, '-v'], capture_output=True, text=True).stdout.strip()
        if not re.search(r'version 3\.02\b', ver):
            ap.error('NASM 3.02 needed (--nasm), %s is: %s' % (NASM, ver or 'no version'))
    c = Ctx(a.rom, a.build, a.v, a.logs)
    POST_CACHE_OFF = bool(a.coverage or a.profile or a.calls or a.noop)
    counts = dict.fromkeys(COUNTED, 0)          # the results of the tests and their checks
    tests = TESTS
    if a.tests:
        byname = dict(TESTS)
        tests = [(t, byname[t]) for t in a.tests.split(',')]
    tests = [(n, f) for n, f in tests if a.k in n and (not a.t or set(a.t.split(',')) & set(TAGS[n].split()))
             and n not in a.skip.split(',')]
    global STOCK, SKIP_STRICT
    STOCK = a.stock
    SKIP_STRICT = b'reinVGA-' in c.rom
    describe_rom(c)

    if a.j > 1 and not (a.coverage or a.profile or a.calls):
        if not POST_CACHE_OFF:
            c.machine()                     # prime the POST cache; the forked workers inherit it
        run_parallel(c, tests, a, counts)
        summary(counts, a.logs)
        sys.exit(1 if counts['FAIL'] or counts['XPASS'] else 0)
    for name, fn in tests:
        if a.x and (counts['FAIL'] or counts['XPASS']):
            break
        cur[0] = name
        if a.profile:
            Machine.calls = prof.setdefault(name, {'cov': [], 'calls': set()})['calls']
        print('%-14s ' % name, end='', flush=True)       # the test that is running now
        res, dt = run_test(c, name, fn, a.v)
        for r in res:
            counts[r[1]] += 1
        print(result_text(res, dt), flush=True)
    summary(counts, a.logs)
    if a.calls:
        with open(a.calls, 'w') as f:
            for ax, bx, dl in sorted(Machine.calls or ()):
                f.write('%04X %04X %02X\n' % (ax, bx, dl))
    if a.noop:
        print('noop: %d INT 10h calls matched %s' % (Machine.noop_hits, a.noop))
    if a.profile:
        write_profile(a.profile, prof)
    if a.coverage:
        write_coverage(a.coverage, covs)
    sys.exit(1 if counts['FAIL'] or counts['XPASS'] else 0)


if __name__ == '__main__':
    main()
