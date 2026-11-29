# Changelog

The progress of reinVGA, the clean-room VGA BIOS for the S3 Trio64 family, from the git history
of main. Pull request numbers are in brackets. The ROM version is the one in
[src/rom/build.py](src/rom/build.py); its sign-on shows it. [features.md](features.md) lists what
the ROM supports today.

## ROM 0.8.3 (2026-11-29)

- The default memory clock is 55 MHz (55.04 MHz, SR10/SR11 = 46h/79h) instead of 50 MHz
  (50.11 MHz), the owner's choice; `make MCLK=50` still builds the 50 MHz image. The display FIFO
  values stay those of 50.11 MHz, the slowest MCLK a build may load.

## ROM 0.8.2 (2026-11-29)

Build and CI only; the ROM code is that of 0.8.1.

- One file, `86c764_or_765.vbi`, for the Trio64 and the Trio64V+, instead of `86c764.vbi` and
  its copy `86c765.vbi`; `make vbios` builds it, `make vbios-test` runs rom_test.py on it with
  both chip models. Our 86Box fork's reinVGA entries load the new name.
- CI runs the emulator suite once, as "emu-suite (video bios)": every test on the Trio64 model,
  and the tests that depend on the chip model again on the Trio64V+ model, in the `765` group
  of [src/emu/suite.py](src/emu/suite.py) (the Trio64-only tests in a `764` group), which ends with a table of each group's counts.

## ROM 0.8.1 (2026-11-29)

The black picture on the Hercules Terminator 64 (86C765) is fixed (#182); checked on the card
with a test ROM.

- POST powers the pixel clock PLL down for at least 10 ms and up again, then waits at least 10 ms,
  right after it wakes the chip, on every chip (an owner's choice; no data book asks for it). After
  some power-ons the Hercules board's pixel clock did not run: the screen stayed black, the
  palette and the DAC took no write. A test ROM with this restart gave the picture on 10 of 10 cold
  boots there; the ECS VI-940 (86C764-P, 1 MB) gives its usual results with it.
- The 2 ms wait on mode 03h's pixel clock before POST's mode set (0.7.5) is gone: it did not help.
- How it was found: from the data books (the clock synthesizer and RAMDAC registers, SR14 and
  SR18, and the V+ reset and clock sections) and bench tests on the card with our own ROM: its
  VALIDATE and VGAREGS logs on good and black boots, test ROMs that ruled causes out, and the PLL
  bit typed in DEBUG on a black boot, which brought the picture back.

## ROM 0.8.0 (2026-11-29)

The owner set the version to 0.8 (tools 1.0.4), with every #189 finding fixed. The code is that
of 0.7.7.

## ROM 0.7.7 (2026-11-28)

AH=09h in the graphics modes (#189 group F); emulator only.

- In the one-page graphics modes 04h-06h and 11h-13h, AH=09h and 0Ah write at the cursor of
  page 0 whatever BH holds, and AH=08h reads there (B09-10).
- In mode 13h, AH=09h and 0Ah draw the glyph's background in colour BH (B09-13); AH=0Eh and 13h
  still draw it in colour 0.
- Every #189 finding now has a fix, apart from M10F-1 (kept, a project decision).

## ROM 0.7.6 (2026-11-28)

Cursor emulation (#189 group B); emulator only.

- With cursor emulation on, AH=01h adjusts the shape in an 8-line cell too (80x50, the 200-line
  modes: 0104h gives 01h/07h), keeps a shape that ends on the last line of an 8- or 16-line cell
  (0E0Fh at 16 lines), and turns a start above a non-zero end into the end line down to the last
  line (0201h gives 01h/0Fh at 16 lines) (B01-5, B01-9, B01-10). 0607h still gives 0D0Eh at 16
  lines and 0B0Ch at 14.
- Questions on 4F15h (VBE/DDC) on the Trio64V+ boards to the dirty side (Q-2026-11-28-4, #205,
  for #136). The return export's questions check takes a rule ID with its qualifier, such as
  MODE-102 (all modes) (#205, fixes #206).

## ROM 0.7.5 (2026-11-28)

Three POST waits and a shorter sign-on hold, all owner's choices; emulator only (#202, for #182).

- Before its mode 03h set, POST selects that mode's pixel clock and waits at least 2 ms, so the
  first palette and DAC writes come on a settled clock. It is a test for the black picture on the
  Hercules Terminator 64 (#182). Later mode sets have no pause.
- POST pauses at least 250 us after it loads the memory clock again, as before 0.7.4.
- Before the memory clock load, POST waits (bounded) for a graphics engine command that a warm
  boot may find running, and resets an engine that never goes idle.
- The sign-on is held 1.92 s (35 timer periods) instead of 1.98 s.

## ROM 0.7.0 to 0.7.4 (2026-11-28)

The owner set the version to 0.7 (tools 1.0.3) (#180). The dirty side's export of 28 November
(7851ace, #185) brought 19 findings (issue #189, groups A-H) and the Trio64V+ rules (POST-43 to
POST-50). Every change below is checked in the emulator only; no card has run a 0.7 ROM yet.

- One image for every chip and board: the 32 KB image is written twice into the 64 KB file, so a
  board may map either half; `86c764p-hi.vbi` is gone (ROM-4, #195). The file is `86c764.vbi`,
  for the 86C764-P and the 86C764X alike (it was `86c764p.vbi`), and `make vbios-86c765` copies it
  to `86c765.vbi` for the Trio64V+; CI runs the ROM tests and the whole emulator suite on the
  Trio64V+ model too (#198, #200). Our
  86Box fork loads the two names (reinvga/86Box#5, #6).
- Trio64V+ (#197, group E, #118): the sign-on names "Trio64V+ 86C765" and "1-cycle EDO"; POST
  writes 3C3h = 01h on it, tries 4 MB with EDO memory too, and clears CR65 bits 4-3 and CR66 bit 3
  (before bit 7). A V+ strapped for the Trio64-compatible mode takes the Trio64 rows.
- POST waits at least 2 ms on the PIT before its first access to the chip, for the DRAM and the
  chip to be ready after power-on (owner's choice; the DRAM sheets ask for 500 us) (#197).
- Up to 4 MB of video memory on every chip, as far as its data book allows (owner's decision):
  4 MB on a Trio64 with fast page memory only, on a Trio64V+ with either type (#197).
- POST runs in full on every init call, a repeated one too, apart from the INT 10h hook and the
  2 s hold; SRA bit 6 is cleared with EDO memory; CR59/CR5A are left alone when AX does not
  address our card (#194, group D).
- The index registers are left on SR04, GR06 and CR0F after POST, and text output keeps the
  caller's sequencer index (#191, group A).
- 0040:0087h bit 1 follows the mode (mono or colour); a four-page palette setting (AX=1013h)
  clears AR14 bits 1-0 (#193, group G).
- The display combination table is IBM's 16 entries, with 0040:008Ah = 0Bh after POST: Fallout!
  reaches its menu in 86Box (#190, issue #176).
- 4F15h BL=00h reports no DDC level (AX=004Fh, BX=0000h), as a board without DDC lines (#196,
  group H). 10Fh stays offered, a project decision against the dirty side's M10F-1
  (Q-2026-11-28-3, #192).
- Emulator: the milestone-5 monitor model is removed (#188). Tests for each group above.
- Still open from #189: group B (cursor emulation) and group F (AH=09h in the graphics modes).

## ROM 0.1.24 to 0.1.30 (2026-11-25 to 2026-11-27)

The Windows 98 bugs, the display FIFO and 10Fh. All three 764 cards ran 0.1.30 code on
28 November: 158 PASS / 0 FAIL / 0 WARN on the VI-941B and the DSP-3364P, 148 / 0 / 0 on the
VI-940 (1 MB); the Hercules Terminator 64 (86C765) ran it with a black picture (#182, #181).

- AH=12h BL=35h switches the display through 46E8h and 3C3h; VALIDATE tests BL=35h and AX=1A01h,
  both pass on the 764 cards (0.1.24, #144, #145, issue #143).
- AH=0Eh draws in the VESA direct colour modes 10Dh-117h, so DOS output is seen there; VALIDATE
  and VBESHOW test it (0.1.25, #146, #150, issue #77).
- Windows 98 SE: the video comes back on after a status read, and every mode set turns the
  hardware cursor (CR45) off (0.1.26, #151, issues #148, #149); the VESA modes end the vertical
  blank at VT - 2 (0.1.27, #154, issue #152); every mode set turns memory-mapped I/O off (0.1.28,
  #155, issue #153).
- The display FIFO M of the VESA modes comes from the 9-MCLK entry cycle and the memory size:
  the mouse streaks under Windows 98 are gone (0.1.29, #159, issue #156).
- 10Fh starts the FIFO fetch past the blank start (CR3B = 2Ch): no more repeated slice on the
  764 cards (0.1.30, #169, issue #165).
- Tools: the standard mode viewers draw the planar and CGA modes right (#168); VALIDATE times the
  graphics engine fill (INFO, #178); VGALOG reads our ROM version (#171); RUNTESTS.BAT takes an
  optional card label (#160); dead code removed (#139).
- Emulator tests: fewer repeated runs and every test says what it tests (#162, #163). Docs: what
  DOS games ask of the ROM (#175); the floating straps of the DSP-3364P (#141, #142).
- Questions to the dirty side: Q-2026-11-25-7 (#147), Q-2026-11-26-2 (#158), Q-2026-11-27-1 to 3
  (#161, #166, #172), Q-2026-11-28-1 and 2 (#177, #179, #184), the V+ black picture (#183).

## ROM 0.1.22 to 0.1.23 (2026-11-25)

VBE 1.2 complete; the graphics engine clears video memory at a VESA mode set.

- 4F08h set/get DAC width, always 6 bits, the Trio64's DAC (#128). That was the cards' last
  VALIDATE FAIL: 146 PASS / 0 FAIL / 1 WARN on the VI-941B and the DSP-3364P with ROM 0.1.22.
- 4F15h (VBE/DDC) answers and fails every call, no EDID (#135).
- A VESA graphics mode set clears video memory with one graphics engine fill instead of the CPU's
  bank loop: about 10 ms for 2 MB against 151 ms on both 764 cards (ENGPOC). The CPU clears as
  before if the engine does not finish (#134, for #72). Card run of ROM 0.1.23 pending.
- Card findings for the engine:
  - the MB base registers (MULT_MISC2, MULT_MISC) are ignored on both 764 cards; a fill reaches past 1 MB by its lines (ENGMB);
  - the colour expansion bit order and the BitBLT directions are as modelled (ENGXP).
- Emulator: a graphics engine model with the rectangle fill, BitBLT and colour expansion. Anything
  it does not cover stops the test (#133, #138, for #71). A test helper that replayed stale code is
  fixed (#138, fixes #137).
- VALIDATE checks the cursor-off shapes (#89) and the VESA sync and blank (#90) (#127), and that
  AH=14h-19h do nothing (#126). VBESHOW shows the VESA text modes (#129). VGASHOW is split into
  VGASHOW, EGASHOW and CGASHOW (#130).
- Text output in the VESA 256-colour modes (#74) waits on a question to the dirty side
  (Q-2026-11-25-6, #140).

## ROM 0.1.16 to 0.1.21 (2026-11-24 to 2026-11-25)

Every 764 test card runs the ROM; all VESA modes measured on the card.

- Card runs: the VI-941B with ROM 0.1.19 and 0.1.20 (the code of 0.1.21), the DSP-3364P with
  0.1.21: VALIDATE 144 PASS / 1 FAIL (4F08h) / 1 WARN (4F15h, no DDC) on both, every VESA mode at
  its expected refresh rate.
- Planar VESA modes 102h and 104h: 4F05h banks aliased at 256 KB on the 764-P cards. The cause was
  CR31 bit 6 (and bit 3); back to the IBM mapping with CR31 = 01h (#105, #114, fixes #99). VALIDATE
  `/V` probes which register moves the planar window (#111, #113).
- 132-column text modes 109h-10Ch held back: they lock up or garble the picture on the DSP-3364P
  (#100, #98 open).
- 113h, 114h, 116h, 117h: horizontal sync 32 character clocks and blank 64, as the DMT timing
  (#119, fixes #90).
- AH=09h/0Ah in modes 06h and 11h draw colour 0; AH=01h cursor off writes CR0Ah/CR0Bh = 1Eh/00h
  (#121, fixes #88 and #89).
- The ROM leaves the inter-applications area 0040:00F0h-00FFh alone (#120, fixes #86).
- Sign-on names the 86C764X and the 86C764-P by CR2F (#112, fixes #109); the Trio64V+ is #118.
- `86c764p-hi.vbi`: the image in the upper half of the EEPROM, for the DSP-3364P (#101).
- VALIDATE: 4F07h start line from the memory size (#103, fixes #102); MCLK up to 70 MHz on the
  86C764X is INFO (#104); `/V` logs for reading card results (#107, fixes #106).
- RUNTESTS.BAT: a required card label, numbered result archives named by chip with NEXTNAME.COM,
  quieter output (#115, #116, #123). Card results go to `/srv/dosshare/rein/results/` (#117).
- Questions on the Trio64V+ to the dirty side (#110, fixes #108).

## ROM 0.1.7 to 0.1.15 (2026-11-24)

VBE 1.2 completed, apart from 4F08h.

- Every VBE 1.2 mode the Trio64 can show at a VESA DMT or IBM timing: 100h-105h, 107h-117h, with
  the register values computed by [src/rom/vesaparm.py](src/rom/vesaparm.py) (#67). All 23 pass
  X-VESA in 86Box.
- 4F03h current mode (#82), 4F04h save/restore state with an S3 register class (#84), 4F06h
  logical scan line and 4F07h display start (#93).
- AX=1A01h, set the display combination code (#83).
- The choices settled by the cleanroom export of 24 November cited as rules and tested (#92, #95);
  parameter table GR07 and CR0F values by the rules (#96, fixes #87).
- VBE/PM (4F10h) held off to keep space in the 32 KB image (#68).
- Source reorganised into topic folders with shared routines; about 6 KB of the image free (#78).
- Python code type-checked with mypy and a 120-line function limit in CI (#80); CI skips the build
  for Markdown-only changes (#69).

## ROM 0.1.1 to 0.1.6 (2026-11-23)

VBE 1.2 with mode 101h (milestone 4), and the first fixes found on cards.

- VBE 1.2: 4F00h, 4F01h, 4F02h, 4F05h with the far window function, and mode 101h, 640x480 in
  256 colours (#42). Milestone 4, confirmed on the 764-P card.
- Version numbers a.b.c with `make rom-bump`; the sign-on names the last src/rom commit (#35, #46).
- INT 10h keeps FS and GS; X-VESA hung without it (#48).
- 101h: the horizontal blank ends at HT - 2, removing a black strip at the left edge (#51).
- Modes 07h and 0Fh: monochrome palette from the video and intensify bits, as CT770R checks (#55).
- POST wakes a Trio64 whose setup register is 3C3h; the DSP-3364P showed a black picture (#60).
- The memory clock is a build option, `make MCLK=50..70` (#61).
- AH=1Ch save/restore video state and AH=12h BL=35h display switch (#64).
- VBESHOW `/O` fix for CR11 bit 7 (#53, fixes #52).
- Card baseline 2026-11-23 on the 764-P with ROM 0.1.2: VALIDATE 113 PASS / 13 FAIL, line for line
  equal to the emulator.

## Standard VGA complete (2026-11-22 to 2026-11-23)

Milestones 2 and 3: DOS programs and 3D Bench run on the card.

- Mode 12h with the text calls drawing characters as pixels (#9), so the Award POST logo shows.
- AH=11h fonts (#10), AH=10h palette registers and DAC (#16), mode 13h (#11).
- AH=12h BL=20h print screen (#21); AH=1Bh functionality/state block (#38).
- Every standard VGA mode: 04h-06h, 0Dh-11h, and 00h-03h at 200 lines (#25).
- Dynamic save area, character set overrides and palette profile at mode set (#28).
- Text calls in every graphics mode, AH=0Bh CGA palette, AH=0Ch/0Dh pixels (#41).
- POST tries 4 MB first on fast page memory (#45).
- Video parameter table built from VGATEST and Ferraro Table 9.6 (#37).
- Superscape 3D Bench call test; milestone 3 met in 86Box and on the card (#24).
- VALIDATE test groups (`/G`), run in parallel emulator processes in CI (#23, #29, #56, #57).
- The ROM source split into one topic per file with clean-room citations (#8, #32); the
  repository rules split next to their code (#36).

## First ROM (2026-11-21 to 2026-11-22)

Milestone 1: text mode on the card.

- The ROM made a PCI option ROM for the Trio64, built as `86c764p.vbi`, with 86Box and emulator
  support for running it (#7).
- POST: wake, unlock and identify the chip; PCI, MCLK, memory size, engine and S3 state; BIOS data
  area, vectors and tables; mode 03h at boot; sign-on with chip, memory and clock; re-run on warm
  reset.
- ROM fonts 8x8, 8x14, 8x16 from Joseph Gil's FNTCOL16, with 9x14 and 9x16 alternates (#6).
- INT 10h text set: AH=00h for modes 00h-03h and 07h, AH=01h-03h, 05h-0Ah, 0Eh, 0Fh, 13h; AH=04h
  (no light pen); AH=12h BL=10h and 30h-36h; AX=1A00h.
- Fixes from the first card runs: SR02 during text writes (Award POST font corruption), the font
  load restoring GR01, GR03 and GR08, mode 07h at 350 lines.
- Emulator test suite (`make check`) on Unicorn with a VGA register model (#19).
- The DOS tools (VALIDATE, VBESHOW, VGASHOW, VGALOG, VGAREGS, VGAREGSW, DACDUMP) and the docs
  merged into this repository; tools version 1.0.0.
- Clean-room process: return export to the dirty side and a list of questions (#12, #15).
