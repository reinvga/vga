<p align="center"><a href="https://github.com/reinvga/docs/blob/main/reinvga-banner.svg"><img src="https://github.com/reinvga/docs/blob/main/reinvga-banner.svg?raw=true" alt="reinVGA, the open source PCI VGA BIOS" width="100%"></a></p>

# bios

The VBIOS, a PCI option ROM for S3 Trio64-family cards. [cleanroom.md](cleanroom.md) describes the
clean-room distribution: its contents, related repositories, and the emulator setup.

## make all

`make all` (or just `make`) builds one file:

- `build/86c764p.ROM`: the VBIOS, PCI option ROM. A 64 KB file: the 32 KB ROM image (assembled
  from `src/rom/s3trio64.asm` by `src/rom/build.py`, checksum patched) followed by FFh padding.

`make all` and `make vbios` are the same as `make vbios-86c775`. Options: `VENDOR=0x.... DEVICE=0x....` write the
card's PCI IDs into the image, `PAD=32|64|128` sets the file size in KB, and `OFFSET=` moves the
image to another 32 KB boundary (`make clean` after changing `PAD` or `OFFSET`).

`make vbios-86c775-test` builds the ROM and runs it in the emulator (needs `pip install .`, see
[cleanroom.md](cleanroom.md)). `make clean` empties `build/`.

## Requirements

- NASM 3.02: `nasm/nasm-3.02/nasm` if present, else `nasm` from PATH; override with `NASM=/path/to/nasm`.
- Python 3.12 or later.

## CI

GitHub Actions (`.github/workflows/build.yml`) builds and tests the ROM on every push to `main`
and on pull requests, and uploads `build/86c764p.ROM` as the `86c764` artifact. NASM 3.02 comes
from the `ci-files` release.
