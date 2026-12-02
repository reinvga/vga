# Features

reinVGA is an open source video BIOS for PCI graphics cards with the S3 Trio64 and Trio64V+ chips,
with DOS tools that test a video BIOS on a real card. This page describes what the ROM and the
tools do. [bios.md](bios.md) covers building the ROM, and [tools.md](tools.md) covers running the
tools.

## Chips

One ROM image, `86c764_or_765.vbi`, serves every supported chip. The chips share the PCI IDs
5333:8811, and the ROM tells them apart by their revision register (CR2F).

| Chip | ROM | Tools | Test cards |
| --- | --- | --- | --- |
| 86C764-P, Trio64 | Yes | Yes | ECS VI-941B (2 MB), two ECS VI-940 (1 MB) |
| 86C764X, Trio64 PnP | Yes | Yes | ExpertColor DSP-3364P (2 MB) |
| 86C765, Trio64V+ | Yes | Yes | STB Powergraph 64, Hercules Terminator 64 (2 MB each) |
| 86C775, Trio64V2/DX (86C785 GX) | No | Yes | Gainward GW503A, ST775C |
| 86C732 Trio32, 86C767 Trio64UV+ | No, no card to test on | Found and named | none |

All three supported chips get the same features. The few places where the ROM acts differently by
chip are noted below.

## The ROM

### Image

- A 32 KB PCI option ROM, stored twice in a 64 KB file, so a board may map either half of its
  EEPROM.
- Real-mode code for a 486 or later.
- Build options: other PCI IDs (`VENDOR=`, `DEVICE=`), the file size (`PAD=32|64|128`) and the
  memory clock (`MCLK=`, 50 to 70 MHz, default 55 MHz; above the data book's 60 MHz is an
  overclock). See [bios.md](bios.md).
- `make vbios-diag` builds a diagnostic variant that shows a register check on the screen.

### Power-on (POST)

| Step | What it does |
| --- | --- |
| Power-up pause | Waits at least 2 ms before the first access to the chip |
| Wake, unlock, identify | Wakes the chip through 3C3h, unlocks the S3 registers and identifies the chip by CR2D-CR2F |
| Pixel clock PLL | Restarts the PLL: off for at least 10 ms, on, then 10 ms to settle |
| Memory clock | Loads the build's `MCLK`, after any running graphics engine command has finished |
| Memory size | Finds 1, 2 or 4 MB, within each chip's data book limits |
| Sign-on | Two lines: the ROM name, version and commit; then the chip, its revision, the memory size and type, and the memory clock. Held on screen for about 2 s |
| Mode 03h | Sets 80x25 text. Every init call, a warm reset too, runs the whole POST |
| Registers left | The S3 registers locked again; on the Trio64V+ its extra registers set up as well |
| BIOS data | Display combination code 0Bh at 0040:008Ah; the inter-application area 0040:00F0h-00FFh left alone |

### Standard VGA modes

All of 00h-13h at the IBM timings: text at 200, 350 and 400 lines, monochrome 07h, CGA 04h-06h,
EGA 0Dh-10h, and 11h, 12h and 13h. AH=11h gives 43 and 50 line text.

Every mode set turns on the 16-bit path to video memory. Below a 57 MHz memory clock it also turns
on 2-MCLK CPU writes. Speed against a card's own ROM: [performance.md](performance.md).

### INT 10h functions

| AH | Function | Notes |
| --- | --- | --- |
| 00h, 0Fh | Set and get mode | |
| 01h-03h | Cursor shape and position | Cursor emulation at every character height |
| 04h | Light pen | Reports no light pen |
| 05h | Active page | |
| 06h, 07h | Scroll window | Text and graphics modes |
| 08h-0Ah | Read and write character | Text and graphics modes |
| 0Bh | CGA palette | |
| 0Ch, 0Dh | Write and read pixel | |
| 0Eh, 13h | Teletype, write string | Text and graphics modes |
| 10h | Palette registers and DAC | |
| 11h | Fonts | 8x8, 8x14 and 8x16 fonts, 9-dot alternates |
| 12h | Alternate select | BL=10h, 20h (print screen), 30h-36h; BL=35h switches the display through 46E8h and 3C3h |
| 1Ah | Display combination | Get and set, IBM's 16-entry table |
| 1Bh | Functionality and state | |
| 1Ch | Save and restore video state | |
| 4Fh | VESA BIOS Extension 1.2 | Below |

Any other function returns with every register unchanged.

### VESA BIOS Extension 1.2

| Function | Notes |
| --- | --- |
| 4F00h | Controller information, VBE version 1.2 |
| 4F01h | Mode information |
| 4F02h | Set mode, with or without clearing video memory |
| 4F03h | Current mode |
| 4F04h | Save and restore state: the AH=1Ch classes and the S3 registers |
| 4F05h | Window A bank, also through the far window function |
| 4F06h | Logical scan line length |
| 4F07h | Display start, in all of video memory |
| 4F08h | DAC width, always 6 bits |
| 4F15h | VBE/DDC: answers as a board with no DDC lines, so no EDID |

Not supported: VBE 2.0 and later (no linear frame buffer, no 4F09h or 4F0Ah), and VBE/PM (4F10h).

### VESA modes

23 modes, at 60 Hz VESA DMT timings, the IBM 400-line 70 Hz timing, or a 70 Hz line of our own
for 132 columns:

| Mode | Picture | Colours | Memory |
| --- | --- | --- | --- |
| 100h | 640x400 | 256 | 1 MB |
| 101h | 640x480 | 256 | 1 MB |
| 102h | 800x600 | 16 | 1 MB |
| 103h | 800x600 | 256 | 1 MB |
| 104h | 1024x768 | 16 | 1 MB |
| 105h | 1024x768 | 256 | 1 MB |
| 107h | 1280x1024 | 256 | 2 MB |
| 108h | 80x60 text | 16 | 1 MB |
| 109h-10Ch | 132x25, 132x43, 132x50, 132x60 text | 16 | 1 MB |
| 10Dh-10Fh | 320x200 | 32K, 64K, 16.8M | 1 MB |
| 110h, 111h | 640x480 | 32K, 64K | 1 MB |
| 112h | 640x480 | 16.8M | 2 MB |
| 113h, 114h | 800x600 | 32K, 64K | 1 MB |
| 115h | 800x600 | 16.8M | 2 MB |
| 116h, 117h | 1024x768 | 32K, 64K | 2 MB |

Not offered: 106h and 118h-11Bh, whose pixel clocks are above the chip's limit. A mode that needs
2 MB is listed on a 1 MB card, marked as not supported, and cannot be set. The display FIFO is set
for each mode and the build's memory clock.

### Output in VESA modes and the graphics engine

- The BIOS text and pixel calls (AH=06h-0Eh, 13h) work in every VESA mode except 104h: the text
  modes, 102h, the 256-colour modes and the direct colour modes. So DOS output can be seen there.
  In 104h the mode information says the calls are not supported, as VBE 1.2 allows.
- The graphics engine clears video memory at a VESA mode set and moves the lines of a scroll in
  the 256-colour and direct colour modes. If the engine does not finish, the CPU does the work.

## The tools

DOS programs for a 386 or later. Each runs with any VGA BIOS, a card's own ROM included, and on
every chip in "Chips", and names the chip it finds. Details and options: [tools.md](tools.md).

| Tool | What it does |
| --- | --- |
| VALIDATE | Tests a video BIOS against public sources, using only the standard VGA registers, INT 10h and VBE: every VGA mode against the IBM reference, the BIOS functions, every VESA mode and VBE function, and the BIOS text and pixel calls in VESA modes. One PASS, FAIL, WARN, INFO or SKIP line per test |
| S3TESTS | Tests an S3 Trio64-family BIOS against the chip data books: chip ID, memory clock and type, the S3 registers in every VGA and VESA mode, clocks and memory mapping, the S3 side of the VBE functions, a video memory test and the graphics engine fill speed |
| VBESHOW | Shows each VESA mode the BIOS lists with a frame and a pattern, and measures its refresh, line frequency and total lines. One mode, every mode in turn, or interactive; register overrides (`/O`) and an LCD phase pattern (`/L`) |
| VGASHOW, EGASHOW, CGASHOW | The same for the standard modes 00h-13h, grouped by adapter: 400-line text and 11h-13h, 350-line text and 0Dh-10h, 200-line text and 04h-06h |
| DACDUMP | Prints the miscellaneous output register and the 256 DAC entries |
| VGALOG | Resident INT 10h logger: mode sets and VBE calls, to a file or a RAM ring, with optional port traces of mode sets and window function calls |
| VGAREGS | Appends a snapshot of the sequencer, CRTC, graphics controller and PCI registers to `VGAREGS.TXT` |
| VGAREGSW | The same snapshot from a Windows 9x console, and a watch of register changes over time |
| NEXTNAME | Names the next results archive by the chip on the card (`764P`, `764X`, `765`, ...) and a run number |
| RUNTESTS.BAT | The full card run: VALIDATE, S3TESTS and every viewer under VGALOG, with VGAREGS snapshots, packed into a numbered archive in `RESULTS` |

## How it is checked

- Emulator: every ROM feature above has a test in [src/emu/](src/emu/). The tests run on a model
  of the Trio64 and, where the result depends on the chip, of the Trio64V+ (`make check`, CI).
- 86Box: the VESA modes, Windows 98 and DOS games, using our 86Box fork's "reinVGA" cards.
- Real cards: RUNTESTS.BAT on the test cards listed in "Chips".
