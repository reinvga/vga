# Changelog

The progress of reinVGA, the clean-room VGA BIOS for the S3 Trio64 family, from the git history
of main. Pull request numbers are in brackets. The ROM version is the one in
[src/rom/build.py](src/rom/build.py); its sign-on shows it. [features.md](features.md) lists what
the ROM supports today.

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
