<p align="center"><img src="reinvga-banner.svg" alt="reinVGA, the open source PCI VGA BIOS" width="100%"></p>

# bios

## What this project does

reinVGA is an open source video BIOS (VGA BIOS) for graphics cards with the S3 Trio64 chips. The
video BIOS is the small program on the card that starts the card when the PC is switched on and
gives programs the screen modes and text and graphics functions they expect.

We write it from scratch, using only public sources: the chip makers' data books, the VESA and IBM
standards, and other published references. No code from the original video BIOSes is used. A
clean-room process keeps the two apart: one side studies the original behaviour and writes a specification, the other side
writes the code from that specification and the public sources alone. The process is described in
[cleanroom-process.md](cleanroom-process.md).

Most of the video BIOS is general CGA, EGA and VGA code and tables: the standard modes, text
output, fonts, palettes and the BIOS data. This part works the same on any VGA chip and can be
reused for other chips. Only the chip setup, the memory clock and the VESA modes are specific to
the S3 Trio64. A possible future feature is support for other chip families, such as the Cirrus
Logic CL-GD543x.

The specification the ROM is written from ([cleanroom-facts/s3/](cleanroom-facts/s3/)) has 597
rules, each naming its public source. 427 of them (about 70 %) describe a general video BIOS: 344
for the CGA, EGA and VGA functions and tables, 61 for VESA VBE 1.2 and 22 for the PCI option ROM
and its calling conventions. The other 170 (about 30 %) are specific to the S3 chips: the chip
rules, the power-on setup of the chip and the register setup of the VESA modes.

Developers are welcome to take the clean-room export (the specification, the rules, the test
tools and the emulator, [cleanroom.md](cleanroom.md)) and build their own software from it,
including video BIOSes of their own, for these chips or others.

Our goals:

1. **Public code and documentation for everyone** to use in their own projects. That includes
   people who write emulators and need video ROM code they can read, debug and learn from. Every
   rule names its public source, and the code comments say what each part does and why, with the
   source, so the ROM can be understood and checked.
2. **Better compatibility** than the original Trio64 video BIOSes.
3. **Better speed** than the original Trio64 video BIOSes.

## The ROM

The VBIOS, a PCI option ROM for S3 Trio64-family cards. [cleanroom.md](cleanroom.md) describes the
clean-room distribution: its contents and the emulator setup.

## make all

`make all` (or just `make`) builds:

- `build/video/rein/86c764_or_765.vbi`: the VBIOS, PCI option ROM. A 64 KB file: the 32 KB ROM image (assembled
  from [src/rom/s3trio64.asm](src/rom/s3trio64.asm) and the `.inc` files it includes, one topic each
  (the file map, the provenance statement and the citation legend are in its header), by
  [src/rom/build.py](src/rom/build.py), checksum patched) twice, at 0000h and 8000h (ROM-4 in
  [spec-a-post.md](cleanroom-facts/s3/cleanroom/spec-a-post.md)). The chip decodes a 64 KB ROM range and a
  board may map either half of the part (the ExpertColor DSP-3364P maps the upper half, #78), so one file
  serves every board. A system BIOS that scans the ROM window for 55h AAh may find the second copy and call
  its init as well; the init knows such a repeated call by the INT 10h vector (`init` in
  [src/rom/s3trio64.asm](src/rom/s3trio64.asm)). The same image serves the 86C764-P, the 86C764X and
  the Trio64V+ (86C765): they share the PCI IDs 5333:8811 and the ROM tells them apart by CR2F (POST-43, POST-44).
  It is in `video/rein/`, its place in an 86Box ROM set, so that 86Box finds it with `-R build`; our
  86Box fork's "reinVGA Trio64" and "reinVGA Trio64V+" entries both load it under this name.
- `build/COPYLEFT.TXT`: Joseph Gil's notice for the ROM fonts, which ships with the ROM.
- `build/FONTS.TXT`: which ROM fonts are Gil's (unmodified) and which are ours (the narrowed 8x16 glyphs, the 9x14
  alternates), from `src/rom/FONTS.TXT`; it ships with the ROM too.

## Fonts

The ROM fonts (8x8, 8x14 and 8x16) are the VGA built-in fonts of Joseph (Yossi) Gil's EGA/VGA
screen font collection, FNTCOL16.ZIP version 1.6. They are not stored here: `make fonts` (run by
`make all`) downloads the copy of the archive in this repository's `ci_files` release
([FNTCOL16.ZIP](https://github.com/reinvga/vga/releases/download/ci_files/FNTCOL16.ZIP)); its public
origin is the x2ftp mirror
([fntcol16.zip](http://ftp.lanet.lv/ftp/mirror/x2ftp/msdos/programming/misc/fntcol16.zip)). It checks
`VGA-ROM.F08`, `VGA-ROM.F14`, `VGA-ROM.F16` and `COPYLEFT.TXT` against the SHA-256 hashes in the
allowlist entry
([allowlist.md](cleanroom-facts/s3/cleanroom/allowlist.md), "Public sources cleared to cross") and writes them to `build/fonts/` (`src/rom/gilfonts.py`).
`FONTZIP=path/to/fntcol16.zip` uses a local copy instead of the download, either one, as the files
are checked by their hashes, not by the archive's.

The collection has no 9-dot fonts, so `make fonts` also builds, by our own rules, the ROM's 8x16
font and the 9x14 and 9x16 alternate tables (`ROM8X16.BIN`, `ALT9X14.BIN`, `ALT9X16.BIN`), in IBM's
layout: the fonts for 8-dot character cells, the alternates with the wider forms for the 9-dot
text modes. Gil draws 18 characters (M T V W X Y Z m v w x 0 and six others) 8 columns wide in his
8x16 font and 7 in his 8x14 font. Those 18 are narrowed by one column in the ROM's 8x16 font, and
Gil's wide forms go into the 9x16 table; the 9x14 table holds his 8x14 glyphs widened by one
column (the rules are in `src/rom/gilfonts.py`). The narrowed 8x16 glyphs and the widened 9x14
glyphs are **our modification, not Gil's fonts**: his notice asks that modified versions of his
fonts not be passed off as his, so they are labelled as ours here, in `FONTS.TXT` and in the ROM
source. The 8x8 and 8x14 fonts and the 9x16 alternates are his glyphs, unmodified. Gil's notice
governs the use of the fonts and is kept whole with them.

`make all` builds the ROM as `make vbios` does. The image carries the S3 Trio64's PCI IDs,
5333:8811 (`86c764/765 [Trio32/64/64V+]` in the PCI ID database). Options: `VENDOR=0x.... DEVICE=0x....`
write another card's PCI IDs into the image, and `PAD=32|64|128` sets the file size in KB, with the image in
every 32 KB block (one, two or four copies; `make clean` after changing `PAD`). `MCLK=` sets the memory
clock POST loads, in MHz, 50 to 70 (default 55): [src/rom/build.py](src/rom/build.py) takes the PLL setting
nearest to it (spec A POST-23), so `MCLK=60` gives 59.96 MHz (SR10/SR11 = 42h/41h) and the default
55 MHz gives 55.04 MHz (46h/79h; POST-23 has 50 MHz, available as `MCLK=50`, 50.11 MHz, 41h/28h); the build prints the clock and the sign-on shows it. The display FIFO M
of the VESA modes follows the clock (spec B MODE-137): the build writes [src/rom/vbe/vesaparm.inc](src/rom/vbe/vesaparm.inc)
for its `MCLK`, and the copy in the tree is the default's. The data book limit is 60 MHz:
above it is an overclock of the board (POST-22), and VALIDATE reports it as WARN 02 on its MCLK line.
A change of `MCLK` builds the ROM again (`build/mclk.txt`); `make return-export` needs the same `MCLK`.

`make vbios-test` builds the ROM and runs the rom_test tests on it in the emulator, with the Trio64
model and then with the Trio64V+ model (needs `pip install .`, see
[cleanroom.md](cleanroom.md)). `make clean` empties `build/`.

## VESA modes

The ROM lists every VBE 1.2 mode ([standards/vesa/vbe12.txt](standards/vesa/vbe12.txt), section
4) that the Trio64 can show at a VESA DMT timing (DMT 1.0 rev. 13, public copy
[glenwing.github.io/docs/VESA-DMT-1.13.pdf](https://glenwing.github.io/docs/VESA-DMT-1.13.pdf)) or at the IBM VGA timing, within
the data book's clock limits (T32/64 table 8-1, chip rule CLK-1). The registers of each are derived
by [src/rom/vesaparm.py](src/rom/vesaparm.py) with the formulas of spec B (MODE-104 to MODE-136)
and written to [src/rom/vbe/vesaparm.inc](src/rom/vbe/vesaparm.inc); `make check` fails when the two
differ.

| Mode | Picture | Colours | Timing | Memory | AH=00h |
| --- | --- | --- | --- | --- | --- |
| 100h | 640x400 | 256 | IBM 400 lines, 70 Hz | 1 MB | 41h |
| 101h | 640x480 | 256 | DMT 60 Hz | 1 MB | 40h |
| 102h | 800x600 | 16, planar | DMT 60 Hz | 1 MB | 6Ah |
| 103h | 800x600 | 256 | DMT 60 Hz | 1 MB | 42h |
| 104h | 1024x768 | 16, planar | DMT 60 Hz | 1 MB | 43h |
| 105h | 1024x768 | 256 | DMT 60 Hz | 1 MB | 44h |
| 107h | 1280x1024 | 256, clock doubled | DMT 60 Hz | 2 MB | 45h |
| 108h | 80x60 text | 16 | DMT 640x480, 60 Hz | 1 MB | 46h |
| 109h | 132x25 text, 8x16 | 16 | 132-column line, 400 lines, 70.7 Hz | 1 MB | 47h |
| 10Ah | 132x43 text, 8x8 | 16 | 132-column line, 350 lines, 70.7 Hz | 1 MB | 48h |
| 10Bh | 132x50 text, 8x8 | 16 | 132-column line, 400 lines, 70.7 Hz | 1 MB | 49h |
| 10Ch | 132x60 text, 8x8 | 16 | 132-column line, 480 lines, 60.5 Hz | 1 MB | 4Ah |
| 10Dh-10Fh | 320x200 | 32K, 64K, 16.8M | IBM 400 lines, double-scanned | 1 MB | 4Bh-4Dh |
| 110h, 111h | 640x480 | 32K, 64K | DMT 60 Hz | 1 MB | 4Eh, 4Fh |
| 112h | 640x480 | 16.8M | DMT 60 Hz | 2 MB | 50h |
| 113h, 114h | 800x600 | 32K, 64K | DMT 60 Hz | 1 MB | 51h, 52h |
| 115h | 800x600 | 16.8M | DMT 60 Hz | 2 MB | 53h |
| 116h, 117h | 1024x768 | 32K, 64K | DMT 60 Hz | 2 MB | 54h, 55h |

Not listed: 106h (1280x1024x16 needs 108 MHz, and a planar mode runs in colour mode 0, 80 MHz at
most), 118h (65 MHz, above the 50 MHz of 32 bits a pixel) and 119h-11Bh (108 MHz, above 80 MHz in
15/16 bits a pixel and 50 MHz in 32; 11Bh would also need more than 4 MB). The data book's own
resolution table (T32/64 1.6) has 1024x768x32 and 1280x1024x16 only interlaced. A mode that needs
2 MB is listed on a 1 MB card too, with ModeAttributes D0 = 0, and 4F02h refuses it.

The 132-column text modes 109h-10Ch run at a pixel clock of 39.375 MHz, below the 40 MHz above
which the data book wants CR31 bit 6 and CR3A bit 5 (high speed text font fetch and writing), so
both stay 0 (spec C open question 18, Q-2026-11-24-5; issue #232; at a pixel clock above 40 MHz
the DSP-3364P locked up with CR31 bit 6 on and garbled the text with it off, issue #98). 10Bh and 10Ch were never
measured on a card by the dirty side (the data book's feature list names 132x43); they share the
line of 109h and 10Ah and are listed as a project choice, for FreeDOS MODE (FD-14).

Choices the specification settled, or left to the project, through the questions to the dirty side
([return/dirty-side-questions.md](return/dirty-side-questions.md),
[return/question-notes.md](return/question-notes.md)):

- The 16-bit modes count the horizontal registers in units of 4 pixels (8 bytes), the rule of
  VALIDATE's refresh prediction, which matched the card for 110h-117h: MODE-109 (all modes) in
  [spec-b-modeset.md](cleanroom-facts/s3/cleanroom/spec-b-modeset.md).
- CR5D bits 3 and 5 stay 0, so a horizontal blank is at most 64 and a sync at most 32 character
  clocks (MODE-113, all modes): 113h and 114h get a sync of 32, 116h and 117h a blank of 64 and a
  sync of 32 (issue #90).
- No public timing has 132 columns: 109h-10Ch use our own line (spec C open question 1,
  Q-2026-11-24-3: the measured 70.53 Hz at 449 lines with a pixel clock of 40 MHz or below): 1056
  of 1240 pixels, front porch 24, sync 96, back porch 64, at 39.375 MHz (31.75 kHz, 70.72 Hz),
  with the IBM 400- and 350-line or the DMT 480-line vertical timing ([src/rom/vesaparm.py](src/rom/vesaparm.py)).
- 106h is left out for its clock: MODE-102 (all modes).
- BitsPerPixel is 15 in the 1:5:5:5 modes (VBE 1.2's "bits that define the color", as VALIDATE
  checks it) and 32 in the 8:8:8 modes, whose pixels take four bytes (VBE 2.0's definition; 24
  would describe 3-byte pixels, which the Trio64 does not have).
- The BIOS text and pixel calls (AH=06h/07h, 08h, 09h/0Ah, 0Ch/0Dh, 0Eh, 13h) draw in every VESA
  mode but 104h (ModeAttributes D2 = 1; no output in 104h is a project decision, issue #75): the text modes, 102h (VESA's mode 6Ah),
  the 256-colour modes 100h, 101h, 103h, 105h and 107h and the direct colour modes 10Dh-117h
  (issues #74 and #77, [src/rom/gfx/vesa.inc](src/rom/gfx/vesa.inc)). VBE 1.2 asks a BIOS that
  reports D2 = 1 for all of them (VBE-31, Q-2026-11-25-6). In the 256-colour and direct colour
  modes they work as in mode 13h: one page, the colour BL a DAC entry with no XOR (the pixel itself
  at 8 bits a pixel, packed to the mode's pixel in a direct colour mode: 07h light grey, 0Fh white),
  AH=09h/0Ah on background BH, AH=0Eh and 13h on pixel 0 (black), AH=08h a pixel set when not 0, AH=0Dh in a
  direct colour mode the first DAC entry of that colour, AH=06h/07h the new lines in colour BH, and
  AH=05h leaves the display start (4F07h) alone. The CPU draws through the bank window; a scroll
  moves the lines with the graphics engine at 1 byte a pixel (one BitBLT where a scan line is one
  engine line, else one a line and piece) and fills the new lines with the CPU.

Every mode is checked in the emulator (`vbe_modes` in [src/emu/tests.py](src/emu/tests.py), with
1, 2 and 4 MB, and VALIDATE's line per mode), and on the test cards by VALIDATE, S3TESTS and
`VBESHOW /R` in RUNTESTS.BAT ([tools.md](tools.md)).

VBE/PM (4F10h, monitor power management) is held off, for the free space of the 32 KB image.
4F10h answers AX = 0100h, not supported, like every function the ROM does not have
([src/rom/vbe/vbe.inc](src/rom/vbe/vbe.inc)), and X-VESA reports "VBE/PM standard not supported".

## Requirements

- NASM 3.02: `nasm/nasm-3.02/nasm` if present, else `nasm` from PATH; override with `NASM=/path/to/nasm`.
- Python 3.12 or later.
- Network access to GitHub for the first build after `make clean` (or `FONTZIP=`).

## CI

GitHub Actions (`.github/workflows/build.yml`, Python 3.15) runs on every pull request ([CI.md](CI.md)). `tools` builds the DOS tools and publishes `tools-<version>-<shortsha>.zip` (the tools,
flat, as in `build/TOOLS.ZIP`; the version and the 8-digit SHA are the ones the tools print). `rom` builds and tests the ROM and publishes
`rom-<version>-<shortsha>.zip`: `86c764_or_765.vbi` with Gil's notice `COPYLEFT.TXT` and `FONTS.TXT`,
flat; the version and the 8-digit SHA are the ones the sign-on shows (the last commit that
changed `src/rom`, so a commit elsewhere leaves the image as it was). Both zips are uploaded as the
files themselves. NASM 3.02 and Gil's `FNTCOL16.ZIP` come from the `ci_files` release.

The `emu-suite` job runs the emulator suite (`src/emu/tests.py`, every test) on the two
artifacts, unpacked, once, on the Trio64 model (`--chip 764p`), through
[src/emu/suite.py](src/emu/suite.py): the tests whose result depends on the chip model run once more
on the Trio64V+ model, in the `765` group, and the Trio64-only tests are in a `764` group
(`CHIP_GROUPS`, one image serves both chips); each VALIDATE and S3TESTS test group
(`validate.<tag>`, `s3tests.<tag>`, `/G <tag>`) runs in an emulator process of its own, so do the longest
other tests (alone or in small parts, `REST_PARTS`), and the other tests in one more process; the
number of cores plus one of them run at a time (`--at-once`, 3 on the two-core runner), the slowest
first. Each process keeps its own output and logs (`emu-logs/<name>.txt`,
`emu-logs/<name>/`); suite.py then prints the outputs one after the other, a table of the groups
(the counts of each process, `ok` or `FAIL`) and a last line that adds up their counts, and the job fails when any process has a FAIL or an XPASS or ended without its
summary line. The ROM is built with
the Trio64's IDs (5333:8811, the default), with the emulator modelling the Trio64 (`--chip 764p`). What the ROM does is in [features.md](features.md).
A test or check that needs more than the ROM has yet is listed in `EXPECTED_FAIL` in `tests.py`
(empty now) and reports XFAIL, so only a new failure fails the build (an XPASS means a test or check now passes:
remove its entry). An entry for a VALIDATE line can name the fail bits it covers (`EXPECTED_BITS`,
empty now): a line that fails another bit is a FAIL. A test that judges many checks (VALIDATE's lines, the modes, VGATEST's 18 tests) has a result
per check, so one entry names one check. The counts and the result lines go to the job summary, the
output and logs to the `emu-suite` artifact. The tests of the DOS tools use the tools from the tools
zip (`--build build/tools`); the tests that assemble a cut-down VALIDATE use NASM 3.02, and the vgatest
test takes `standards/VGATEST2.ZIP`.

Locally: `make check` builds the tools and the ROM and runs the tests tagged `clean` on it through
`suite.py`, as CI does (the 765 group on the Trio64V+ model included), with the bundled NASM 3.02
(`ROM=<image>` for another image); `tests.py` refuses another NASM version.
Without `-t clean` it runs every test:
`python3 src/emu/tests.py --rom build/video/rein/86c764_or_765.vbi -j $(nproc)`.
`--list` lists the tests, `-k`, `-t` and `--tests` select them, `--logs` keeps the tools' output.
`python3 src/emu/suite.py --out emu-logs -- --rom build/video/rein/86c764_or_765.vbi` runs it as CI does.
