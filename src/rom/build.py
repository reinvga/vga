#!/usr/bin/env python3
"""Build the VBIOS, PCI option ROM from src/rom/s3trio64.asm.

Assembles s3trio64.asm with NASM, pads the code with 00h to a 32 KB image
(ROM-3), patches the expansion ROM checksum (offset 06h) so the sum of all
image bytes is 0 mod 256, optionally overwrites the vendor/device IDs in the
PCI data structure (the source has the Trio64's, 5333h:8811h), and writes the 32 KB image once at offset 0, padding the
rest of the part with FFh (ROM-4). A system BIOS that scans the whole ROM
window for 55h AAh then finds exactly one image and calls its init once -
repeating the image would make such a BIOS run both copies and beep twice.
64 KB (--pad 64, the default) or 128 KB (--pad 128) parts are the usual
sockets; --pad 32 is a 32 KB part with no padding. The image goes in the
first 32 KB; --offset KB places it at another 32 KB boundary instead, with
FFh before it, for a board that maps the upper block of its decode window
(the default file is then still --pad KB large, so keep it no larger than
the part: a file larger than the part wraps around when flashed and its
last blocks overwrite the image).

--mclk MHz is the memory clock POST loads, 50 to 70 MHz (default 50): the
PLL setting nearest to it is computed here (mclk_pll, POST-23) and passed to
NASM as MCLK_SR10/MCLK_SR11 (post.inc post_mclk).

A PCI 2.1 POST skips an image whose vendor/device IDs do not match the
card (PCI 2.3 section 6.3.2), so pass the card's real IDs when it is not
a Trio64 (5333h:8811h).

The ROM fonts (Gil's VGA-ROM.F08/F14/F16, fetched and checked by
gilfonts.py, and the ROM8X16.BIN font and ALT9X14.BIN/ALT9X16.BIN alternate
tables it builds)
are read from the --fonts folder, build/fonts by default.

Usage: build.py --nasm PATH -o OUT [--vendor 0x8086] [--device 0x1229]
                [--pad 64] [--offset 0] [--fonts build/fonts] [--mclk 50]
       build.py --bump      (the ROM version a.b.c becomes a.b.c+1, see VERSION)
Out: a --pad KB file: the image, then FFh padding, one valid checksum.
"""
from __future__ import annotations
from typing import NoReturn

import argparse
import os
import re
import subprocess
import sys
import tempfile

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "s3trio64.asm")
FONT_FILES = ("VGA-ROM.F08", "VGA-ROM.F14", "ROM8X16.BIN", "ALT9X14.BIN", "ALT9X16.BIN")
IMAGE_SIZE = 32 * 1024
# The ROM version a.b.c: a and b are the owner's to set, c goes up by one in every pull request
# that changes src/rom (build.py --bump, make rom-bump; src/rom/CLAUDE.md). The sign-on shows
# reinVGA-<VERSION>-<short SHA of the last src/rom commit>, padded (VERSION_FIELD).
VERSION = "0.1.18"
# the sign-on's version field, padded with trailing spaces to this many characters, so the banner
# is as long, and POST makes as many INT 10h calls, whatever the version, the SHA and the "+"
# (project choice: a NUL would end the string early and change the count again)
VERSION_FIELD = 24
PAD_KB = 64
# the MCLK a build may ask for, in MHz: 50 is the default (POST-23), 70 the project's limit for an
# optional build without an overclock flag (POST-22; the data book limit is 60 MHz, MEM-1)
MCLK_DEFAULT = 50.0
MCLK_MIN, MCLK_MAX = 50.0, 70.0
FREF = 14.31818                                 # MHz, the PLL reference (PLL-1)


def die(msg: str) -> NoReturn:
    sys.exit("build.py: " + msg)


def version(sha: str | None) -> str:
    """VERSION-<sha>: the given SHA, else the first 8 digits of the last commit that changed
    src/rom, + when src/rom differs from HEAD; VERSION alone outside a git checkout. Not HEAD:
    a commit outside src/rom then leaves the image as it was, so a ROM built, flashed and tested
    stays the image the newer commit builds (return export RX-15; project choice, issue #34)."""
    if sha is None:
        here = os.path.dirname(SRC)
        try:
            sha = subprocess.run(["git", "log", "-1", "--format=%H", "--", "."], cwd=here,
                                 capture_output=True, text=True, check=True).stdout.strip()[:8]
            if not sha:
                return VERSION
            dirty = subprocess.run(["git", "diff", "--quiet", "HEAD", "--", "."], cwd=here)
            if dirty.returncode:
                sha += "+"
        except (OSError, subprocess.CalledProcessError):
            return VERSION
    return "%s-%s" % (VERSION, sha)


def field(text: str) -> str:
    """text padded with trailing spaces to VERSION_FIELD characters (the sign-on's version)."""
    if len(text) > VERSION_FIELD:
        die("version %r is longer than the sign-on's %d characters (VERSION_FIELD)"
            % (text, VERSION_FIELD))
    return text.ljust(VERSION_FIELD)


def pll_mhz(m: int, n: int, r: int) -> float:
    """The PLL output, 14.31818 MHz x (M + 2) / ((N + 2) x 2^R) (PLL-1)."""
    return FREF * (m + 2) / ((n + 2) << r)


def mclk_pll(mhz: float) -> tuple[int, int]:
    """(SR10, SR11) for the MCLK nearest to mhz (POST-23): M 1-127, N 1-31, R 0-3 (PLL-2), the
    VCO 14.31818 x (M + 2) / (N + 2) in 135-270 MHz (PLL-1, POST-21), the output not above
    MCLK_MAX (POST-22); on equal frequencies the smallest N, then the smallest R. SR10 = R x 20h
    + N, SR11 = M, bits 7 = 0 (POST-21)."""
    best: tuple[tuple[float, int, int], int, int, int] | None = None
    for n in range(1, 32):
        for r in range(4):
            for m in range(1, 128):
                vco = FREF * (m + 2) / (n + 2)
                f = pll_mhz(m, n, r)
                if not 135.0 <= vco <= 270.0 or f > MCLK_MAX:
                    continue
                key = (round(abs(f - mhz), 9), n, r)
                if best is None or key < best[0]:
                    best = (key, m, n, r)
    assert best is not None, 'no MCLK setting in the PLL range'
    _, m, n, r = best
    return r << 5 | n, m


def bump() -> None:
    """VERSION a.b.c becomes a.b.(c+1), in this file; a and b stay as they are."""
    path = os.path.abspath(__file__)
    with open(path) as f:
        src = f.read()
    m = re.search(r'^VERSION = "(\d+)\.(\d+)\.(\d+)"$', src, re.M)
    if not m:
        die('no VERSION = "a.b.c" line in %s' % path)
    a, b, c = m.groups()
    new = "%s.%s.%d" % (a, b, int(c) + 1)
    field(new + "-01234567+")                   # the longest sign-on it gives must still fit
    with open(path, "w") as f:
        f.write(src[:m.start()] + 'VERSION = "%s"' % new + src[m.end():])
    print("build.py: ROM version %s.%s.%s -> %s" % (a, b, c, new))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--nasm", default="nasm", help="NASM 3.02 binary")
    ap.add_argument("-o", "--out", help="output file (64 KB)")
    ap.add_argument("--bump", action="store_true",
                    help="raise the last number of the ROM version (VERSION a.b.c) by one in"
                         " this file and stop; a and b are set by hand")
    ap.add_argument("--fonts", default=os.path.join("build", "fonts"),
                    help="folder of the fonts and alternate tables (gilfonts.py -o)")
    ap.add_argument("--vendor", help="vendor ID to write (hex, e.g. 0x8086)")
    ap.add_argument("--device", help="device ID to write (hex, e.g. 0x1229)")
    ap.add_argument("--sha", help="the commit for the sign-on (default: the last commit that"
                    " changed src/rom, 8 digits, with + when src/rom has changes not committed)")
    ap.add_argument("--diag", action="store_true",
                    help="the diagnostic build: NASM -DDIAG (s3trio64.asm diag)")
    ap.add_argument("--mclk", type=float, default=MCLK_DEFAULT,
                    help="the memory clock POST loads, in MHz, %g to %g (default %g); the"
                         " nearest PLL setting is taken (POST-23), e.g. 60 gives 59.96"
                         % (MCLK_MIN, MCLK_MAX, MCLK_DEFAULT))
    ap.add_argument("--pad", type=int, default=PAD_KB,
                    help="pad the image with FFh to this file size in KB: 64 for a"
                         " 64 KB EEPROM (the default), 128 for a 128 KB EEPROM,"
                         " 32 for a 32 KB part with no padding")
    ap.add_argument("--offset", type=int, default=0,
                    help="place the image at this offset in KB (a multiple of 32),"
                         " FFh before it; e.g. --pad 128 --offset 96 puts it in the"
                         " last 32 KB, which survives flashing a 128 KB file into a"
                         " 32 KB EEPROM (wraparound)")
    args = ap.parse_args()
    if args.bump:
        bump()
        return
    if not args.out:
        ap.error("-o/--out is required")
    if args.pad < IMAGE_SIZE // 1024 or args.pad % (IMAGE_SIZE // 1024):
        die("--pad must be a multiple of %d KB (32, 64, 128, ...)"
            % (IMAGE_SIZE // 1024))
    if args.offset % (IMAGE_SIZE // 1024) or not 0 <= args.offset <= args.pad - IMAGE_SIZE // 1024:
        die("--offset must be a multiple of %d KB between 0 and --pad minus %d KB"
            % (IMAGE_SIZE // 1024, IMAGE_SIZE // 1024))

    if not MCLK_MIN <= args.mclk <= MCLK_MAX:
        die("--mclk must be %g to %g MHz (POST-22)" % (MCLK_MIN, MCLK_MAX))
    sr10, sr11 = mclk_pll(args.mclk)

    for name in FONT_FILES:
        if not os.path.isfile(os.path.join(args.fonts, name)):
            die("%s not found in %s: run src/rom/gilfonts.py -o %s first"
                % (name, args.fonts, args.fonts))

    with tempfile.TemporaryDirectory() as td:
        binfile = os.path.join(td, "hello.bin")
        # the fonts are the last bytes of the image: s3trio64.asm places them by their total size
        font_bytes = sum(os.path.getsize(os.path.join(args.fonts, n)) for n in FONT_FILES)
        r = subprocess.run([args.nasm, "-f", "bin", "-DFONT_BYTES=%d" % font_bytes]
                           + ['-DREIN_VERSION="%s"' % field(version(args.sha))]
                           + ["-DMCLK_SR10=0x%02X" % sr10, "-DMCLK_SR11=0x%02X" % sr11]
                           + (["-DDIAG"] if args.diag else []) + [
                            "-i", os.path.abspath(args.fonts) + os.sep,
                            "-i", os.path.dirname(SRC) + os.sep,     # the topic folders
                            "-o", binfile, SRC])
        if r.returncode:
            die("NASM failed with exit code %d" % r.returncode)
        with open(binfile, "rb") as f:
            rom = bytearray(f.read())

    if len(rom) > IMAGE_SIZE:
        die("assembled code is %d bytes, larger than the %d byte image"
            % (len(rom), IMAGE_SIZE))
    if rom[0] != 0x55 or rom[1] != 0xAA:
        die("assembled code does not start with the 55h AAh signature")
    rom += b"\x00" * (IMAGE_SIZE - len(rom))    # pad to 32 KB with 00h (ROM-3)
    rom[2] = IMAGE_SIZE // 512                  # Initialization Size, 512-byte units
    pcir_off = pcir(rom)                         # the pointer at 18h must resolve

    if args.vendor:
        rom[pcir_off + 4:pcir_off + 6] = int(args.vendor, 16).to_bytes(2, "little")
    if args.device:
        rom[pcir_off + 6:pcir_off + 8] = int(args.device, 16).to_bytes(2, "little")

    rom[6] = (-(sum(rom) - rom[6])) & 0xFF     # checksum over the image
    if (sum(rom) & 0xFF) != 0:
        die("checksum patch failed")

    out = (b"\xFF" * (args.offset * 1024) + bytes(rom)
           + b"\xFF" * (args.pad * 1024 - args.offset * 1024 - IMAGE_SIZE))
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    with open(args.out, "wb") as f:
        n = f.write(out)
    if n != len(out):
        die("%s: wrote %d of %d bytes" % (args.out, n, len(out)))

    if rom[pcir_off + 4:pcir_off + 8] == b"\x00" * 4:
        print("build.py: warning: vendor/device IDs are 0000h/0000h; a PCI 2.1\n"
              "POST skips an image whose IDs do not match the card (section\n"
              "6.3.2): build with --vendor and --device", file=sys.stderr)
    print("build.py: %s, %d KB, one %d KB image at %02Xh0000h plus FFh padding,"
          " checksum %02Xh" % (args.out, len(out) // 1024, IMAGE_SIZE // 1024,
                              args.offset, rom[6]))
    print("build.py: MCLK %.2f MHz (asked %g), SR10 = %02Xh, SR11 = %02Xh"
          % (pll_mhz(sr11, sr10 & 0x1F, sr10 >> 5), args.mclk, sr10, sr11))


def pcir(rom: bytearray) -> int:
    """Offset of the PCIR structure, from the pointer at 18h-19h (PCI 2.1)."""
    off = int.from_bytes(rom[0x18:0x1A], "little")
    if rom[off:off + 4] != b"PCIR":
        die("PCIR signature not found at offset %04Xh" % off)
    if off & 3:
        die("PCIR at offset %04Xh is not DWORD aligned" % off)
    return off


if __name__ == "__main__":
    main()
