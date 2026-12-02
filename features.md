# Features

What reinVGA does today: the ROM on each chip of the S3 Trio64 family and what each DOS tool
does. ROM 0.8.2, tools 1.0.4 (main, 29 November 2026).

## Chips

The ROM is one image, `86c764_or_765.vbi`, for every chip it supports. The 86C764-P, the 86C764X
and the 86C765 get the same feature set: everything in "The ROM" below holds on all three, and
the few places where the ROM acts by chip are named there.

| Chip | ROM | Tools | Test cards | Latest card result (VALIDATE PASS / FAIL / WARN) |
| --- | --- | --- | --- | --- |
| 86C764-P, Trio64 | Yes, the full feature set | Yes | ECS VI-941B (2 MB), two ECS VI-940 (1 MB) | VI-941B 158 / 0 / 0 (0.8.1, run 764p_015); both VI-940 148 / 0 / 0 (0.8.2, runs 764p_016, 764p_017) |
| 86C764X, Trio64 PnP | Yes, identical to the 86C764-P | Yes | ExpertColor DSP-3364P (2 MB) | 158 / 0 / 0 (0.8.1, run 764x_011) |
| 86C765, Trio64V+ | Yes, identical to the 86C764-P | Yes | STB Powergraph 64, Hercules Terminator 64 (2 MB each) | both 158 / 0 / 0 (0.8.1, runs 765_009, 765_010) |
| 86C775, Trio64V2/DX (86C785 GX) | No: out of scope for now | Yes | Gainward GW503A, ST775C | not run on our ROM |
| 86C732 Trio32, 86C767 Trio64UV+ | No: no card to test on | Yes, found and named | none | none |

A 1 MB card runs fewer VALIDATE tests (148): the modes that need 2 MB are skipped. These results
are of VALIDATE before issue #253 split its S3 checks out into S3TESTS: a run since gives VALIDATE
and S3TESTS lines, which add up to the same checks.

## The ROM

### Image and build

- A 32 KB PCI option ROM with the Trio64's PCI IDs, 5333:8811, which the Trio64V+ shares. The
  64 KB file holds the image twice, so a board may map either half of its EEPROM (ROM-4).
- Build options: `VENDOR=` and `DEVICE=` write another card's PCI IDs, `PAD=32|64|128` sets the
  file size, `MCLK=` the memory clock (50 to 70 MHz, the nearest PLL setting; above the data
  book's 60 MHz is an overclock of the board). See [bios.md](bios.md).
- `make vbios-diag` builds a diagnostic variant with an on-screen register check, for a real card.

### POST

| Feature | Notes |
| --- | --- |
| Power-up pause | At least 2 ms before the first access to the chip |
| Wake, unlock, identify | 3C3h wake (the DSP-3364P needs it); a Trio64V+ gets 3C3h = 01h after the unlock |
| Pixel clock PLL restart | Down for at least 10 ms, up, then 10 ms, on every chip (#182: the Hercules board's pixel clock did not start at some power-ons) |
| Memory clock | Loaded from the build's `MCLK`; waits for a running graphics engine command first and pauses at least 250 us after the load |
| Memory size | 1, 2 or 4 MB, within each data book's limits (4 MB on a Trio64 with fast page memory, on a Trio64V+ with fast page or EDO) |
| Sign-on | ROM version and commit, then the chip (86C764-P, 86C764X or Trio64V+ 86C765 by CR2F), the memory size and type, the memory clock; held 1.92 s |
| Mode 03h at boot | Every init call, a warm reset too, runs the whole POST |
| Registers after POST | S3 registers locked, index registers on SR04, GR06 and CR0F; the Trio64V+ CR65 and CR66 rows on the V+ |
| BIOS data | Inter-applications area 0040:00F0h-00FFh left alone; display combination 0040:008Ah = 0Bh |

### Standard VGA modes

All of 00h-13h at the IBM timings: text at 200, 350 and 400 lines, 07h monochrome, CGA 04h-06h,
EGA 0Dh-10h, 11h, 12h and 13h, and 43 and 50 line text through AH=11h.

CPU access to video memory: every mode set turns on the 16-bit VGA memory path (CR31 bit 2, every
mode) and, below a 57 MHz memory clock, 2-MCLK CPU writes (SRA bit 7, every mode). On the 1 MB
86C764-P, 16- and 32-bit writes are as fast as the stock ROM's or faster in every standard mode; in
the packed and direct colour VESA modes the 16-bit path doubles 32-bit writes on the 86C764X (#186).
Measurements against the stock ROM: [performance.md](performance.md).

### INT 10h functions

| AH | Function | Notes |
| --- | --- | --- |
| 00h, 0Fh | Set and get mode | |
| 01h-03h | Cursor shape and position | Cursor emulation at every cell height |
| 04h | Light pen | Reports no light pen |
| 05h | Active page | |
| 06h, 07h | Scroll window | Text and graphics modes |
| 08h-0Ah | Read and write character | |
| 0Bh | CGA palette | |
| 0Ch, 0Dh | Write and read pixel | |
| 0Eh, 13h | Teletype, write string | |
| 10h | Palette registers and DAC | |
| 11h | Fonts | |
| 12h | Alternate select | BL=10h, 20h, 30h-36h; BL=35h switches the display through 46E8h and 3C3h |
| 1Ah | Display combination | Get and set; IBM's 16-entry table |
| 1Bh | Functionality and state block | |
| 1Ch | Save and restore video state | |
| 14h-19h | Not VGA functions | Return unchanged |

### VESA BIOS Extension 1.2

| Function | Notes |
| --- | --- |
| 4F00h-4F03h | Controller information (VBE 1.2), mode information, set mode, current mode |
| 4F04h | Save and restore state: the AH=1Ch classes and the S3 registers |
| 4F05h | Window control, and the far window function |
| 4F06h, 4F07h | Logical scan line, display start (above 256 KB through CR69) |
| 4F08h | DAC width: always 6 bits |
| 4F15h | VBE/DDC answers as a board without DDC lines: no EDID |
| Not in | VBE 2.0 and later (no linear frame buffer, 4F09h, 4F0Ah), VBE/PM 4F10h (held off for ROM space) |

### VESA modes

23 modes, at 60 Hz DMT timings or the IBM 70 Hz 400-line timing:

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

Not offered: 106h and 118h-11Bh (pixel clock above the chip's limit). A mode that needs 2 MB is listed on a 1 MB card but cannot be
set. The display FIFO is set per mode.

### Output and the graphics engine

- The BIOS text and pixel calls (AH=06h-0Eh, 13h) draw in every VESA mode but 104h: the text
  modes, 102h, the 256-colour modes 100h, 101h, 103h, 105h and 107h and the direct colour modes
  10Dh-117h (ModeAttributes D2 = 1; #74, #77), so DOS output is seen there.
  No output in 104h is a project decision: games do not use that mode (#75). Which of these calls
  real programs make: [docs/vesa-survey.md](docs/vesa-survey.md).
- The graphics engine clears video memory at a VESA mode set (one fill), and moves the lines of a
  scroll in the 256-colour and direct colour modes.

## The tools

DOS tools for a 386 or later; each runs on any VGA BIOS (a stock one too) and on every chip in
"Chips", and names the chip it finds. Details and options: [tools.md](tools.md).

| Tool | What it does |
| --- | --- |
| VALIDATE | Tests the video BIOS against public sources, chip-free (standard VGA registers, INT 10h and VBE only): every VGA mode against the IBM reference, the BIOS functions, every VESA mode and VBE function, the BIOS text and pixel calls in the 256-colour and direct colour modes. One PASS, FAIL, WARN, INFO or SKIP line per test, in eight groups (`/G`) |
| S3TESTS | Tests an S3 Trio64-family BIOS against the chip data books: chip ID, memory clock and type, the S3 extensions off in every VGA mode, every VESA mode's registers, PLL and memory mapping, the S3 side of the VBE functions, 4F14h, the VRAM test, graphics engine fill speed (INFO). Lines as VALIDATE's, in seven groups |
| VBESHOW | Shows each VESA mode the BIOS lists with a frame and a pattern, and measures its refresh, line frequency and total lines; interactive, every mode in turn or robot; register overrides (`/O`) and an LCD phase pattern (`/L`) |
| VGASHOW, EGASHOW, CGASHOW | The same for the standard modes 00h-13h, split by adapter: 400-line text and 11h-13h, 350-line text and 0Dh-10h, 200-line text and 04h-06h |
| DACDUMP | Prints the miscellaneous output register and the 256 DAC entries |
| VGALOG | Resident INT 10h logger: mode sets and VBE calls, to a file or a RAM ring; port access trace of mode sets and far window function calls |
| VGAREGS | Appends a snapshot of the sequencer, CRTC, graphics controller and PCI registers to `VGAREGS.TXT` |
| VGAREGSW | The same snapshot from a Windows 9x console, and a watch of register changes over time |
| NEXTNAME | Names the next results archive by the chip on the card (`764P`, `764X`, `765`, ...) and a run number |
| RUNTESTS.BAT | The card run: VALIDATE, S3TESTS and every viewer under VGALOG, VGAREGS snapshots, packed into a numbered archive in `RESULTS` |

## Checks

- Emulator: every feature above has a test in [src/emu/](src/emu/), run on the Trio64 model and,
  for the tests that depend on the chip, on the Trio64V+ model (`make check`, CI).
- 86Box: the VESA modes, Windows 98 and DOS games, with our 86Box fork's "reinVGA" BIOS choices.
- Cards: RUNTESTS.BAT on every test card in "Chips"; the results are on the issues.
