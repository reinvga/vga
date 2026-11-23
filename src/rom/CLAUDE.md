# src/rom: rules for the video BIOS source

Project-wide rules, including the hard rules for the ROM, are in [../../AGENTS.md](../../AGENTS.md).
The assembly and speed rules:

@../assembly.md

## ROM source

The ROM is a clean-room work, and its source has to show that. Readability and simplicity come
before speed and size there.

- Every comment that explains why the code does something cites its clean-side source: a rule ID
  of the specification (`POST-n`, `B0E-n`, `TAB-n`, ...), a public standard or data book section
  (`PCI 2.3 6.3.1.2`, `T32/64 11.1`, `Ferraro 11.13.7`, `RBIL`), or "project choice" with the
  reason. The citation legend and the provenance statement are at the top of
  [s3trio64.asm](s3trio64.asm); keep them current.
- Nothing comes from a vendor BIOS: no code, tables, strings, labels, routine structure or comments
  from a vendor ROM, its disassembly or its source. Neither the source nor the image names a BIOS
  vendor (rule ROM-10); the chip maker and the chip ("S3", "Trio64") may be named. A system BIOS
  seen on a real board is described by what it does, not by its maker.
- Help the reader who has not written an option ROM or a VGA BIOS before: a short note at the top
  of a file or routine on what is going on and where to read about it (a chapter or section of
  PCI 2.3, the S3 data book, Ferraro, RBIL or the IBM reference). Point to the book; do not repeat
  it beyond the minimum needed to follow the code.
- Use the names in [defs.inc](defs.inc) (ports, BIOS data area fields, the INT 10h
  caller frame `[bp+CALLER_xx]`, the `SET_CR`/`MOD_CR`/`SET_SR`/`MOD_SR` macros) instead of bare
  numbers.
- One topic per file: `s3trio64.asm` holds the header, the init outline and the include list;
  each `.inc` file starts with what it holds and the sources it rests on. A new INT 10h function
  goes into the file of its group and into `int10_table` (int10.inc).
- A jump table ends with `dw 0`, so `src/emu/codemap.py` (the coverage map) sees where it ends.

## ROM version

The ROM version is a.b.c, `VERSION` in [build.py](build.py); the sign-on shows it with the short
SHA of the last commit that changed src/rom, padded with spaces to a fixed width.

- a and b are the owner's: never change them. An agent never sets them, not even to reset c.
- c goes up by one in every pull request that changes anything in src/rom: run `make rom-bump`
  once in the branch and commit the change with the rest. CI fails a pull request that changes
  src/rom with the version of its base.
- Two open pull requests may bump to the same c; the one merged second then conflicts on the
  `VERSION` line. Rebase it on main and run `make rom-bump` again.
