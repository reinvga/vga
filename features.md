# Features

What the reinVGA ROM supports, at ROM 0.1.15. [CHANGELOG.md](CHANGELOG.md) shows how it got here.

## Summary

- One ROM image, `86c764p.vbi`, a 32 KB PCI option ROM for the S3 Trio64 (PCI 5333:8811). Other
  PCI IDs can be written into it at build time. `86c764p-hi.vbi` holds the same image in the upper
  half of the EEPROM, for a board that maps that half (the DSP-3364P).
- ROM 0.1.19 has been run on every 764 test card: the two ECS VI-940 (86C764-P, 1 MB), the ECS
  VI-941B (86C764-P, 2 MB) and the ExpertColor DSP-3364P (86C764X, 2 MB). The 765 and 775 cards have
  not been run with the current ROM.
- All standard VGA modes (00h-13h) and the standard INT 10h functions AH=00h-13h, 1Ah, 1Bh and 1Ch
  are in.
- VBE 1.2 is in: 23 VESA modes up to 1280x1024 in 256 colours and 1024x768 in 64K colours, and
  functions 4F00h-4F07h. 4F08h (DAC width) is missing.
- Nothing from VBE 2.0 or later: no linear frame buffer, no protected mode interface, no DDC/EDID,
  no power management.
- The graphics engine is not used. In VESA graphics modes other than 102h, the BIOS text and pixel
  calls draw nothing.
- Every feature is tested in the emulator. Card results on the 764 cards are from ROM 0.1.19 (2026-11-25); the
  765 and 775 are checked in the emulator and, for the VESA modes, in 86Box.

## Legend

- Yes: in the ROM. Partial: in the ROM with a limit given in the notes. No: not in the ROM.
- Checked on: Card (a real card, 86C764-P or 86C764X), 86Box, Emu (the emulator suite, `make check`).

## Chips and cards

| Chip | Test cards | ROM | Checked on | Notes |
| --- | --- | --- | --- | --- |
| 86C764-P, Trio64 | ECS VI-940 (two, 1 MB), ECS VI-941B (2 MB) | Yes | Card | The card baseline; ROM 0.1.19 passes all but 4F08 on a VI-940 and the VI-941B (2026-11-25). The VI-941B's strapping pins float, so its DRAM timing (CR68 bits 3-0) changes from boot to boot, a fault of that board |
| 86C764X, Trio64 PnP | ExpertColor DSP-3364P, 2 MB | Yes | Card | ROM 0.1.19 passes all but 4F08 (2026-11-25). The card runs a 70 MHz memory clock (`make MCLK=70`); its VRAM test passed at 70 MHz |
| 86C765, Trio64V+ | STB Powergraph 64, Hercules Terminator 64 | Partial | none | Same image; not run on these cards |
| 86C775, Trio64V2/DX | Gainward GW503A, ST775C | Partial | none | Needs `DEVICE=0x8901` at build; not run |
| 86C732 Trio32, 86C767 Trio64UV+ | none | No | none | Found by the tools only |

## POST

| Feature | Status | Checked on | Notes |
| --- | --- | --- | --- |
| Wake, unlock and identify the chip | Yes | Card | 3C3h wake for the DSP-3364P: Emu only |
| Memory size, 1, 2 or 4 MB | Yes | Card | 4 MB tried first on fast page memory |
| Memory clock | Yes | Card | 50 MHz default, `make MCLK=50..70` |
| Sign-on with chip, memory, clock, version | Yes | Card | Names the 86C764X and 86C764-P by CR2F (#109): Emu, card run pending |
| Mode 03h at boot, re-run on warm reset | Yes | Card | |

## Standard VGA modes

| Modes | Status | Checked on | Notes |
| --- | --- | --- | --- |
| 00h-03h text, 400, 350 and 200 lines | Yes | Card | |
| 07h monochrome text, 400 and 350 lines | Yes | Card | Mono palette from video and intensify bits: Emu |
| 04h-06h CGA graphics | Yes | Card | |
| 0Dh-10h EGA graphics | Yes | Card | 0Fh mono palette: Emu |
| 11h, 12h 640x480 | Yes | Card | |
| 13h 320x200x256 | Yes | Card | |
| 43 and 50 line text (AH=11h) | Yes | Card | |

## INT 10h functions

| AH | Function | Status | Checked on | Notes |
| --- | --- | --- | --- | --- |
| 00h, 0Fh | Set and get mode | Yes | Card | |
| 01h-03h | Cursor shape and position | Yes | Card | Cursor-off value fixed in ROM 0.1.20 (#89), its card run pending |
| 04h | Light pen | Partial | Card | Returns "no light pen" |
| 05h | Active page | Yes | Card | |
| 06h, 07h | Scroll window | Yes | Card | Text and graphics modes |
| 08h-0Ah | Read and write character | Yes | Card | |
| 0Bh | CGA palette | Yes | Card | |
| 0Ch, 0Dh | Write and read pixel | Yes | Card | |
| 0Eh, 13h | Teletype, write string | Yes | Card | |
| 10h | Palette registers and DAC | Yes | Card | |
| 11h | Fonts | Yes | Card | |
| 12h | Alternate select, BL=10h, 20h, 30h-34h, 36h | Yes | Card | |
| 12h | BL=35h display switch | Yes | Emu | |
| 1Ah | Display combination, get | Yes | Card | |
| 1Ah | Display combination, set (AL=01h) | Yes | Emu | |
| 1Bh | Functionality and state block | Yes | Card | |
| 1Ch | Save and restore video state | Yes | Emu | |
| 14h-19h | none on a VGA | No | | Return unchanged |

## VESA BIOS Extension

| Function | Status | Checked on | Notes |
| --- | --- | --- | --- |
| 4F00h controller information | Yes | Card | Reports VBE 1.2 |
| 4F01h mode information | Yes | Card | |
| 4F02h set mode | Yes | Card | |
| 4F03h current mode | Yes | Emu | |
| 4F04h save and restore state | Yes | Emu | AH=1Ch classes plus S3 registers |
| 4F05h window control, far window function | Yes | Card | |
| 4F06h logical scan line | Yes | Emu | |
| 4F07h display start | Yes | Emu | |
| 4F08h DAC palette width | No | | Listed as an expected failure |
| 4F09h-4F0Ah (VBE 2.0) | No | | Out of scope: VBE 1.2 only |
| 4F10h power management (VBE/PM) | No | | Held off for ROM space (#68) |
| 4F15h DDC, EDID | No | | VALIDATE gives a WARN |
| Linear frame buffer | No | | VBE 2.0 feature |

## VESA modes

| Mode | Picture | Colours | Memory | Status | Checked on |
| --- | --- | --- | --- | --- | --- |
| 100h | 640x400 | 256 | 1 MB | Yes | 86Box, Emu |
| 101h | 640x480 | 256 | 1 MB | Yes | Card |
| 102h | 800x600 | 16 | 1 MB | Yes | 86Box, Emu |
| 103h | 800x600 | 256 | 1 MB | Yes | 86Box, Emu |
| 104h | 1024x768 | 16 | 1 MB | Yes | 86Box, Emu |
| 105h | 1024x768 | 256 | 1 MB | Yes | 86Box, Emu |
| 106h | 1280x1024 | 16 | | No | Needs 108 MHz in a planar mode |
| 107h | 1280x1024 | 256 | 2 MB | Yes | 86Box, Emu |
| 108h | 80x60 text | 16 | 1 MB | Yes | 86Box, Emu |
| 109h-10Ch | 132x25, 43, 50, 60 text | 16 | | No | Held back: lock up or a garbled picture on the DSP-3364P (#98) |
| 10Dh-10Fh | 320x200 | 32K, 64K, 16.8M | 1 MB | Yes | Emu (86Box shows them at 140 Hz, an 86Box fault) |
| 110h, 111h | 640x480 | 32K, 64K | 1 MB | Yes | 86Box, Emu |
| 112h | 640x480 | 16.8M | 2 MB | Yes | 86Box, Emu |
| 113h, 114h | 800x600 | 32K, 64K | 1 MB | Yes | 86Box, Emu; sync 32 since ROM 0.1.20 (#90), its card run pending |
| 115h | 800x600 | 16.8M | 2 MB | Yes | 86Box, Emu |
| 116h, 117h | 1024x768 | 32K, 64K | 2 MB | Yes | 86Box, Emu; blank 64 and sync 32 since ROM 0.1.20 (#90), its card run pending |
| 118h-11Bh | 1024x768 16.8M, 1280x1024 high colour | | | No | Pixel clock above the chip's limit |

All modes use 60 Hz DMT timings or the IBM 70 Hz 400-line timing. A mode that needs 2 MB is listed
on a 1 MB card but cannot be set.

## Output in VESA modes

| Feature | Status | Notes |
| --- | --- | --- |
| BIOS text and pixel calls in VESA text modes and 102h | Yes | |
| BIOS text and pixel calls in other VESA graphics modes | No | #74, #75, #77 |
| Graphics engine (fills, BitBLT) | No | #71, #72, #76 |
| Clearing memory at a VESA mode set | Yes | By the CPU, not the engine |

## Known open bugs

| Issue | What |
| --- | --- |
| #89 | AH=01h: cursor-off register values: fixed in ROM 0.1.20, VALIDATE's cursor test checks it, card run pending |
| #90 | VESA 113h, 114h, 116h, 117h: sync and blank one clock short: fixed in ROM 0.1.20, VALIDATE's VESA lines check it (HS, HB), card run pending |
