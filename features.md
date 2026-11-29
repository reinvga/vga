# Features

What the reinVGA ROM supports, at ROM 0.7.4. [CHANGELOG.md](CHANGELOG.md) shows how it got here.

## Summary

- One ROM image, a 32 KB PCI option ROM for the S3 Trio64 and the Trio64V+ (PCI 5333:8811), in
  `86c764.vbi` for the 86C764-P and the 86C764X and, the same file, `86c765.vbi` for the 86C765
  (`make vbios-86c765`). Other PCI IDs can be written into it at build time. The 64 KB file holds
  the image twice (ROM-4), so a board may map either half of the EEPROM (the DSP-3364P maps the
  upper half).
- All three 764 test cards ran 0.1.30 code (2026-11-28): the ECS VI-941B (86C764-P, 2 MB) and the
  ExpertColor DSP-3364P (86C764X, 2 MB) give 158 PASS, 0 FAIL, 0 WARN in VALIDATE, the ECS VI-940
  (86C764-P, 1 MB) 148, 0, 0. The STB Powergraph 64 (86C765, 2 MB) runs 0.7.4 with a picture
  (2026-11-28, run 765_003, 158 PASS). On the Hercules Terminator 64 (86C765, 2 MB) 0.7.4 and 0.8.0
  pass the same tests, but the picture stays black at most cold boots (#182). The 764 cards have not
  run a 0.7 ROM yet (0.7.0 to 0.7.4: the fixes of #189 and the Trio64V+ rows). The 775 cards have
  not been run with the current ROM.
- All standard VGA modes (00h-13h) and the standard INT 10h functions AH=00h-13h, 1Ah, 1Bh and 1Ch
  are in.
- VBE 1.2 is in: 23 VESA modes up to 1280x1024 in 256 colours and 1024x768 in 64K colours, and
  functions 4F00h-4F08h. 4F08h (ROM 0.1.22) reports the Trio64's fixed 6-bit DAC.
- Up to 4 MB of video memory on every chip, as far as its data book allows (owner's decision,
  2026-11-28); no VESA mode needs more than 2 MB yet.
- Nothing from VBE 2.0 or later: no linear frame buffer, no protected mode interface, no power
  management. 4F15h (VBE/DDC) answers but reads no EDID: BL=00h reports no DDC level (AX=004Fh, BX=0000h), every
  other call fails with AX=014Fh (VBE-84).
- The graphics engine clears video memory at a VESA graphics mode set (#72), and is used nowhere
  else yet. The emulator models its fill, BitBLT and colour expansion (#71), and a card showed the
  details the model assumes (#138), ready for the text output of #74. In VESA graphics modes other
  than 102h, the BIOS text and pixel calls draw nothing, except AH=0Eh in the direct colour modes
  10Dh-117h, so that DOS output is seen there (#77; the engine scrolls).
- Every feature is tested in the emulator, and CI runs the ROM tests and the emulator suite on
  the Trio64 and the Trio64V+ models. On the 764 cards (2026-11-28, 0.1.30 code) every VESA mode runs at its
  expected refresh rate (4F15h is an INFO, "DDC2 not offered"). The engine clear takes the 101h
  mode set with clear from 21.4 to 11.8 ms on the VI-941B and from 19.9 to 11.6 ms on the
  DSP-3364P (0.1.23). The 765 and 775 are checked in the emulator and, for the VESA modes, in
  86Box.

## Legend

- Yes: in the ROM. Partial: in the ROM with a limit given in the notes. No: not in the ROM. N/A:
  not applicable to a VGA BIOS (the call belongs to other hardware).
- Checked on: Card (a real card, 86C764-P or 86C764X), 86Box, Emu (the emulator suite, `make check`).

## Chips and cards

| Chip | Test cards | ROM | Checked on | Notes |
| --- | --- | --- | --- | --- |
| 86C764-P, Trio64 | ECS VI-940 (two, 1 MB), ECS VI-941B (2 MB) | Yes | Card | The card baseline. With 0.1.30 code (2026-11-28, runs 764p_011, 764p_012) the VI-941B passes all 158 VALIDATE tests and the VI-940 all 148 it runs with 1 MB. The VI-941B's strapping pins float, so its DRAM timing (CR68 bits 3-0) changes from boot to boot, a fault of that board |
| 86C764X, Trio64 PnP | ExpertColor DSP-3364P, 2 MB | Yes | Card | ROM 0.1.30 passes all 158 VALIDATE tests at the default 50 MHz memory clock (2026-11-28, run 764x_010). The card's own BIOS runs 70 MHz (`make MCLK=70`); its VRAM test passed at 70 MHz. Its strapping pins float, a fault of that board: CR36, CR37 and CR68 read 9Eh 7Fh FDh or 8Eh 0Eh 8Dh from boot to boot. Only VL-Bus and monitor ID bits change (T32/64 Table 5-2); the DRAM timing (CR68 bits 3-0) stays fixed, and VALIDATE gives the same result in both states |
| 86C765, Trio64V+ | STB Powergraph 64, Hercules Terminator 64 | Partial | Card, 86Box | Same image. `make vbios-86c765` writes it as `86c765.vbi`. Both boards read CR36 = 92h (2 MB, 1-cycle EDO), CR37 = FFh, CR68 = FFh and CR6F = 1Eh (LPB mode), and 0.7.4 names them "Trio64V+ 86C765" with "1-cycle EDO" in the sign-on. The V+ pulls its strapping pins high inside the chip (V+ 5), so these bits cannot float: the 00b memory type is the board's own pull-downs. On the STB Powergraph 64 (CR2F = 41h, PCI revision 40h) ROM 0.7.4 shows the picture (2026-11-28, run 765_003): VALIDATE passes every test (158 PASS, the counts of the 764X), and VBESHOW, VGASHOW, EGASHOW and CGASHOW give the Hercules board's results. On the Hercules Terminator 64 (CR2F = 54h) ROM 0.7.4 gives the same results (run 765_002, 158 PASS), but the picture is black at most cold boots: one boot gave the picture and the next three were black (2026-11-28). ROM 0.8.0, with the pixel clock pause before POST's mode set, is the same (2026-11-29, run 765_004, 158 PASS): the first cold power-on after the ROM was programmed gave the picture, the next three were black. ROM 0.1.30 was black there too (run 765_001). The board's own BIOS never gives a black boot. On a black boot the attribute palette reads 00h and the DAC takes no write ([cleanroom-facts/s3/cleanroom/spec-a-post.md](cleanroom-facts/s3/cleanroom/spec-a-post.md), open question 15); the cause is open (#182). In 86Box the BIOS choice "reinVGA Trio64V+" of the S3 Trio64V+ PCI card runs the same image and shows the picture |
| 86C775, Trio64V2/DX | Gainward GW503A, ST775C | Partial | none | Needs `DEVICE=0x8901` at build; not run |
| 86C732 Trio32, 86C767 Trio64UV+ | none | No | none | Found by the tools only |

## POST

| Feature | Status | Checked on | Notes |
| --- | --- | --- | --- |
| Power-up pause | Yes | Emu | At least 2 ms on the PIT before the first access to the chip, for the DRAM and the chip after power-on (ROM 0.7.4, owner's choice) |
| Wake, unlock and identify the chip | Yes | Card | Includes the 3C3h wake the DSP-3364P needs (#58); a Trio64V+ gets 3C3h = 01h after the unlock (POST-46, ROM 0.7.4, Emu) |
| Memory size, 1, 2 or 4 MB | Yes | Card | Up to 4 MB on every chip, as far as its data book allows (owner's project decision, 2026-11-28): 4 MB is tried first, on a Trio64 with fast page memory only (the book requires it for 4 MB), on a Trio64V+ with fast page or EDO memory (from ROM 0.7.4). No 4 MB card has been run. No VESA mode needs more than 2 MB yet |
| Memory clock | Yes | Card | 50 MHz default, `make MCLK=50..70`. POST first waits for a graphics engine command a warm boot may find running, and pauses at least 250 us after the load. Before its mode 03h set, POST selects that mode's pixel clock and waits at least 2 ms, so the first palette writes come on a settled clock (project choices; the last two for #182, ROM 0.7.5. On the Hercules Terminator 64 ROM 0.8.0 is still black at most cold boots, run 765_004) |
| Sign-on with chip, memory, clock, version | Yes | Card | Names the 86C764X and 86C764-P by CR2F (#109), and from ROM 0.7.4 the Trio64V+ ("Trio64V+ 86C765", "1-cycle EDO"; #118, Emu). Held on screen 1.92 s (35 timer periods; 1.98 s before ROM 0.7.5) |
| Mode 03h at boot, re-run on warm reset | Yes | Card | From ROM 0.7.3 every init call runs the whole POST, apart from the INT 10h hook and the sign-on hold (#189 group D, Emu) |
| Registers left after POST | Yes | Emu | S3 registers locked, index registers on SR04, GR06 and CR0F (ROM 0.7.2, #189 group A); the Trio64V+ forms of CR65 and CR66 (ROM 0.7.4) |
| Inter-applications area 0040:00F0h-00FFh left alone | Yes | Card | #86 |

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
| 01h-03h | Cursor shape and position | Yes | Card | Cursor off writes CR0Ah/CR0Bh = 1Eh/00h (#89). Cursor emulation adjusts every cell height, 8 lines too (#189 group B, emulator only) |
| 04h | Light pen | Partial | Card | Returns "no light pen" |
| 05h | Active page | Yes | Card | |
| 06h, 07h | Scroll window | Yes | Card | Text and graphics modes |
| 08h-0Ah | Read and write character | Yes | Card | Colour 0 drawn in modes 06h and 11h (#88). AH=09h uses page 0 in the one-page graphics modes and draws the mode 13h background in colour BH (#189 group F, emulator only) |
| 0Bh | CGA palette | Yes | Card | |
| 0Ch, 0Dh | Write and read pixel | Yes | Card | |
| 0Eh, 13h | Teletype, write string | Yes | Card | |
| 10h | Palette registers and DAC | Yes | Card | AX=1013h four-page mode clears AR14 bits 1-0 (ROM 0.7.2, #189 group G, Emu) |
| 11h | Fonts | Yes | Card | |
| 12h | Alternate select, BL=10h, 20h, 30h-34h, 36h | Yes | Card | |
| 12h | BL=35h display switch | Yes | Card | Decoders off and on through 46E8h and 3C3h, as BL=32h (#143); VALIDATE passes on both 764 cards (764p_006, 764x_006) |
| 1Ah | Display combination, get | Yes | Card | |
| 1Ah | Display combination, set (AL=01h) | Yes | Card | VALIDATE sets every DCC table entry and reads it back; passes on both 764 cards (764p_006, 764x_006). The table is IBM's 16 entries, 0040:008Ah = 0Bh after POST (issue #176, ROM 0.7.2; emulator only so far) |
| 1Bh | Functionality and state block | Yes | Card | |
| 1Ch | Save and restore video state | Yes | Card | |
| 14h-19h | none on a VGA | N/A | Emu | Not applicable to a VGA: 14h and 15h are PC Convertible LCD calls, 16h-19h are not defined; they return unchanged, as VALIDATE checks (#126) |

## VESA BIOS Extension

| Function | Status | Checked on | Notes |
| --- | --- | --- | --- |
| 4F00h controller information | Yes | Card | Reports VBE 1.2 |
| 4F01h mode information | Yes | Card | |
| 4F02h set mode | Yes | Card | |
| 4F03h current mode | Yes | Card | |
| 4F04h save and restore state | Yes | Card | AH=1Ch classes plus S3 registers |
| 4F05h window control, far window function | Yes | Card | |
| 4F06h logical scan line | Yes | Card | |
| 4F07h display start | Yes | Card | Start above 256 KB through CR69 |
| 4F08h DAC palette width | Yes | Card, Emu | Always 6 bits, the Trio64's DAC. The one VALIDATE FAIL on the cards up to ROM 0.1.21; passes on the VI-941B and the DSP-3364P from 0.1.22 |
| 4F09h-4F0Ah (VBE 2.0) | No | | Out of scope: VBE 1.2 only |
| 4F10h power management (VBE/PM) | No | | Held off for ROM space (#68) |
| 4F15h DDC, EDID | Stub | Emu | As a board without DDC lines (VBE-84): BL=00h AX=004Fh, BX=0000h (no DDC level); BL=01h and the others fail with AX=014Fh, no EDID; VALIDATE gives an INFO, before it a WARN |
| Linear frame buffer | No | | VBE 2.0 feature |

## VESA modes

| Mode | Picture | Colours | Memory | Status | Checked on |
| --- | --- | --- | --- | --- | --- |
| 100h | 640x400 | 256 | 1 MB | Yes | Card, 86Box, Emu |
| 101h | 640x480 | 256 | 1 MB | Yes | Card, 86Box, Emu |
| 102h | 800x600 | 16 | 1 MB | Yes | Card, 86Box, Emu; banks past 256 KB fixed (#99) |
| 103h | 800x600 | 256 | 1 MB | Yes | Card, 86Box, Emu |
| 104h | 1024x768 | 16 | 1 MB | Yes | Card, 86Box, Emu; banks past 256 KB fixed (#99) |
| 105h | 1024x768 | 256 | 1 MB | Yes | Card, 86Box, Emu |
| 106h | 1280x1024 | 16 | | No | Needs 108 MHz in a planar mode |
| 107h | 1280x1024 | 256 | 2 MB | Yes | Card, 86Box, Emu |
| 108h | 80x60 text | 16 | 1 MB | Yes | Card, 86Box, Emu |
| 109h-10Ch | 132x25, 43, 50, 60 text | 16 | | No | Held back: lock up or a garbled picture on the DSP-3364P (#98) |
| 10Dh-10Fh | 320x200 | 32K, 64K, 16.8M | 1 MB | Yes | Card, Emu (86Box shows them at 140 Hz, an 86Box fault). 10Fh up to ROM 0.1.29 repeated a slice of each line on the 764 cards (issue #165) |
| 110h, 111h | 640x480 | 32K, 64K | 1 MB | Yes | Card, 86Box, Emu |
| 112h | 640x480 | 16.8M | 2 MB | Yes | Card, 86Box, Emu |
| 113h, 114h | 800x600 | 32K, 64K | 1 MB | Yes | Card, 86Box, Emu; DMT sync and blank (#90) |
| 115h | 800x600 | 16.8M | 2 MB | Yes | Card, 86Box, Emu |
| 116h, 117h | 1024x768 | 32K, 64K | 2 MB | Yes | Card, 86Box, Emu; DMT sync and blank (#90) |
| 118h-11Bh | 1024x768 16.8M, 1280x1024 high colour | | | No | Pixel clock above the chip's limit |

All modes use 60 Hz DMT timings or the IBM 70 Hz 400-line timing. A mode that needs 2 MB is listed
on a 1 MB card but cannot be set. Card: VALIDATE sets each mode and measures its refresh rate on
the VI-941B and the DSP-3364P (2 MB).

## Output in VESA modes

| Feature | Status | Notes |
| --- | --- | --- |
| BIOS text and pixel calls in VESA text modes and 102h | Yes | |
| AH=0Eh (teletype, DOS output) in the direct colour modes 10Dh-117h | Yes | #77; ModeAttributes D2 stays 0. Checked by VALIDATE (`AH=0Eh text in mode` lines) and shown by VBESHOW; card run pending |
| BIOS text and pixel calls in other VESA graphics modes | No | #74, #75 |
| Graphics engine (fills, BitBLT) | Partial | The clear at a VESA mode set, and the AH=0Eh scroll in the direct colour modes (one BitBLT and one fill, #77); colour expansion modelled in the emulator and checked on a card, not used yet (#71, #74, #76) |
| Clearing memory at a VESA mode set | Yes | One graphics engine fill of all memory, the CPU if the engine does not finish (#72); the standard modes by the CPU. Checked on the VI-941B and the DSP-3364P with ROM 0.1.23: the last 64 KB of 2 MB reads zero |

## Known open bugs

| Issue | What |
| --- | --- |
| #98 | VESA 109h-10Ch (132-column text) lock up the DSP-3364P; the modes are held back |
| #182 | The Hercules Terminator 64 (86C765) shows a black picture at most cold boots, on every ROM up to 0.8.0 (runs 765_001, 765_002, 765_004); the STB Powergraph 64 does not |

Fixed since ROM 0.1.15 and verified on the cards: #86, #88, #89, #90, #99, #143, #148, #149, #152,
#153, #156, #165. Fixed in 0.7.x, emulator only so far: #176 and every #189 group (A to H).
