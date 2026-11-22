# To do

Noted 22 November 2026. Not started.

The emulator suite in reinvga/bios has two tests for tools that are not in this repository, so
they always skip there (also listed in reinvga/bios `todo.md`):

- **MCLK.COM** (`src/tools/mclk/mclk.asm`, the memory clock report and set tool): not on the
  clean-room allowlist, so it did not cross. Either clear it and add it here, or drop the bios
  `mclk` test.
- **REPORT.COM** (`src/tools/report/report.asm`, packs a run's files into one ZIP with ZIP.EXE):
  not here either. RUNTESTS.BAT now packs RESULTS.ZIP with ZIP.EXE itself, so REPORT.COM may not
  be needed: either bring it over or drop the bios `report` test.
