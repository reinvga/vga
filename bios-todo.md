# To do

Noted 22 November 2026. Not started.

## Python code quality

- **`src/emu/codemap.py` crashes at startup on Python 3.14**: the `--fail-under` help string ends
  in a bare `%`, which argparse reads as a format character; it needs `%%`.
