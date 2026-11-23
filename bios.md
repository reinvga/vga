<p align="center"><a href="https://github.com/reinvga/docs/blob/main/reinvga-banner.svg"><img src="https://github.com/reinvga/docs/blob/main/reinvga-banner.svg?raw=true" alt="reinVGA, the open source PCI VGA BIOS" width="100%"></a></p>

# bios

The VBIOS, a PCI option ROM for S3 Trio64-family cards. [bios-cleanroom.md](bios-cleanroom.md) describes the
clean-room distribution: its contents, related repositories, and the emulator setup.

## make all

`make all` (or just `make`) builds:

- `build/video/rein/86c764p.vbi`: the VBIOS, PCI option ROM. A 64 KB file: the 32 KB ROM image (assembled
  from [src/rom/s3trio64.asm](src/rom/s3trio64.asm) and the `.inc` files it includes, one topic each
  (the file map, the provenance statement and the citation legend are in its header), by
  [src/rom/build.py](src/rom/build.py), checksum patched) followed by FFh padding.
  It is in `video/rein/`, its place in an 86Box ROM set, so that 86Box finds it with `-R build`.
- `build/COPYLEFT.TXT`: Joseph Gil's notice for the ROM fonts, which ships with the ROM.
- `build/FONTS.TXT`: which ROM fonts are Gil's (unmodified) and which are ours (the narrowed 8x16 glyphs, the 9x14
  alternates), from `src/rom/FONTS.TXT`; it ships with the ROM too.

## Fonts

The ROM fonts (8x8, 8x14 and 8x16) are the VGA built-in fonts of Joseph (Yossi) Gil's EGA/VGA
screen font collection, FNTCOL16.ZIP version 1.6. They are not stored here: `make fonts` (run by
`make all`) downloads the archive from its public origin, the x2ftp mirror
([fntcol16.zip](http://ftp.lanet.lv/ftp/mirror/x2ftp/msdos/programming/misc/fntcol16.zip)), checks
`VGA-ROM.F08`, `VGA-ROM.F14`, `VGA-ROM.F16` and `COPYLEFT.TXT` against the SHA-256 hashes in the
allowlist entry
([allowlist.md](https://github.com/reinvga/docs/blob/main/cleanroom-facts/s3/cleanroom/allowlist.md),
"Public sources cleared to cross") and writes them to `build/fonts/` (`src/rom/gilfonts.py`).
`FONTZIP=path/to/fntcol16.zip` uses a local copy instead of the download; CI uses the copy in the
`ci_files` release.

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

`make all` and `make vbios` are the same as `make vbios-86c764`. The image carries the S3 Trio64's PCI IDs,
5333:8811 (`86c764/765 [Trio32/64/64V+]` in the PCI ID database). Options: `VENDOR=0x.... DEVICE=0x....`
write another card's PCI IDs into the image, `PAD=32|64|128` sets the file size in KB, and `OFFSET=` moves the
image to another 32 KB boundary (`make clean` after changing `PAD` or `OFFSET`). `MCLK=` sets the memory
clock POST loads, in MHz, 50 to 70 (default 50): [src/rom/build.py](src/rom/build.py) takes the PLL setting
nearest to it (spec A POST-23), so `MCLK=60` gives 59.96 MHz (SR10/SR11 = 42h/41h) and the default
50.11 MHz (41h/28h); the build prints the clock and the sign-on shows it. The data book limit is 60 MHz:
above it is an overclock of the board (POST-22), and VALIDATE reports it as WARN 02 on its MCLK line.
A change of `MCLK` builds the ROM again (`build/mclk.txt`); `make return-export` needs the same `MCLK`.

`make vbios-86c764-test` builds the ROM and runs it in the emulator (needs `pip install .`, see
[bios-cleanroom.md](bios-cleanroom.md)). `make clean` empties `build/`.

## Requirements

- NASM 3.02: `nasm/nasm-3.02/nasm` if present, else `nasm` from PATH; override with `NASM=/path/to/nasm`.
- Python 3.12 or later.
- Network access to the x2ftp mirror for the first build after `make clean` (or `FONTZIP=`).

## CI

GitHub Actions (`.github/workflows/build.yml`, Python 3.15) runs on every push to `main` and on pull requests, in
three jobs. `tools` builds the DOS tools and publishes `tools-<version>-<shortsha>.zip` (the tools,
flat, as in `build/TOOLS.ZIP`; the version and the 8-digit SHA are the ones the tools print). `rom` builds and tests the ROM and publishes
`rom-<version>-<shortsha>.zip`: `86c764p.vbi` with Gil's notice `COPYLEFT.TXT` and `FONTS.TXT`,
flat; the version and the 8-digit SHA are the ones the sign-on shows (the last commit that
changed `src/rom`, so a commit elsewhere leaves the image as it was). Both zips are uploaded as the
files themselves. NASM 3.02 and Gil's `FNTCOL16.ZIP` come from the `ci_files` release.

The third job, `emu-suite`, runs the emulator suite (`src/emu/tests.py`, every test) on the two
artifacts, unpacked, through [src/emu/suite.py](src/emu/suite.py): each VALIDATE test group
(`validate.<tag>`, VALIDATE `/G <tag>`) runs in an emulator process of its own, twice the number of
cores plus one of them at a time (`--at-once`, 5 on the two-core runner; suite.py's own default is
the number of cores plus one), and the other tests in one more process
(`-j` the number of cores). Each process keeps its own output and logs (`emu-logs/<name>.txt`,
`emu-logs/<name>/`); suite.py then prints the outputs one after the other and a last line that adds
up their counts, and the job fails when any process has a FAIL or an XPASS or ended without its
summary line. The ROM is built with
the Trio64's IDs (5333:8811, the default), with the emulator modelling the Trio64 (`--chip 764p`). The ROM carries out the
milestone 1 text set, AH=10h (palette registers and DAC), AH=11h (fonts), AH=12h BL=35h (the display
switch), AH=1Bh (the state block), AH=1Ch (save/restore video state, [src/rom/state.inc](src/rom/state.inc)),
the mode set of every standard VGA mode (00h-07h, 0Dh-13h) and, in every graphics mode, the text calls
AH=06h-0Ah, 0Eh and 13h drawing characters as pixels, AH=0Bh (the CGA palette) and AH=0Ch/0Dh (pixels),
and the VBE 1.2 calls of milestone 4: 4F00h, 4F01h (101h, and 100h queryable only), 4F02h of VESA
mode 101h (640x480x256, banked; AH=00h/0Fh number 40h, where the text and pixel calls draw nothing)
and 4F05h with its far window function ([src/rom/vbe.inc](src/rom/vbe.inc)). The tests and checks
that need more (AX=1A01h, the VBE functions spec C leaves out of milestones 1-4: 4F03h, 4F04h,
4F06h-4F09h) fail: they are listed in `EXPECTED_FAIL` in `tests.py` and report
XFAIL, so only a new failure fails the build (an XPASS means a test or check now passes: remove its
entry). A test that judges many checks (VALIDATE's lines, the modes, VGATEST's 18 tests) has a result
per check, so one entry names one check. The counts and the result lines go to the job summary, the
output and logs to the `emu-suite` artifact. The tests of the DOS tools use the tools from the tools
zip (`--build build/tools`); the tests that assemble a cut-down VALIDATE use NASM 3.02, and the vgatest
test takes `standards/VGATEST2.ZIP`.

Locally: `make check` builds the tools and the ROM and runs the tests tagged `clean` on it, with
the bundled NASM 3.02 (`ROM=<image>` for another image); `tests.py` refuses another NASM version.
Without `-t clean` it runs every test:
`python3 src/emu/tests.py --rom build/video/rein/86c764p.vbi -j $(nproc)`.
`--list` lists the tests, `-k`, `-t` and `--tests` select them, `--logs` keeps the tools' output.
`python3 src/emu/suite.py --out emu-logs -- --rom build/video/rein/86c764p.vbi` runs it as CI does.
