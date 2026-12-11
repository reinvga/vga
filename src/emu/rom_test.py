#!/usr/bin/env python3
"""Emulator tests for the VBIOS, PCI option ROM (needs python3 and unicorn).

    python3 src/emu/rom_test.py [ROM image, default build/video/rein/86c764.vbi] [--chip 764p] (86c765.vbi with --chip 765) [-k name] [-v] [-j N, tests at once, default the number of cores]
    make vbios-test   (this, with the Trio64 model and then with --chip 765)

The Machine loads the image at C0000 and post() far-calls C000:0003 like a
system BIOS, with AX = 0048h, the card's PCI address, and with CF clear (the
emulator does not use the old PCI BIOS CF convention, and neither must the
ROM). The tests watch what the ROM does on
the way: the INT 10h calls it makes (the emulator's IRET stub stays behind
the vector, so the text is recorded, not shown), what it programs into
PIT channel 2 (ports 43h/42h), the speaker gate at port 61h and the machine
time it spends. Each test prints PASS, FAIL (with the reason) or SKIP (with
what the ROM does not have yet); the exit code is 1 when a test failed.

Tests
  header       55AAh, 32 KB size byte, byte sum 00h, a PCIR structure (class
               030000h VGA, image length = size byte, code type 0, last
               image), and the same 32 KB image in every 32 KB block of the
               file (ROM-4: twice in 64 KB, so a board may map either half)
  post         the init runs code and returns to the caller's far call; before
               its first register write it wakes the chip with the 46E8h
               sequence (10h, 102h = 01h, 08h) and, on this board, no 3C3h write;
               it returns with 3C4h/3CEh/3D4h = 04h/06h/0Fh (CONV-14)
  signon       mode 03h set first (AH=00h, POST-34), then the sign-on message
               on the INT 10h teletype (AH=0Eh): a title, then the chip, its
               memory size and type and the MCLK read from the chip
               line, then "Card vvvv:dddd" with the PCIR vendor:device IDs
  signon_chips the chip line names the 86C764X (CR2F 20h) and 86C764-P (02h) of the
               card runs, "86C764" for any other Trio64 CR2F, the Trio32, and "chip ID"
               with CR2D:CR2E for an unknown chip (issue #109)
  memsize      1 MB and 2 MB EDO, 2 MB and 4 MB fast page cards: POST sets CR36 bits 7-5 to the
               size (110b, 100b, 000b) and the sign-on shows it; on 1 MB the 2 MB pages wrap; SRA
               bit 6 is set only on fast page while 4 MB is tried, and stays 1 only with 4 MB,
               also when SRA = C0h before POST (a warm boot; EDO clears it, POST-17); the same
               size on 1, 2 and 4 MB when a warm boot left CR53 = 10h or 4AE8h bit 5 = 1 (#330)
  post_pci     POST with AX = 0050h, an empty slot: CR59/CR5A left as found; with
               AX = 0048h, the card: CR5A bits 6-0 cleared, bit 7 kept (POST-1, POST-11);
               the PCI command word 0020h or 0001h becomes 0023h or 0003h, written as a
               word (never the status word), 0003h and an empty slot not written (POST-9)
  post_state   POST after a warm boot left the POST-36 registers dirty and the locks open:
               each row of spec A after it (POST-36b to y), the locks (POST-8), CR58 bits
               7, 4, 3 = 0 (POST-13), 4AE8h = 0 (POST-31), MISC bit 3 = 0 during the MCLK
               load (POST-26), no write to CR36 bits 4-0, CR37, CR68, CR6D and above
               (POST-36z, CONV-11), INT 42h = the system BIOS's INT 10h, INT 6Dh = ours (TAB-30)
  wake3c3      a board whose setup register is 3C3h (CR65 = 04h, the chip
               asleep until 3C3h bit 0 = 1; DSP-3364P, issue #58): POST adds
               3C3h = 01h after the 46E8h sequence and reaches the sign-on, and
               AH=12h BL=32h AL=01h, 00h and BL=35h AL=02h, 03h turn the chip
               off and on again (issue #143)
  power_up     POST waits 2 to 5 ms of machine time before its first access to the chip (the 46E8h
               wake-up), with PIT channel 0 in mode 3 and in mode 2 (POST-41)
  vplus        86c765.vbi on the Trio64V+ model (CR2F 40h, 41h, 54h; CR6F bit 0 = 0 and 1, never
               read by POST, #267): 3C3h = 01h after the unlock (POST-46), CR65 bits 4-3 and CR66
               bit 3 cleared, bit 3 before bit 7 (POST-50 d, e), the sign-on names the chip and
               1-cycle EDO (POST-44, POST-47); 86c764.vbi on a Trio64 model: no 3C3h write, CR65
               bit 2 kept
  mclk_pause   POST waits at least 250 us after the MCLK load (SR15 bit 0 back to 0) before its
               next OUT that is not to the PIT, with PIT channel 0 in mode 3 and in mode 2
               (POST-29; project choice, issue #182)
  dclk_pll     a board whose pixel clock PLL does not run after power-on (Machine.dclk_dead, the
               Hercules Terminator 64, issue #182): POST powers the DCLK PLL down for at least 10 ms
               and up again, at least 10 ms before its next access, before the MCLK load, and leaves
               mode 03h with its attribute palette and DAC loaded and a running display
               (post_dclk_pll, project choice)
  engine_warm  a warm boot that finds the graphics engine busy: POST loads the MCLK only once it is
               idle; an engine that never goes idle is reset first, and POST goes on (project choice)
  quiet        POST makes no sound: no 61h write with the speaker data bit set
  hold         POST holds the sign-on about 1.9 s (35 x 65536 PIT clocks on
               channel 2, 1.92 s) before it returns
  image        the image sum is still 00h after POST (the ROM is not written,
               ROM-6)
  once         a second init call (INT 10h ours) runs the whole POST again: the
               MCLK, SRD = 00h, mode 03h, the sign-on (POST-27, POST-34), but
               no second INT 10h hook and no second hold; after a warm reset
               (INT 10h the system BIOS's again) the init runs as a first call
  ipc_area     POST and the INT 10h calls AH=0Fh, 03h, 0Eh, 00h, AX=1A00h,
               4F00h leave the inter-applications area 0040:00F0h-00FFh as
               they found it (BDA-20, issue #86)
  int10_hook   INT 10h hooked into C000h (SKIP while the ROM has no INT 10h
               handler)
  int10_keep   every call of int10_stack's lists keeps the registers that are no output of it,
               the high halves, DS, ES, FS, GS and the BIOS data outside the video fields
               (BDA-20); AH = 1Dh-4Eh and 50h-FFh change nothing at all
  int10_regs   one INT 10h call with an unused AH gives every register (all
               32 bits) and the flags back as given
  int10_segs   FS, GS, DS, ES and bits 31-16 of EAX-EBP come back as given
               from the calls that load FS or GS inside (AH=00h, 10h, 11h,
               13h in a graphics mode, 1Bh, 4Fh), CONV-4 and spec C's
               "General rule" (issue #47: X-VESA keeps its screen in FS)
  int10_mode3  INT 10h AX=0003h returns and AH=0Fh reports mode 03h, 80
               columns (SKIP while the handler carries out no function)
  int10_tty    in mode 03h: AH=02h sets the cursor (BIOS data, CR0Eh/0Fh),
               AH=0Eh writes characters and does CR and LF, a wrap in the
               last cell scrolls the page up with the bottom line's first
               attribute, AH=03h reads the cursor and shape back
  int10_window in mode 03h: AH=01h stores CX and scales 0607h to CR0A/0B =
               0Dh/0Eh, CX=2000h gives 1Eh/00h (cursor off); AH=06h/07h scroll a window up and down (only the
               window changes, blanks in BH's attribute, AL=0 clears it);
               AH=05h sets the page, its start and CR0Ch/0Dh
  int10_pages  in mode 03h, pages other than 0: AH=02h BH=1 with page 0 active
               leaves CR0E/0F alone, AH=03h BH=1 returns page 1's cursor, AH=05h
               moves the hardware cursor to the new page's cursor and keeps video
               memory; with page 1 active AH=0Eh (BH=0 given) writes, moves the
               cursor and scrolls on page 1, AH=06h/07h scroll page 1, page 0
               kept; a mode set clears all 8 cursors, the page and the start
  int10_sizes  text sizes other than 80x25 and windows past the screen: AX=0600h
               DX=184Fh (the common clear screen) in mode 01h, 13h and at 43 and 50
               rows blanks the screen, or rows 0-24, and nothing else; DX=FFFFh
               scrolls the whole screen (the corner taken at the screen's edge), AL
               above the window's height blanks it; AH=0Eh scrolls on the last row
               at 43 and 50 rows; AH=13h wraps at column 39 in mode 01h and scrolls
               below the last row
  int10_chars  in mode 03h: AH=09h writes CX cells from the cursor across
               the row end without moving it, AH=0Ah keeps the attributes,
               AH=08h reads a cell, control codes are written as
               characters, and page 1 is written and read while page 0 shows;
               AH=06h, 07h, 09h, 0Ah, 0Eh and 13h set SR02 = 0Fh back to 03h and
               keep the sequencer index the caller set (CONV-9)
  int10_font   AH=00h loads the same font into plane 2 when a program left
               GR01 (set/reset), GR03 (XOR) and GR08 (bit mask) changed
  int10_modes  AH=00h sets modes 00h-03h and 07h at 400 and 350 lines (0040:0089h
               bits 7, 4): AH=0Fh, columns, CRTC port, 0040:0065h, character
               height, equipment bits 5-4, MISC, and the buffer (B800h or B000h)
               cleared to 0720h; mode 07h at 350 lines is 9x14 (MISC A6h, SR01 bit 0 = 0)
  int10_modeset AH=00h with AL bit 7 in every standard mode: memory kept (planes 0 and 1
               in text), 0087h bit 7 and AH=0Fh AL bit 7 (B00-4, B0F-2); AH=12h BL=31h:
               AR00-0F, AR11 and the DAC kept by a mode set, the defaults back when on
               again; numbers the ROM does not have (08h-0Ch, 14h-3Fh, 54h-5Fh) change
               nothing (B00-23)
  int10_ident  AH=04h returns AH = 00h (no light pen, the rest as given);
               AH=12h BL=10h returns BX = 0003h and CX from 0040:0088h (0009h),
               AH kept; AH=12h BL=36h turns the screen off and on (SR01 bit 5
               only, AL = 12h, the sequencer index kept); AX=1A00h returns
               AL = 1Ah, BX = 0008h; other BL and AL come back as given
  int10_alt    AH=12h BL=30h-34h: AL = 12h; 30h the scan line bits of 0040:0089h
               (and 350 lines at the next mode set: 0040:0085h = 14), 31h
               palette loading (bit 3: the DAC kept by a mode set), 32h 46E8h
               = 00h, 08h (and 3C3h = 00h at off), 33h grey summing (bit 1: DAC entry 1 is 05,05,05
               after a mode set), 34h 0040:0087h bit 0; an undefined AL
               comes back as given
  int10_fonts  in mode 03h, AH=11h: AX=1130h returns the INT 1Fh/43h vectors
               and the ROM fonts (BH=06h is the 8x16 font in plane 2, 04h is
               03h + 1024), CX = height, DL = rows - 1, BH=08h as given;
               AX=1100h puts a user table into the slots of block BL (0, 2,
               5: at 0, 32 KB, 24 KB), the rest of each slot and the text
               kept, then the mode's plane access, SR03, the height and the
               index registers as before; AX=1103h sets SR03; AX=1111h,
               1112h, 1114h load the ROM font and recalculate (0040:0084h,
               0085h, 004Ch, CR09, CR12/CR07, CR0A/0B; CR11 bit 7 kept);
               AX=1110h BH=0 does nothing; AX=1120h-1124h set INT 1Fh/43h,
               0040:0085h and the rows of BL (or DL); undefined AL change
               nothing
  int10_string in mode 03h: AH=13h writes a string with attribute BL (AL=0, the
               cursor unchanged) and with attribute bytes (AL=3, the cursor
               left after it); CR and LF act and are not written, a wrap on
               the last row scrolls, page 1 is written while page 0 shows
  int10_fonttabs INT 1Fh after POST = AX=1130h BH=04h; the 9x14 and 9x16 alternate tables
               (BH=05h, 07h: code, glyph, ..., 00h) loaded by the mode set in 03h, 07h at
               400 lines and 07h at 350, not 03h at 350; INT 43h after 04h-06h, 0Dh-13h
               (B00-16); AH=09h AL=80h in 06h (INT 1Fh) and 13h (INT 43h)
  int10_mode13 AX=0013h (320x200, 256 colours): AH=0Fh, the BIOS data (40x25,
               8x8 cells, page length 2000h, 0065h = 1Eh, 0066h = 3Fh, cursor
               shape 0), MISC 63h, SR04 0Eh (chain 4), video memory cleared,
               INT 43h at the ROM 8x8 font, all 256 DAC entries = Ferraro
               Table 8.14 (read from the cleared extract, not from the ROM);
               grey summing makes entry 20h grey, palette loading off keeps
               the DAC; AH=09h draws in the 8-bit colour BL (no XOR), AH=0Eh
               draws and scrolls on the last row, AH=06h/07h fill with BH and
               scroll, AH=08h reads a character back (00h from a blank cell)
  int10_mode12 AX=0012h (640x480, 16 colours): AH=0Fh, the BIOS data (80x30,
               8x16 cells, page length A000h, 0065h = 1Eh, 0066h = 3Fh, cursor
               shape 0), MISC E3h, the four planes cleared, INT 43h at the ROM
               8x16 font; AH=09h draws the glyph in colour BL (CX cells,
               background 0, the cursor kept), BL bit 7 XORs it away again;
               AH=0Eh draws and moves the cursor, a line feed on the last row
               scrolls the screen up; AH=06h fills a window with colour BH
               (FFh in its planes, 00h in the others, nothing outside), and
               AH=06h/07h scroll it; AH=13h draws a string, which AH=08h reads
               back (00h from a blank cell); SR02, GR03, GR05, GR08 and the
               indexes come back as the caller left them
  int10_palette
               in mode 03h, AH=10h: AL=00h/07h one palette register (also with the attribute
               flip-flop at data), 01h/08h the overscan, 02h/09h all 16 and the overscan (the buffer
               byte after them kept), 03h blink (AR10 bit 3 and 0040:0065h bit 5, the other AR10
               bits kept), 10h/15h one DAC entry, 12h/17h a block of entries (the entry and the
               buffer byte after it kept), 13h/1Ah the colour page, 18h/19h the PEL mask, 1Bh the
               weighted grey (30 R + 59 G + 11 B, within 1) and 10h with grey summing on; the
               dynamic save area gets AR00-0Fh and AR11; after every call SI, DI, BP and ES are as
               given and the attribute index has PAS = 1; an undefined AL changes nothing
  int10_attr_flip
               a mode set turns the video on (AR index bit 5) with the flip-flop at "index",
               whatever moved it after AR00-14 were loaded: AR index 20h and AR14 = 00h afterwards
               (B00-8, B00-9; issue #148)
  int10_cr45   a mode set turns the hardware cursor off (CR45 = 00h, as POST leaves it) whatever a
               driver left there (project choice, issue #149)
  int10_cr53   a mode set turns memory-mapped I/O off (CR53 = 00h, as POST leaves it) whatever a
               driver left there, so the font load reaches plane 2 (Windows 98's S3 driver leaves
               CR53 = 10h; project choice, issue #153)
  int10_sra    a mode set at the default 54.89 MHz MCLK leaves SRA bit 7 (2-MCLK CPU writes) 1 in every
               standard mode and in twelve VESA modes, also when a driver cleared it (issue #186)
  int10_cr31   every standard mode set leaves CR31 bit 2 = 1 (the 16-bit VGA memory path) and bit 3
               = 0, also right after 101h; 102h and 104h CR31 = 05h; the packed and direct colour
               VESA modes CR31 = 0Dh, bit 2 with the enhanced mapping, after mode 03h (issue #186)
  vbe_fifo_m   4F02h sets the display FIFO M of FIFO_M for the installed memory (issue #156), and a
               VGA mode set after it M = 31 again (MODE-148); on the Trio64V+ model (86c765.vbi)
               FIFO_M_VPLUS, the M in MCLKs with CR54 bit 2 (issue #293), with CR6F bit 0 = 0 and 1,
               and no mode set reads CR6F (#267)
  int10_stack  no INT 10h call uses more than STACK_LIMIT (208) bytes of the caller's stack: every
               standard and VESA mode set, in each mode the teletype, string and AH=06h/07h scrolls
               from the bottom right corner, the cell, pixel, cursor and page calls, and the font,
               palette, state (1Ch, 4F04h) and VBE calls in mode 03h; the stack below 0000:7000 is
               filled with a pattern before each call and read after it; the limit is a ratchet,
               the deepest use rounded up to 16 (owner's decision, 5 December 2026)
"""
from __future__ import annotations
from typing import Any, Callable

import argparse
import concurrent.futures
import copy
import functools
import os
import re
import struct
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from unicorn.x86_const import (UC_X86_REG_AX, UC_X86_REG_BX, UC_X86_REG_CS,   # noqa: E402
                               UC_X86_REG_SS, UC_X86_REG_SP, UC_X86_REG_EFLAGS,
                               UC_X86_REG_IP, UC_X86_REG_EAX, UC_X86_REG_EBX,
                               UC_X86_REG_ECX, UC_X86_REG_EDX, UC_X86_REG_ESI,
                               UC_X86_REG_EDI, UC_X86_REG_EBP, UC_X86_REG_DS,
                               UC_X86_REG_FS, UC_X86_REG_GS,
                               UC_X86_REG_ES)
from vgaemu import Machine, CHIP_CODES, CHIP_CR2F, CHIPS, chip_ids    # noqa: E402

IMAGE = 32 * 1024
CALL = 0x7D00                                    # where the extra far calls are placed


class Skip(Exception):
    """The ROM does not have the functionality the test needs yet."""


def check(cond: object, msg: str) -> None:
    if not cond:
        raise AssertionError(msg)


class Recorder(Machine):
    """Machine that records port 42h/43h/61h writes and INT 10h calls. The
    unicorn hooks hold the bound methods from __init__, so recording has to
    happen in overrides, not by swapping attributes after the fact."""

    def __init__(self, rom: bytes) -> None:
        self.p43: list[int] = []
        self.p42: list[int] = []
        self.p61: list[int] = []
        self.raw: list[tuple[int, int]] = []
        self.p46e8: list[int] = []               # Video Subsystem Enable writes (AH=12h BL=32h)
        self.p3c3: list[int] = []                # 3C3h writes (vga_enable, AH=12h BL=32h; issue #58)
        self.wake: list[tuple[int, int]] = []    # 46E8h, 102h, 3C3h writes before the chip is used
        self.used = False                        # a sequencer or CRTC data write was seen
        self.t_wake: int | None = None           # the machine time of the first 46E8h write
        self.i10: list[int] = []                 # AH of every INT 10h call
        self.tty = bytearray()                   # AL of every AH=0Eh call
        self.tlog: list[tuple[int, int, int, int]] | None = None   # (time, port, size, value) of OUTs
        super().__init__(rom)

    def _out(self, uc: Any, port: int, size: int, val: int, ud: Any) -> None:
        if port == 0x43:
            self.p43.append(val)
        elif port == 0x42:
            self.p42.append(val)
        elif port == 0x61:
            self.p61.append(val)
        elif port == 0x46E8:
            self.p46e8.append(val)
            if self.t_wake is None:
                self.t_wake = self.t
        elif port == 0x3C3:
            self.p3c3.append(val)
        if port in (0x3C5, 0x3D5, 0x3B5) or (port in (0x3C4, 0x3D4, 0x3B4) and size == 2):
            self.used = True                     # a data write, also as the high byte of an index word
        elif port in (0x46E8, 0x102, 0x3C3) and not self.used:
            self.wake.append((port, val))
        if port in (0x42, 0x43):
            self.raw.append((port, val))
        if self.tlog is not None:
            self.tlog.append((self.t, port, size, val))
        return Machine._out(self, uc, port, size, val, ud)

    def _intr(self, uc: Any, n: int, ud: Any) -> None:
        if n == 0x10:
            ax = uc.reg_read(UC_X86_REG_AX)
            self.i10.append(ax >> 8)
            if ax >> 8 == 0x0E:
                self.tty.append(ax & 0xFF)
        return Machine._intr(self, uc, n, ud)

    def far_call(self, code: bytes, limit: int = 50_000_000) -> None:
        """Run code (ending in HLT) at 0000:7D00 on a fresh stack."""
        self.mu.mem_write(CALL, code)
        # unicorn keeps the code it translated at CALL for an earlier call: drop it, or a second
        # far call runs (part of) the first one's code
        self.mu.ctl_remove_cache(CALL, CALL + 0x100)
        for reg, v in ((UC_X86_REG_CS, 0), (UC_X86_REG_SS, 0), (UC_X86_REG_SP, 0x7000),
                       (UC_X86_REG_EFLAGS, 0x202)):
            self.mu.reg_write(reg, v)
        self.mu.emu_start(CALL, CALL + len(code) - 1, count=limit)
        ip = self.mu.reg_read(UC_X86_REG_IP)
        check(self.mu.reg_read(UC_X86_REG_CS) == 0 and ip == CALL + len(code) - 1,
              'the call did not return (stopped at %04X:%04X)'
              % (self.mu.reg_read(UC_X86_REG_CS), ip))


# what Recorder records (the port writes and INT 10h calls of POST), kept with a POST snapshot
RECORDED = ('p43', 'p42', 'p61', 'raw', 'p46e8', 'p3c3', 'wake', 'used', 'i10', 'tty')


class Ctx:
    """The ROM file, and one machine that has run POST (shared by the tests that only look).
    cache: POST snapshots by model and ROM (tests.py passes its own): a Recorder starts from one,
    with what POST recorded, instead of running POST again."""

    def __init__(self, data: bytes, cache: dict[tuple[Any, ...], dict[str, Any]] | None = None) -> None:
        self.data = data
        self.rom = data[:IMAGE]                  # the image the BIOS copies
        self._m: Recorder | None = None
        self._vec: tuple[int, int] | None = None
        self.notes: list[str] = []
        self.cache = cache

    def posted(self) -> tuple[Recorder, tuple[int, int]]:
        if self._m is None:
            self._m = Recorder(self.rom)
            key = (Machine.chip, chip_ids(), Machine.vram, Machine.fast_page, self.rom)
            snap = None if self.cache is None else self.cache.get(key)
            if snap is None:
                self._vec = self._m.post()
                if self.cache is not None:
                    self.cache[key] = {'post': self._m.post_snapshot(),
                                       'rec': copy.deepcopy({k: getattr(self._m, k) for k in RECORDED})}
            else:
                self._vec = self._m.load_post_snapshot(snap['post'])
                for k, v in copy.deepcopy(snap['rec']).items():
                    setattr(self._m, k, v)
        assert self._vec is not None
        return self._m, self._vec

    def note(self, msg: str) -> None:
        self.notes.append(msg)

    def hooked(self) -> tuple[Recorder, tuple[int, int]]:
        m, vec = self.posted()
        if vec[0] != 0xC000:
            raise Skip('the ROM has no INT 10h handler yet (vector %04X:%04X)' % vec)
        return m, vec


def pcir(rom: bytes) -> int:
    return struct.unpack_from('<H', rom, 0x18)[0]


def t_header(c: Ctx) -> None:
    """55AAh, 32 KB size byte, byte sum 00h, a PCIR structure (class 030000h VGA, image length =
    size byte, code type 0, last image), and the same image in every 32 KB block of the file (ROM-4)."""
    rom = c.rom
    check(rom[:2] == b'\x55\xAA', 'no 55AAh signature')
    check(rom[2] * 512 == IMAGE, 'size byte %02Xh, expected 40h (32 KB)' % rom[2])
    check(sum(rom) & 0xFF == 0, 'byte sum is %02Xh, not 00h' % (sum(rom) & 0xFF))
    p = pcir(rom)
    check(p % 4 == 0 and p + 0x18 <= IMAGE and rom[p:p + 4] == b'PCIR',
          'no DWORD-aligned PCIR structure at %04Xh' % p)
    check(struct.unpack_from('<H', rom, p + 0x0A)[0] == 0x18, 'PCIR length is not 18h')
    check(rom[p + 0x0D:p + 0x10] == b'\x00\x00\x03',
          'PCIR class code bytes %s, not 00 00 03 (VGA, 030000h, ROM-2)' % rom[p + 0x0D:p + 0x10].hex(' '))
    check(struct.unpack_from('<H', rom, p + 0x10)[0] == rom[2],
          'PCIR image length %04Xh, the size byte says %02Xh'
          % (struct.unpack_from('<H', rom, p + 0x10)[0], rom[2]))
    check(rom[p + 0x14] == 0, 'PCIR code type %02Xh, not 00h (x86)' % rom[p + 0x14])
    check(rom[p + 0x15] & 0x80, 'PCIR indicator %02Xh: not the last image' % rom[p + 0x15])
    blocks = [c.data[o:o + IMAGE] for o in range(0, len(c.data), IMAGE)]
    check(len(c.data) % IMAGE == 0 and all(b == rom for b in blocks),
          'the %d KB file does not hold the image in every 32 KB block (ROM-4): blocks %s differ'
          % (len(c.data) // 1024, [i for i, b in enumerate(blocks) if b != rom]))
    c.note('%d KB file, PCIR at %04Xh, IDs %04X:%04X'
           % (len(c.data) // 1024, p, *struct.unpack_from('<HH', rom, p + 4)))


def t_post(c: Ctx) -> None:
    """The init runs code and returns to the caller's far call; before its first register write it
    wakes the chip with the 46E8h sequence (10h, 102h = 01h, 08h) and, on this board, no 3C3h
    write; it returns with the index registers on SR04, GR06 and CR0F (CONV-14)."""
    m, vec = c.posted()                          # raises when the far call is not returned to
    check(m.t > 0, 'the virtual clock did not move: no code ran')
    # the wake-up before any register write (POST-2): the data book's 46E8h sequence; this
    # board wakes through 46E8h, so no 3C3h write (vga_enable, issue #58)
    want = [(0x46E8, 0x10), (0x102, 0x01), (0x46E8, 0x08)]
    check(m.wake == want, 'wake-up writes %s, expected %s'
          % (' '.join('%Xh=%02Xh' % w for w in m.wake), ' '.join('%Xh=%02Xh' % w for w in want)))
    # the index registers on standard registers, not on the lock keys (CONV-14; the dirty side's
    # finding of 28 November 2026, issue #189)
    got = (m.r['si'], m.r['gi'], m.r['ci'])
    check(got == (0x04, 0x06, 0x0F), 'after POST 3C4h/3CEh/3D4h = %02Xh/%02Xh/%02Xh, expected 04h/06h/0Fh'
          % got)
    c.note('returned after %.1f s of machine time, INT 10h vector %04X:%04X'
           % (m.t / 1193182, *vec))


def t_signon(c: Ctx) -> None:
    """Mode 03h set first (AH=00h, POST-34), then the sign-on message on the INT 10h teletype
    (AH=0Eh): a title, then the chip, its memory size and type and the MCLK read from the chip
    line, then "Card vvvv:dddd" with the PCIR vendor:device IDs."""
    m, _ = c.posted()
    # POST sets mode 03h first (POST-34), then prints on the teletype
    check(m.i10[:1] == [0x00] and set(m.i10[1:]) == {0x0E},
          'expected one AH=00h (the mode set), then teletype calls only: AH %s'
          % ' '.join('%02Xh' % a for a in m.i10[:4]))
    text = m.tty.decode('ascii', 'replace')
    lines = text.split('\r\n')
    check(len(lines) == 3 and lines[2] == '', 'expected two CR LF lines, got %r' % text)
    title, chip = lines[0], lines[1]
    # build.py VERSION_FIELD: the version is padded with spaces to 24 characters, so the banner's
    # length (and POST's count of INT 10h calls) does not depend on the version or the SHA
    check(re.match(r'reinVGA-\d+\.\d+\.\d+(-[0-9a-f]{8}\+?)? *$', title) is not None,
          'title line %r, expected reinVGA-<a.b.c>-<8-digit git SHA>[+]' % title)
    check(len(title) == len('reinVGA-') + 24,
          'title line %r is %d characters, expected %d (padded with spaces)'
          % (title, len(title), len('reinVGA-') + 24))
    # the chip, its memory and its clock, read from the chip (POST-39); the model is a Trio64
    # (CR2E = 11h; CR2F 02h for --chip 764p, 20h for 764x, 00h for 764: signon_name) strapped for
    # PCI, sized 1, 2 or 4 MB (--vram), with the MCLK POST loaded into SR10/SR11: a build input of
    # 50 to 70 MHz but not 55 to 57 (build.py --mclk, POST-22, POST-23; the default 54.89 MHz), shown to 0.1 MHz (PLL-1)
    name = signon_name(chip_ids())
    want = re.compile(r'S3 %s rev ([0-9A-F]{2}), [124]MB( EDO| FPM| 1-cycle EDO)? (\d+\.\d)MHz$'
                      % re.escape(name))
    mm = want.match(chip)
    check(mm is not None, 'chip line %r, expected S3 %s rev nn, <size> <type> <MHz>' % (chip, name))
    assert mm is not None                    # check raised otherwise
    sr10, sr11 = m.r['seq'][0x10], m.r['seq'][0x11]
    n, r, mv = sr10 & 0x1F, (sr10 >> 5) & 3, sr11 & 0x7F
    mhz = 14.31818 * (mv + 2) / ((n + 2) << r)
    tenths = (14318180 * (mv + 2) // ((n + 2) << r) + 50000) // 100000    # as the ROM rounds
    check(n >= 1 and 135 <= 14.31818 * (mv + 2) / (n + 2) <= 270 and 49.95 <= mhz <= 70.0,
          'SR10/SR11 = %02Xh/%02Xh: %.2f MHz, expected a PLL setting of 50 to 70 MHz, VCO 135-270 MHz'
          % (sr10, sr11, mhz))
    check(mm.group(3) == '%d.%d' % divmod(tenths, 10), 'MCLK %s MHz, expected %d.%d (SR10/SR11 ='
          ' %02Xh/%02Xh)' % ((mm.group(3),) + divmod(tenths, 10) + (sr10, sr11)))
    check(mm.group(1) == '%02X' % chip_ids()[2], 'revision %s, but CR2F is %02Xh'
          % (mm.group(1), chip_ids()[2]))
    c.note('%r / %r' % (title, chip))


def signon_name(ids: tuple[int, int, int, int]) -> str:
    """The chip the sign-on names from CR2D, CR2E, CR2F and CR30 (signon_chip, post/signon.inc):
    CR30 bits 7-4 = Eh and CR2E 10h the Trio32, 11h the Trio64 (T64-ID-1), with the part from
    CR2F as the card runs read it (20h 86C764X, 02h 86C764-P; issue #109), and the Trio64V+ for any
    CR2F with bit 6 set (POST-44); else "chip ID" and CR2D:CR2E."""
    cr2d, cr2e, cr2f, cr30 = ids
    if cr30 & 0xF0 == 0xE0 and cr2e == 0x10:
        return 'Trio32 86C732'
    if cr30 & 0xF0 == 0xE0 and cr2e == 0x11 and cr2f & 0x40:
        return 'Trio64V+ 86C765'
    if cr30 & 0xF0 == 0xE0 and cr2e == 0x11:
        return 'Trio64 86C764' + {0x20: 'X', 0x02: '-P'}.get(cr2f, '')
    return 'chip ID %02X%02X' % (cr2d, cr2e)


def t_signon_chips(c: Ctx) -> None:
    """The chip line names the 86C764X (CR2F 20h) and 86C764-P (02h) of the card runs, "86C764" for
    any other Trio64 CR2F, the Trio64V+ for CR2F 40h, 41h and 54h (bit 6 set, POST-44), the Trio32,
    and "chip ID" with CR2D:CR2E for an unknown chip (issue #109)."""
    # the chip line for each ID the sign-on tells apart (signon_chip; issue #109): the 86C764X
    # (CR2F 20h) and 86C764-P (02h) of the card runs, a Trio64 with another CR2F (00h), the
    # Trio64V+ by CR2F bit 6 (40h the data book's, 41h and 54h our two boards', POST-44), the
    # Trio32, an unknown CR2E and a CR30 without an ID
    chip = CHIPS[Machine.chip]
    ids, old_cr2f = chip['ids'], Machine.cr2f
    cases = ((0x88, 0x11, 0x20, 0xE1), (0x88, 0x11, 0x02, 0xE1), (0x88, 0x11, 0x00, 0xE1),
             (0x88, 0x11, 0x40, 0xE1), (0x88, 0x11, 0x41, 0xE1), (0x88, 0x11, 0x54, 0xE1),
             (0x88, 0x10, 0x00, 0xE1), (0x88, 0x12, 0x00, 0xE1), (0x88, 0x11, 0x20, 0x00))
    try:
        for case in cases:
            chip['ids'], Machine.cr2f = case, case[2]
            m = Recorder(c.rom)
            m.post()
            lines = m.tty.decode('ascii', 'replace').split('\r\n')
            want = 'S3 %s rev %02X, ' % (signon_name(case), case[2])
            check(len(lines) == 3 and lines[1].startswith(want),
                  'CR2D-CR30 %s: chip line %r, expected %r...' % (' '.join('%02X' % v for v in case),
                                                                   lines[1:2], want))
    finally:
        chip['ids'], Machine.cr2f = ids, old_cr2f
    c.note('%d chip IDs named' % len(cases))


def _memsize_post(c: Ctx, mb: int, fpm: bool, warm: Callable[[Recorder], None]) -> Recorder:
    """POST on a card of mb MB, fast page or EDO, on a machine of its own; warm(m) sets up what a warm
    boot left in the chip before it."""
    saved = Machine.vram, Machine.fast_page
    Machine.vram, Machine.fast_page = mb, fpm
    try:
        m = Recorder(c.rom)
        warm(m)
        m.post()
    finally:
        Machine.vram, Machine.fast_page = saved
    return m


def _warm_sra(m: Recorder) -> None:
    """SRA = C0h, as a warm boot after a 4 MB setting may leave it; every SR/CR write logged."""
    m.wlog = []                                  # every SR/CR write with its old value
    m.r['seq'][0x0A] = 0xC0


def _warm_cr53(m: Recorder) -> None:
    """CR53 = 10h, memory-mapped I/O on, as the Windows 98 S3 driver leaves it (issue #153)."""
    m.r['crtc'][0x53] = 0x10


def _warm_4ae8(m: Recorder) -> None:
    """4AE8h bit 5 = 1, memory-mapped I/O on through the register ORed with CR53 bit 4."""
    m.advfunc = 0x20


def t_memsize(c: Ctx) -> None:
    """1 MB and 2 MB EDO, 2 MB and 4 MB fast page cards: POST sets CR36 bits 7-5 to the size (110b,
    100b, 000b) and the sign-on shows it; on 1 MB the 2 MB pages wrap; SRA bit 6 is set only on
    fast page while 4 MB is tried, and stays 1 only with 4 MB, also when a warm boot left SRA = C0h.
    On the Trio64V+ (--chip 765, always 1-cycle EDO in the model) 4 MB is tried with EDO too
    (POST-48), and the sign-on names the type "1-cycle EDO" (POST-47). A warm boot that left
    memory-mapped I/O on (CR53 bit 4 or 4AE8h bit 5) gives the same size on 1, 2 and 4 MB: POST
    turns it off before the memory test (POST-40, issue #330)."""
    # (MB, fast page, CR36 bits 7-5): the 4 MB candidate is tried on fast page memory only, with SRA
    # bit 6 = 1, which stays 1 exactly when 4 MB holds (POST-15, POST-17); a 2 MB fast page board
    # tries it, fails and goes on to 2 MB with SRA bit 6 = 0 again; EDO never sets it, and clears it
    # when a warm boot left it set (SRA = C0h before POST: the dirty side's finding of 28 November
    # 2026, issue #189). The Trio64V+ tries 4 MB with EDO as well (POST-48, VP-MEM-4)
    vplus = Machine.chip == 'vplus'                 # the S3 86C765 (Trio64V+); 'trio64' is the 86C764
    for mb, fpm, code in ((1, False, 0x6), (2, False, 0x4), (2, True, 0x4), (4, True, 0x0)):
        m = _memsize_post(c, mb, fpm, _warm_sra)
        card = '%d MB %s card' % (mb, 'fast page' if fpm else 'EDO')
        got = m.r['crtc'].get(0x36, 0) >> 5
        check(got == code, '%s: CR36 bits 7-5 = %d, expected %d' % (card, got, code))
        check(b', %dMB ' % mb in m.tty, '%s: sign-on %r' % (card, bytes(m.tty)))
        bit6 = m.r['seq'].get(0x0A, 0) & 0x40
        check(bool(bit6) == (mb == 4), '%s: SRA bit 6 = %d after POST' % (card, bool(bit6)))
        set6 = any(w[0] == 'SR' and w[1] == 0x0A and w[2] & 0x40 for w in m.wlog or [])
        check(set6 == (fpm or vplus), '%s: SRA bit 6 %s during POST' % (card, 'set' if set6 else 'never set'))
        if vplus:
            check(b'MB 1-cycle EDO ' in m.tty, '%s: sign-on %r, expected 1-cycle EDO (POST-47)' % (card, bytes(m.tty)))
    # memory-mapped I/O left on: A0000h-A7FFFh is the engine's (T32/64 13.3.1), so a memory test
    # through it finds no size and keeps the 1 MB code (A-5b); the model's CR36 bits 7-5 read back
    # as written, so a wrong code shows in the sign-on as on a card
    for warm, what in ((_warm_cr53, 'CR53 = 10h'), (_warm_4ae8, '4AE8h bit 5 = 1')):
        for mb, fpm, code in ((1, False, 0x6), (2, False, 0x4), (4, True, 0x0)):
            m = _memsize_post(c, mb, fpm, warm)
            got = m.r['crtc'].get(0x36, 0) >> 5
            check(got == code and b', %dMB ' % mb in m.tty, '%d MB card, %s before POST: CR36 bits 7-5 = %d, '
                  'expected %d; sign-on %r (issue #330)' % (mb, what, got, code, bytes(m.tty)))


def t_post_pci(c: Ctx) -> None:
    """POST with AX = 0050h, an empty slot (configuration reads FFFFFFFFh): CR59 and CR5A are left as
    found (the PCI base is unknown), CR5A = 55h stays; with AX = 0048h, the card, CR5A bits 6-0 are
    cleared and bit 7 kept (POST-1, POST-11). The PCI command word 0020h or 0001h becomes 0023h or
    0003h with one write of the command word alone, 0003h is not written, and at AX = 0050h nothing
    is (POST-9). POST-1 names 5333h:8811h alone, so a chip model with
    another device ID (the Trio64V2's 8901h) counts as not ours at 0048h too."""
    ours = CHIPS[Machine.chip]['dev'] == 0x8811
    for ax, pre, want in ((0x0050, 0x55, 0x55), (0x0048, 0x55, 0x00), (0x0048, 0xD5, 0x80)):
        want = want if ours or ax != 0x0048 else pre
        m = Recorder(c.rom)
        m.r['crtc'].update({0x59: 0xE0, 0x5A: pre})
        m.post(ax=ax)
        cr59, cr5a = m.r['crtc'].get(0x59, 0), m.r['crtc'].get(0x5A, 0)
        check((cr59, cr5a) == (0xE0, want), 'POST with AX = %04Xh and CR5A = %02Xh: CR59/CR5A %02Xh/%02Xh, '
              'expected E0h/%02Xh (POST-1, POST-11)' % (ax, pre, cr59, cr5a, want))
    # the command register (POST-9): a system BIOS that left I/O or memory decoding off; POST sets
    # bits 0 and 1, keeps the others (bit 5, DAC snooping, here) and writes the command word alone,
    # never the status word above it (write 1 to clear); with both on already, or at AX = 0050h, no
    # configuration write at all
    saved = Machine.pci_cmd
    try:
        for ax, pre, want in ((0x0048, 0x0020, 0x0023), (0x0048, 0x0001, 0x0003), (0x0048, 0x0003, 0x0003),
                              (0x0050, 0x0000, 0x0000)):
            want = want if ours or ax != 0x0048 else pre
            Machine.pci_cmd = pre
            m = Recorder(c.rom)
            m.post(ax=ax)
            got, writes = m.r['pci_cmd'], m.r['pci_w']
            check(got == want, 'POST with AX = %04Xh and the command word %04Xh: %04Xh after, expected %04Xh (POST-9)'
                  % (ax, pre, got, want))
            check(all(reg == 0x04 and off + size <= 2 for reg, off, size, _ in writes),
                  'POST with the command word %04Xh wrote configuration space %s: only the command word may '
                  'be written (POST-9; the status bits are write 1 to clear)'
                  % (pre, ', '.join('%02Xh+%d (%d bytes) = %Xh' % w for w in writes)))
            check(bool(writes) == (want != pre), 'POST with AX = %04Xh and the command word %04Xh: %d writes, '
                  'expected %s' % (ax, pre, len(writes), 'one' if want != pre else 'none'))
    finally:
        Machine.pci_cmd = saved


# a warm boot's S3 registers (POST-36): every row of spec A at a value a driver or a program may
# leave, and the locks open. Bits the rows leave to the chip or to open questions are left alone:
# CR65 bit 2 (the setup port, spec A open question 3), SRA bit 7 (question 5). The old bank fields
# (CR35 bits 3-0, CR51 bits 3-2) are 0 here: a high bank there makes POST find too little memory
# (issue #355), which tests.py memsize_bank checks
DIRTY_SR = {0x08: 0x06, 0x09: 0x80, 0x0A: 0x3F, 0x0B: 0x13, 0x0D: 0xF1, 0x14: 0x60, 0x15: 0xD1, 0x18: 0xBF}
DIRTY_CR = {0x31: 0x7A, 0x32: 0x10, 0x33: 0x5A, 0x34: 0x17, 0x35: 0x30, 0x38: 0x48, 0x39: 0xA5, 0x3A: 0xB8,
            0x40: 0xD1, 0x42: 0x20, 0x43: 0x84, 0x45: 0x11, 0x50: 0xC1, 0x51: 0x33, 0x53: 0x19, 0x55: 0x94,
            0x56: 0x1F, 0x57: 0xFF, 0x58: 0x9B, 0x63: 0xFF, 0x65: 0x18, 0x66: 0xC8, 0x67: 0x50, 0x69: 0x0F,
            0x6A: 0x3F}
# after POST: (register, index, mask, value, rule); a register reads value in the bits of mask
POST_STATE = [('SR', 0x08, 0xFF, 0x00, 'POST-8'), ('CR', 0x38, 0xFF, 0x00, 'POST-8'), ('CR', 0x39, 0xFF, 0x00, 'POST-8'),
              ('SR', 0x09, 0xFF, 0x00, 'POST-36b'), ('SR', 0x0A, 0x3F, 0x00, 'POST-36c, POST-20'),
              ('SR', 0x0B, 0xFF, 0x00, 'POST-36d'), ('SR', 0x0D, 0xFF, 0x00, 'POST-36e'),
              ('SR', 0x14, 0xFF, 0x00, 'POST-36g, POST-28'), ('SR', 0x15, 0xFF, 0x02, 'POST-36g, POST-25'),
              ('SR', 0x18, 0xBF, 0x00, 'POST-36h'), ('CR', 0x31, 0x7A, 0x00, 'POST-36i'),
              ('CR', 0x32, 0x10, 0x00, 'POST-36j'), ('CR', 0x33, 0xFF, 0x00, 'POST-36k'),
              ('CR', 0x35, 0xFF, 0x00, 'POST-36k'), ('CR', 0x34, 0x17, 0x00, 'POST-36l'),
              ('CR', 0x3A, 0xB8, 0x00, 'POST-36m'), ('CR', 0x40, 0xFF, 0x30, 'POST-36n, POST-8'),
              ('CR', 0x42, 0x20, 0x00, 'POST-36o'), ('CR', 0x43, 0xFF, 0x00, 'POST-36o'),
              ('CR', 0x45, 0xFF, 0x00, 'POST-36p'), ('CR', 0x50, 0xFF, 0x00, 'POST-36q'),
              ('CR', 0x51, 0xFF, 0x00, 'POST-36q'), ('CR', 0x53, 0xFF, 0x00, 'POST-36r, POST-50a'),
              ('CR', 0x55, 0xFF, 0x00, 'POST-36t'), ('CR', 0x56, 0xFF, 0x00, 'POST-36u'),
              ('CR', 0x57, 0xFF, 0x00, 'POST-36u'), ('CR', 0x63, 0xFF, 0x00, 'POST-36u'),
              ('CR', 0x58, 0x98, 0x00, 'POST-13, POST-36v'), ('CR', 0x65, 0x18, 0x00, 'POST-36x, POST-50d'),
              ('CR', 0x66, 0xC8, 0x00, 'POST-36x, POST-50e'), ('CR', 0x67, 0xF0, 0x00, 'POST-36s'),
              ('CR', 0x69, 0xFF, 0x00, 'POST-36y'), ('CR', 0x6A, 0xFF, 0x00, 'POST-36y')]


def t_post_state(c: Ctx) -> None:
    """POST after a warm boot that left every S3 register of spec A's POST-36 rows dirty, the locks
    open (SR08 = 06h, CR38 = 48h, CR39 = A5h, CR40 bit 0 = 1), CR58 bits 7, 4, 3 set, 4AE8h = 0031h
    and MISC with clock select 11b: after POST each row holds its value (POST-36b to y), the chip is
    locked (POST-8), CR58 bits 7, 4, 3 = 0 (POST-13), 4AE8h = 0000h (POST-31); MISC bit 3 = 0 at
    every SR10, SR11 and SR15 write of the MCLK load (POST-26); CR36 bits 4-0 written only as read,
    and no write to CR37, CR68 or CR6D and above (POST-36z, CONV-11); INT 42h = the system BIOS's
    INT 10h handler before POST and INT 6Dh = the INT 10h entry (TAB-30)."""
    m = Recorder(c.rom)
    m.r['seq'].update(DIRTY_SR)
    m.r['crtc'].update(DIRTY_CR)
    m.r['misc'] = 0x6F
    m.advfunc = 0x0031
    bios10 = struct.pack('<HH', 0xF065, 0xF000)  # the system BIOS's video entry (Machine: an IRET there)
    m.mu.mem_write(0x40, bios10)
    m.wlog, m.tlog = [], []
    m.post()
    bad = []
    for reg, i, mask, want, rule in POST_STATE:
        got = (m.r['seq'] if reg == 'SR' else m.r['crtc']).get(i, 0)
        if got & mask != want:
            bad.append('%s%02X = %02Xh (bits %02Xh should be %02Xh, %s)' % (reg, i, got, mask, want, rule))
    sra6 = 0x40 if Machine.vram == 4 else 0      # SRA bit 6 = 1 only with 4 MB (POST-17)
    if m.r['seq'].get(0x0A, 0) & 0x40 != sra6:
        bad.append('SRA bit 6 = %d with %d MB (POST-17)' % (not sra6, Machine.vram))
    if m.advfunc:
        bad.append('4AE8h = %04Xh (POST-31)' % m.advfunc)
    check(not bad, 'after POST from dirty registers: ' + '; '.join(bad))
    # the MCLK load with a fixed VGA pixel clock selected (POST-26)
    misc, idx, late = 0x6F, 0, []
    for t, port, size, val in m.tlog:
        if port == 0x3C2:
            misc = val & 0xFF
        elif port == 0x3C4:
            idx = val & 0xFF
        if (port == 0x3C4 and size == 2 or port == 0x3C5) and idx in (0x10, 0x11, 0x15) and misc & 0x08:
            late.append('SR%02X with MISC %02Xh' % (idx, misc))
    check(not late, 'the MCLK load with MISC bit 3 = 1, the programmable pixel clock (POST-26): ' + ', '.join(late))
    ci = m.r['ci']
    m.r['ci'] = 0x36
    strap = m._in(m.mu, 0x3D5, 1, None) & 0x1F   # CR36 bits 4-0, the board's strapping
    m.r['ci'] = ci
    wrong = sorted({'CR%02X' % w[1] for w in m.wlog if w[0] == 'CR' and (w[1] in (0x37, 0x68) or w[1] >= 0x6D
                    or w[1] == 0x36 and w[2] & 0x1F != strap)})
    check(not wrong, 'POST wrote %s (POST-36z, POST-14, POST-18, CONV-11)' % ', '.join(wrong))
    v42, v6d, v10 = m.mem(0x42 * 4, 4), m.mem(0x6D * 4, 4), m.mem(0x10 * 4, 4)
    check(v42 == bios10, 'INT 42h = %04X:%04X, expected the system BIOS\'s INT 10h F000:F065 (TAB-30)'
          % struct.unpack('<HH', v42)[::-1])
    check(v6d == v10 and v10[2:] == b'\x00\xC0', 'INT 6Dh = %04X:%04X, INT 10h = %04X:%04X: expected both '
          'the ROM\'s entry (TAB-30)' % (*struct.unpack('<HH', v6d)[::-1], *struct.unpack('<HH', v10)[::-1]))


def t_wake3c3(c: Ctx) -> None:
    """A board whose setup register is 3C3h (CR65 = 04h, the chip asleep until 3C3h bit 0 = 1;
    DSP-3364P, issue #58): POST adds 3C3h = 01h after the 46E8h sequence and reaches the sign-on,
    and AH=12h BL=32h AL=01h, 00h and BL=35h AL=02h, 03h turn the chip off and on again (issue
    #143)."""
    # a board whose setup register is 3C3h (CR65 bit 2 = 1 at reset, the DSP-3364P): the chip
    # ignores 46E8h and answers nothing until 3C3h bit 0 = 1 (issue #58). POST must wake it,
    # and AH=12h BL=32h must turn it off and on again.
    saved = Machine.setup_3c3
    Machine.setup_3c3 = True
    try:
        m = Recorder(c.rom)
        vec = m.post()
    finally:
        Machine.setup_3c3 = saved
    want = [(0x46E8, 0x10), (0x102, 0x01), (0x46E8, 0x08), (0x3C3, 0x01)]
    check(m.wake == want, 'wake-up writes %s, expected %s'
          % (' '.join('%Xh=%02Xh' % w for w in m.wake), ' '.join('%Xh=%02Xh' % w for w in want)))
    check(not m.r['asleep'], 'the chip is still asleep after POST')
    check(b'reinVGA-' in m.tty and m.r['crtc'].get(0x36, 0) >> 5 in (0, 4, 6),
          'POST did not reach the sign-on: %r' % bytes(m.tty))
    if vec[0] != 0xC000:
        raise Skip('the ROM has no INT 10h handler yet')

    def alt(al: int) -> int:
        m.far_call(bytes([0xB3, 0x32, 0xB8, al, 0x12, 0xCD, 0x10, 0xF4]))
        return m.mu.reg_read(UC_X86_REG_AX) & 0xFF

    check(alt(1) == 0x12 and m.r['asleep'], 'BL=32h AL=01h: the chip is still on')
    check(alt(0) == 0x12 and not m.r['asleep'], 'BL=32h AL=00h: the chip did not wake')

    def switch(al: int) -> int:                         # AH=12h BL=35h, the state buffer at 3000:0000
        m.far_call(bytes([0xB8, 0x00, 0x30, 0x8E, 0xC0, 0x31, 0xD2, 0xB3, 0x35, 0xB8, al, 0x12, 0xCD, 0x10, 0xF4]))
        return m.mu.reg_read(UC_X86_REG_AX) & 0xFF

    # BL=35h turns the decoders off and on with BL=32h's code, so through 3C3h as well (issue #143)
    check(switch(2) == 0x12 and m.r['asleep'], 'BL=35h AL=02h: the chip is still on')
    check(switch(3) == 0x12 and not m.r['asleep'], 'BL=35h AL=03h: the chip did not wake')
    c.note('3C3h board: POST, BL=32h and BL=35h wake the chip')


def t_power_up(c: Ctx) -> None:
    """POST waits at least 2 ms of machine time before its first access to the chip (the 46E8h
    wake-up), with PIT channel 0 in mode 3 (counting by 2) and in mode 2, and not more than 5 ms
    (POST-41: the DRAM sheets ask for at most 500 us; the 2 ms are the owner's choice)."""
    # the virtual clock counts PIT clocks (1193182 a second): 2 ms = 2387, 5 ms = 5966; the ROM
    # asks for 4800 counts of channel 0, 2400 clocks in mode 3 and 4800 in mode 2 (pit_delay)
    for mode in (3, 2):
        m = Recorder(c.rom)
        m.pit[0x40]['mode'] = mode
        t0 = m.t
        m.post()
        assert m.t_wake is not None, 'no 46E8h write in POST'
        ms = (m.t_wake - t0) * 1000 / 1193182
        check(2.0 <= ms <= 5.0, 'PIT channel 0 in mode %d: the first 46E8h write after %.2f ms, '
              'expected 2 to 5 ms (the power-up pause)' % (mode, ms))
        c.note('mode %d: %.2f ms' % (mode, ms))


def seq_writes(tlog: list[tuple[int, int, int, int]]) -> list[tuple[int, int, int]]:
    """(time, index, value) of every sequencer data write in a Recorder.tlog: an index word to 3C4h
    or a byte to 3C5h after an index byte."""
    out: list[tuple[int, int, int]] = []
    idx = 0
    for t, port, size, val in tlog:
        if port == 0x3C4:
            idx = val & 0xFF
            if size == 2:
                out.append((t, idx, val >> 8))
        elif port == 0x3C5:
            out.append((t, idx, val & 0xFF))
    return out


def t_mclk_pause(c: Ctx) -> None:
    """After the MCLK load (SR15 bit 0 written 1, then 0) POST waits at least 250 us of machine time
    before its next OUT that is not to the PIT (POST-29; MCLK_PAUSE, 600 counts of channel 0: 300 PIT
    clocks in mode 3, 600 in mode 2; project choice, issue #182), and not more than 1 ms."""
    for mode in (3, 2):
        m = Recorder(c.rom)
        m.pit[0x40]['mode'] = mode
        m.tlog = []
        m.post()
        sw = seq_writes(m.tlog)
        k = next((k for k in range(1, len(sw)) if sw[k][1] == 0x15 and not sw[k][2] & 1
                  and sw[k - 1][1] == 0x15 and sw[k - 1][2] & 1), None)
        assert k is not None, 'PIT mode %d: no MCLK load (SR15 bit 0 = 1, then 0) in POST' % mode
        t_load = sw[k][0]
        t_next = next((t for t, port, _s, _v in m.tlog if t > t_load and not 0x40 <= port <= 0x43), None)
        assert t_next is not None, 'PIT mode %d: no OUT after the MCLK load' % mode
        us = (t_next - t_load) * 1e6 / 1193182
        check(250 <= us <= 1000, 'PIT channel 0 in mode %d: the next OUT %.0f us after the MCLK load, '
              'expected 250 to 1000 us (MCLK_PAUSE)' % (mode, us))
        c.note('mode %d: %.0f us' % (mode, us))


def t_dclk_pll(c: Ctx) -> None:
    """On a board whose DCLK PLL does not run after power-on (Machine.dclk_dead: 3DAh stands, AR00-AR0F
    and the DAC take no write, the Hercules Terminator 64 at some power-ons, issue #182), POST powers
    the PLL down (SR14 bit 0 = 1) for at least 10 ms of machine time and up again, waits at least 10 ms
    before its next OUT that is not to the PIT, and does it before the MCLK load (SR15 bit 0), the
    first of the clock steps. After POST the display runs and mode 03h's attribute palette (AR00-AR0F,
    IBM VGA) and DAC (entry 07h 2Ah 2Ah 2Ah, 3Fh 3Fh 3Fh 3Fh) are loaded (post_dclk_pll, project
    choice)."""
    saved = Machine.dclk_dead
    Machine.dclk_dead = True
    try:
        m = Recorder(c.rom)
        m.tlog = []
        m.post()
    finally:
        Machine.dclk_dead = saved
    dp = m.r['dpll']
    assert [v for _t, v in dp] == [1, 0], 'SR14 bit 0 in POST: %s, expected 1 then 0' % [v for _t, v in dp]
    down = (dp[1][0] - dp[0][0]) * 1000 / 1193182
    check(down >= 10, 'the DCLK PLL powered down %.2f ms, expected at least 10 ms' % down)
    t_next = next((t for t, port, _s, _v in m.tlog if t > dp[1][0] and not 0x40 <= port <= 0x43), None)
    assert t_next is not None, 'no OUT after the DCLK PLL power-up'
    up = (t_next - dp[1][0]) * 1000 / 1193182
    check(up >= 10, 'the next OUT %.2f ms after the DCLK PLL power-up, expected at least 10 ms' % up)
    t_mclk = next((t for t, i, v in seq_writes(m.tlog) if i == 0x15 and v & 1), None)
    check(t_mclk is not None and t_mclk > dp[1][0], 'the MCLK load does not come after the DCLK PLL restart')
    check(not m._dclk_stopped(), 'the pixel clock is still stopped after POST')
    ar = [m.r['atc'].get(i, 0) for i in range(16)]
    want = [0, 1, 2, 3, 4, 5, 0x14, 7, 0x38, 0x39, 0x3A, 0x3B, 0x3C, 0x3D, 0x3E, 0x3F]
    check(ar == want, 'AR00-AR0F after POST: %s, expected %s' % (' '.join('%02X' % v for v in ar),
                                                                 ' '.join('%02X' % v for v in want)))
    check(list(m.dac[7]) == [0x2A] * 3 and list(m.dac[0x3F]) == [0x3F] * 3,
          'DAC entries 07h, 3Fh after POST: %s %s' % (list(m.dac[7]), list(m.dac[0x3F])))
    c.note('PLL down %.1f ms, next OUT %.1f ms after it' % (down, up))


def dclk_ok(sr12: int, sr13: int) -> bool:
    """SR12/SR13 a valid pixel clock PLL setting: N >= 1 and M >= 1 (PLL-2), the VCO 14.31818 MHz x
    (M + 2) / (N + 2) within 135-270 MHz (PLL-1, MODE-119)."""
    n, m = sr12 & 0x1F, sr13 & 0x7F
    return n >= 1 and m >= 1 and 135 <= 14.31818 * (m + 2) / (n + 2) <= 270


def t_dclk_load(c: Ctx) -> None:
    """The pixel clock PLL gets no setting but a valid one or the mode's own from SR12/SR13 (issue
    #320). With SR15 bit 1 = 1 a MISC write with clock select 11b loads SR12/SR13 into the PLL
    (T64-PLL-1, POST-24). POST leaves them at a valid setting while MISC selects a fixed clock, and
    every VESA mode set that selects 11b has written the mode's own SR12/SR13 when it writes MISC
    (MODE-121), here from 00h/00h, what POST left there before the fix."""
    m = Recorder(c.rom)
    if m.post()[0] != 0xC000:
        raise Skip('the ROM has no INT 10h handler yet')
    s12, s13 = m.r['seq'].get(0x12, 0), m.r['seq'].get(0x13, 0)
    check(dclk_ok(s12, s13), 'SR12/SR13 after POST %02Xh/%02Xh: not a valid PLL setting' % (s12, s13))
    check(m.r['misc'] & 0x0C != 0x0C, 'MISC %02Xh after POST: clock select 11b' % m.r['misc'])
    bad, seen = [], 0
    for mode in FIFO_M:
        m.r['seq'][0x12] = m.r['seq'][0x13] = 0
        m.tlog = []
        m.far_call(b'\xB8\x02\x4F\xBB' + (mode | 0x8000).to_bytes(2, 'little') + b'\xCD\x10\xF4')
        cur = {0x12: 0, 0x13: 0}
        loads = []
        idx = 0
        for _t, port, size, val in m.tlog:
            if port == 0x3C4:
                idx = val & 0xFF
                if size == 2 and idx in cur:
                    cur[idx] = val >> 8
            elif port == 0x3C5 and idx in cur:
                cur[idx] = val & 0xFF
            elif port == 0x3C2 and val & 0x0C == 0x0C:
                loads.append((cur[0x12], cur[0x13]))
        m.tlog = None
        final = (m.r['seq'].get(0x12, 0), m.r['seq'].get(0x13, 0))
        if not loads:
            continue
        seen += 1
        wrong = [ld for ld in loads if ld != final]
        if wrong:
            bad.append('%03Xh: MISC loads %s, the mode\'s clock %02Xh/%02Xh'
                       % (mode, ', '.join('%02Xh/%02Xh' % ld for ld in wrong), final[0], final[1]))
    check(seen > 0, 'no VESA mode set wrote MISC with clock select 11b')
    check(not bad, '; '.join(bad))
    c.note('POST SR12/SR13 %02Xh/%02Xh; %d mode sets with clock select 11b' % (s12, s13, seen))


def t_engine_warm(c: Ctx) -> None:
    """A warm boot that finds the graphics engine busy (a command a display driver started): POST
    writes SR10/SR11 (the MCLK) only after the engine reports idle. An engine that never goes idle
    is reset (42E8h bits 15-14 = 10b) before the MCLK is loaded, within 300 ms, and POST goes on to
    the sign-on (post_engine_wait; project choice, owner 28 November 2026)."""
    m = Recorder(c.rom)
    m.tlog = []
    busy_end = m.t + 12 * 1193182 // 1000               # busy for 12 ms: past the 2 ms power-up pause
    m.engine.busy_until = busy_end
    m.post()
    t10 = next((t for t, i, _v in seq_writes(m.tlog) if i in (0x10, 0x11)), None)
    assert t10 is not None, 'no SR10/SR11 write in POST'
    check(t10 >= busy_end, 'engine busy until %d: SR10/SR11 written at %d, before it was idle'
          % (busy_end, t10))
    m = Recorder(c.rom)
    m.tlog = []
    t0 = m.t
    m.engine.stuck = True
    m.post()
    t10 = next((t for t, i, _v in seq_writes(m.tlog) if i in (0x10, 0x11)), None)
    assert t10 is not None, 'stuck engine: no SR10/SR11 write in POST'
    resets = [t for t, port, _s, v in m.tlog if port == 0x42E8 and v & 0xC000 == 0x8000 and t < t10]
    check(bool(resets), 'stuck engine: no engine reset (42E8h bits 15-14 = 10b) before the MCLK load')
    ms = (t10 - t0) * 1000 / 1193182
    check(ms <= 300, 'stuck engine: the MCLK loaded %.0f ms after the call, expected at most 300 ms' % ms)
    check(b'S3 ' in m.tty, 'stuck engine: no sign-on after POST')
    c.note('stuck engine: MCLK after %.0f ms' % ms)


def t_vplus(c: Ctx) -> None:
    """rom.vplus: vplus is the S3 86C765 (Trio64V+), trio64 the S3 86C764 (Trio64; vgaemu.CHIPS).
    The Trio64V+ rows of POST, built into 86c765.vbi (CHIP_765) and run on the Trio64V+ model
    (--chip 765) with CR2F 40h, 41h, 54h and CR6F bit 0 = 0 and 1: POST never reads CR6F (#267),
    so the Trio64-compatible mode takes the same rows. 3C3h = 01h is written after the unlock even
    though the chip answered the 46E8h wake-up (POST-46); CR65 bits 4-3 cleared from 18h
    (POST-50d); CR66 bit 3 cleared from 88h while bit 7 is still 1, bit 7 after (POST-50e, REG-2);
    the sign-on names the chip, the memory size and 1-cycle EDO (POST-44, POST-47). 86c764.vbi on the Trio64 model
    (86C764-P): no 3C3h write, CR65 bit 2 kept (its setup port select, from 1Ch to 04h), the CR66
    order the same."""
    vp = Machine.chip == 'vplus'
    cases = ((0x40, 0), (0x41, 0), (0x54, 0), (0x54, 1)) if vp else ((Machine.cr2f, 0),)
    saved = Machine.cr2f
    try:
        for cr2f, cr6f in cases:
            Machine.cr2f = cr2f
            what = '%s CR2F %02Xh CR6F %02Xh' % (CHIPS[Machine.chip]['name'], chip_ids()[2], cr6f)
            m = Recorder(c.rom)
            m.r['crtc'].update({0x65: 0x18 if vp else 0x1C, 0x66: 0x88, 0x6F: cr6f})
            m.r['cr6f_reads'] = 0
            log: list[Any] = []
            m.wlog = log
            m.post()
            check(m.r['cr6f_reads'] == 0, '%s: POST read CR6F %d times (#267)' % (what, m.r['cr6f_reads']))
            check(m.p3c3 == ([0x01] if vp else []), '%s: 3C3h writes %s in POST, expected %s'
                  % (what, m.p3c3, '01h' if vp else 'none'))
            cr65, cr66 = m.r['crtc'].get(0x65, 0), m.r['crtc'].get(0x66, 0)
            want65 = 0x00 if vp else 0x04
            check(cr65 == want65 and cr66 & 0xC8 == 0, '%s: CR65/CR66 = %02Xh/%02Xh after POST, expected '
                  '%02Xh/bits 7-6 and 3 = 0' % (what, cr65, cr66, want65))
            w66 = [(new, old) for reg, i, new, old, *_ in log if reg == 'CR' and i == 0x66]
            clear3 = next((k for k, (new, old) in enumerate(w66) if old & 0x08 and not new & 0x08), None)
            check(clear3 is not None and w66[clear3][0] & 0x80, '%s: CR66 writes %s (new, old): bit 3 not '
                  'cleared while bit 7 = 1 (REG-2)' % (what, w66))
            if vp:
                # the size the model has (--vram), which POST finds (rom.memsize, POST-48)
                want = 'S3 Trio64V+ 86C765 rev %02X, %dMB 1-cycle EDO ' % (chip_ids()[2], Machine.vram)
                check(want.encode() in m.tty, '%s: sign-on %r, expected %r' % (what, bytes(m.tty), want))
    finally:
        Machine.cr2f = saved
    c.note('3 Trio64V+ IDs and the compatible mode' if vp else 'a Trio64: no Trio64V+ rows')


def t_quiet(c: Ctx) -> None:
    """POST makes no sound: no 61h write with the speaker data bit set."""
    m, _ = c.posted()
    # POST may time its hold on PIT channel 2 with the speaker off: no 61h write with the
    # speaker data bit (1) set, and port 61h as found at the end
    loud = [v for v in m.p61 if v & 0x02]
    check(not loud, 'POST turned the speaker on (61h writes %s)' % ['%02Xh' % v for v in loud[:4]])
    c.note('%d PIT channel 2 commands (setup and latches), %d 61h writes' % (sum(1 for v in m.p43 if v & 0xC0 == 0x80),
                                                             len(m.p61)))


def t_hold(c: Ctx) -> None:
    """POST holds the sign-on about 1.9 s (35 x 65536 PIT clocks on channel 2, 1.92 s; owner, 28
    November 2026) before it returns: timed from the hold's count load on port 42h to the return."""
    m = Recorder(c.rom)
    m.tlog = []
    m.post()
    t42 = [t for t, port, _s, _v in m.tlog if port == 0x42]
    assert t42, 'no PIT channel 2 count load in POST (the hold)'
    # the virtual clock counts PIT clocks: 35 periods of 65536 are 1.922 s of machine time
    s = (m.t - t42[-1]) / 1193182
    check(1.90 <= s <= 1.95, 'the hold lasted %.3f s of machine time, expected 1.92 s (35 periods)' % s)
    c.note('%.3f s' % s)


def t_image(c: Ctx) -> None:
    """The image sum is still 00h after POST (the ROM is not written, ROM-6)."""
    m, _ = c.posted()
    check(m.mem(0xC0000, IMAGE) == c.rom, 'the image in C0000 changed during POST (ROM-6)')


def t_once(c: Ctx) -> None:
    """A second init call while INT 10h is ours runs the whole POST again (POST-27, POST-34): the
    MCLK loaded, SRD = 00h, mode 03h, the sign-on; but INT 10h is not hooked a second time (INT 42h
    stays the system BIOS's) and there is no second hold. After a warm reset (INT 10h the
    system BIOS's again) the init runs as a first call, with the hold."""
    m = Recorder(c.rom)                          # a machine of its own: the shared one stays as POST left it
    m.post()
    mclk = (m.r['seq'].get(0x10), m.r['seq'].get(0x11))
    vecs = m.mem(0x40, 4), m.mem(0x42 * 4, 4)
    # the dirty side's case (finding of 28 November 2026, issue #189): mode 13h, another MCLK,
    # SRD = F0h (sync off) left by a program, then the entry called again with AX = 0048h
    m.int10(0x0013)
    m.r['seq'].update({0x10: 0x22, 0x11: 0x33, 0x0D: 0xF0})
    p43, g61, tty, t = len(m.p43), len(m.p61), len(m.tty), m.t
    m.far_call(b'\xB8\x48\x00\x9A\x03\x00\x00\xC0\xF4', limit=200_000_000)  # mov ax,0048h ; call far C000:0003
    got = (m.r['seq'].get(0x10), m.r['seq'].get(0x11))
    check(got == mclk, 'a second init call: SR10/SR11 %s, expected the MCLK of POST %s (POST-27)'
          % ('/'.join('%02Xh' % (v or 0) for v in got), '/'.join('%02Xh' % (v or 0) for v in mclk)))
    check(m.r['seq'].get(0x0D, 0) == 0, 'a second init call: SRD %02Xh, expected 00h (POST-36e)'
          % m.r['seq'].get(0x0D, 0))
    check(m.mem(0x449, 1) == b'\x03', 'a second init call: mode %02Xh, expected 03h (POST-34)' % m.mem(0x449, 1)[0])
    check(len(m.tty) > tty, 'a second init call did not print the sign-on (POST-39)')
    check((m.mem(0x40, 4), m.mem(0x42 * 4, 4)) == vecs, 'a second init call changed INT 10h/42h: %r, before %r'
          % ((m.mem(0x40, 4), m.mem(0x42 * 4, 4)), vecs))
    ch2 = sum(1 for v in m.p43[p43:] if v & 0xC0 == 0x80)
    check(ch2 == 0 and len(m.p61) == g61 and (m.t - t) / 1193182 < 1.0,
          'a second init call held again: %d channel 2 commands, %d 61h writes, %.2f s'
          % (ch2, len(m.p61) - g61, (m.t - t) / 1193182))
    # a warm reset (Ctrl+Alt+Del): RAM survives, the system BIOS puts its own INT 10h vector
    # back; the init must run again. On a machine of its own, so the shared one stays as POST
    # left it
    m = Recorder(c.rom)
    m.post()
    tty = len(m.tty)
    ivt = m.mem(0x40, 4)
    m.mu.mem_write(0x40, struct.pack('<HH', 0xF065, 0xF000))
    m.mu.mem_write(0x449, b'\x07')
    m.far_call(b'\xB8\x48\x00\x9A\x03\x00\x00\xC0\xF4', limit=200_000_000)  # mov ax,0048h ; call far C000:0003
    check(len(m.tty) > tty, 'after a warm reset the init did not run again (no sign-on)')
    check(m.mem(0x42, 2) == b'\x00\xC0' and m.mem(0x449, 1) == b'\x03',
          'after a warm reset: INT 10h %r, mode %r' % (m.mem(0x40, 4), m.mem(0x449, 1)))
    check(m.mem(0x40, 4) == ivt, 'INT 10h %r after the warm reset, %r before' % (m.mem(0x40, 4), ivt))


def t_int10_hook(c: Ctx) -> None:
    """INT 10h hooked into C000h (SKIP while the ROM has no INT 10h handler)."""
    _, vec = c.hooked()
    check(vec[0] == 0xC000, 'INT 10h vector %04X:%04X' % vec)


IPC = 0x4F0                                      # 0040:00F0h-00FFh, the inter-applications area


def t_ipc_area(c: Ctx) -> None:
    """POST and the INT 10h calls AH=0Fh, 03h, 0Eh, 00h, AX=1A00h, 4F00h leave the
    inter-applications area 0040:00F0h-00FFh as they found it (BDA-20, issue #86)."""
    # BDA-20: the area belongs to programs; a pattern there before POST must still be there after
    # POST and after the calls of the dirty side's finding (findings.md, BDA-20)
    m = Recorder(c.rom)
    pat = bytes(range(0xA0, 0xB0))
    m.mu.mem_write(IPC, pat)
    m.post()
    check(m.mem(IPC, 16) == pat, 'POST changed 0040:00F0h-00FFh: %s' % m.mem(IPC, 16).hex(' '))
    for name, code in (('AH=0Fh', i10x(0x0F)), ('AH=03h', i10x(0x03)), ('AX=1A00h', i10x(0x1A)),
                       ('AH=0Eh', i10x(0x0E, al=ord('A'))), ('AH=00h', i10x(0x00, al=0x03)),
                       ('AX=4F00h', b'\x31\xFF\x8E\xC7\xBF\x00\x80' + i10x(0x4F))):
        m.far_call(code + b'\xF4')
        check(m.mem(IPC, 16) == pat, '%s changed 0040:00F0h-00FFh: %s' % (name, m.mem(IPC, 16).hex(' ')))


def t_int10_regs(c: Ctx) -> None:
    """One INT 10h call with an unused AH gives every register (all 32 bits) and the flags back as
    given."""
    m, _ = c.hooked()
    # one INT 10h with every 32-bit register and DS/ES set to known values, the flags with CF
    # and ZF set: everything must come back as given (the skeleton carries out no function)
    regs = {UC_X86_REG_EAX: 0x1234AB55, UC_X86_REG_EBX: 0x89ABCDEF, UC_X86_REG_ECX: 0x13579BDF,
            UC_X86_REG_EDX: 0x2468ACE0, UC_X86_REG_ESI: 0x0F1E2D3C, UC_X86_REG_EDI: 0x4B5A6978,
            UC_X86_REG_EBP: 0x8796A5B4, UC_X86_REG_DS: 0x1234, UC_X86_REG_ES: 0x5678}
    for r, v in regs.items():
        m.mu.reg_write(r, v)
    m.far_call(b'\xF9\x9C\x58\x0C\x40\x50\x9D'      # stc ; pushf ; pop ax ; or al,40h ;
               b'\xB4\x55\xCD\x10\xF4')               # push ax ; popf (CF, ZF) ; mov ah,55h ;
    fl = m.mu.reg_read(UC_X86_REG_EFLAGS)                 # int 10h ; hlt
    want = dict(regs)
    want[UC_X86_REG_EAX] = (m.mu.reg_read(UC_X86_REG_EAX) & 0xFFFF00FF) | 0x5500
    got = {r: m.mu.reg_read(r) for r in regs}
    bad = ['%d: %08X, expected %08X' % (r, got[r], want[r]) for r in regs
           if r != UC_X86_REG_EAX and got[r] != want[r]]
    check(not bad, 'registers changed by INT 10h: %s' % ', '.join(bad))
    check(got[UC_X86_REG_EAX] >> 8 & 0xFF == 0x55, 'AH changed by INT 10h')
    check(fl & 0x41 == 0x41, 'CF or ZF changed by INT 10h (flags %04X)' % fl)


def t_int10_segs(c: Ctx) -> None:
    """FS, GS, DS, ES and bits 31-16 of EAX-EBP come back as given from the calls that load FS or GS
    inside (AH=00h, 10h, 11h, 13h in a graphics mode, 1Bh, 4Fh), CONV-4 and spec C's "General
    rule" (issue #47: X-VESA keeps its screen in FS)."""
    m, _ = c.hooked()
    buf = 0x8000                                 # 0800:0000h, a free buffer for ES:BP, ES:DX, ES:DI
    m.mu.mem_write(buf, b'FSGS!' + bytes(0x1000 - 5))
    # (AX, BX, CX, DX, the low words of SI, DI, BP): the font, string and palette paths load FS
    # or GS for the caller's data (font.inc, text.inc, gfx.inc, modepal.inc), a mode set too
    calls = [(0x0003, 0, 0, 0, 0, 0, 0),
             (0x1100, 0x0A00, 0x0100, 0, 0, 0, 0),     # 8x10 user font from ES:BP, as X-VESA
             (0x1002, 0, 0, 0, 0, 0, 0),               # the palette from ES:DX
             (0x1B00, 0, 0, 0, 0, 0, 0),               # the state block to ES:DI
             (0x0012, 0, 0, 0, 0, 0, 0),
             (0x1300, 0x000F, 5, 0, 0, 0, 0),          # a string from ES:BP in a graphics mode
             (0x4F01, 0, 0x0101, 0, 0, 0, 0),
             (0x4F02, 0x0101, 0, 0, 0, 0, 0),
             (0x4F05, 0, 0, 0, 0, 0, 0)]
    segs = {UC_X86_REG_FS: 0x1357, UC_X86_REG_GS: 0x2468, UC_X86_REG_DS: 0x0123,
            UC_X86_REG_ES: buf >> 4}
    names = {UC_X86_REG_FS: 'FS', UC_X86_REG_GS: 'GS', UC_X86_REG_DS: 'DS', UC_X86_REG_ES: 'ES'}
    wide = ((UC_X86_REG_EAX, 'EAX'), (UC_X86_REG_EBX, 'EBX'), (UC_X86_REG_ECX, 'ECX'),
            (UC_X86_REG_EDX, 'EDX'), (UC_X86_REG_ESI, 'ESI'), (UC_X86_REG_EDI, 'EDI'),
            (UC_X86_REG_EBP, 'EBP'))
    for ax, bx, cx, dx, si, di, bp in calls:
        for (r, _), low, high in zip(wide, (ax, bx, cx, dx, si, di, bp), range(0xA1B2, 0xA1B9)):
            m.mu.reg_write(r, high << 16 | low)
        for r, v in segs.items():
            m.mu.reg_write(r, v)
        m.far_call(b'\xCD\x10\xF4')                 # int 10h ; hlt
        bad = ['%s %04X, expected %04X' % (names[r], m.mu.reg_read(r), v) for r, v in segs.items()
               if m.mu.reg_read(r) != v]
        bad += ['%s bits 31-16 %04X, expected %04X' % (n, m.mu.reg_read(r) >> 16, high)
                for (r, n), high in zip(wide, range(0xA1B2, 0xA1B9)) if m.mu.reg_read(r) >> 16 != high]
        check(not bad, 'AX=%04Xh changed %s (CONV-4)' % (ax, ', '.join(bad)))


def t_int10_mode3(c: Ctx) -> None:
    """INT 10h AX=0003h returns and AH=0Fh reports mode 03h, 80 columns (SKIP while the handler
    carries out no function)."""
    m, _ = c.hooked()
    m.far_call(b'\xB8\x03\x00\xCD\x10'           # mov ax,0003h ; int 10h
               b'\xB4\x0F\xCD\x10\xF4')          # mov ah,0Fh ; int 10h ; hlt
    ax = m.mu.reg_read(UC_X86_REG_AX)
    if ax == 0x0F03:                             # both calls came back as given
        raise Skip('the INT 10h handler carries out no function yet (AH=0Fh came back as given)')
    check(ax & 0x7F == 0x03, 'AH=0Fh reports mode %02Xh, expected 03h' % (ax & 0xFF))
    check(ax >> 8 == 80, 'AH=0Fh reports %d columns, expected 80' % (ax >> 8))
    check((m.mu.reg_read(UC_X86_REG_BX) >> 8) & 0xFF == 0, 'active page is not 0')


def i10(ah: int, al: int = 0, bh: int = 0, dx: int | None = None) -> bytes:
    """mov bh,BH ; [mov dx,DX] ; mov ax,AH:AL ; int 10h"""
    code = bytes([0xB7, bh])
    if dx is not None:
        code += bytes([0xBA]) + struct.pack('<H', dx)
    return code + bytes([0xB8, al, ah, 0xCD, 0x10])


def t_int10_tty(c: Ctx) -> None:
    """In mode 03h: AH=02h sets the cursor (BIOS data, CR0Eh/0Fh), AH=0Eh writes characters and does
    CR and LF, a wrap in the last cell scrolls the page up with the bottom line's first
    attribute, AH=03h reads the cursor and shape back."""
    m, _ = c.hooked()
    m.far_call(b'\xB8\x03\x00\xCD\x10\xF4')   # mov ax,0003h ; int 10h ; hlt
    if m.mem(0x449, 1)[0] != 3:
        raise Skip('no mode 03h set yet')

    def cell(row: int, col: int) -> bytes:
        """Character and attribute at row, column of page 0 (80 columns)."""
        return m.mem(0xB8000 + 2 * (row * 80 + col), 2)

    def crtc() -> int:
        """The hardware cursor, CR0Eh:CR0Fh."""
        return (m.r['crtc'].get(0x0E, 0) << 8) | m.r['crtc'].get(0x0F, 0)

    m.far_call(i10(0x02, dx=0x0500) + i10(0x0E, ord('H')) + i10(0x0E, ord('i'))
               + i10(0x0E, 0x0D) + i10(0x0E, 0x0A) + i10(0x0E, ord('Z')) + b'\xF4')
    check(cell(5, 0) == b'H\x07' and cell(5, 1) == b'i\x07', 'row 5: %r %r' % (cell(5, 0), cell(5, 1)))
    check(cell(6, 0)[0:1] == b'Z', 'CR LF did not put Z at row 6 column 0: %r' % cell(6, 0))
    check(m.mem(0x450, 2) == b'\x01\x06', 'cursor in the BIOS data %r, expected row 6 column 1'
          % m.mem(0x450, 2))
    check(crtc() == 6 * 80 + 1, 'CR0E/0F = %d, expected %d' % (crtc(), 6 * 80 + 1))
    # the last cell, then one more: the page scrolls up a line, the new bottom line in the
    # attribute of the bottom line's first cell (set to 1Eh here)
    m.mu.mem_write(0xB8000 + 2 * (24 * 80) + 1, b'\x1E')
    m.far_call(i10(0x02, dx=0x184F) + i10(0x0E, ord('X')) + i10(0x0E, ord('Y')) + b'\xF4')
    check(cell(23, 79)[0:1] == b'X', 'after the scroll, X is not at row 23 column 79: %r' % cell(23, 79))
    check(cell(24, 0) == b'Y\x1E' and cell(24, 1) == b' \x1E',
          'the new bottom line: %r %r, expected Y and a blank in 1Eh' % (cell(24, 0), cell(24, 1)))
    check(cell(4, 0)[0:1] == b'H', 'row 5 did not move up to row 4: %r' % cell(4, 0))
    m.far_call(i10(0x03) + b'\xF4')
    dx, cx = m.mu.reg_read(UC_X86_REG_EDX) & 0xFFFF, m.mu.reg_read(UC_X86_REG_ECX) & 0xFFFF
    check(dx == 0x1801 and cx == 0x0D0E, 'AH=03h: DX %04X CX %04X, expected 1801h 0D0Eh' % (dx, cx))


def i10x(ah: int, al: int = 0, bh: int = 0, cx: int = 0, dx: int = 0) -> bytes:
    """mov bh,BH ; mov cx,CX ; mov dx,DX ; mov ax,AH:AL ; int 10h"""
    return (bytes([0xB7, bh, 0xB9]) + struct.pack('<H', cx) + bytes([0xBA]) + struct.pack('<H', dx)
            + bytes([0xB8, al, ah, 0xCD, 0x10]))


def t_int10_window(c: Ctx) -> None:
    """In mode 03h: AH=01h stores CX and scales 0607h to CR0A/0B = 0Dh/0Eh, CX=2000h gives 1Eh/00h
    (cursor off); AH=06h/07h scroll a window up and down (only the window changes, blanks in BH's
    attribute, AL=0 clears it); AH=05h sets the page, its start and CR0Ch/0Dh."""
    m, _ = c.hooked()
    m.far_call(b'\xB8\x03\x00\xCD\x10\xF4')
    if m.mem(0x449, 1)[0] != 3:
        raise Skip('no mode 03h set yet')
    cr = m.r['crtc']
    m.far_call(i10x(0x01, cx=0x0607) + b'\xF4')
    check(m.mem(0x460, 2) == b'\x07\x06', '0040:0060h %r, expected the caller\'s 0607h' % m.mem(0x460, 2))
    check((cr.get(0x0A), cr.get(0x0B)) == (0x0D, 0x0E), 'CX=0607h: CR0A/0B %02X/%02X, expected 0D/0E'
          % (cr.get(0x0A, 0), cr.get(0x0B, 0)))
    m.far_call(i10x(0x01, cx=0x2000) + b'\xF4')
    check((cr.get(0x0A), cr.get(0x0B)) == (0x1E, 0x00), 'CX=2000h: CR0A/0B %02X/%02X, expected the cursor off '
          'as 1E/00 (B01-7)' % (cr.get(0x0A, 0), cr.get(0x0B, 0)))
    m.far_call(i10x(0x01, cx=0x0D0E) + b'\xF4')
    # a screen of row letters: row r is 80 cells of 'A' + r in attribute 07h
    m.mu.mem_write(0xB8000, b''.join(bytes([65 + r, 7]) * 80 for r in range(25)))

    def ch(row: int, col: int) -> str:
        """The character at row, column of page 0."""
        return chr(m.mem(0xB8000 + 2 * (row * 80 + col), 1)[0])

    def at(row: int, col: int) -> int:
        """The attribute at row, column of page 0."""
        return m.mem(0xB8000 + 2 * (row * 80 + col) + 1, 1)[0]

    m.far_call(i10x(0x06, al=1, bh=0x1E, cx=0x020A, dx=0x0513) + b'\xF4')   # rows 2-5, cols 10-19
    check(ch(2, 10) == 'D' and ch(4, 19) == 'F', 'AH=06h: the window did not move up (%s %s)'
          % (ch(2, 10), ch(4, 19)))
    check(ch(5, 10) == ' ' and at(5, 19) == 0x1E, 'AH=06h: the bottom line is not blank in 1Eh')
    check(ch(2, 9) == 'C' and ch(2, 20) == 'C' and ch(6, 10) == 'G' and ch(1, 10) == 'B',
          'AH=06h changed cells outside the window')
    m.far_call(i10x(0x07, al=2, bh=0x2F, cx=0x020A, dx=0x0513) + b'\xF4')
    check(ch(4, 10) == 'D' and ch(5, 10) == 'E', 'AH=07h: the window did not move down (%s %s)'
          % (ch(4, 10), ch(5, 10)))
    check(ch(2, 10) == ' ' and at(3, 19) == 0x2F, 'AH=07h: the top lines are not blank in 2Fh')
    m.far_call(i10x(0x06, al=0, bh=0x70, cx=0x020A, dx=0x0513) + b'\xF4')
    check(all(ch(r, cl) == ' ' and at(r, cl) == 0x70 for r in range(2, 6) for cl in range(10, 20)),
          'AL=0 did not blank the whole window in 70h')
    check(ch(2, 9) == 'C' and ch(6, 10) == 'G', 'AL=0 changed cells outside the window')
    m.far_call(i10x(0x05, al=1) + b'\xF4')
    start = (cr.get(0x0C, 0) << 8) | cr.get(0x0D, 0)
    check(m.mem(0x462, 1)[0] == 1 and m.mem(0x44E, 2) == b'\x00\x10' and start == 0x0800,
          'AH=05h AL=1: page %d, start %r, CR0C/0D %04X (expected 1, 1000h, 0800h)'
          % (m.mem(0x462, 1)[0], m.mem(0x44E, 2), start))
    m.far_call(i10x(0x05, al=0) + b'\xF4')
    check((cr.get(0x0C, 0), cr.get(0x0D, 0)) == (0, 0), 'AH=05h AL=0 did not go back to page 0')


def t_int10_pages(c: Ctx) -> None:
    """In mode 03h, the text pages other than 0: AH=02h BH=1 with page 0 active changes only the BIOS
    data (B02-3), AH=03h BH=1 returns page 1's cursor (B03-2), AH=05h moves the hardware cursor to
    the new page's cursor and keeps video memory (B05-3, B05-4); with page 1 active AH=0Eh (BH=0
    given) writes and scrolls page 1 (B0E-2) and AH=06h/07h scroll page 1 (B06-5), page 0 kept; a
    mode set puts all eight cursors, the page and the start back to 0 (B00-17)."""
    m, _ = c.hooked()
    m.far_call(b'\xB8\x03\x00\xCD\x10\xF4')
    if m.mem(0x449, 1)[0] != 3:
        raise Skip('no mode 03h set yet')
    cr = m.r['crtc']

    def hw() -> int:
        """The hardware cursor, CR0Eh:CR0Fh."""
        return (cr.get(0x0E, 0) << 8) | cr.get(0x0F, 0)

    def cursor(page: int) -> int:
        """The cursor of a page in the BIOS data, row:column."""
        return int.from_bytes(m.mem(0x450 + 2 * page, 2), 'little')

    m.far_call(i10x(0x02, bh=0, dx=0x0305) + i10x(0x02, bh=1, dx=0x0A14) + b'\xF4')
    check(cursor(0) == 0x0305 and cursor(1) == 0x0A14, 'AH=02h: cursors %04X %04X in the BIOS data, '
          'expected 0305h 0A14h' % (cursor(0), cursor(1)))
    check(hw() == 3 * 80 + 5, 'AH=02h BH=1 with page 0 active moved the hardware cursor: CR0E/0F = %d, '
          'expected %d (B02-3)' % (hw(), 3 * 80 + 5))
    for page, want in ((1, 0x0A14), (0, 0x0305)):
        m.far_call(i10x(0x03, bh=page) + b'\xF4')
        dx = m.mu.reg_read(UC_X86_REG_EDX) & 0xFFFF
        check(dx == want, 'AH=03h BH=%d: DX %04X, expected %04X (B03-2)' % (page, dx, want))
    # page 0 rows 'A' + r, page 1 (4 KB on) rows 'a' + r, all in attribute 07h
    m.mu.mem_write(0xB8000, b''.join(bytes([65 + r, 7]) * 80 for r in range(25)))
    m.mu.mem_write(0xB9000, b''.join(bytes([97 + r, 7]) * 80 for r in range(25)))
    page0, page1 = m.mem(0xB8000, 4000), m.mem(0xB9000, 4000)
    m.far_call(i10x(0x05, al=1) + b'\xF4')
    check(hw() == 0x800 + 10 * 80 + 20, 'AH=05h AL=1: CR0E/0F = %04Xh, expected %04Xh, page 1\'s cursor '
          '(B05-3)' % (hw(), 0x800 + 10 * 80 + 20))
    check(m.mem(0xB8000, 4000) == page0 and m.mem(0xB9000, 4000) == page1, 'AH=05h changed video memory (B05-4)')
    pages_active1(m, page0)
    m.far_call(i10x(0x05, al=0) + b'\xF4')
    check(hw() == 3 * 80 + 5, 'AH=05h AL=0: CR0E/0F = %d, expected page 0\'s cursor %d (B05-3)'
          % (hw(), 3 * 80 + 5))
    m.far_call(b''.join(i10x(0x02, bh=p, dx=0x0101 * (p + 1)) for p in range(8))
               + i10x(0x05, al=2) + b'\xB8\x03\x00\xCD\x10\xF4')
    check(m.mem(0x450, 16) == bytes(16), 'mode 03h left the cursors %s (B00-17)' % m.mem(0x450, 16).hex())
    check(m.mem(0x462, 1)[0] == 0 and m.mem(0x44E, 2) == b'\x00\x00' and (cr.get(0x0C), cr.get(0x0D)) == (0, 0),
          'mode 03h after page 2: page %d, start %r, CR0C/0D %02X/%02X (B00-17)'
          % (m.mem(0x462, 1)[0], m.mem(0x44E, 2), cr.get(0x0C, 0), cr.get(0x0D, 0)))


def pages_active1(m: Recorder, page0: bytes) -> None:
    """t_int10_pages with page 1 active (rows 'a' + r, page 0's cursor at 0305h): AH=0Eh with BH=0
    writes, moves the cursor and scrolls on page 1 (B0E-2); AH=06h/07h scroll a window of page 1
    (B06-5); page 0 stays as page0."""
    cr = m.r['crtc']

    def ch(row: int, col: int) -> str:
        """The character at row, column of page 1."""
        return chr(m.mem(0xB9000 + 2 * (row * 80 + col), 1)[0])

    m.far_call(i10x(0x02, bh=1, dx=0x0500) + i10x(0x0E, al=ord('H'), bh=0) + i10x(0x0E, al=ord('i'), bh=0)
               + b'\xF4')
    hw = (cr.get(0x0E, 0) << 8) | cr.get(0x0F, 0)
    check(ch(5, 0) + ch(5, 1) == 'Hi', 'AH=0Eh with page 1 active: page 1 row 5 starts %r, expected Hi (B0E-2)'
          % (ch(5, 0) + ch(5, 1)))
    check(m.mem(0x452, 2) == b'\x02\x05' and m.mem(0x450, 2) == b'\x05\x03',
          'AH=0Eh: cursors page 0 %r page 1 %r, expected page 1 at row 5 column 2, page 0 kept'
          % (m.mem(0x450, 2), m.mem(0x452, 2)))
    check(hw == 0x800 + 5 * 80 + 2, 'AH=0Eh on page 1: CR0E/0F = %04Xh, expected %04Xh' % (hw, 0x800 + 5 * 80 + 2))
    # the last cell of page 1, then one more: page 1 scrolls up a line
    m.far_call(i10x(0x02, bh=1, dx=0x184F) + i10x(0x0E, al=ord('X')) + i10x(0x0E, al=ord('Y')) + b'\xF4')
    check(ch(23, 79) == 'X' and ch(24, 0) == 'Y' and ch(4, 0) == 'H' and ch(0, 0) == 'b',
          'AH=0Eh past the last cell of page 1 did not scroll page 1: %r %r %r %r, expected X Y H b'
          % (ch(23, 79), ch(24, 0), ch(4, 0), ch(0, 0)))
    check(m.mem(0xB8000, 4000) == page0, 'AH=0Eh on page 1 changed page 0')
    m.far_call(i10x(0x06, al=1, bh=0x1E, cx=0x020A, dx=0x0513) + b'\xF4')   # rows 2-5, cols 10-19
    check(ch(2, 10) == 'e' and ch(2, 9) == 'd' and ch(5, 10) == ' ', 'AH=06h with page 1 active: page 1 '
          'row 2 %r %r, row 5 %r, expected e d and a blank (B06-5)' % (ch(2, 10), ch(2, 9), ch(5, 10)))
    m.far_call(i10x(0x07, al=2, bh=0x2F, cx=0x020A, dx=0x0513) + b'\xF4')
    check(ch(4, 10) == 'e' and ch(2, 10) == ' ' and ch(6, 10) == 'h', 'AH=07h with page 1 active: page 1 '
          'rows 2, 4, 6 %r %r %r, expected a blank, e, h (B06-5)' % (ch(2, 10), ch(4, 10), ch(6, 10)))
    check(m.mem(0xB8000, 4000) == page0, 'AH=06h/07h on page 1 changed page 0')


def t_int10_sizes(c: Ctx) -> None:
    """Text sizes other than 80x25 and windows past the screen: AX=0600h CX=0000h DX=184Fh (the
    common clear screen) in mode 01h, 13h and at 43 and 50 rows, DX=FFFFh and AL above the window's
    height (B06-1 to B06-4; a corner past the screen taken at its edge and AL above the height as AL = 0
    are the ROM's choice, bios-rules.md open questions 10 and 11, i10_scroll in text/text.inc); AH=0Eh scrolls at row 50 after AX=1112h (B0E-10); AH=13h wraps at
    column 39 in 40 columns and scrolls below the last row (B0E-5, B13-6)."""
    m, _ = c.hooked()
    m.far_call(b'\xB8\x01\x00\xCD\x10\xF4')     # mov ax,0001h ; int 10h ; hlt
    if m.mem(0x449, 1)[0] != 1:
        raise Skip('no mode 01h set yet')
    sizes_40(m)
    for scan, rows in ((1, 43), (2, 50)):
        sizes_rows(m, scan, rows)
    sizes_mode13(m)


def text_rows(m: Recorder, cols: int, rows: int, size: int = 0x4000) -> bytes:
    """Fill B800h with row letters: row r of page 0 is cols cells of 'A' + r % 26 in attribute 07h,
    the rest of the size bytes '#' in 07h. Returns what was written."""
    data = b''.join(bytes([65 + r % 26, 7]) * cols for r in range(rows))
    data += b'#\x07' * ((size - len(data)) // 2)
    m.mu.mem_write(0xB8000, data)
    return data


def sizes_40(m: Recorder) -> None:
    """t_int10_sizes in mode 01h (40x25): the clear with DL = 4Fh blanks the 40 columns and nothing
    past the page; AH=13h wraps from column 39 to the next row and scrolls below the last row."""
    data = text_rows(m, 40, 25)
    m.far_call(i10x(0x06, al=0, bh=0x1E, cx=0x0000, dx=0x184F) + b'\xF4')
    check(m.mem(0xB8000, 2000) == b' \x1E' * 1000, 'mode 01h: AX=0600h DX=184Fh did not blank the 40x25 '
          'screen in 1Eh (B06-1)')
    check(m.mem(0xB8000 + 2000, 0x4000 - 2000) == data[2000:], 'mode 01h: AX=0600h DX=184Fh wrote past the '
          'page (a right edge past column 39 not taken at the screen\'s edge, B06-4, open question 11)')
    text_rows(m, 40, 25)
    m.mu.mem_write(0x6000, b'abcde')

    def string(dx: int) -> bytes:
        """AH=13h AL=1 of the 5 characters at 0000:6000h in attribute 4Eh from DX on page 0."""
        return (b'\x31\xC0\x8E\xC0\xBD\x00\x60\xB3\x4E'    # xor ax,ax ; mov es,ax ; mov bp,6000h ; mov bl,4Eh
                + i10x(0x13, al=1, bh=0, cx=5, dx=dx) + b'\xF4')

    def cell(row: int, col: int) -> bytes:
        """Character and attribute at row, column of page 0 (40 columns)."""
        return m.mem(0xB8000 + 2 * (row * 40 + col), 2)

    def chars(row: int, cols: range) -> bytes:
        """The characters of row at cols."""
        return b''.join(cell(row, c)[:1] for c in cols)

    m.far_call(string(0x0326))
    got = chars(3, range(37, 40)) + chars(4, range(0, 4))
    check(got == b'DabcdeE', 'mode 01h: AH=13h from row 3 column 38: %r, expected D, ab, then cde on row 4, '
          'then E (B0E-5)' % got)
    check(cell(4, 2) == b'e\x4E' and cell(5, 0) == b'F\x07', 'mode 01h: AH=13h: %r %r, expected e in 4Eh, F'
          % (cell(4, 2), cell(5, 0)))
    check(m.mem(0x450, 2) == b'\x03\x04', 'mode 01h: AH=13h AL=1 left the cursor %r, expected row 4 column 3'
          % m.mem(0x450, 2))
    # from row 24 column 38: c wraps below the last row, the page scrolls up a line (B13-6)
    m.far_call(string(0x1826))
    got = chars(23, range(37, 40)) + chars(24, range(0, 3))
    check(got == b'Yabcde' and cell(24, 3) == b' \x07' and chars(0, range(1)) == b'B',
          'mode 01h: AH=13h from row 24 column 38: rows 23-24 %r, row 24 column 3 %r, row 0 %r, expected Y ab '
          'cde, a blank in 07h, B (B13-6)' % (got, cell(24, 3), cell(0, 0)))
    check(m.mem(0x450, 2) == b'\x03\x18', 'mode 01h: AH=13h on the last row left the cursor %r, expected row 24 '
          'column 3' % m.mem(0x450, 2))


def sizes_rows(m: Recorder, scan: int, rows: int) -> None:
    """t_int10_sizes in mode 03h at 350 (scan = 1) or 400 lines (2) with the 8x8 font (AX=1112h):
    rows text rows. The clear with DX=184Fh blanks rows 0-24 only, DX=FFFFh with AL = 1 scrolls
    every row up (the bottom taken at the last row: open question 11), AL above the window's height
    blanks it as AL = 0 (B06-2, open question 10), and AH=0Eh on the last row scrolls the whole page (B0E-10)."""
    m.far_call(bytes([0xB3, 0x30]) + i10x(0x12, al=scan) + b'\xB8\x03\x00\xCD\x10'
               + bytes([0xB3, 0x00]) + i10x(0x11, al=0x12) + b'\xF4')
    last = m.mem(0x484, 1)[0]
    check(last == rows - 1, '%d rows: 0040:0084h = %d after AX=1112h, expected %d' % (rows, last, rows - 1))
    size = 2 * 80 * rows

    def row(r: int) -> bytes:
        """The 80 cells of row r of page 0."""
        return m.mem(0xB8000 + 160 * r, 160)

    data = text_rows(m, 80, rows)
    m.far_call(i10x(0x06, al=0, bh=0x1E, cx=0x0000, dx=0x184F) + b'\xF4')
    check(m.mem(0xB8000, 25 * 160) == b' \x1E' * 2000 and m.mem(0xB8000 + 25 * 160, 0x4000 - 25 * 160)
          == data[25 * 160:], '%d rows: AX=0600h DX=184Fh did not blank rows 0-24 alone' % rows)
    data = text_rows(m, 80, rows)
    m.far_call(i10x(0x06, al=1, bh=0x2F, cx=0x0000, dx=0xFFFF) + b'\xF4')
    check(m.mem(0xB8000, size - 160) == data[160:size] and row(rows - 1) == b' \x2F' * 80
          and m.mem(0xB8000 + size, 0x4000 - size) == data[size:],
          '%d rows: AX=0601h DX=FFFFh did not scroll rows 1-%d up and blank row %d in 2Fh alone (B06-4, '
          'open question 11)'
          % (rows, rows - 1, rows - 1))
    data = text_rows(m, 80, rows)
    m.far_call(i10x(0x07, al=0xC8, bh=0x4E, cx=0x0A05, dx=0x0C14) + b'\xF4')   # 200 lines, rows 10-12
    want = [bytearray(data[160 * r:160 * r + 160]) for r in range(rows)]
    for r in (10, 11, 12):
        want[r][10:42] = b' \x4E' * 16          # columns 5-20 blank in 4Eh
    bad = [r for r in range(rows) if row(r) != want[r]]
    check(not bad, '%d rows: AX=07C8h on rows 10-12, columns 5-20 did not blank the window alone: rows %s '
          '(open question 10)' % (rows, bad))
    # X in the last cell wraps below the last row (one scroll), the LF scrolls again
    data = text_rows(m, 80, rows)
    m.far_call(i10x(0x02, dx=(rows - 1) << 8 | 79) + i10x(0x0E, al=ord('X')) + i10x(0x0E, al=0x0A) + b'\xF4')
    check(m.mem(0xB8000, size - 480) == data[320:size - 160]
          and row(rows - 3) == data[size - 160:size - 2] + b'X\x07'
          and m.mem(0xB8000 + size - 320, 320) == b' \x07' * 160, '%d rows: AH=0Eh past the last cell, then LF: '
          'the page did not scroll up two lines (B0E-10)' % rows)
    check(m.mem(0x450, 2) == bytes([0, rows - 1]), '%d rows: AH=0Eh left the cursor %r, expected row %d column 0'
          % (rows, m.mem(0x450, 2), rows - 1))


def sizes_mode13(m: Recorder) -> None:
    """t_int10_sizes in mode 13h (40x25 cells of 8x8 pixels): AX=0600h DX=184Fh and DX=FFFFh fill the
    whole screen with BH, and AL = 1 with DX=FFFFh scrolls it up a row (B06-6, B06-7, open question 11)."""
    m.far_call(b'\xB8\x13\x00\xCD\x10\xF4')
    if m.mem(0x449, 1)[0] != 0x13:
        raise Skip('no mode 13h yet')
    for dx, colour in ((0x184F, 0x2C), (0xFFFF, 0x5A)):
        m.far_call(i10x(0x06, al=0, bh=colour, cx=0x0000, dx=dx) + b'\xF4')
        screen = m.mem(0xA0000, 64000)
        check(screen == bytes([colour]) * 64000, 'mode 13h: AX=0600h DX=%04Xh did not fill the screen with %02Xh: '
              '%d pixels differ' % (dx, colour, sum(1 for p in screen if p != colour)))
    m.mu.mem_write(0xA0000 + 8 * 320, b'\x11' * 2560)          # row 1
    m.mu.mem_write(0xA0000 + 24 * 8 * 320, b'\x77' * 2560)     # row 24
    m.far_call(i10x(0x06, al=1, bh=0x33, cx=0x0000, dx=0xFFFF) + b'\xF4')
    check(m.mem(0xA0000, 2560) == b'\x11' * 2560 and m.mem(0xA0000 + 23 * 2560, 2560) == b'\x77' * 2560
          and m.mem(0xA0000 + 24 * 2560, 2560) == b'\x33' * 2560, 'mode 13h: AX=0601h DX=FFFFh did not scroll '
          'the screen up a row and fill row 24 with 33h (B06-7, open question 11)')


def t_int10_chars(c: Ctx) -> None:
    """In mode 03h: AH=09h writes CX cells from the cursor across the row end without moving it,
    AH=0Ah keeps the attributes, AH=08h reads a cell, control codes are written as characters,
    and page 1 is written and read while page 0 shows; AH=06h, 07h, 09h, 0Ah, 0Eh and 13h set SR02 =
    0Fh back to 03h and leave the sequencer index as the caller set it (CONV-9)."""
    m, _ = c.hooked()
    m.far_call(b'\xB8\x03\x00\xCD\x10\xF4')
    if m.mem(0x449, 1)[0] != 3:
        raise Skip('no mode 03h set yet')

    def cell(off: int) -> bytes:
        """Character and attribute at offset off of B800h."""
        return m.mem(0xB8000 + off, 2)

    def at(row: int, col: int) -> int:
        """The offset of row, column in page 0 (80 columns)."""
        return 2 * (row * 80 + col)

    m.far_call(i10x(0x02, dx=0x0A4E) + bytes([0xB3, 0x4E]) + i10x(0x09, al=ord('Q'), cx=5) + b'\xF4')
    want = [(10, 78), (10, 79), (11, 0), (11, 1), (11, 2)]
    check(all(cell(at(r, cl)) == b'Q\x4E' for r, cl in want), 'AH=09h: %r' % [cell(at(r, cl)) for r, cl in want])
    check(cell(at(11, 3)) == b' \x07', 'AH=09h wrote past CX cells')
    check(m.mem(0x450, 2) == b'\x4E\x0A', 'AH=09h moved the cursor')
    m.far_call(bytes([0xB3, 0x17]) + i10x(0x0A, al=ord('R'), cx=2) + b'\xF4')
    check(cell(at(10, 78)) == b'R\x4E' and cell(at(10, 79)) == b'R\x4E' and cell(at(11, 0)) == b'Q\x4E',
          'AH=0Ah: %r %r %r' % (cell(at(10, 78)), cell(at(10, 79)), cell(at(11, 0))))
    m.far_call(i10x(0x08) + b'\xF4')
    ax = m.mu.reg_read(UC_X86_REG_EAX) & 0xFFFF
    check(ax == 0x4E52, 'AH=08h: AX %04X, expected 4E52h' % ax)
    m.far_call(bytes([0xB3, 0x07]) + i10x(0x09, al=0x0D, cx=1) + b'\xF4')
    check(cell(at(10, 78)) == b'\x0D\x07', 'AH=09h did not write 0Dh as a character')
    m.far_call(i10x(0x02, bh=1, dx=0x0000) + bytes([0xB3, 0x1F]) + i10x(0x09, al=ord('P'), bh=1, cx=1)
               + i10x(0x08, bh=1) + b'\xF4')
    ax = m.mu.reg_read(UC_X86_REG_EAX) & 0xFFFF
    check(cell(0x1000) == b'P\x1F' and ax == 0x1F50, 'page 1: cell %r, AH=08h %04X' % (cell(0x1000), ax))
    check(m.mem(0x462, 1)[0] == 0, 'writing page 1 changed the active page')
    # a caller (the Award POST) left SR02 = 0Fh: each text write sets 03h again, or plane 2, the
    # font, would be written too; and a program that set the sequencer index for its own writes
    # finds it as it left it (CONV-9; the dirty side's finding of 28 November 2026, issue #189)
    m.mu.mem_write(0x6000, b'S')
    writes = {'AH=09h': i10x(0x09, al=ord('S'), cx=1), 'AH=0Ah': i10x(0x0A, al=ord('S'), cx=1),
              'AH=0Eh': i10x(0x0E, al=ord('S')), 'AH=06h': i10x(0x06, al=1, dx=0x184F),
              'AH=07h': i10x(0x07, al=1, dx=0x184F),
              'AH=13h': b'\x31\xC0\x8E\xC0\xBD\x00\x60\xB3\x07' + i10x(0x13, cx=1)}  # ES:BP = 0000:6000h
    for what, code in writes.items():
        # mov dx,3C4h ; mov ax,0F02h ; out dx,ax ; mov al,1Dh ; out dx,al: SR02 = 0Fh, index 1Dh
        m.far_call(b'\xBA\xC4\x03\xB8\x02\x0F\xEF\xB0\x1D\xEE' + code + b'\xF4')
        check(m.r['seq'].get(2) == 0x03, '%s left SR02 %02Xh, expected 03h' % (what, m.r['seq'].get(2, 0)))
        check(m.r['si'] == 0x1D, '%s left the sequencer index %02Xh, expected 1Dh as set (CONV-9)'
              % (what, m.r['si']))


def t_int10_font(c: Ctx) -> None:
    """AH=00h loads the same font into plane 2 when a program left GR01 (set/reset), GR03 (XOR) and
    GR08 (bit mask) changed."""
    m, _ = c.hooked()
    m.far_call(b'\xB8\x03\x00\xCD\x10\xF4')
    if m.mem(0x449, 1)[0] != 3:
        raise Skip('no mode 03h set yet')
    clean = bytes(m.planes[2][0:0x2000])         # the font as a mode set with the GR defaults loads it
    # a program (VGASHOW) left GR01 = 0Fh (set/reset on), GR03 = 18h (XOR), GR08 = 10h (bit mask):
    # mov dx,3CEh ; mov ax,0F01h ; out dx,ax ; mov ax,1803h ; out dx,ax ; mov ax,1008h ; out dx,ax ;
    # mov ax,0003h ; int 10h ; hlt
    m.far_call(b'\xBA\xCE\x03\xB8\x01\x0F\xEF\xB8\x03\x18\xEF\xB8\x08\x10\xEF'
               b'\xB8\x03\x00\xCD\x10\xF4')
    font = bytes(m.planes[2][0:0x2000])
    bad = [i // 32 for i in range(0, 0x2000, 32) if font[i:i + 32] != clean[i:i + 32]]
    check(not bad, 'mode 03h after GR01/03/08 left changed: %d glyphs differ, first %s'
          % (len(bad), ['%02Xh' % g for g in bad[:4]]))
    check(clean[0x41 * 32:0x41 * 32 + 16] != bytes(16), "glyph 41h ('A') is empty")


# mode: columns, buffer, CRTC port, 0040:0065h, equipment bits 5-4, MISC at 400 and 350 lines
MODES = {0x00: (40, 0xB8000, 0x3D4, 0x2C, 0x20, 0x67, 0xA3),
         0x01: (40, 0xB8000, 0x3D4, 0x28, 0x20, 0x67, 0xA3),
         0x02: (80, 0xB8000, 0x3D4, 0x2D, 0x20, 0x67, 0xA3),
         0x03: (80, 0xB8000, 0x3D4, 0x29, 0x20, 0x67, 0xA3),
         0x07: (80, 0xB0000, 0x3B4, 0x29, 0x30, 0x66, 0xA6)}


def t_int10_modes(c: Ctx) -> None:
    """AH=00h sets modes 00h-03h and 07h at 400 and 350 lines (0040:0089h bits 7, 4): AH=0Fh,
    columns, CRTC port, 0040:0065h, character height, equipment bits 5-4, MISC, and the buffer
    (B800h or B000h) cleared to 0720h; mode 07h at 350 lines is 9x14 (MISC A6h, SR01 bit 0 = 0)."""
    m, _ = c.hooked()
    vga = m.mem(0x489, 1)[0]
    try:
        for lines in (400, 350):
            # the scan line choice for the next mode sets: 0040:0089h bit 4 = 1 for 400 lines,
            # bits 7 and 4 = 0 for 350 (BDA-16)
            m.mu.mem_write(0x489, bytes([vga & 0x6F | (0x10 if lines == 400 else 0)]))
            for mode, (cols, buf, port, cga, equip, misc4, misc3) in MODES.items():
                m.mu.mem_write(buf, b'\x55\xAA' * 8)          # not blanks: the mode set must clear it
                # mov ax,00mmh ; int 10h ; mov ah,0Fh ; int 10h ; hlt
                m.far_call(bytes([0xB8, mode, 0x00, 0xCD, 0x10, 0xB4, 0x0F, 0xCD, 0x10, 0xF4]))
                ax = m.mu.reg_read(UC_X86_REG_AX)
                what = 'mode %02Xh at %d lines' % (mode, lines)
                check(ax == cols << 8 | mode, '%s: AH=0Fh AX %04X' % (what, ax))
                check(struct.unpack('<H', m.mem(0x463, 2))[0] == port, '%s: CRTC port %r' % (what, m.mem(0x463, 2)))
                check(m.mem(0x465, 1)[0] == cga, '%s: 0040:0065h %02Xh, expected %02Xh'
                      % (what, m.mem(0x465, 1)[0], cga))
                height = 16 if lines == 400 else 14
                check(m.mem(0x485, 1)[0] == height, '%s: character height %d' % (what, m.mem(0x485, 1)[0]))
                check(m.mem(0x410, 1)[0] & 0x30 == equip, '%s: equipment %02Xh' % (what, m.mem(0x410, 1)[0]))
                misc = misc4 if lines == 400 else misc3
                check(m.r['misc'] == misc, '%s: MISC %02Xh, expected %02Xh' % (what, m.r['misc'], misc))
                check(m.mem(buf, 16) == b'\x20\x07' * 8, '%s: buffer %05Xh not cleared' % (what, buf))
                if mode == 0x07:                         # 9 dots wide at 350 and 400 lines (MODE-12)
                    check(m.r['seq'].get(1, 0) & 1 == 0, '%s: SR01 %02Xh, 8 dots' % (what, m.r['seq'].get(1, 0)))
    finally:
        # back to POST's state, mode 03h at 400 lines, for the tests that follow
        m.mu.mem_write(0x489, bytes([vga]))
        m.far_call(b'\xB8\x03\x00\xCD\x10\xF4')


KEEP_MODES = (0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07, 0x0D, 0x0E, 0x0F, 0x10, 0x11, 0x12, 0x13)
TEXT_MODES = (0x00, 0x01, 0x02, 0x03, 0x07)


def _vram_pattern(m: Recorder) -> bytes:
    """Video memory filled with a pattern no mode set writes (each byte its offset's low bits XOR
    5Ah); returns it."""
    m.sync()
    pat = bytes((i * 7 ^ 0x5A) & 0xFF for i in range(256)) * (len(m.vram) // 256)
    m.vram[:] = pat
    m.reload_window()
    return pat


def t_int10_modeset(c: Ctx) -> None:
    """AH=00h paths beyond the plain mode set. AL bit 7 (B00-4, B00-6, B0F-2) in every standard mode:
    video memory kept (in the text modes planes 0 and 1; plane 2 takes the font), 0040:0049h the
    mode, 0040:0087h bit 7 set and AH=0Fh AL with bit 7; the same mode without bit 7 clears both.
    AH=12h BL=31h AL=01h (B12.31-2): a mode set keeps AR00-AR0F, AR11 and the DAC; with AL=00h the
    next mode set loads the defaults again. Mode numbers the ROM does not have (B00-23: 08h-0Ch,
    14h-3Fh and other vendors' 54h-5Fh where the ROM has no mode): the registers, the BIOS data,
    video memory and the DAC unchanged, AH=0Fh still the old mode."""
    m, _ = c.hooked()
    for mode in KEEP_MODES:
        m.int10(mode)
        pat = _vram_pattern(m)
        m.int10(0x80 | mode)
        m.sync()
        what = 'AX=00%02Xh' % (0x80 | mode)
        if mode in TEXT_MODES:
            kept = all(m.vram[i::4] == pat[i::4] for i in (0, 1))
        else:
            kept = m.vram == pat
        check(kept, '%s: video memory not kept (%s)' % (what, 'planes 0 and 1' if mode in TEXT_MODES else 'all'))
        al = m.int10(0x0F00)['ax'] & 0xFF
        check(m.mem(0x449, 1)[0] == mode and m.mem(0x487, 1)[0] & 0x80 and al == 0x80 | mode,
              '%s: 0049h %02Xh, 0087h %02Xh, AH=0Fh AL %02Xh (B00-4, B0F-2)' % (what, m.mem(0x449, 1)[0],
                                                                                 m.mem(0x487, 1)[0], al))
        m.int10(mode)
        al = m.int10(0x0F00)['ax'] & 0xFF
        check(not m.mem(0x487, 1)[0] & 0x80 and al == mode, 'AX=00%02Xh after %s: 0087h %02Xh, AH=0Fh AL %02Xh'
              % (mode, what, m.mem(0x487, 1)[0], al))
    _modeset_palette(m)
    _modeset_unknown(m)


def _modeset_palette(m: Recorder) -> None:
    """t_int10_modeset, AH=12h BL=31h: palette loading off keeps AR00-AR0F, AR11 and the DAC over a
    mode set of 03h and of 12h; on again, the defaults come back."""
    for mode in (0x03, 0x12):
        m.int10(mode)
        default = [m.r['atc'].get(i, 0) for i in range(16)], m.r['atc'].get(0x11, 0), m.dac_bytes()
        check(m.int10(0x1201, bx=0x31)['ax'] & 0xFF == 0x12, 'AX=1201h BL=31h: AL not 12h')
        own = [(i * 5 + 3) & 0x3F for i in range(16)]
        for i, v in enumerate(own):
            m.int10(0x1000, bx=v << 8 | i)
        m.int10(0x1001, bx=0x2A00)
        m.int10(0x1010, bx=1, cx=0x0A0B, dx=0x0C00)        # DAC entry 1 = 0Ch, 0Bh, 0Ah
        before = [m.r['atc'].get(i, 0) for i in range(16)], m.r['atc'].get(0x11, 0), m.dac_bytes()
        m.int10(mode)
        after = [m.r['atc'].get(i, 0) for i in range(16)], m.r['atc'].get(0x11, 0), m.dac_bytes()
        check(after == before, 'mode %02Xh with palette loading off: %s changed (B12.31-2)'
              % (mode, ', '.join(n for n, a, b in zip(('AR00-AR0F', 'AR11', 'the DAC'), after, before) if a != b)))
        m.int10(0x1200, bx=0x31)
        m.int10(mode)
        after = [m.r['atc'].get(i, 0) for i in range(16)], m.r['atc'].get(0x11, 0), m.dac_bytes()
        check(after == default, 'mode %02Xh with palette loading on again: %s not the defaults'
              % (mode, ', '.join(n for n, a, b in zip(('AR00-AR0F', 'AR11', 'the DAC'), after, default) if a != b)))


def _modeset_unknown(m: Recorder) -> None:
    """t_int10_modeset, B00-23: AH=00h with a number the ROM does not have changes nothing. The ROM's
    own extended numbers (AH=0Fh after each VESA mode it lists, S3M-1, and 49h, 4Bh) are left out."""
    own = {0x49, 0x4B}
    for mode in range(0x100, 0x120):
        if m.int10(0x4F02, bx=mode)['ax'] == 0x004F:
            own.add(m.int10(0x0F00)['ax'] & 0x7F)
    m.int10(0x0003)
    m.int10(0x0200, dx=0x0A05)                          # the cursor at row 10, column 5
    m.int10(0x0E41)
    for n in [*range(0x08, 0x0D), *range(0x14, 0x40), *range(0x54, 0x60)]:
        if n in own:
            continue
        m.sync()
        before = m.snapshot(), m.mem(0x400, 0x100), bytes(m.vram), m.dac_bytes(), dict(m.r['crtc']), dict(m.r['seq'])
        m.int10(n)
        m.sync()
        after = m.snapshot(), m.mem(0x400, 0x100), bytes(m.vram), m.dac_bytes(), dict(m.r['crtc']), dict(m.r['seq'])
        ax = m.int10(0x0F00)['ax']
        diff = [w for w, a, b in zip(('the VGA registers', 'the BIOS data', 'video memory', 'the DAC',
                                      'the CRTC registers', 'the sequencer'), after, before) if a != b]
        check(not diff and ax == 0x5003, 'AX=00%02Xh, a mode the ROM does not have: %s changed, AH=0Fh AX %04X '
              '(B00-23)' % (n, ', '.join(diff) or 'nothing', ax))


def t_int10_string(c: Ctx) -> None:
    """In mode 03h: AH=13h writes a string with attribute BL (AL=0, the cursor unchanged) and with
    attribute bytes (AL=3, the cursor left after it); CR and LF act and are not written, a wrap
    on the last row scrolls, page 1 is written while page 0 shows."""
    m, _ = c.hooked()
    m.far_call(b'\xB8\x03\x00\xCD\x10\xF4')   # mov ax,0003h ; int 10h ; hlt: a clear page 0

    def cell(off: int) -> bytes:
        """Character and attribute at offset off of B800h."""
        return m.mem(0xB8000 + off, 2)

    def at(row: int, col: int) -> int:
        """The offset of row, column in page 0 (80 columns)."""
        return 2 * (row * 80 + col)

    STR = 0x6000                                 # the string, at 0000:6000h

    def call(al: int, bh: int, bl: int, cx: int, dx: int, data: bytes) -> None:
        """INT 10h AH=13h with the string data at ES:BP = 0000:6000h."""
        m.mu.mem_write(STR, data)
        m.far_call(b'\x31\xC0\x8E\xC0'           # xor ax,ax ; mov es,ax
                   + bytes([0xBD]) + struct.pack('<H', STR) + bytes([0xB3, bl])   # mov bp ; mov bl
                   + i10x(0x13, al=al, bh=bh, cx=cx, dx=dx) + b'\xF4')

    # AL=0: attribute BL for every character, CR and LF act and are not written (CX counts
    # them, B13-4), and the cursor (set to 0101h first) does not move (B13-7)
    m.far_call(i10x(0x02, dx=0x0101) + b'\xF4')
    call(0, 0, 0x1E, 5, 0x0305, b'Ab\r\nC')
    check(cell(at(3, 5)) == b'A\x1E' and cell(at(3, 6)) == b'b\x1E', 'AL=0: %r %r'
          % (cell(at(3, 5)), cell(at(3, 6))))
    check(cell(at(3, 7)) == b' \x07' and cell(at(4, 0)) == b'C\x1E', 'AL=0: CR LF %r %r'
          % (cell(at(3, 7)), cell(at(4, 0))))
    check(m.mem(0x450, 2) == b'\x01\x01', 'AL=0 moved the cursor: %r' % m.mem(0x450, 2))
    # AL=3: an attribute byte after each character but not after LF (B13-3); X in the last
    # column, Y wraps to the next row, LF keeps the column (B0E-7), so Z is at row 12 column 1;
    # the cursor is left after Z
    call(3, 0, 0x00, 4, 0x0A4F, b'X\x4FY\x2F\nZ\x1F')
    check(cell(at(10, 79)) == b'X\x4F' and cell(at(11, 0)) == b'Y\x2F' and cell(at(12, 1)) == b'Z\x1F',
          'AL=3: %r %r %r' % (cell(at(10, 79)), cell(at(11, 0)), cell(at(12, 1))))
    check(m.mem(0x450, 2) == b'\x02\x0C', 'AL=3: cursor %r, expected row 12 column 2' % m.mem(0x450, 2))
    # AL=1 in the last cell: Q wraps below the last row, the page scrolls up one line (B13-6),
    # and the marker L in row 24 moves to row 23
    m.mu.mem_write(0xB8000 + at(24, 0), b'L\x07')
    call(1, 0, 0x70, 2, 0x184F, b'PQ')
    check(cell(at(23, 79)) == b'P\x70' and cell(at(24, 0)) == b'Q\x70' and cell(at(23, 0)) == b'L\x07',
          'wrap on the last row: %r %r %r' % (cell(at(23, 79)), cell(at(24, 0)), cell(at(23, 0))))
    check(m.mem(0x450, 2) == b'\x01\x18', 'AL=1: cursor %r, expected row 24 column 1' % m.mem(0x450, 2))
    # BH=1: the string goes to page 1 (B800:1000h) and its cursor (0040:0052h), while page 0
    # stays the active page (B13-5)
    call(1, 1, 0x1F, 2, 0x0000, b'Pg')
    check(cell(0x1000) == b'P\x1F' and cell(0x1002) == b'g\x1F', 'page 1: %r %r'
          % (cell(0x1000), cell(0x1002)))
    check(m.mem(0x452, 2) == b'\x02\x00' and m.mem(0x462, 1)[0] == 0,
          'page 1: cursor %r, active page %d' % (m.mem(0x452, 2), m.mem(0x462, 1)[0]))

def t_int10_ident(c: Ctx) -> None:
    """AH=04h returns AH = 00h (no light pen, the rest as given); AH=12h BL=10h returns BX = 0003h
    and CX from 0040:0088h (0009h), AH kept; AH=12h BL=36h turns the screen off and on (SR01 bit
    5 only, AL = 12h, the sequencer index kept); AX=1A00h returns AL = 1Ah, BX = 0008h; other BL
    and AL come back as given."""
    m, _ = c.hooked()
    m.far_call(b'\xB8\x03\x00\xCD\x10\xF4')           # mode 03h: the CRTC at 3D4h

    def call(ax: int, bx: int) -> tuple[int, int, int]:
        """INT 10h with AX, BX and CX = 1234h; the returned AX, BX, CX."""
        m.far_call(bytes([0xB8]) + struct.pack('<H', ax) + bytes([0xBB]) + struct.pack('<H', bx)
                   + b'\xB9\x34\x12\xCD\x10\xF4')
        ax, bx, cx = (m.mu.reg_read(r) & 0xFFFF for r in (UC_X86_REG_EAX, UC_X86_REG_EBX,
                                                           UC_X86_REG_ECX))
        return ax, bx, cx

    ax, bx, cx = call(0x1200, 0xFF10)            # BH = FFh: a caller's test that BH changed
    check(bx == 0x0003 and cx == 0x0009 and ax >> 8 == 0x12,
          'AH=12h BL=10h: AX %04X BX %04X CX %04X, expected AH 12h, BX 0003h, CX 0009h' % (ax, bx, cx))
    ax, bx, cx = call(0x1200, 0xFF20)            # BL=20h: returns nothing, every register as given
    check(ax == 0x1200 and bx == 0xFF20 and cx == 0x1234,
          'AH=12h BL=20h changed AX %04X BX %04X CX %04X' % (ax, bx, cx))
    ax, bx, cx = call(0x04AA, 0x5678)            # AH=04h: no light pen (M1-LPEN)
    check(ax == 0x00AA and bx == 0x5678 and cx == 0x1234,
          'AH=04h: AX %04X BX %04X CX %04X, expected AX 00AAh, the rest as given' % (ax, bx, cx))
    sr = m.r['seq']
    sr01 = sr.get(1, 0)
    m.far_call(b'\xBA\xC4\x03\xB0\x04\xEE\xF4')     # mov dx,3C4h ; mov al,04h ; out dx,al: index 4
    ax, bx, cx = call(0x1201, 0x0036)            # screen off
    check(ax & 0xFF == 0x12 and sr.get(1, 0) == sr01 | 0x20 and m.r['si'] == 4,
          'AH=12h BL=36h AL=01h: AL %02Xh, SR01 %02Xh (was %02Xh), index %02Xh'
          % (ax & 0xFF, sr.get(1, 0), sr01, m.r['si']))
    ax, bx, cx = call(0x1200, 0x0036)            # screen on
    check(ax & 0xFF == 0x12 and sr.get(1, 0) == sr01 & ~0x20,
          'AH=12h BL=36h AL=00h: AL %02Xh, SR01 %02Xh' % (ax & 0xFF, sr.get(1, 0)))
    ax, bx, cx = call(0x1202, 0x0036)            # AL=02h: undefined, as given
    check(ax == 0x1202 and sr.get(1, 0) == sr01 & ~0x20, 'AH=12h BL=36h AL=02h: AX %04X' % ax)
    ax, bx, cx = call(0x1A00, 0xFFFF)
    check(ax & 0xFF == 0x1A and bx == 0x0008, 'AX=1A00h: AX %04X BX %04X, expected AL 1Ah, BX 0008h'
          % (ax, bx))
    ax, bx, cx = call(0x1A02, 0xFFFF)            # AL=02h: unsupported, as given (B1A-1)
    check(ax == 0x1A02 and bx == 0xFFFF, 'AX=1A02h: AX %04X BX %04X, expected as given' % (ax, bx))


def t_int10_alt(c: Ctx) -> None:
    """AH=12h BL=30h-34h: AL = 12h; 30h the scan line bits of 0040:0089h (and 350 lines at the next
    mode set: 0040:0085h = 14), 31h palette loading (bit 3: the DAC kept by a mode set), 32h
    46E8h = 00h, 08h (and 3C3h = 00h at off), 33h grey summing (bit 1: DAC entry 1 is 05,05,05
    after a mode set), 34h 0040:0087h bit 0; an undefined AL comes back as given."""
    m, _ = c.hooked()

    def bda(a: int) -> int:
        """The BIOS data byte 0040:a."""
        return m.mem(0x400 + a, 1)[0]

    def alt(bl: int, al: int) -> int:
        """INT 10h AH=12h with BL, AL; the returned AL."""
        m.far_call(bytes([0xB3, bl, 0xB8, al, 0x12, 0xCD, 0x10, 0xF4]))
        return m.mu.reg_read(UC_X86_REG_AX) & 0xFF

    def mode3() -> None:
        """INT 10h AX=0003h."""
        m.far_call(b'\xB8\x03\x00\xCD\x10\xF4')

    saved = bda(0x89), bda(0x88), bda(0x87)
    try:
        check(alt(0x30, 1) == 0x12 and bda(0x89) & 0x90 == 0x00 and bda(0x88) & 0x0F == 0x09,
              'BL=30h AL=01h: 0089h %02Xh 0088h %02Xh' % (bda(0x89), bda(0x88)))
        mode3()
        check(bda(0x85) == 14, 'BL=30h AL=01h, then mode 03h: character height %d, expected 14' % bda(0x85))
        check(alt(0x30, 0) == 0x12 and bda(0x89) & 0x90 == 0x80 and bda(0x88) & 0x0F == 0x08,
              'BL=30h AL=00h: 0089h %02Xh 0088h %02Xh' % (bda(0x89), bda(0x88)))
        check(alt(0x30, 2) == 0x12 and bda(0x89) & 0x90 == 0x10, 'BL=30h AL=02h: 0089h %02Xh' % bda(0x89))
        check(alt(0x30, 3) == 0x03 and bda(0x89) & 0x90 == 0x10, 'BL=30h AL=03h was not returned as given')
        m.dac[1] = [1, 2, 3]
        check(alt(0x31, 1) == 0x12 and bda(0x89) & 0x08, 'BL=31h AL=01h: 0089h %02Xh' % bda(0x89))
        mode3()
        check(m.dac[1] == [1, 2, 3], 'palette loading off, a mode set changed DAC entry 1: %s' % m.dac[1])
        check(alt(0x31, 0) == 0x12 and not bda(0x89) & 0x08, 'BL=31h AL=00h: 0089h %02Xh' % bda(0x89))
        check(alt(0x33, 0) == 0x12 and bda(0x89) & 0x02, 'BL=33h AL=00h: 0089h %02Xh' % bda(0x89))
        mode3()
        check(m.dac[1] == [5, 5, 5], 'grey summing on: DAC entry 1 %s, expected 05,05,05' % m.dac[1])
        check(alt(0x33, 1) == 0x12 and not bda(0x89) & 0x02, 'BL=33h AL=01h: 0089h %02Xh' % bda(0x89))
        mode3()
        check(m.dac[1] == [0, 0, 0x2A], 'grey summing off again: DAC entry 1 %s' % m.dac[1])
        n, n3 = len(m.p46e8), len(m.p3c3)
        check(alt(0x32, 1) == 0x12 and alt(0x32, 0) == 0x12 and m.p46e8[n:] == [0x00, 0x08],
              'BL=32h AL=01h, 00h: 46E8h writes %s, expected 00h, 08h' % m.p46e8[n:])
        check(m.p3c3[n3:] == [0x00],
              'BL=32h AL=01h, 00h: 3C3h writes %s, expected 00h (off) only (issue #58)' % m.p3c3[n3:])
        check(alt(0x34, 1) == 0x12 and bda(0x87) & 0x01, 'BL=34h AL=01h: 0087h %02Xh' % bda(0x87))
        check(alt(0x34, 0) == 0x12 and not bda(0x87) & 0x01, 'BL=34h AL=00h: 0087h %02Xh' % bda(0x87))
        check(alt(0x34, 2) == 0x02, 'BL=34h AL=02h was not returned as given')
    finally:
        for a, v in zip((0x89, 0x88, 0x87), saved):
            m.mu.mem_write(0x400 + a, bytes([v]))
        mode3()


def t_int10_mode12(c: Ctx) -> None:
    """AX=0012h (640x480, 16 colours): AH=0Fh, the BIOS data (80x30, 8x16 cells, page length A000h,
    0065h = 1Eh, 0066h = 3Fh, cursor shape 0), MISC E3h, the four planes cleared, INT 43h at the
    ROM 8x16 font; AH=09h draws the glyph in colour BL (CX cells, background 0, the cursor kept),
    BL bit 7 XORs it away again; AH=0Eh draws and moves the cursor, a line feed on the last row
    scrolls the screen up; AH=06h fills a window with colour BH (FFh in its planes, 00h in the
    others, nothing outside), and AH=06h/07h scroll it; AH=13h draws a string, which AH=08h reads
    back (00h from a blank cell); SR02, GR03, GR05, GR08 and the indexes come back as the caller
    left them."""
    m, _ = c.hooked()
    try:
        mode12(m)
    finally:
        m.far_call(b'\xB8\x03\x00\xCD\x10\xF4')   # back to mode 03h for the tests that follow


def mode12(m: Recorder) -> None:
    """The checks of t_int10_mode12 (its entry in the module docstring)."""
    m.planes = [b'\x55' * 0x10000] * 4           # not 0: the mode set must clear the planes
    m.far_call(b'\xB8\x12\x00\xCD\x10\xB4\x0F\xCD\x10\xF4')   # mov ax,0012h ; int 10h ; mov ah,0Fh ; int 10h
    ax = m.mu.reg_read(UC_X86_REG_AX)
    if ax == 0x0F12:
        raise Skip('no mode 12h yet (AH=00h came back as given)')
    check(ax == 0x5012, 'AH=0Fh after AX=0012h: AX %04X, expected 5012h' % ax)

    def bda(a: int, n: int = 1) -> int:
        """The BIOS data at 0040:a, n bytes."""
        return int.from_bytes(m.mem(0x400 + a, n), 'little')

    got = (bda(0x4A, 2), bda(0x84), bda(0x85, 2), bda(0x4C, 2), bda(0x65), bda(0x66), bda(0x60, 2),
           bda(0x10) & 0x30, m.r['misc'])
    want = (80, 29, 16, 0xA000, 0x1E, 0x3F, 0, 0x20, 0xE3)
    check(got == want, 'columns, last row, height, page length, 0065h, 0066h, cursor shape, '
          'equipment, MISC: %s, expected %s' % (['%X' % v for v in got], ['%X' % v for v in want]))
    check(all(m.planes[p][i] == 0 for p in range(4) for i in range(0, 0x10000, 0x101)),
          'the planes are not cleared')
    off, seg = struct.unpack('<HH', m.mem(0x10C, 4))
    font = m.mem(seg * 16 + off, 4096)
    check(seg == 0xC000 and font[0x41 * 16:0x42 * 16] != bytes(16),
          'INT 43h %04X:%04X is not the ROM 8x16 font' % (seg, off))

    def cell(p: int, row: int, col: int) -> bytes:
        """The 16 bytes of plane p in the cell at row, column (80 bytes a line, 16 lines a row)."""
        return bytes(m.planes[p][row * 1280 + col + 80 * i] for i in range(16))

    def drawn(row: int, col: int, ch: int, colour: int) -> bool:
        """The cell holds glyph ch in colour, on colour 0."""
        g = font[ch * 16:ch * 16 + 16]
        return all(cell(p, row, col) == (g if colour >> p & 1 else bytes(16)) for p in range(4))

    def solid(row: int, col: int, colour: int) -> bool:
        """Every pixel of the cell has colour."""
        return all(cell(p, row, col) == (b'\xFF' if colour >> p & 1 else b'\x00') * 16 for p in range(4))

    def bl(v: int) -> bytes:
        """mov bl, v"""
        return bytes([0xB3, v])

    # AH=09h: 'A' in colour 0Eh, 3 cells from row 2 column 3, the first over a cell of colour 0Fh
    # (its background must become 0); the cursor does not move
    for p in range(4):
        for i in range(16):
            m.planes[p][2 * 1280 + 3 + 80 * i] = 0xFF
    m.far_call(i10x(0x02, dx=0x0203) + bl(0x0E) + i10x(0x09, al=0x41, cx=3) + b'\xF4')
    check(all(drawn(2, col, 0x41, 0x0E) for col in (3, 4, 5)), 'AH=09h: the cells are not glyph 41h in 0Eh')
    check(solid(2, 6, 0), 'AH=09h drew past CX cells')
    check(m.mem(0x450, 2) == b'\x03\x02', 'AH=09h moved the cursor: %r' % m.mem(0x450, 2))
    # BL bit 7: XOR, so the same glyph in 8Eh takes it away again
    m.far_call(bl(0x8E) + i10x(0x09, al=0x41, cx=1) + b'\xF4')
    check(solid(2, 3, 0), 'AH=09h BL=8Eh did not XOR the glyph away')
    # the caller's SR02 = 05h, GR03 = 08h, GR05 = 00h, GR08 = 0Fh and the indexes 04h, 06h come
    # back: mov dx,3C4h ; mov ax,0502h ; out dx,ax ; mov al,04h ; out dx,al ; mov dx,3CEh ;
    # mov ax,0803h ; out dx,ax ; mov ax,0F08h ; out dx,ax ; mov al,06h ; out dx,al
    m.far_call(b'\xBA\xC4\x03\xB8\x02\x05\xEF\xB0\x04\xEE\xBA\xCE\x03\xB8\x03\x08\xEF'
               b'\xB8\x08\x0F\xEF\xB0\x06\xEE' + bl(0x01) + i10x(0x09, al=0x42, cx=1) + b'\xF4')
    sr, gc = m.r['seq'], m.r['gc']
    left = (sr.get(2, 0), gc.get(3, 0), gc.get(5, 0), gc.get(8, 0), m.r['si'], m.r['gi'])
    check(left == (0x05, 0x08, 0x00, 0x0F, 0x04, 0x06), 'AH=09h left SR02, GR03, GR05, GR08 and the '
          'indexes %s, expected 05 08 00 0F 04 06' % ' '.join('%02X' % v for v in left))
    # the mode's values again: SR02 = 0Fh, GR03 = 00h, GR08 = FFh
    m.far_call(b'\xBA\xC4\x03\xB8\x02\x0F\xEF\xBA\xCE\x03\xB8\x03\x00\xEF\xB8\x08\xFF\xEF\xF4')
    # AH=0Eh: 'H' in 0Fh at row 5 column 0, CR, LF, 'i' in 0Ch; the cursor follows
    m.far_call(i10x(0x02, dx=0x0500) + bl(0x0F) + i10x(0x0E, al=0x48) + i10x(0x0E, al=0x0D)
               + i10x(0x0E, al=0x0A) + bl(0x0C) + i10x(0x0E, al=0x69) + b'\xF4')
    check(drawn(5, 0, 0x48, 0x0F) and drawn(6, 0, 0x69, 0x0C), 'AH=0Eh: H and i are not drawn')
    check(m.mem(0x450, 2) == b'\x01\x06', 'AH=0Eh: cursor %r, expected row 6 column 1' % m.mem(0x450, 2))
    # a line feed on the last row scrolls the screen up: row 29 to row 28, row 29 colour 0
    m.far_call(i10x(0x02, dx=0x1D00) + bl(0x0F) + i10x(0x0E, al=0x5A) + i10x(0x0E, al=0x0A) + b'\xF4')
    check(drawn(28, 0, 0x5A, 0x0F) and solid(29, 0, 0), 'AH=0Eh LF on row 29 did not scroll')
    check(drawn(4, 0, 0x48, 0x0F), 'the scroll did not move row 5 to row 4')
    check(m.mem(0x450, 2) == b'\x01\x1D', 'AH=0Eh LF on the last row: cursor %r' % m.mem(0x450, 2))
    # AH=06h AL=0: rows 10-11, columns 5-6 in colour 04h; the cells around it stay
    m.far_call(i10x(0x02, dx=0x0A04) + bl(0x0F) + i10x(0x09, al=0x41, cx=1)
               + i10x(0x06, al=0, bh=0x04, cx=0x0A05, dx=0x0B06) + b'\xF4')
    check(all(solid(r, cl, 4) for r in (10, 11) for cl in (5, 6)), 'AH=06h AL=0 BH=04h: the window is not colour 4')
    check(drawn(10, 4, 0x41, 0x0F) and solid(12, 5, 0) and solid(10, 7, 0), 'AH=06h changed cells outside the window')
    # AH=07h AL=1 over rows 9-10, column 4: row 9 (colour 0) comes down over the 'A' of row 10,
    # and row 9 becomes colour 01h
    m.far_call(i10x(0x07, al=1, bh=0x01, cx=0x0904, dx=0x0A04) + b'\xF4')
    check(solid(9, 4, 1) and solid(10, 4, 0), 'AH=07h AL=1: rows 9-10 of column 4 are not colour 1, 0')
    # AH=06h AL=1 over rows 10-12, column 5: row 11 (colour 4) comes up, row 12 (colour 0) to
    # row 11, and row 12 becomes colour 02h
    m.far_call(i10x(0x06, al=1, bh=0x02, cx=0x0A05, dx=0x0C05) + b'\xF4')
    check(solid(10, 5, 4) and solid(11, 5, 0) and solid(12, 5, 2),
          'AH=06h AL=1: rows 10-12 of column 5 are not colour 4, 0, 2')
    # AH=13h AL=1: 'Ok' in colour 0Ah at row 20 column 70, the cursor left after it
    m.mu.mem_write(0x6000, b'Ok')
    m.far_call(b'\x31\xC0\x8E\xC0\xBD\x00\x60' + bl(0x0A) + i10x(0x13, al=1, cx=2, dx=0x1446) + b'\xF4')
    check(drawn(20, 70, ord('O'), 0x0A) and drawn(20, 71, ord('k'), 0x0A), 'AH=13h: the string is not drawn')
    check(m.mem(0x450, 2) == b'\x48\x14', 'AH=13h AL=1: cursor %r, expected row 20 column 72' % m.mem(0x450, 2))
    # AH=08h reads 'O' back (the colour does not matter), and 00h from a cell of colour 0 (B08-4)
    m.far_call(i10x(0x02, dx=0x1446) + i10x(0x08) + b'\xF4')
    check(m.mu.reg_read(UC_X86_REG_AX) & 0xFF == ord('O'), 'AH=08h: AL %02Xh, expected 4Fh'
          % (m.mu.reg_read(UC_X86_REG_AX) & 0xFF))
    m.far_call(i10x(0x02, dx=0x1400) + i10x(0x08, al=0x55) + b'\xF4')
    check(m.mu.reg_read(UC_X86_REG_AX) & 0xFF == 0, 'AH=08h on a blank cell: AL %02Xh, expected 00h'
          % (m.mu.reg_read(UC_X86_REG_AX) & 0xFF))


def t_int10_fonts(c: Ctx) -> None:
    """In mode 03h, AH=11h: AX=1130h returns the INT 1Fh/43h vectors and the ROM fonts (BH=06h is
    the 8x16 font in plane 2, 04h is 03h + 1024), CX = height, DL = rows - 1, BH=08h as given;
    AX=1100h puts a user table into the slots of block BL (0, 2, 5: at 0, 32 KB, 24 KB), the rest
    of each slot and the text kept, then the mode's plane access, SR03, the height and the index
    registers as before; AX=1103h sets SR03; AX=1111h, 1112h, 1114h load the ROM font and
    recalculate (0040:0084h, 0085h, 004Ch, CR09, CR12/CR07, CR0A/0B; CR11 bit 7 kept); AX=1110h
    BH=0 does nothing; AX=1120h-1124h set INT 1Fh/43h, 0040:0085h and the rows of BL (or DL);
    undefined AL change nothing."""
    m, _ = c.hooked()
    vectors = m.mem(0x7C, 4), m.mem(0x10C, 4)    # INT 1Fh and INT 43h as POST left them
    try:
        fonts(m)
    finally:
        m.mu.mem_write(0x7C, vectors[0])
        m.mu.mem_write(0x10C, vectors[1])
        m.far_call(b'\xB8\x03\x00\xCD\x10\xF4')   # mode 03h again: font, rows and CRTC as POST left them


def font_call(m: Recorder, ax: int, bx: int = 0, cx: int = 0, dx: int = 0, es: int = 0,
              bp: int = 0) -> list[int]:
    """INT 10h with these registers; AX, BX, CX, DX, BP, ES as returned."""
    def w(v: int) -> bytes:
        return struct.pack('<H', v)
    m.far_call(b'\xB8' + w(es) + b'\x8E\xC0\xBD' + w(bp) + b'\xBB' + w(bx) + b'\xB9' + w(cx)
               + b'\xBA' + w(dx) + b'\xB8' + w(ax) + b'\xCD\x10\xF4')
    return [m.mu.reg_read(r) & 0xFFFF for r in (UC_X86_REG_EAX, UC_X86_REG_EBX, UC_X86_REG_ECX,
                                                 UC_X86_REG_EDX, UC_X86_REG_EBP, UC_X86_REG_ES)]


def fonts(m: Recorder) -> None:
    """The checks of t_int10_fonts (its entry in the module docstring)."""
    m.far_call(b'\xB8\x03\x00\xCD\x10\xF4')
    call = functools.partial(font_call, m)

    def bda(a: int, n: int = 1) -> int:
        """The BIOS data at 0040:a, n bytes."""
        return int.from_bytes(m.mem(0x400 + a, n), 'little')

    def plane2(off: int, n: int) -> bytes:
        """n bytes of plane 2 from off."""
        return bytes(m.planes[2][off:off + n])

    def vector(n: int) -> tuple[int, int]:
        """Interrupt vector n as (segment, offset)."""
        off, seg = struct.unpack('<HH', m.mem(n * 4, 4))
        return seg, off

    cr, sr, gc = m.r['crtc'], m.r['seq'], m.r['gc']
    # AX=1130h (B1130-1 to B1130-4)
    ptr = {}
    for bh in range(8):
        ax, bx, cx, dx, bp, es = call(0x1130, bx=bh << 8, dx=0xFF00)
        check(cx == 16 and dx == 0xFF18, 'AX=1130h BH=%02Xh: CX %04X DX %04X, expected 16 and DH as given, '
              'DL 18h' % (bh, cx, dx))
        ptr[bh] = (es, bp)
    check(ptr[0] == vector(0x1F) and ptr[1] == vector(0x43),
          'AX=1130h BH=00h/01h are not the INT 1Fh/43h vectors: %s %s' % (ptr[0], ptr[1]))
    check(all(ptr[bh][0] == 0xC000 for bh in range(2, 8)) and len({ptr[bh] for bh in range(2, 8)}) == 6,
          'AX=1130h BH=02h-07h: %s' % [ptr[bh] for bh in range(2, 8)])
    check(ptr[4][1] == ptr[3][1] + 1024, 'AX=1130h BH=04h is not BH=03h + 1024')
    f16, f14, f8 = (m.mem(ptr[bh][0] * 16 + ptr[bh][1], 4096) for bh in (6, 2, 3))
    check(f16[0x41 * 16:0x42 * 16] == plane2(0x41 * 32, 16) != bytes(16),
          'AX=1130h BH=06h: glyph 41h is not the one mode 03h loaded')
    ax, bx, cx, dx, bp, es = call(0x1130, bx=0x0800, cx=0x1234, dx=0x5678, es=0x1111, bp=0x2222)
    check((bx, cx, dx, bp, es) == (0x0800, 0x1234, 0x5678, 0x2222, 0x1111), 'AX=1130h BH=08h changed registers')

    # AX=1100h (B1100-1 to B1100-6): 2 glyphs of 16 bytes for codes 80h, 81h of block BL
    user = bytes(range(1, 33))
    m.mu.mem_write(0x6000, user)
    m.mu.mem_write(0xB8000, b'T\x1ET\x1E')        # text, kept by the load
    for bl, base in ((0, 0), (2, 0x8000), (5, 0x6000)):
        p2 = bytearray(m.planes[2][0:0x10000])   # slots 7Fh-82h EEh, through the planes setter, which
        p2[base + 0x7F * 32:base + 0x83 * 32] = b'\xEE' * 128      # keeps the model's window in step
        m.planes = [m.planes[0][0:0x10000], m.planes[1][0:0x10000], p2]
        # the caller's sequencer index 01h, graphics controller index 05h: kept (CONV-9)
        m.far_call(b'\xBA\xC4\x03\xB0\x01\xEE\xBA\xCE\x03\xB0\x05\xEE\xF4')
        call(0x1100, bx=0x1000 | bl, cx=2, dx=0x80, bp=0x6000)
        slot = base + 0x80 * 32
        check(plane2(slot, 16) == user[:16] and plane2(slot + 32, 16) == user[16:],
              'AX=1100h BL=%d: the glyphs are not at %05Xh' % (bl, slot))
        check(plane2(slot + 16, 16) == b'\xEE' * 16 and plane2(base + 0x7F * 32, 32) == b'\xEE' * 32
              and plane2(base + 0x82 * 32, 32) == b'\xEE' * 32, 'AX=1100h BL=%d wrote outside its glyphs' % bl)
        check((m.r['si'], m.r['gi']) == (1, 5), 'AX=1100h: indexes %02X %02X, expected 01 05'
              % (m.r['si'], m.r['gi']))
    check(m.mem(0xB8000, 4) == b'T\x1ET\x1E', 'AX=1100h changed the text')
    got = [sr.get(i, 0) for i in (2, 3, 4)] + [gc.get(i, 0) for i in (4, 5, 6)] + [bda(0x85, 2), bda(0x84)]
    check(got == [0x03, 0x00, 0x02, 0x00, 0x10, 0x0E, 16, 24], 'after AX=1100h: SR02-04, GR04-06, '
          'height, rows - 1 %s, expected the mode\'s 3 0 2 0 10 E, 10, 18' % ['%X' % v for v in got])

    # AX=1103h (B1103-1)
    m.far_call(b'\xBA\xC4\x03\xB0\x01\xEE\xF4')
    call(0x1103, bx=0x0005)
    check(sr.get(3) == 0x05 and m.r['si'] == 1, 'AX=1103h BL=05h: SR03 %02Xh, index %02Xh'
          % (sr.get(3, 0), m.r['si']))
    call(0x1103, bx=0x0000)

    # AX=1111h, 1112h, 1114h (B1110-1 to B1110-9): font, height, rows at 400 lines
    for ax, font, h in ((0x1112, f8, 8), (0x1111, f14, 14), (0x1114, f16, 16)):
        # CR07 bit 1 (vertical display end bit 8) cleared first, so the recalculation has to write
        # CR07 past the CR11 protection: mov dx,3D4h ; mov ax,0E11h ; out dx,ax (CR11 bit 7 = 0) ;
        # mov ax,1D07h ; out dx,ax ; mov ax,8E11h ; out dx,ax (protected again)
        m.far_call(b'\xBA\xD4\x03\xB8\x11\x0E\xEF\xB8\x07\x1D\xEF\xB8\x11\x8E\xEF\xF4')
        call(ax, bx=0)
        rows = 400 // h
        end = rows * h - 1
        what = 'AX=%04Xh' % ax
        check(plane2(0x41 * 32, h) == font[0x41 * h:0x42 * h], '%s: glyph 41h is not the ROM font\'s' % what)
        sizes = (bda(0x85, 2), bda(0x84), bda(0x4C, 2))
        check(sizes == (h, rows - 1, rows * 160), '%s: height, rows - 1, page length %s, expected %s'
              % (what, sizes, (h, rows - 1, rows * 160)))
        vde = cr.get(0x12, 0) | (cr.get(0x07, 0) >> 1 & 1) << 8 | (cr.get(0x07, 0) >> 6 & 1) << 9
        check(cr.get(0x09, 0) & 0x1F == h - 1 and vde == end and cr.get(0x11, 0) & 0x80,
              '%s: CR09 %02Xh, vertical display end %d (expected %d), CR11 %02Xh'
              % (what, cr.get(0x09, 0), vde, end, cr.get(0x11, 0)))
        check((cr.get(0x0A, 0) & 0x1F, cr.get(0x0B, 0) & 0x1F) == (h - 2, h - 1), '%s: CR0A/0B %02X/%02X'
              % (what, cr.get(0x0A, 0), cr.get(0x0B, 0)))
        _, _, cx, dx, _, _ = call(0x1130, bx=0x0000)
        check(cx == h and dx & 0xFF == rows - 1, '%s, then AX=1130h: CX %d DL %d' % (what, cx, dx & 0xFF))
    m.far_call(b'\xB4\x0F\xCD\x10\xF4')
    check(m.mu.reg_read(UC_X86_REG_EAX) & 0xFFFF == 0x5003, 'AH=0Fh after AX=1114h is not mode 03h')
    call(0x1110, bx=0x0000, cx=1, dx=0x41, bp=0x6000)       # BH = 0: nothing
    check(bda(0x85, 2) == 16 and plane2(0x41 * 32, 16) == f16[0x41 * 16:0x42 * 16], 'AX=1110h BH=0 changed something')

    # AX=1120h-1124h (B1120-1, B1120-2, B1121-1 to B1121-3)
    call(0x1120, es=0x1234, bp=0x5678)
    check(vector(0x1F) == (0x1234, 0x5678), 'AX=1120h: INT 1Fh %04X:%04X' % vector(0x1F))
    for ax, bl, dl, cx, want, h, rows in ((0x1121, 0, 20, 10, (0x2000, 0x0100), 10, 20),
                                          (0x1122, 2, 0, 0, ptr[2], 14, 25),
                                          (0x1123, 3, 0, 0, ptr[3], 8, 43),
                                          (0x1124, 1, 0, 0, ptr[6], 16, 14)):
        call(ax, bx=bl, cx=cx, dx=dl, es=0x2000, bp=0x0100)
        check(vector(0x43) == want and bda(0x85, 2) == h and bda(0x84) == rows - 1,
              'AX=%04Xh BL=%d: INT 43h %04X:%04X, height %d, rows - 1 %d; expected %04X:%04X, %d, %d'
              % ((ax, bl) + vector(0x43) + (bda(0x85, 2), bda(0x84)) + want + (h, rows - 1)))

    # undefined AL: nothing changes (B11-1)
    m.far_call(b'\xB8\x03\x00\xCD\x10\xF4')
    before = plane2(0, 0x2000), bda(0x84), bda(0x85, 2), dict(sr), dict(gc)
    for ax in (0x1105, 0x1113, 0x1115, 0x1125, 0x1131, 0x1140):
        got = call(ax, bx=0x1000, cx=1, dx=0x41, bp=0x6000)
        check(got[:4] == [ax, 0x1000, 1, 0x41] and (plane2(0, 0x2000), bda(0x84), bda(0x85, 2), dict(sr),
              dict(gc)) == before, 'AX=%04Xh changed something' % ax)


def alt_table(m: Recorder, seg: int, off: int, h: int) -> dict[int, bytes]:
    """The 9-dot alternate table at seg:off (TAB-10): a code byte, h glyph bytes, ..., 00h at the
    end; -> {code: glyph}. Fails on a code twice or no end within 256 entries."""
    out: dict[int, bytes] = {}
    a = seg * 16 + off
    for _ in range(256):
        code = m.mem(a, 1)[0]
        if code == 0:
            return out
        check(code not in out, 'alternate table %04X:%04X: code %02Xh twice' % (seg, off, code))
        out[code] = m.mem(a + 1, h)
        a += 1 + h
    raise AssertionError('alternate table %04X:%04X: no 00h end in 256 entries' % (seg, off))


def t_int10_fonttabs(c: Ctx) -> None:
    """The font tables and vectors past their pointers. INT 1Fh after POST = AX=1130h BH=04h, the
    8x8 glyphs of 80h-FFh (TAB-28). AX=1130h BH=05h and 07h: the 9x14 and 9x16 alternate tables
    (TAB-10: code, glyph, ..., 00h), each at least one entry; the mode set loads them over the 8-dot
    glyphs in plane 2 in 03h and 07h at 400 lines (9x16) and 07h at 350 lines (9x14), not in 03h at
    350 lines (8 dots; B00-14). INT 43h after the mode set: 8x8 in 04h-06h, 0Dh, 0Eh, 13h, 8x14 in
    0Fh, 10h, 8x16 in 11h, 12h (B00-16). Codes 80h-FFh in a graphics mode: AH=09h AL=80h draws INT
    1Fh's glyph in 06h (AX=1120h set it) and the 8x8 font's in 13h (INT 43h)."""
    m, _ = c.hooked()
    call = functools.partial(font_call, m)

    def vector(n: int) -> tuple[int, int]:
        off, seg = struct.unpack('<HH', m.mem(n * 4, 4))
        return seg, off
    ptr = {bh: (es, bp) for bh in range(8) for _, _, _, _, bp, es in [call(0x1130, bx=bh << 8)]}
    check(vector(0x1F) == ptr[4], 'INT 1Fh after POST %04X:%04X, AX=1130h BH=04h %04X:%04X (TAB-28)'
          % (vector(0x1F) + ptr[4]))
    fonts = {h: m.mem(ptr[bh][0] * 16 + ptr[bh][1], 256 * h) for bh, h in ((3, 8), (2, 14), (6, 16))}
    alts = {14: alt_table(m, *ptr[5], 14), 16: alt_table(m, *ptr[7], 16)}
    check(alts[14] and alts[16], 'alternate tables: %d entries (9x14), %d (9x16)' % (len(alts[14]), len(alts[16])))
    vga = m.mem(0x489, 1)[0]
    try:
        for lines, mode, h, nine in ((400, 0x03, 16, True), (400, 0x07, 16, True), (350, 0x07, 14, True),
                                     (350, 0x03, 14, False)):
            m.mu.mem_write(0x489, bytes([vga & 0x6F | (0x10 if lines == 400 else 0)]))
            m.int10(mode)
            p2 = bytes(m.planes[2][0:256 * 32])
            want = {code: fonts[h][code * h:code * h + h] for code in range(256)}
            if nine:
                want.update(alts[h])
            bad = [code for code in range(256) if p2[code * 32:code * 32 + h] != want[code]]
            check(not bad, 'mode %02Xh at %d lines: plane 2 glyphs %s not the %s font (B00-14)'
                  % (mode, lines, ' '.join('%02X' % b for b in bad[:8]), '9-dot' if nine else '8-dot'))
    finally:
        m.mu.mem_write(0x489, bytes([vga]))
    for mode, bh in ((0x04, 3), (0x05, 3), (0x06, 3), (0x0D, 3), (0x0E, 3), (0x13, 3), (0x0F, 2), (0x10, 2),
                     (0x11, 6), (0x12, 6)):
        m.int10(mode)
        check(vector(0x43) == ptr[bh], 'INT 43h after mode %02Xh: %04X:%04X, expected AX=1130h BH=%02Xh %04X:%04X '
              '(B00-16)' % ((mode,) + vector(0x43) + (bh,) + ptr[bh]))
    _fonttabs_high(m, fonts[8])


def _fonttabs_high(m: Recorder, f8: bytes) -> None:
    """t_int10_fonttabs: AH=09h AL=80h in 06h with INT 1Fh at a user table (AX=1120h), and in 13h
    from the 8x8 font."""
    glyph = bytes([0x81, 0x42, 0x24, 0x18, 0xF0, 0x0F, 0xAA, 0x55])
    m.int10(0x0006)
    m.mu.mem_write(0x6000, glyph + bytes(1016))
    font_call(m, 0x1120, es=0x0000, bp=0x6000)
    m.int10(0x0980, bx=0x0001, cx=1)
    got = bytes(m.mem(0xB8000 + (y >> 1) * 80 + (y & 1) * 0x2000, 1)[0] for y in range(8))
    check(got == glyph, 'mode 06h AH=09h AL=80h: %s, expected the INT 1Fh glyph %s' % (got.hex(), glyph.hex()))
    m.int10(0x0013)
    m.int10(0x0980, bx=0x000F, cx=1)
    m.sync()
    got = bytes(sum(0x80 >> x for x in range(8) if m.mem(0xA0000 + y * 320 + x, 1)[0] == 0x0F) for y in range(8))
    check(got == f8[0x80 * 8:0x81 * 8], 'mode 13h AH=09h AL=80h: %s, expected the 8x8 font\'s %s'
          % (got.hex(), f8[0x80 * 8:0x81 * 8].hex()))
    m.int10(0x0003)


FERRARO_8_14 = os.path.join(os.path.dirname(os.path.abspath(__file__)), '../../cleanroom-facts/s3/cleanroom/'
                            'primary-extracts/ferraro-table-8-14-color-register-defaults.md')


def ferraro_dac() -> list[list[int]]:
    """The 256 [red, green, blue] of Ferraro Table 8.14, from the cleared extract."""
    vals: list[int] = []
    for line in open(FERRARO_8_14):
        cells = [c.strip() for c in line.strip().strip('|').split('|')] if line.startswith('| ') else []
        for k in range(0, len(cells) - 1, 2):
            if cells[k].isdigit():
                vals += [int(v) for v in cells[k + 1].split()]
    assert len(vals) == 768
    return [vals[i:i + 3] for i in range(0, 768, 3)]


def t_int10_mode13(c: Ctx) -> None:
    """AX=0013h (320x200, 256 colours): AH=0Fh, the BIOS data (40x25, 8x8 cells, page length 2000h,
    0065h = 1Eh, 0066h = 3Fh, cursor shape 0), MISC 63h, SR04 0Eh (chain 4), video memory
    cleared, INT 43h at the ROM 8x8 font, all 256 DAC entries = Ferraro Table 8.14 (read from the
    cleared extract, not from the ROM); grey summing makes entry 20h grey, palette loading off
    keeps the DAC; AH=09h draws in the 8-bit colour BL (no XOR), AH=0Eh draws and scrolls on the
    last row, AH=06h/07h fill with BH and scroll, AH=08h reads a character back (00h from a blank
    cell)."""
    m, _ = c.hooked()
    vga = m.mem(0x489, 1)
    try:
        mode13(m)
    finally:
        m.mu.mem_write(0x489, vga)
        m.far_call(b'\xB8\x03\x00\xCD\x10\xF4')   # back to mode 03h for the tests that follow


def mode13(m: Recorder) -> None:
    """The checks of t_int10_mode13 (its entry in the module docstring)."""
    # the ROM 8x8 font, from AX=1130h BH=03h: mov bh,03h ; mov ax,1130h ; int 10h
    m.far_call(b'\xB7\x03\xB8\x30\x11\xCD\x10\xF4')
    font8 = struct.pack('<HH', m.mu.reg_read(UC_X86_REG_EBP) & 0xFFFF, m.mu.reg_read(UC_X86_REG_ES))
    m.planes = [b'\x55' * 0x10000] * 4           # not 0: the mode set must clear video memory
    m.dac[0x20] = [1, 2, 3]
    m.far_call(b'\xB8\x13\x00\xCD\x10\xB4\x0F\xCD\x10\xF4')   # mov ax,0013h ; int 10h ; mov ah,0Fh ; int 10h
    ax = m.mu.reg_read(UC_X86_REG_AX)
    if ax == 0x0F13:
        raise Skip('no mode 13h yet (AH=00h came back as given)')
    check(ax == 0x2813, 'AH=0Fh after AX=0013h: AX %04X, expected 2813h' % ax)

    def bda(a: int, n: int = 1) -> int:
        """The BIOS data at 0040:a, n bytes."""
        return int.from_bytes(m.mem(0x400 + a, n), 'little')

    got = (bda(0x4A, 2), bda(0x84), bda(0x85, 2), bda(0x4C, 2), bda(0x65), bda(0x66), bda(0x60, 2),
           bda(0x10) & 0x30, m.r['misc'], m.r['seq'].get(4, 0))
    want = (40, 24, 8, 0x2000, 0x1E, 0x3F, 0, 0x20, 0x63, 0x0E)
    check(got == want, 'columns, last row, height, page length, 0065h, 0066h, cursor shape, '
          'equipment, MISC, SR04: %s, expected %s' % (['%X' % v for v in got], ['%X' % v for v in want]))
    check(all(m.planes[p][i] == 0 for p in range(4) for i in range(0, 16000, 7)),
          'video memory is not cleared')
    check(m.mem(0x10C, 4) == font8, 'INT 43h %r is not the ROM 8x8 font %r' % (m.mem(0x10C, 4), font8))
    want_dac = ferraro_dac()
    bad = [i for i in range(256) if list(m.dac[i]) != want_dac[i]]
    check(not bad, 'DAC entries differ from Ferraro Table 8.14: %s, first %02Xh = %s, expected %s'
          % (len(bad), bad[0], list(m.dac[bad[0]]), want_dac[bad[0]]) if bad else '')
    vram = 0xA0000                               # chain 4: the window shows the pixels, a byte each
    m.far_call(b'\xB7\x03\xB8\x30\x11\xCD\x10\xF4')   # AX=1130h BH=03h: the 8x8 font
    font = m.mem(m.mu.reg_read(UC_X86_REG_ES) * 16 + (m.mu.reg_read(UC_X86_REG_EBP) & 0xFFFF), 2048)

    def cell(row: int, col: int) -> bytes:
        """The 64 pixel bytes of the cell at row, column (320 bytes a line, 8 lines a row)."""
        return b''.join(m.mem(vram + (row * 8 + y) * 320 + col * 8, 8) for y in range(8))

    def drawn(row: int, col: int, ch: int, colour: int) -> bool:
        """The cell holds glyph ch in colour, on colour 0."""
        return cell(row, col) == bytes(colour if font[ch * 8 + y] << x & 0x80 else 0
                                       for y in range(8) for x in range(8))

    # AH=09h: 'A' in colour 8Fh (all 8 bits, no XOR: B09-8), 2 cells from row 2 column 3, the
    # first over pixels of colour 55h (the background must become 0); the cursor stays
    for y in range(8):
        m.mu.mem_write(vram + (16 + y) * 320 + 24, b'\x55' * 8)
    m.far_call(i10x(0x02, dx=0x0203) + bytes([0xB3, 0x8F]) + i10x(0x09, al=0x41, cx=2) + b'\xF4')
    check(drawn(2, 3, 0x41, 0x8F) and drawn(2, 4, 0x41, 0x8F) and cell(2, 5) == bytes(64),
          'AH=09h in mode 13h: the cells are not glyph 41h in 8Fh')
    check(m.mem(0x450, 2) == b'\x03\x02', 'AH=09h moved the cursor: %r' % m.mem(0x450, 2))
    # AH=0Eh 'Z' in 0Ch at row 24 column 0, then LF on the last row: the screen scrolls up, the
    # new row 24 is colour 0, the 'A' of row 2 moves to row 1
    m.far_call(i10x(0x02, dx=0x1800) + bytes([0xB3, 0x0C]) + i10x(0x0E, al=0x5A) + b'\xF4')
    check(drawn(24, 0, 0x5A, 0x0C), 'AH=0Eh in mode 13h: Z is not drawn')
    check(m.mem(0x450, 2) == b'\x01\x18', 'AH=0Eh in mode 13h: cursor %r' % m.mem(0x450, 2))
    m.far_call(bytes([0xB3, 0x0C]) + i10x(0x0E, al=0x0A) + b'\xF4')
    check(drawn(23, 0, 0x5A, 0x0C) and cell(24, 0) == bytes(64) and drawn(1, 3, 0x41, 0x8F),
          'AH=0Eh LF on the last row of mode 13h did not scroll')
    # AH=06h AL=0: rows 10-11, columns 5-6 filled with colour 9Ah (B06-7); the cells around stay
    m.far_call(i10x(0x06, al=0, bh=0x9A, cx=0x0A05, dx=0x0B06) + b'\xF4')
    check(all(cell(r, c) == b'\x9A' * 64 for r in (10, 11) for c in (5, 6)), 'AH=06h in mode 13h: window not 9Ah')
    check(cell(9, 5) == bytes(64) and cell(10, 7) == bytes(64), 'AH=06h in mode 13h changed cells outside')
    # AH=07h AL=1 over rows 10-12, column 5: row 10 comes down, row 10 becomes 21h
    m.far_call(i10x(0x07, al=1, bh=0x21, cx=0x0A05, dx=0x0C05) + b'\xF4')
    check(cell(10, 5) == b'\x21' * 64 and cell(11, 5) == b'\x9A' * 64 and cell(12, 5) == b'\x9A' * 64,
          'AH=07h AL=1 in mode 13h: rows 10-12 of column 5')
    # AH=08h reads 'A' back at row 1 column 3, and 00h from a blank cell
    m.far_call(i10x(0x02, dx=0x0103) + i10x(0x08) + b'\xF4')
    check(m.mu.reg_read(UC_X86_REG_AX) & 0xFF == 0x41, 'AH=08h in mode 13h: AL %02Xh, expected 41h'
          % (m.mu.reg_read(UC_X86_REG_AX) & 0xFF))
    m.far_call(i10x(0x02, dx=0x0300) + i10x(0x08, al=0x55) + b'\xF4')
    check(m.mu.reg_read(UC_X86_REG_AX) & 0xFF == 0, 'AH=08h on a blank cell in mode 13h: AL %02Xh'
          % (m.mu.reg_read(UC_X86_REG_AX) & 0xFF))
    # grey summing on (0040:0089h bit 1): entry 20h (0, 0, 63) is loaded as grey 7 (B12.33-2)
    m.mu.mem_write(0x489, bytes([m.mem(0x489, 1)[0] | 0x02]))
    m.far_call(b'\xB8\x13\x00\xCD\x10\xF4')
    check(list(m.dac[0x20]) == [7, 7, 7], 'grey summing: DAC entry 20h %s, expected 7, 7, 7' % list(m.dac[0x20]))
    # default palette loading off (bit 3): the DAC is kept (B12.31-2)
    m.mu.mem_write(0x489, bytes([m.mem(0x489, 1)[0] & ~0x02 | 0x08]))
    m.dac[0x20] = [1, 2, 3]
    m.far_call(b'\xB8\x13\x00\xCD\x10\xF4')
    check(list(m.dac[0x20]) == [1, 2, 3], 'palette loading off: DAC entry 20h %s' % list(m.dac[0x20]))


def t_int10_palette(c: Ctx) -> None:
    """In mode 03h, AH=10h: AL=00h/07h one palette register (also with the attribute flip-flop at
    data), 01h/08h the overscan, 02h/09h all 16 and the overscan (the buffer byte after them
    kept), 03h blink (AR10 bit 3 and 0040:0065h bit 5, the other AR10 bits kept), 10h/15h one DAC
    entry, 12h/17h a block of entries (the entry and the buffer byte after it kept), 13h/1Ah the
    colour page, 18h/19h the PEL mask, 1Bh the weighted grey (30 R + 59 G + 11 B, within 1) and
    10h with grey summing on; the dynamic save area gets AR00-0Fh and AR11; after every call SI,
    DI, BP and ES are as given and the attribute index has PAS = 1; an undefined AL changes
    nothing."""
    m, _ = c.hooked()
    m.far_call(b'\xB8\x03\x00\xCD\x10\xF4')     # mode 03h
    try:
        palette(m)
    finally:
        m.far_call(b'\xB8\x03\x00\xCD\x10\xF4')


PAL_BUF = 0x0600                                 # 0000:0600h, the buffer for ES:DX of palette()


def pal_call(m: Recorder, ax: int, bx: int = 0, cx: int = 0, dx: int = 0,
             data: bool = False) -> tuple[int, int, int, int]:
    """INT 10h with AX, BX, CX, DX and ES = 0 (the attribute flip-flop left at "data" when
    data); the returned AX, BX, CX, DX. SI, DI, BP and ES must come back as given, and the
    attribute index with PAS = 1 (B10-2, B10-3)."""
    code = b''
    if data:                                     # flip-flop to "index", then an index write
        code += b'\xBA\xDA\x03\xEC\xBA\xC0\x03\xB0\x20\xEE'
    code += (b'\x31\xC0\x8E\xC0'                 # xor ax,ax ; mov es,ax
             b'\xBE\x5A\xA5\xBF\xC3\x3C\xBD\x96\x69'    # SI = A55Ah, DI = 3CC3h, BP = 6996h
             + b'\xB8' + struct.pack('<H', ax) + b'\xBB' + struct.pack('<H', bx)
             + b'\xB9' + struct.pack('<H', cx) + b'\xBA' + struct.pack('<H', dx)
             + b'\xCD\x10\xF4')
    m.far_call(code)
    ret = [m.mu.reg_read(r) & 0xFFFF for r in (UC_X86_REG_EAX, UC_X86_REG_EBX,
                                                UC_X86_REG_ECX, UC_X86_REG_EDX)]
    kept = [m.mu.reg_read(r) & 0xFFFF for r in (UC_X86_REG_ESI, UC_X86_REG_EDI,
                                                 UC_X86_REG_EBP, UC_X86_REG_ES)]
    check(kept == [0xA55A, 0x3CC3, 0x6996, 0], 'AX=%04Xh changed SI, DI, BP or ES: %s'
          % (ax, ' '.join('%04X' % v for v in kept)))
    check(m.r['ai'] & 0x20, 'AX=%04Xh left PAS = 0 (attribute index %02Xh): no picture (B10-3)'
          % (ax, m.r['ai']))
    return ret[0], ret[1], ret[2], ret[3]


def same(ax: int, got: tuple[int, ...], want: tuple[int, ...]) -> None:
    """The registers AX=ax returned are want."""
    check(got == want, 'AX=%04Xh returned AX BX CX DX %s, expected %s'
          % (ax, ' '.join('%04X' % v for v in got), ' '.join('%04X' % v for v in want)))


def palette(m: Recorder) -> None:
    """The checks of t_int10_palette: the attribute controller calls here, the DAC ones and the
    rest in palette_dac."""
    atc, buf = m.r['atc'], PAL_BUF
    call = functools.partial(pal_call, m)

    # AX=1000h/1007h (B1000-1, B1007-1, B10-2), with the flip-flop at "data" (B10-4)
    same(0x1000, call(0x1000, 0x3B03, 0x1111, 0x2222, data=True), (0x1000, 0x3B03, 0x1111, 0x2222))
    check(atc.get(3) == 0x3B, 'AX=1000h BX=3B03h: AR03 = %02Xh, expected 3Bh' % atc.get(3, 0))
    same(0x1007, call(0x1007, 0xFF03, 0x1111, 0x2222, data=True), (0x1007, 0x3B03, 0x1111, 0x2222))
    # AX=1001h/1008h (B1001-1, B1008-1)
    same(0x1001, call(0x1001, 0x0500), (0x1001, 0x0500, 0, 0))
    check(atc.get(0x11) == 0x05, 'AX=1001h BH=05h: AR11 = %02Xh' % atc.get(0x11, 0))
    same(0x1008, call(0x1008, 0xFF00), (0x1008, 0x0500, 0, 0))
    # AX=1002h/1009h (B1002-1, B1009-1): 17 bytes; the buffer byte after them kept
    table = bytes(range(0x21, 0x31)) + b'\x07'
    m.mu.mem_write(buf, table)
    same(0x1002, call(0x1002, 0, 0, buf), (0x1002, 0, 0, buf))
    got = bytes(atc.get(i, 0) for i in range(16)) + bytes([atc.get(0x11, 0)])
    check(got == table, 'AX=1002h: AR00-0Fh, AR11 = %s, expected %s' % (got.hex(' '), table.hex(' ')))
    m.mu.mem_write(buf + 0x20, b'\xEE' * 18)
    same(0x1009, call(0x1009, 0, 0, buf + 0x20), (0x1009, 0, 0, buf + 0x20))
    got = m.mem(buf + 0x20, 18)
    check(got == table + b'\xEE', 'AX=1009h wrote %s, expected %s ee' % (got.hex(' '), table.hex(' ')))
    # AX=1003h (B1003-1, B1003-2): AR10 bit 3 and 0040:0065h bit 5, the other AR10 bits kept
    ar10 = atc.get(0x10, 0)
    call(0x1003, 0x0000)
    check(atc.get(0x10) == ar10 & ~0x08 and not m.mem(0x465, 1)[0] & 0x20,
          'AX=1003h BL=00h: AR10 %02Xh (was %02Xh), 0040:0065h %02Xh'
          % (atc.get(0x10, 0), ar10, m.mem(0x465, 1)[0]))
    call(0x1003, 0x0001)
    check(atc.get(0x10) == ar10 | 0x08 and m.mem(0x465, 1)[0] & 0x20,
          'AX=1003h BL=01h: AR10 %02Xh (was %02Xh), 0040:0065h %02Xh'
          % (atc.get(0x10, 0), ar10, m.mem(0x465, 1)[0]))
    palette_dac(m)


def palette_dac(m: Recorder) -> None:
    """The checks of t_int10_palette from AX=1010h on (palette)."""
    atc, regs, buf = m.r['atc'], m.r, PAL_BUF
    call = functools.partial(pal_call, m)
    # AX=1010h/1015h (B1010-1, B1015-1)
    same(0x1010, call(0x1010, 0x0005, 0x0203, 0x0100), (0x1010, 0x0005, 0x0203, 0x0100))
    check(m.dac[5] == [1, 2, 3], 'AX=1010h: DAC entry 5 = %s, expected 1, 2, 3' % m.dac[5])
    same(0x1015, call(0x1015, 0x0005, 0xFFFF, 0xFF77), (0x1015, 0x0005, 0x0203, 0x0177))
    # AX=1012h/1017h (B1012-1, B1017-1): 16 entries from 20h; entry 30h and the buffer byte
    # after the block kept
    block = bytes((i * 7 + 1) & 0x3F for i in range(48))
    m.mu.mem_write(buf, block)
    m.dac[0x30] = [9, 9, 9]
    same(0x1012, call(0x1012, 0x0020, 16, buf), (0x1012, 0x0020, 16, buf))
    got = bytes(sum((m.dac[0x20 + i] for i in range(16)), []))
    check(got == block, 'AX=1012h: DAC 20h-2Fh = %s, expected %s' % (got.hex(' '), block.hex(' ')))
    check(m.dac[0x30] == [9, 9, 9], 'AX=1012h CX=16 changed entry 30h: %s' % m.dac[0x30])
    m.mu.mem_write(buf + 0x40, b'\xEE' * 49)
    same(0x1017, call(0x1017, 0x0020, 16, buf + 0x40), (0x1017, 0x0020, 16, buf + 0x40))
    got = m.mem(buf + 0x40, 49)
    check(got == block + b'\xEE', 'AX=1017h wrote %s' % got.hex(' '))
    # AX=1013h/101Ah (B1013-1, B1013-2, B101A-1): sixteen pages, page 3; four pages, page 2
    call(0x1013, 0x0100)
    check(atc.get(0x10, 0) & 0x80, 'AX=1013h BX=0100h: AR10 %02Xh, bit 7 clear' % atc.get(0x10, 0))
    call(0x1013, 0x0301)
    check(atc.get(0x14, 0) & 0x0F == 0x03, 'AX=1013h BX=0301h: AR14 %02Xh' % atc.get(0x14, 0))
    same(0x101A, call(0x101A, 0xFFFF), (0x101A, 0x0301, 0, 0))
    call(0x1013, 0x0000)
    call(0x1013, 0x0201)
    check(atc.get(0x10, 0) & 0x80 == 0 and atc.get(0x14, 0) & 0x0C == 0x08,
          'AX=1013h BX=0000h, 0201h: AR10 %02Xh AR14 %02Xh' % (atc.get(0x10, 0), atc.get(0x14, 0)))
    same(0x101A, call(0x101A, 0xFFFF), (0x101A, 0x0200, 0, 0))
    # four pages clear AR14 bits 1-0 (B1013-2, decision AR14-4P): sixteen pages, page 15 (AR14 = 0Fh),
    # then four pages, page 2: AR14 = 08h, and AX=1007h BL=14h reads BH = 08h (findings.md)
    call(0x1013, 0x0100)
    call(0x1013, 0x0F01)
    call(0x1013, 0x0000)
    call(0x1013, 0x0201)
    same(0x1007, call(0x1007, 0x0014), (0x1007, 0x0814, 0, 0))
    # AX=1018h/1019h (B1018-1, B1019-1)
    call(0x1018, 0x000F)
    check(regs.get('pel') == 0x0F, 'AX=1018h BL=0Fh: PEL mask %02Xh' % regs.get('pel', 0xFF))
    same(0x1019, call(0x1019, 0x5500), (0x1019, 0x550F, 0, 0))
    call(0x1018, 0x00FF)
    # AX=101Bh (B101Bh-1, B101B-2): (30 R + 59 G + 11 B + 50) / 100 within 1; entry 45h kept
    rgbs = ([63, 0, 0], [0, 63, 0], [0, 0, 63], [10, 40, 20], [33, 33, 33])
    for i, rgb in enumerate(rgbs):
        m.dac[0x40 + i] = list(rgb)
    m.dac[0x45] = [1, 2, 3]
    same(0x101B, call(0x101B, 0x0040, 5), (0x101B, 0x0040, 5, 0))
    for i, (r, g, b) in enumerate(rgbs):
        want = (30 * r + 59 * g + 11 * b + 50) // 100
        e = m.dac[0x40 + i]
        check(e[0] == e[1] == e[2] and abs(e[0] - want) <= 1,
              'AX=101Bh: entry %02Xh = %s, expected grey %d (within 1)' % (0x40 + i, e, want))
    check(m.dac[0x45] == [1, 2, 3], 'AX=101Bh CX=5 changed entry 45h: %s' % m.dac[0x45])
    # AX=1010h with grey summing on (B10-9): pure red becomes grey 19
    flags = m.mem(0x489, 1)[0]
    m.mu.mem_write(0x489, bytes([flags | 0x02]))
    call(0x1010, 0x0006, 0x0000, 0x3F00)
    m.mu.mem_write(0x489, bytes([flags]))
    check(m.dac[6][0] == m.dac[6][1] == m.dac[6][2] and abs(m.dac[6][0] - 19) <= 1,
          'AX=1010h with grey summing: DAC entry 6 = %s, expected grey 19' % m.dac[6])
    # a dynamic save area (B10-5): a RAM copy of the save pointer table at 0000:0800h with its
    # area at 0000:0900h; AR00-0Fh at offsets 00h-0Fh, AR11 at 10h, AR10 nowhere
    saved = m.mem(0x4A8, 4)
    off, seg = struct.unpack('<HH', saved)
    m.mu.mem_write(0x0800, m.mem(seg * 16 + off, 0x1C))
    m.mu.mem_write(0x0804, struct.pack('<HH', 0x0900, 0))
    m.mu.mem_write(0x0900, b'\x00' * 0x20)
    m.mu.mem_write(0x4A8, struct.pack('<HH', 0x0800, 0))
    try:
        call(0x1000, 0x2A04)
        call(0x1001, 0x1300)
        call(0x1000, 0x0A10)
        area = m.mem(0x0900, 0x20)
        check(area == bytes(4) + b'\x2A' + bytes(11) + b'\x13' + bytes(15),
              'dynamic save area after AX=1000h BX=2A04h, AX=1001h BH=13h, AX=1000h BX=0A10h: %s'
              % area.hex(' '))
    finally:
        m.mu.mem_write(0x4A8, saved)
    # an AL outside the list changes nothing (B10-1)
    before = (dict(atc), [list(e) for e in m.dac])
    for al in (0x04, 0x0A, 0x11, 0x1C):
        same(0x1000 | al, call(0x1000 | al, 0x1234, 0x5678, 0x9ABC), (0x1000 | al, 0x1234, 0x5678, 0x9ABC))
    check((dict(atc), [list(e) for e in m.dac]) == before, 'an AL outside the list changed a register')


class FlipRecorder(Recorder):
    """Recorder that moves the attribute controller's flip-flop to "data" at each graphics
    controller data write between a mode set's AR14 write and its next 3C0h write (load_gc, the
    last step before the video goes on), as something outside the ROM might between two of its
    accesses (Windows 98's exit to MS-DOS mode did, issue #148)."""

    def __init__(self, rom: bytes) -> None:
        self.armed = False
        self.flipped = 0
        super().__init__(rom)

    def _out(self, uc: Any, port: int, size: int, val: int, ud: Any) -> None:
        r = self.r
        if port == 0x3C0 and r['aff'] == 1 and r['ai'] & 0x1F == 0x14:
            self.armed = True                    # AR14's data: load_attr is done
        elif port == 0x3C0:
            self.armed = False
        elif port in (0x3CE, 0x3CF) and self.armed:       # load_gc writes words to 3CEh
            r['aff'] = 1
            self.flipped += 1
        return Recorder._out(self, uc, port, size, val, ud)


def t_int10_attr_flip(c: Ctx) -> None:
    """The mode set turns the video on (AR index bit 5) with the flip-flop at "index" whatever
    moved it after AR00-14 were loaded: AR index 20h and AR14 = 00h afterwards (B00-8, B00-9;
    issue #148)."""
    m = FlipRecorder(c.rom)
    vec = m.post()
    if vec[0] != 0xC000:
        raise Skip('the ROM has no INT 10h handler yet (vector %04X:%04X)' % vec)
    for name, code in (('mode 03h', b'\xB8\x03\x00\xCD\x10\xF4'),
                       ('mode 12h', b'\xB8\x12\x00\xCD\x10\xF4'),
                       ('VBE 101h', b'\xB8\x02\x4F\xBB\x01\x01\xCD\x10\xF4')):
        before = m.flipped
        m.far_call(code)
        check(m.flipped > before, '%s: the flip-flop was not moved (no AR14 write?)' % name)
        r = m.r
        check(r['ai'] & 0x20, '%s: AR index %02Xh, palette address source 0: screen blank' % (name, r['ai']))
        check(r['atc'].get(0x14, 0) == 0, '%s: AR14 = %02Xh, expected 00h' % (name, r['atc'].get(0x14, 0)))


def t_int10_cr45(c: Ctx) -> None:
    """A mode set turns the hardware cursor off (CR45 = 00h, as POST leaves it) whatever a
    driver left there (project choice, issue #149)."""
    m, _ = c.hooked()
    for name, code in (('mode 03h', b'\xB8\x03\x00\xCD\x10\xF4'),
                       ('VBE 101h', b'\xB8\x02\x4F\xBB\x01\x01\xCD\x10\xF4'),
                       ('VBE 102h', b'\xB8\x02\x4F\xBB\x02\x01\xCD\x10\xF4')):
        m.r['crtc'][0x45] = 0x01                 # a driver's cursor on
        m.far_call(code)
        cr45 = m.r['crtc'].get(0x45, 0)
        check(cr45 == 0, '%s: CR45 = %02Xh after the mode set, expected 00h' % (name, cr45))
    m.far_call(b'\xB8\x03\x00\xCD\x10\xF4')


def t_int10_sra(c: Ctx) -> None:
    """A mode set at the default 54.89 MHz MCLK leaves SRA bit 7 (2-MCLK CPU writes to video memory,
    T32/64 SRA) 1 in every standard mode and in twelve VESA modes, each set after a driver's
    SRA = 00h (written through the ports); the bit made 16- and 32-bit writes 31-45 % faster in
    every mode on the VI-940 (VIDSPEED, issue #186)."""
    m, _ = c.hooked()
    std = [n for n in range(0x14) if n not in (8, 9, 10, 11, 12)]
    sets = [('mode %02Xh' % n, bytes([0xB8, n, 0x00, 0xCD, 0x10, 0xF4])) for n in std]
    sets += [('VBE %03Xh' % n, b'\xB8\x02\x4F\xBB' + struct.pack('<H', n) + b'\xCD\x10\xF4')
             for n in (0x100, 0x101, 0x102, 0x103, 0x104, 0x105, 0x10D, 0x10E, 0x110, 0x111, 0x113, 0x114)]
    # mov dx,3C4h ; mov ax,0608h ; out dx,ax ; mov ax,000Ah ; out dx,ax: SR08 = 06h, SRA = 00h
    clear = b'\xBA\xC4\x03\xB8\x08\x06\xEF\xB8\x0A\x00\xEF\xF4'
    for name, code in sets:
        m.far_call(clear)
        m.far_call(code)
        sra = m.r['seq'].get(0x0A, 0)
        check(sra & 0x80, '%s: SRA = %02Xh, expected bit 7 = 1' % (name, sra))
    m.far_call(b'\xB8\x03\x00\xCD\x10\xF4')


def t_int10_cr31(c: Ctx) -> None:
    """Every standard mode set (00h-13h) leaves CR31 bit 2 = 1, the 16-bit VGA memory path (T32/64
    CR31; MODE-146), with bit 3 = 0 (the IBM mapping), also right after 101h; 102h and 104h leave
    CR31 = 05h. The bit doubled the 16- and 32-bit writes and the reads of the text modes, 04h and
    13h on the VI-940 (VIDSPEED, issue #186). The packed and direct colour VESA modes leave CR31 =
    0Dh, the bit with the enhanced mapping (MODE-127 allows either value, owner decision CR31-2
    on Q-2026-12-01-3): it doubled their 32-bit writes on the DSP-3364P; each is set after mode 03h,
    so the test sees the mode set write it. With 1 MB the modes that need more (FIFO_M None: 107h,
    112h) are left out (issue #331)."""
    m, _ = c.hooked()
    def vbe(n: int) -> bytes:
        return b'\xB8\x02\x4F\xBB' + struct.pack('<H', n) + b'\xCD\x10\xF4'
    sets = [(0x04, 'mode %02Xh' % n, bytes([0xB8, n, 0x00, 0xCD, 0x10, 0xF4]), 0x101, '101h')
            for n in range(0x14) if n not in (8, 9, 10, 11, 12)]
    sets += [(0x05, 'VBE %03Xh' % n, vbe(n), 0x101, '101h') for n in (0x102, 0x104)]
    sets += [(0x0D, 'VBE %03Xh' % n, vbe(n), 0x03, 'mode 03h')
             for n in (0x100, 0x101, 0x103, 0x105, 0x107, 0x10E, 0x10F, 0x111, 0x112, 0x114)
             if Machine.vram > 1 or FIFO_M[n][0] is not None]
    for want, name, code, before, bname in sets:
        m.far_call(vbe(before) if before > 0xFF else bytes([0xB8, before, 0x00, 0xCD, 0x10, 0xF4]))
        m.far_call(code)
        cr31 = m.r['crtc'].get(0x31, 0)
        check(cr31 == want, '%s after %s: CR31 = %02Xh, expected %02Xh' % (name, bname, cr31, want))
    m.far_call(b'\xB8\x03\x00\xCD\x10\xF4')


def t_int10_cr53(c: Ctx) -> None:
    """A mode set turns memory-mapped I/O off (CR53 = 00h, as POST leaves it) whatever a driver left
    there, so the font load reaches plane 2: with CR53 bit 4 on, A0000h-A7FFFh is the graphics
    engine's (T32/64 13.3.1). Windows 98's S3 driver leaves CR53 = 10h; its exit to MS-DOS mode (AX =
    0003h) and its full-screen DOS box (AX = 0083h) then showed one striped glyph in every cell on
    both 764 cards (project choice, issue #153)."""
    m, _ = c.hooked()
    m.far_call(b'\xB8\x03\x00\xCD\x10\xF4')
    clean = bytes(m.planes[2][0:0x2000])         # the font as a mode set with CR53 = 00h loads it
    check(clean[0x41 * 32:0x41 * 32 + 16] != bytes(16), "glyph 41h ('A') is empty")
    # mov dx,3D4h ; mov ax,0A539h ; out dx,ax ; mov ax,1053h ; out dx,ax: CR39 = A5h, CR53 = 10h
    mmio = b'\xBA\xD4\x03\xB8\x39\xA5\xEF\xB8\x53\x10\xEF'
    for name, code in (('mode 03h', b'\xB8\x03\x00\xCD\x10\xF4'),
                       ('mode 83h', b'\xB8\x83\x00\xCD\x10\xF4'),
                       ('VBE 101h', b'\xB8\x02\x4F\xBB\x01\x01\xCD\x10\xF4'),
                       ('VBE 102h', b'\xB8\x02\x4F\xBB\x02\x01\xCD\x10\xF4')):
        m.planes[2][0:0x2000] = bytes(0x2000)    # no font from the mode set before
        m.far_call(mmio + code)
        cr53 = m.r['crtc'].get(0x53, 0)
        check(cr53 == 0, '%s: CR53 = %02Xh after the mode set, expected 00h' % (name, cr53))
        if name.startswith('mode'):
            font = bytes(m.planes[2][0:0x2000])
            bad = [i // 32 for i in range(0, 0x2000, 32) if font[i:i + 32] != clean[i:i + 32]]
            check(not bad, '%s with CR53 = 10h before: %d glyphs not loaded, first %s'
                  % (name, len(bad), ['%02Xh' % g for g in bad[:4]]))
    m.far_call(b'\xB8\x03\x00\xCD\x10\xF4')


# The display FIFO M after 4F02h (CR54 bits 7-3) by mode, with 1 MB and with 2 or 4 MB: each of M + 1
# cycles an entry cycle of 9 MCLKs (T32/64 7.4) within the time the 64- or 128-byte FIFO lasts at
# the default build's 54.89 MHz (MODE-137; issue #156: at the bound the cards were clean, above it
# they streaked; MODE-136's old M = 31 streaked); 111h and 114h with 1 MB below it, M = 4 and 2
# (vesaparm.py FIFO_M1_CARD: they streaked at 6 and 5, and at 3, on the VI-940, issues #305, #254 and #284;
# below MODE-137's bound by project decision, #284 and #305). The planar
# and text modes keep the VGA modes' 31 (MODE-148). None: the mode needs more than 1 MB. Other MCLKs: tests.py mclk_build.
FIFO_M: dict[int, tuple[int | None, int]] = {0x100: (14, 30), 0x101: (14, 30), 0x102: (31, 31), 0x103: (8, 18), 0x104: (31, 31),
          0x105: (4, 10), 0x107: (None, 6), 0x108: (31, 31), 0x10D: (14, 30), 0x10E: (14, 30),
          0x10F: (6, 14), 0x110: (6, 14), 0x111: (4, 14), 0x112: (None, 6), 0x113: (3, 8),
          0x114: (2, 8), 0x115: (None, 3), 0x116: (None, 4), 0x117: (None, 4)}
# The same on the Trio64V+ (86c765.vbi, issue #293): M counted in MCLKs, CR54 bits 2 and 7-3 (db018
# CR54, 7.5), M and one more 9-MCLK entry cycle within the time the FIFO lasts, at most 63: M =
# floor(FIFO bytes x 54.89 / MB/s) - 9. 111h and 114h with 1 MB the time of the Trio64's 4 and 2,
# 9 x 4 = 36 and 9 x 2 = 18 (#305, #284);
# the planar and text modes 31 as on the Trio64 (MODE-148).
FIFO_M_VPLUS: dict[int, tuple[int | None, int]] = {
    0x100: (63, 63), 0x101: (63, 63), 0x102: (31, 31), 0x103: (63, 63), 0x104: (31, 31), 0x105: (44, 63),
    0x107: (None, 55), 0x108: (31, 31), 0x10D: (63, 63), 0x10E: (63, 63), 0x10F: (61, 63), 0x110: (61, 63),
    0x111: (36, 63), 0x112: (None, 61), 0x113: (34, 63), 0x114: (18, 63), 0x115: (None, 34),
    0x116: (None, 44), 0x117: (None, 44)}


def fifo_cr54(m: int) -> int:
    """CR54 for a FIFO M: bits 7-3 its low 5 bits, bit 2 the sixth (db018 CR54; T32/64 CR54 below 32)."""
    return (m & 0x1F) << 3 | (m >> 5) << 2


def t_vbe_fifo_m(c: Ctx) -> None:
    """4F02h sets the display FIFO M of FIFO_M for the installed memory (issue #156), FIFO_M_VPLUS on
    the Trio64V+ model (86c765.vbi, --chip 765; issue #293), and a VGA mode set after it M = 31 again
    (MODE-148). On the Trio64V+ with CR6F bit 0 = 0 (LPB) and 1 (compatible): the same values, and no
    mode set reads CR6F (#267: the image is for the LPB mode and never asks)."""
    vp = Machine.chip == 'vplus'
    table = FIFO_M_VPLUS if vp else FIFO_M
    for mb, col, cr6f in ((1, 0, 0), (2, 1, 0), (4, 1, 0)) + (((2, 1, 1),) if vp else ()):
        saved = Machine.vram, Machine.fast_page
        Machine.vram, Machine.fast_page = mb, True
        try:
            m = Recorder(c.rom)
            m.r['crtc'][0x6F] = cr6f
            if m.post()[0] != 0xC000:
                raise Skip('the ROM has no INT 10h handler yet')
            m.r['cr6f_reads'] = 0
            bad = []
            for mode, ms in table.items():
                want = ms[col]
                if want is None:
                    continue
                m.far_call(b'\xB8\x02\x4F\xBB' + mode.to_bytes(2, 'little') + b'\xCD\x10\xF4')
                got = m.r['crtc'].get(0x54, 0)
                if got != fifo_cr54(want):
                    bad.append('%03Xh CR54 %02Xh, expected %02Xh' % (mode, got, fifo_cr54(want)))
            m.far_call(b'\xB8\x03\x00\xCD\x10\xF4')
            if m.r['crtc'].get(0x54, 0) != 0xF8:
                bad.append('mode 03h after them: CR54 %02Xh, expected F8h' % m.r['crtc'].get(0x54, 0))
            if m.r['cr6f_reads']:
                bad.append('the mode sets read CR6F %d times (#267)' % m.r['cr6f_reads'])
        finally:
            Machine.vram, Machine.fast_page = saved
        check(not bad, '%d MB%s: %s' % (mb, ', CR6F %02Xh' % cr6f if vp else '', '; '.join(bad)))


# The most of the caller's stack one INT 10h call may use, in bytes, the int10 caller frame included.
# The ROM runs on the stack of whoever calls INT 10h, which may be small (an interrupt handler, a
# TSR); no source gives a size a video BIOS may count on (VBE20 asks only for a stack "large enough
# for use by VBE and by potential interrupt handlers"). So the limit is a ratchet (owner's decision,
# 5 December 2026): the deepest use, rounded up to 16 bytes, lowered when the ROM gets shallower and
# raised only by the owner. 200 bytes on 5 December 2026: a line feed on the last row in a VESA mode
# (the engine scroll; every VESA text function reserves the 32-byte AH=08h pattern in its locals).
STACK_LIMIT = 208
STACK_LO, STACK_TOP = 0x6000, 0x7000             # Machine.int10 starts at SS:SP = 0000:7000
STACK_BUF = 0x2000                               # ES of the buffers the calls fill (2000:0000)


def stack_use(m: Recorder, **regs: int) -> int:
    """The bytes of stack below 0000:7000 one Machine.int10 call wrote, the deepest of two runs with
    the area filled with A5h, then 5Ah (a byte the ROM writes may equal one fill, not both)."""
    used = 0
    for fill in (0xA5, 0x5A):
        m.mu.mem_write(STACK_LO, bytes([fill]) * (STACK_TOP - STACK_LO))
        m.int10(**regs)
        mem = m.mem(STACK_LO, STACK_TOP - STACK_LO)
        low = next((i for i, b in enumerate(mem) if b != fill), STACK_TOP - STACK_LO)
        used = max(used, STACK_TOP - STACK_LO - low)
    return used


def stack_mode_calls(m: Recorder) -> list[tuple[str, dict[str, int]]]:
    """The calls of one mode that go deepest: the teletype, the string write and AH=06h/07h scroll the
    whole screen from the bottom right corner (through the engine in the VESA modes), the cell and
    pixel functions, the cursor and the page."""
    rows, cols = m.mem(0x484, 1)[0], struct.unpack('<H', m.mem(0x44A, 2))[0]
    corner = rows << 8 | (cols - 1) & 0xFF
    m.mu.mem_write(STACK_BUF * 16, b'stack' * 8)
    return [('02h cursor', {'ax': 0x0200, 'dx': corner}), ('0Eh scroll', {'ax': 0x0E41, 'bx': 0x0007}),
            ('02h cursor', {'ax': 0x0200, 'dx': corner}), ('0Eh LF', {'ax': 0x0E0A, 'bx': 0x0007}),
            ('06h', {'ax': 0x0601, 'bx': 0x0700, 'dx': corner}), ('07h', {'ax': 0x0701, 'bx': 0x0700, 'dx': corner}),
            ('09h', {'ax': 0x0941, 'bx': 0x0007, 'cx': 3}), ('0Ah', {'ax': 0x0A41, 'cx': 3}),
            ('08h', {'ax': 0x0800}), ('0Ch', {'ax': 0x0C05, 'cx': 10, 'dx': 10}),
            ('0Dh', {'ax': 0x0D00, 'cx': 10, 'dx': 10}), ('03h', {'ax': 0x0300}), ('05h', {'ax': 0x0500}),
            ('13h', {'ax': 0x1301, 'bx': 0x0007, 'cx': 40, 'dx': corner, 'es': STACK_BUF, 'bp': 0})]


# the calls that are not about one mode, made in mode 03h: the font, palette, state and VBE functions
STACK_CALLS: list[tuple[str, dict[str, int]]] = [
    ('1104h', {'ax': 0x1104, 'bx': 0}), ('1114h', {'ax': 0x1114, 'bx': 0}), ('1130h', {'ax': 0x1130, 'bx': 0x0600}),
    ('1012h', {'ax': 0x1012, 'bx': 0, 'cx': 256, 'es': STACK_BUF, 'dx': 0}),
    ('1017h', {'ax': 0x1017, 'bx': 0, 'cx': 256, 'es': STACK_BUF, 'dx': 0}),
    ('1002h', {'ax': 0x1002, 'es': STACK_BUF, 'dx': 0}), ('1A00h', {'ax': 0x1A00}),
    ('1B00h', {'ax': 0x1B00, 'bx': 0, 'es': STACK_BUF, 'di': 0}),
    ('12h BL=10h', {'ax': 0x1200, 'bx': 0x0010}), ('12h BL=30h', {'ax': 0x1202, 'bx': 0x0030}),
    ('1C01h', {'ax': 0x1C01, 'cx': 7, 'es': STACK_BUF, 'bx': 0}),
    ('1C02h', {'ax': 0x1C02, 'cx': 7, 'es': STACK_BUF, 'bx': 0}),
    ('4F00h', {'ax': 0x4F00, 'es': STACK_BUF, 'di': 0}), ('4F01h', {'ax': 0x4F01, 'cx': 0x101, 'es': STACK_BUF, 'di': 0}),
    ('4F03h', {'ax': 0x4F03}), ('4F04h save', {'ax': 0x4F04, 'dx': 1, 'cx': 0x0F, 'es': STACK_BUF, 'bx': 0}),
    ('4F04h restore', {'ax': 0x4F04, 'dx': 2, 'cx': 0x0F, 'es': STACK_BUF, 'bx': 0}),
]


def t_int10_stack(c: Ctx) -> None:
    """No INT 10h call uses more than STACK_LIMIT bytes of the caller's stack: every standard and VESA
    mode set, the calls of stack_mode_calls in each mode, and STACK_CALLS (owner's decision 5 December
    2026; .claude/skills/refactor-video-rom)."""
    m, _ = c.hooked()
    deep: dict[str, int] = {}
    vesa = sorted(set(FIFO_M) | {0x109, 0x10A, 0x10B, 0x10C})
    try:
        for mode in [*range(0x08), *range(0x0D, 0x14), *vesa]:
            name = ('%03Xh' if mode > 0xFF else '%02Xh') % mode
            regs = {'ax': 0x4F02, 'bx': mode} if mode > 0xFF else {'ax': mode}
            deep[name + ' set'] = stack_use(m, **regs)
            if mode > 0xFF and m.mu.reg_read(UC_X86_REG_AX) != 0x004F:
                continue                         # not in this build or memory size
            for what, call in stack_mode_calls(m):
                deep[name + ' ' + what] = max(deep.get(name + ' ' + what, 0), stack_use(m, **call))
        m.far_call(b'\xB8\x03\x00\xCD\x10\xF4')
        for what, call in STACK_CALLS:
            deep[what] = stack_use(m, **call)
    finally:
        m.far_call(b'\xB8\x03\x00\xCD\x10\xF4')
    worst = max(deep, key=lambda k: deep[k])
    c.note('deepest %d bytes: %s' % (deep[worst], worst))
    over = ['%s %d' % (k, v) for k, v in sorted(deep.items(), key=lambda kv: -kv[1]) if v > STACK_LIMIT]
    check(not over, 'over %d bytes of stack: %s' % (STACK_LIMIT, ', '.join(over[:8])))


# KEEP_REGS: the 32-bit registers and segments of a full call (call_all), with the sentinels they get
KEEP_REGS = {'eax': UC_X86_REG_EAX, 'ebx': UC_X86_REG_EBX, 'ecx': UC_X86_REG_ECX, 'edx': UC_X86_REG_EDX,
             'esi': UC_X86_REG_ESI, 'edi': UC_X86_REG_EDI, 'ebp': UC_X86_REG_EBP, 'ds': UC_X86_REG_DS,
             'es': UC_X86_REG_ES, 'fs': UC_X86_REG_FS, 'gs': UC_X86_REG_GS}
KEEP_HIGH = {'eax': 0xA1A1, 'ebx': 0xB2B2, 'ecx': 0xC3C3, 'edx': 0xD4D4, 'esi': 0xE5E5, 'edi': 0xF6F6,
             'ebp': 0x1717}
# the outputs of each call of stack_mode_calls and STACK_CALLS (by their first word), the registers
# that may change: AX only where the function returns in it (B0F-5 and RBIL for each function); the
# mode sets (AH=00h, 4F02h) may change AX (RBIL #00010: some BIOSes return AL)
KEEP_OUT = {'set': ('ax',), '08h': ('ax',), '0Dh': ('ax',), '03h': ('cx', 'dx'),
            '1130h': ('cx', 'dx', 'es', 'bp'), '1A00h': ('ax', 'bx'), '1B00h': ('ax',),
            '12h': ('ax', 'bx', 'cx'), '1C01h': ('ax',), '1C02h': ('ax',), '4F00h': ('ax',), '4F01h': ('ax',),
            '4F03h': ('ax', 'bx'), '4F04h': ('ax', 'bx')}
# BDA-20: the bytes of 0040:0000h-00FFh the VGA BIOS owns (and 0010h, whose video bits it owns)
BDA_OWNED = {*range(0x49, 0x67), *range(0x84, 0x8B), *range(0xA8, 0xAC), 0x10}


def call_all(m: Recorder, regs: dict[str, int]) -> dict[str, int]:
    """INT 10h with regs (ax, bx, cx, dx, si, di, bp, es: low 16 bits) and every other register and its
    high half a sentinel (KEEP_HIGH; DS 1234h, ES 5678h, FS 2345h, GS 3456h unless given); -> every
    register of KEEP_REGS after it, and 'flags'."""
    seg = {'ds': 0x1234, 'es': regs.get('es', 0x5678), 'fs': 0x2345, 'gs': 0x3456}
    for name, r in KEEP_REGS.items():
        if name in seg:
            m.mu.reg_write(r, seg[name])
        else:
            low = regs.get(name[1:], 0x5A5A if name in ('esi', 'edi', 'ebp') else 0)
            m.mu.reg_write(r, KEEP_HIGH[name] << 16 | low & 0xFFFF)
    m.far_call(b'\xCD\x10\xF4', limit=Machine.call_limit)
    out = {n: m.mu.reg_read(r) for n, r in KEEP_REGS.items()}
    out['flags'] = m.mu.reg_read(UC_X86_REG_EFLAGS)
    return out


def keep_check(m: Recorder, what: str, fn: str, regs: dict[str, int]) -> list[str]:
    """One call of t_int10_keep, named what, of the function fn (a key of KEEP_OUT, or none): the
    registers that are no output of it, the high halves of all, and 0040:0000h-00FFh outside
    BDA_OWNED as before (BDA-20)."""
    bda = m.mem(0x400, 0x100)
    want = {n: (KEEP_HIGH[n] << 16 | regs.get(n[1:], 0x5A5A if n in ('esi', 'edi', 'ebp') else 0) & 0xFFFF)
            if n in KEEP_HIGH else {'ds': 0x1234, 'es': regs.get('es', 0x5678), 'fs': 0x2345, 'gs': 0x3456}[n]
            for n in KEEP_REGS}
    got = call_all(m, regs)
    outs = KEEP_OUT.get(fn.split()[0], ())
    err = []
    for n in KEEP_REGS:
        mask = 0xFFFF0000 if n in KEEP_HIGH and n[1:] in outs else 0xFFFFFFFF
        if n in outs and n not in KEEP_HIGH:
            continue
        if got[n] & mask != want[n] & mask:
            err.append('%s: %s %X, expected %X' % (what, n.upper(), got[n], want[n]))
    after = m.mem(0x400, 0x100)
    changed = [a for a in range(0x100) if a not in BDA_OWNED and after[a] != bda[a]]
    if changed:
        err.append('%s: 0040:%s changed (BDA-20)' % (what, ' '.join('%04Xh' % a for a in changed[:6])))
    return err


def t_int10_keep(c: Ctx) -> None:
    """Every call of t_int10_stack's lists (the standard and VESA mode sets, stack_mode_calls in each
    mode, STACK_CALLS in mode 03h) keeps the registers that are no output of it (KEEP_OUT), the high
    halves of the 32-bit registers, DS, ES, FS and GS, and the BIOS data area outside the video fields
    (BDA-20). AH = 1Dh-4Eh and 50h-FFh, functions the ROM does not have: every register, the flags,
    the standard and S3 registers, the BIOS data and video memory as before."""
    m, _ = c.hooked()
    err: list[str] = []
    vesa = sorted(set(FIFO_M) | {0x109, 0x10A, 0x10B, 0x10C})
    try:
        for mode in [*range(0x08), *range(0x0D, 0x14), *vesa]:
            name = ('%03Xh' if mode > 0xFF else '%02Xh') % mode
            regs = {'ax': 0x4F02, 'bx': mode} if mode > 0xFF else {'ax': mode}
            err += keep_check(m, '%s set' % name, 'set', regs)
            if mode > 0xFF and m.mu.reg_read(UC_X86_REG_AX) != 0x004F:
                continue
            for what, call in stack_mode_calls(m):
                err += keep_check(m, '%s %s' % (name, what), what, call)
        m.far_call(b'\xB8\x03\x00\xCD\x10\xF4')
        for what, call in STACK_CALLS:
            err += keep_check(m, what, what, call)
        err += keep_unknown(m)
    finally:
        m.far_call(b'\xB8\x03\x00\xCD\x10\xF4')
    check(not err, '%d: %s' % (len(err), '; '.join(err[:6])))


def keep_unknown(m: Recorder) -> list[str]:
    """t_int10_keep: AH = 1Dh-4Eh and 50h-FFh in mode 03h change nothing at all."""
    err = []
    for ah in [*range(0x1D, 0x4F), *range(0x50, 0x100)]:
        m.sync()
        before = m.snapshot(), dict(m.r['crtc']), dict(m.r['seq']), m.mem(0x400, 0x100), bytes(m.vram), m.dac_bytes()
        regs = {'ax': ah << 8 | 0x5A, 'bx': 0x1234, 'cx': 0x2345, 'dx': 0x3456, 'si': 0x4567, 'di': 0x5678, 'bp': 0x6789}
        got = call_all(m, regs)
        m.sync()
        after = m.snapshot(), dict(m.r['crtc']), dict(m.r['seq']), m.mem(0x400, 0x100), bytes(m.vram), m.dac_bytes()
        want = {n: (KEEP_HIGH[n] << 16 | regs[n[1:]]) if n in KEEP_HIGH else
                {'ds': 0x1234, 'es': 0x5678, 'fs': 0x2345, 'gs': 0x3456}[n] for n in KEEP_REGS}
        bad = [n.upper() for n in KEEP_REGS if got[n] != want[n]]
        bad += [w for w, a, b in zip(('VGA registers', 'CRTC', 'sequencer', 'BIOS data', 'video memory', 'DAC'),
                                     after, before) if a != b]
        if bad:
            err.append('AH=%02Xh changed %s' % (ah, ', '.join(bad)))
    return err


TESTS: list[tuple[str, Callable[[Ctx], None]]] = [
    ('header', t_header), ('post', t_post), ('signon', t_signon), ('signon_chips', t_signon_chips), ('memsize', t_memsize), ('post_pci', t_post_pci), ('post_state', t_post_state), ('wake3c3', t_wake3c3), ('power_up', t_power_up), ('mclk_pause', t_mclk_pause), ('dclk_pll', t_dclk_pll), ('dclk_load', t_dclk_load), ('engine_warm', t_engine_warm), ('vplus', t_vplus), ('quiet', t_quiet), ('hold', t_hold),
    ('image', t_image), ('once', t_once), ('ipc_area', t_ipc_area), ('int10_hook', t_int10_hook),
    ('int10_regs', t_int10_regs), ('int10_segs', t_int10_segs), ('int10_mode3', t_int10_mode3),
    ('int10_tty', t_int10_tty),
    ('int10_window', t_int10_window), ('int10_pages', t_int10_pages), ('int10_sizes', t_int10_sizes),
    ('int10_chars', t_int10_chars), ('int10_font', t_int10_font),
    ('int10_modes', t_int10_modes), ('int10_modeset', t_int10_modeset), ('int10_string', t_int10_string),
    ('int10_ident', t_int10_ident), ('int10_alt', t_int10_alt), ('int10_mode12', t_int10_mode12),
    ('int10_fonts', t_int10_fonts), ('int10_fonttabs', t_int10_fonttabs),
    ('int10_mode13', t_int10_mode13), ('int10_palette', t_int10_palette),
    ('int10_attr_flip', t_int10_attr_flip), ('int10_cr45', t_int10_cr45), ('int10_sra', t_int10_sra), ('int10_cr31', t_int10_cr31), ('int10_cr53', t_int10_cr53), ('vbe_fifo_m', t_vbe_fifo_m),
    ('int10_stack', t_int10_stack), ('int10_keep', t_int10_keep),
]


_W: dict[str, Any] = {}                          # the worker's ROM and POST snapshot cache


def _init(chip: str, data: bytes) -> None:
    Machine.chip = CHIP_CODES[chip]
    Machine.cr2f = CHIP_CR2F.get(chip)
    _W.update(data=data, cache={})


def _run(name: str, verbose: bool) -> tuple[str, str]:
    """One test on a machine of its own (POST from the worker's snapshot, as tests.py does)."""
    c = Ctx(_W['data'], _W['cache'])
    try:
        dict(TESTS)[name](c)
        return 'PASS', '; '.join(c.notes)
    except Skip as e:
        return 'SKIP', str(e)
    except Exception as e:                       # an assertion, or POST that did not return
        if verbose:
            traceback.print_exc()
        return 'FAIL', str(e) or type(e).__name__


def main() -> int:
    ap = argparse.ArgumentParser(description='emulator tests for the VBIOS, PCI option ROM')
    ap.add_argument('rom', nargs='?', default='build/video/rein/86c764.vbi', help='ROM file')
    ap.add_argument('--chip', choices=sorted(CHIP_CODES), default='764p',
                    help='the chip model (default 764p: the 86C764-P, a Trio64; 765 the Trio64V+)')
    ap.add_argument('-k', action='append', help='run only these tests (repeatable)')
    ap.add_argument('-v', action='store_true', help='print the traceback of a failure')
    ap.add_argument('-j', type=int, default=os.cpu_count() or 1,
                    help='tests run at once, each in a process of its own (default: the number of cores)')
    a = ap.parse_args()
    with open(a.rom, 'rb') as f:
        data = f.read()
    names = [n for n, _ in TESTS if not a.k or n in a.k]
    if a.k and len(names) != len(set(a.k)):
        ap.error('unknown test in -k; tests: ' + ', '.join(n for n, _ in TESTS))
    counts = {'PASS': 0, 'FAIL': 0, 'SKIP': 0}
    with concurrent.futures.ProcessPoolExecutor(max(1, min(a.j, len(names))), initializer=_init,
                                                initargs=(a.chip, data)) as pool:
        futs = [pool.submit(_run, n, a.v) for n in names]
        for name, fut in zip(names, futs):       # printed in the order of TESTS
            res, why = fut.result()
            counts[res] += 1
            print('%-4s %-12s %s' % (res, name, why), flush=True)
    print('%d passed, %d failed, %d skipped' % (counts['PASS'], counts['FAIL'], counts['SKIP']))
    return 1 if counts['FAIL'] else 0


if __name__ == '__main__':
    sys.exit(main())
