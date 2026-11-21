# Clean-room distribution

[MANIFEST.txt](MANIFEST.txt) lists every file of the clean-room distribution and the source commit
it was exported from.

## Related repositories

- [reinvga/docs](https://github.com/reinvga/docs): documentation and public information sources (vendor data books,
  standards, reference texts).
- [reinvga/tools](https://github.com/reinvga/tools): tools for the project.

## Contents

- The emulator (`src/emu/`): the ROM runs its POST and INT 10h calls under unicorn with a
  VGA register model.
- The VBIOS, PCI option ROM (`src/rom/`): an option ROM with
  the milestone 1 text set (text modes, the text INT 10h calls), assembled from `s3trio64.asm` by `build.py` and run in the emulator
  by `src/emu/rom_test.py`. It carries the 8x8, 8x14 and 8x16 ROM fonts from Joseph Gil's
  FNTCOL16 collection, which `src/rom/gilfonts.py` fetches from its public origin and checks
  against the allowlist hashes, and the 8x16 font with 18 glyphs narrowed and the 9x14 and 9x16
  alternate tables it builds from them (the narrowed 8x16 and the widened 9x14 glyphs are our
  modification, not Gil's, as `src/rom/FONTS.TXT` says; the 9x16 table holds Gil's glyphs).

## Build and test

Needs NASM 3.02 (vendored at `nasm/nasm-3.02/nasm`; override with `NASM=/path/to/nasm`) and
Python 3.12 or later.

    python3 -m venv .venv
    .venv/bin/pip install .                 # unicorn (pyproject.toml)
    . .venv/bin/activate
    make vbios-86c764                       # build/video/rein/86c764p.vbi
    make vbios-86c764-test                  # build the ROM, then run it in the emulator

`make vbios-86c764` builds `build/video/rein/86c764p.vbi` (the Trio64's PCI IDs, 5333:8811; `VENDOR=0x... DEVICE=0x...` for another card's);
`make vbios-86c764-test` runs `src/emu/rom_test.py` on it. For `src/emu/codemap.py` install
`.[coverage]` (capstone).
