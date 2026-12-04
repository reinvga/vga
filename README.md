<p align="center"><img src="reinvga-banner.svg" alt="reinVGA, the open source PCI VGA BIOS" width="100%"></p>

# What this project does

reinVGA is an open source video BIOS (VGA BIOS) for graphics cards with the S3 Trio64 chips. The
[video BIOS](bios.md) is the small program on the card that starts the card when the PC is switched on and
gives programs the screen modes and text and graphics functions they expect. It is developed and tested on a collection of real hardware, and with extensive use of AI agents. The generated code is designed to be useful and legible to humans. 

We write it from scratch, using only public sources: the chip makers' data books, the VESA and IBM
standards, and other published references. No code from the original video BIOSes is used, nor modern video BIOSes from emulators and such. A
clean-room process keeps the proprietary and public information apart: one side studies the original behaviour and writes a specification, the other side
writes the code from that specification and the public sources alone. The process is described in
[cleanroom-process.md](cleanroom-process.md).

A large part of the work is [documentation](docs.md) and [test tools](tools.md).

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
2. **Great compatibility with DOS games.**
3. **Better speed** than the original Trio64 video BIOSes.


# Getting started

1. Read [features.md](features.md) to see what the ROM and the tools do.
2. Try the ROM in 86Box, with no risk to a card ("Try it in an emulator first", below).
3. Get the ROM and the tools: download the prebuilt zips from
   [Releases](https://github.com/reinvga/vga/releases) (`rom-<version>.zip` and
   `tools-<version>.zip`), or build them with `make` ([bios.md](bios.md), [tools.md](tools.md)).
4. Burn the ROM to an EEPROM and put it on your card ([docs/flashing.md](docs/flashing.md)).
5. Run RUNTESTS.BAT on your DOS machine and read the logs ("Your first test run" in
   [tools.md](tools.md)).

## What you need

- One of the supported cards (below; the test cards are the ECS VI-940 and VI-941B, the
  ExpertColor DSP-3364P, the STB Powergraph 64 and the Hercules Terminator 64), or just 86Box.
- For the tools on a real card: a DOS machine with a 386 or later, and a floppy, USB stick or CF
  card to carry the tools zip to it.
- For a real card: an EEPROM programmer for parallel ROM chips like the card's own, and a spare 64 KB
  (512 Kbit) EEPROM or EPROM, so the card's own chip is kept as it is
  ([docs/flashing.md](docs/flashing.md)).
- To build from source: NASM 3.02, Python 3.12 or later, `zip` for the tools archive, and network
  access to GitHub for the first build (the fonts, [bios.md](bios.md)).

## Try it in an emulator first

86Box runs the ROM with no risk to a card. Use our fork,
[reinvga/86Box](https://github.com/reinvga/86Box): it has video cards that load our ROM under a name
of their own, so no other video ROM is loaded in its place. The fork has no prebuilt releases; build
it from source as upstream 86Box is built ([86Box documentation](https://86box.readthedocs.io/)).

1. Set up 86Box's ROM set ([86Box/roms](https://github.com/86Box/roms)) next to the binary, as
   for any 86Box build.
2. Put `86c764_or_765.vbi` from `rom-<version>.zip` in the ROM set as
   `roms/video/rein/86c764_or_765.vbi`.
3. Make a PCI machine. Under Display, pick the "S3 Trio64V+ PCI" card and, in its settings, the BIOS
   "reinVGA Trio64V+" (or the "S3 Trio64 PCI" card with "reinVGA Trio64").
4. Start it. The ROM's sign-on shows for about 2 seconds, in two lines: the ROM name, version and
   commit (`reinVGA-0.9.4-0f743488`), then the chip, its revision, the memory size and type and the
   memory clock. The system BIOS then goes on in 80x25 text (mode 03h).

86Box models the chip, but not every detail of it: a few VALIDATE and S3TESTS results differ in
86Box from the real cards, and the cause is the model, not the ROM. The real cards decide.


# Supported chips

- 86c764-p, the first Trio64
- 86c764x, the second Trio64
- 86c765, Trio64v+

## Planned

- 86c755, Trio64v2

# How it is checked

- Emulator: every ROM feature above has a test in [src/emu/](src/emu/). The tests run on a model
  of the Trio64 and, where the result depends on the chip, of the Trio64V+ (`make check`, CI).
- 86Box: the VESA modes, Windows 98 and DOS games, using our 86Box fork's "reinVGA" cards.
- Real cards: RUNTESTS.BAT on the test cards listed in "Chips".

