# Getting started

The path from first look to a tested card. [README.md](README.md) says what the project is.

1. Read [features.md](features.md) to see what the ROM and the tools do.
2. Try the ROM in 86Box, with no risk to a card ("Try it in an emulator first", below).
3. Get the ROM and the tools: download the prebuilt zips from
   [Releases](https://github.com/reinvga/vga/releases) (`rom-<version>.zip` and
   `tools-<version>.zip`), or build them with `make` ([bios.md](bios.md), [tools.md](tools.md)).
4. Burn the ROM to an EEPROM and put it on your card ([docs/flashing.md](docs/flashing.md)).
5. Run RUNTESTS.BAT on your DOS machine and read the logs ("Your first test run" in
   [tools.md](tools.md)).

## What you need

- One of the supported cards ([features.md](features.md), "Chips"; the test cards are the ECS VI-940 and VI-941B, the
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
