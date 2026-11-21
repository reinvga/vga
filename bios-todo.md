# To do

Noted 22 November 2026. Not started.

## Emulator suite: two tests that always skip

- **`mclk`** wants `MCLK.COM` from reinvga/tools, but `mclk.asm` is not in that repository (it is
  not on the clean-room allowlist, so it did not cross). Either clear MCLK for the clean side and
  add it to reinvga/tools, or drop the test from the clean suite.
- **`report`** wants `src/tools/report/report.asm` (REPORT.COM: packs a run's files into one ZIP
  with ZIP.EXE), which is not in reinvga/tools either. RUNTESTS.BAT now packs RESULTS.ZIP with
  ZIP.EXE itself (reinvga/tools #5), so REPORT.COM may not be needed: either bring it over or drop
  the test.

## Python code quality

- **`src/emu/codemap.py` crashes at startup on Python 3.14**: the `--fail-under` help string ends
  in a bare `%`, which argparse reads as a format character; it needs `%%`.
- **`src/emu/tests.py` has about 110 mypy errors**: variables reused with different types,
  Optional values from `files.get()` used unchecked, names that come from the dirty-file `exec`,
  and the patched `Machine.__init__`. Fixing them means rewriting test bodies, not just adding
  annotations.
