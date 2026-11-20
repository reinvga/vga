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
- The VBIOS, PCI option ROM (`src/rom/`): a generic option
  ROM with no VGA code, assembled from `s3trio64.asm` by `build.py` and run in the emulator
  by `src/emu/rom_test.py`.

## Build and test

Needs NASM 3.02 (vendored at `nasm/nasm-3.02/nasm`; override with `NASM=/path/to/nasm`) and
Python 3.12 or later.

    python3 -m venv .venv
    .venv/bin/pip install .                 # unicorn (pyproject.toml)
    . .venv/bin/activate
    make vbios-86c775                       # build/86c764p.ROM
    make vbios-86c775-test                  # build the ROM, then run it in the emulator

`make vbios-86c775` builds `build/86c764p.ROM` (`VENDOR=0x... DEVICE=0x...` for a card's PCI IDs);
`make vbios-86c775-test` runs `src/emu/rom_test.py` on it. For `src/emu/codemap.py` install
`.[coverage]` (capstone).
