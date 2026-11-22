<p align="center"><a href="https://github.com/reinvga/docs/blob/main/reinvga-banner.svg"><img src="https://github.com/reinvga/docs/blob/main/reinvga-banner.svg?raw=true" alt="reinVGA, the open source PCI VGA BIOS" width="100%"></a></p>

# bios

The VBIOS, a PCI option ROM for S3 Trio64-family cards. [bios-cleanroom.md](bios-cleanroom.md) describes the
clean-room distribution: its contents, related repositories, and the emulator setup.

## make all

`make all` (or just `make`) builds:

- `build/video/rein/86c764p.vbi`: the VBIOS, PCI option ROM. A 64 KB file: the 32 KB ROM image (assembled
  from `src/rom/s3trio64.asm` by `src/rom/build.py`, checksum patched) followed by FFh padding.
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
image to another 32 KB boundary (`make clean` after changing `PAD` or `OFFSET`).

`make vbios-86c764-test` builds the ROM and runs it in the emulator (needs `pip install .`, see
[bios-cleanroom.md](bios-cleanroom.md)). `make clean` empties `build/`.

## Requirements

- NASM 3.02: `nasm/nasm-3.02/nasm` if present, else `nasm` from PATH; override with `NASM=/path/to/nasm`.
- Python 3.12 or later.
- Network access to the x2ftp mirror for the first build after `make clean` (or `FONTZIP=`).

## CI

GitHub Actions (`.github/workflows/build.yml`) builds and tests the ROM on every push to `main`
and on pull requests, and uploads `build/video/rein/86c764p.vbi` with `build/COPYLEFT.TXT` and `build/FONTS.TXT` as the `86c764`
artifact (the ROM in `video/rein/` in it, the notices at its top). NASM 3.02 and
Gil's `FNTCOL16.ZIP` come from the `ci_files` release.

A second job, `emu-suite`, runs the full emulator suite (`src/emu/run_tests.py`) on a ROM built with
the Trio64's IDs (5333:8811, the default), with the emulator modelling the Trio64 (`--chip 764p`). The ROM carries out the
milestone 1 text set only, so the tests that need more (graphics modes, AH=10h/11h/1Bh, VBE) fail: they are listed in `EXPECTED_FAIL` in `run_tests.py` and report XFAIL, so only a
new failure fails the build (an XPASS means a test now passes: remove its entry). The counts and the result lines go to the job summary, the output and logs to the `emu-suite`
artifact. The tests of the DOS tools use the tools as the private
[reinvga/tools](https://github.com/reinvga/tools) builds them: its CI artifact `tools-<version>-<sha>.tgz`,
the newest of its `main` branch, which `run_tests.py` downloads with the gh CLI through the `TOOLS_TOKEN`
secret (a fine-grained token with read access to that repository's Actions); without the secret they SKIP.
The vgatest tests take `VGATEST2.ZIP` from the `ci_files` release (the same file as
`standards/VGATEST2.ZIP` in [reinvga/docs](https://github.com/reinvga/docs)); locally from a docs
checkout next to this one, or `--vgatest PATH`.

Locally: `python3 src/emu/run_tests.py -j max`. The tools come from a reinvga/tools checkout next to
this one when it has built them (`make -C ../tools tools`), else the newest artifact is downloaded
into `build/` with your gh login (`--tools PATH` takes an artifact or a folder, `--no-fetch` stays
offline). `--list` lists the tests, `-k` and `-t` select them, `--logs` keeps each test's output.
