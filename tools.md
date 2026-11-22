<p align="center"><a href="https://github.com/reinvga/docs/blob/main/reinvga-banner.svg"><img src="https://github.com/reinvga/docs/blob/main/reinvga-banner.svg?raw=true" alt="reinVGA, the open source PCI VGA BIOS" width="100%"></a></p>

# tools

DOS tools for testing the project's video BIOS on real hardware. [cleanroom.md](cleanroom.md)
describes the clean-room distribution: its contents, what each tool does, and related repositories.

Rule IDs in the source comments, such as `BDA-13`, `MODE-14`, `T64-REG-1` or `CONV-8`, name facts
in [reinvga/docs](https://github.com/reinvga/docs) `cleanroom-facts/s3/` (`bios-rules.md`,
`chip-rules.md` and the specs in `cleanroom/`). Each rule there cites its public source.

## make all

`make all` (or just `make`) builds, in `build/`:

- `VALIDATE.COM`: the VBIOS test tool: INT 10h, VBE and the chip setup against public sources;
- `VBESHOW.COM`: shows each VBE mode and measures its refresh and line frequency;
- `VGASHOW.COM`: shows the standard VGA modes;
- `DACDUMP.COM`: dumps the DAC;
- `VGALOG.COM`: resident INT 10h logger;
- `VGAREGS.COM`: register snapshot (SR, CR, GR, PCI) appended to VGAREGS.TXT;
- `VGAREGSW.EXE`: the same snapshot from the Windows 9x desktop (a Win32 console program);
- `RUNTESTS.BAT`: runs VALIDATE, VBESHOW /R and VGASHOW /R under VGALOG, with VGAREGS snapshots,
  and packs the logs into `RESULTS.ZIP`;
- `ZIP.EXE`: Info-ZIP for DOS, which `RUNTESTS.BAT` packs the results with;
- `TOOLS.ZIP`: all of the above in one flat archive, to copy to the DOS machine.

The .COM programs are 16-bit DOS programs for a 386 or later. `make tools` builds the programs
without `TOOLS.ZIP`; `make clean` removes `build/`.

## Requirements

- NASM 3.02: `nasm/nasm-3.02/nasm` if present, else `nasm` from PATH; override with
  `NASM=/path/to/nasm`. The build stops if the assembler is not 3.02.
- `zip`, for `TOOLS.ZIP`.

The tool version printed by every tool is set in `src/tools/common/version.inc`. In a git clone the
Makefile appends the commit the tools were built from, git's 8-digit short SHA of HEAD, with a `+`
when `src/tools` has changes not committed: `VALIDATE 1.0.0-33154bba`. A log then names the build
that wrote it, as the ROM's sign-on (`reinVGA-0.1-<sha>`) names the ROM.

## Tests

The emulator suite (`src/emu/tests.py`, `make check`) runs DACDUMP, VGAREGS, VGAREGSW, VGASHOW,
VBESHOW, VGALOG and VALIDATE (`validate.*`, one result per check) against the ROM, with the tools
built in `build/` (`--build`).

## CI

GitHub Actions (`.github/workflows/build.yml`) builds the tools on every push to `main` and on pull
requests (the `tools` job) and publishes them as the `tools-<version>-<shortsha>.zip` artifact
(`build/TOOLS.ZIP`, uploaded as the file itself); NASM 3.02 comes from the `ci_files` release. The
`emu-suite` job then runs the emulator suite on the tools from that zip (see [bios.md](bios.md) "CI").
