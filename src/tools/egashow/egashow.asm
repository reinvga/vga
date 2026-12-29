; EGASHOW.COM - standard video mode viewer (EGA modes 00h-03h, 07h at 350 lines, 0Dh-10h) for monitor and LCD checks of
; the Trio64-family VBIOS (386+). One of three viewers of the modes before VBE, which share their
; code (src/tools/common/stdshow.inc): CGASHOW, EGASHOW and VGASHOW.
;
; Purpose
;   The EGA modes as a VGA shows them: the text modes 00h-03h and 07h at 350 scan lines (INT 10h
;   AH=12h BL=30h AL=01h before each mode set; 8x14 cells, 9x14 in 07h, MODE-3) and the EGA
;   graphics modes 0Dh-10h. CGASHOW shows the CGA modes, VGASHOW the VGA ones, VBESHOW the VESA
;   modes.
;
; Usage
;   EGASHOW                list the 9 modes with their resolution and colour depth
;   EGASHOW mode [/S]      set one mode (hex: 0D, 0x0D or 0Dh) and show it; any key returns
;   EGASHOW /A [/S]        every mode in turn, in table order: a beep when the mode is up, any
;                          key for the next, Esc stops; a summary is printed at the end
;   EGASHOW /R [/S]        robot: as /A, but each mode stays about 0.5 s (9 BIOS ticks) and no key
;                          is needed (Esc still stops); for logs: EGASHOW /R /V > EGASHOW.LOG
;   EGASHOW /I [/S]        interactive: list of the modes on screen, arrows select, Enter shows,
;                          any key returns to the list, Esc quits
;   /V                     debug log in EGASHOW.DBG (see src/tools/common/vdebug.inc): the NASM
;                          version, the ROM version, every INT 10h call (AH=12h BL=30h and
;                          AH=00h for each mode), registers and per-frame timer counts
;   /S                     silent: no key waits (batch runs, the emulator)
;   /B                     modes 02h, 03h and 07h with blinking off (AX=1003h BL=00h): attribute bit 7
;                          then selects the bright backgrounds instead of blinking
;   /H, /?, /HELP          parameter list
;   A mode the tool does not show ends with exit 1 and "not one of the modes EGASHOW shows".
;
; The test pattern and what to expect
;   Every text mode: a white frame of full blocks (DBh) on the edge cells, all four edges visible, with the
;   number of each row inside its ends, 00-24: a band below row 24 is the monitor's or the timing's.
;   Text modes 00h and 01h: a large checker of 0xDB and space on the text segment, cursor hidden.
;   Modes 02h, 03h and 07h: the attribute chart, below. Graphics
;   modes: 16 vertical bars (or as many as the colours), written directly to video memory:
;   A0000h, the planar modes one plane at a time so each bar shows its colour, with SR02, GR05,
;   GR06 and GR08 left as the mode set made them. On top of the pattern, centred, an info box with three lines: the mode with resolution and colour
;   depth, the measured refresh in Hz, line frequency in kHz and the CRTC total lines, and the key
;   that follows. Mode 0Fh has four bars, the pixel values of planes 0 and 2 (fact-base/common/bios-rules.md
;   MODE-4): 0 black, 1 normal, 4 blinking, 5 bright, each with its label near the top. Text modes: the
;   lines are written into the text screen; graphics modes: a black
;   box with the ROM 8x16 font in white, drawn pixel by pixel. After each mode the result line
;   prints the mode, resolution, colour depth, measured refresh, line frequency and total lines.
;   Compare with the monitor's OSD. All standard modes are at most 31.5 kHz line frequency and
;   70 Hz, safe for every VGA monitor; no monitor warning is printed.
;   Expected on the current ROM (IBM VGA timing of the 350-line modes): every mode 70.1 Hz
;   31.5 kHz 449 lines total; 00h/01h 320x350x16 text, 02h/03h 640x350x16 text, 07h 720x350x2 text
;   (measured at 3B4h/3BAh), 0Dh 320x200x16, 0Eh 640x200x16, 0Fh 640x350x2 (mono, 3B4h/3BAh),
;   10h 640x350x16 graphics.
;   Modes 02h and 03h, the colour chart: every attribute byte as its two hex digits, in that attribute, as
;   in VGASHOW (its header says what to expect), but with no ninth dot rows: the characters are 8 dots
;   wide. The right half (bit 7 set) blinks, or with /B has the bright backgrounds; the cursor blinks
;   between the last two brackets, in the shape the BIOS set.
;   Mode 07h, the monochrome chart: as in VGASHOW, with the ninth dot rows (9x14 cells).
;   Blinking: use one mode or /A, since /R is too short to see it.
;
; Emulator test (src/emu/tests.py t_egashow, stdshow_check): /R /S /V runs through the 9 modes
; without keys, each with its IBM resolution, 70 Hz (within 0.5 Hz) and 449 lines total;
; EGASHOW.DBG has AH=12h BL=30h AL=01h once before each mode set and a character height of
; 14 (07h too) in the text modes; 0040:0088h-0089h are as before the run; "EGASHOW 13" is refused
; with exit 1. t_stdshow_gfx (issue #164): in 0Dh-10h every byte of the frame holds its bar's
; colour in all four planes before the info box, and SR02, GR05, GR06 and GR08 in the /V dump are as
; the mode set left them. All PASS on the current ROMs.
;
; Cleanroom rule (AGENTS.md): EGASHOW stays cleanroom permissible, as stdshow.inc says.
bits 16
cpu 386
org 0x100
%include "version.inc"
%include "vdebug.mac"

%define TOOL 'EGASHOW'
%define TITLE 'EGA modes 00h-03h, 07h at 350 lines, 0Dh-10h'
%define NMODES '9'
SCANSEL equ 1                       ; AH=12h BL=30h AL: 350 scan lines

; The modes, in the layout of mtab (stdshow.inc). Resolutions and colour depths are the IBM
; standard mode attributes (public); the fill patterns are ours.
;   00h/01h 40x25 and 02h/03h 80x25 with an 8x14 cell at 350 lines: 320x350, 640x350; 07h 80x25
;   with a 9x14 cell: 720x350 (MODE-3; Ferraro 11.2 Table 11.2, RBIL #00010); 0Dh-10h the IBM EGA
;   graphics modes.
%macro MODES 0
        db 0x00, 0
        dw 320, 350
        db 16
        dw 0
        dw 0xB800
        db 0x01, 0
        dw 320, 350
        db 16
        dw 0
        dw 0xB800
        db 0x02, 0
        dw 640, 350
        db 16
        dw 0
        dw 0xB800
        db 0x03, 0
        dw 640, 350
        db 16
        dw 0
        dw 0xB800
        db 0x07, 0
        dw 720, 350
        db 2
        dw 0
        dw 0xB000
        db 0x0D, 2
        dw 320, 200
        db 16
        dw 40
        dw 0x0000
        db 0x0E, 2
        dw 640, 200
        db 16
        dw 80
        dw 0x0000
        db 0x0F, 2
        dw 640, 350
        db 2
        dw 80
        dw 0x0000
        db 0x10, 2
        dw 640, 350
        db 16
        dw 80
        dw 0x0000
%endmacro
MTN     equ 9

%include "stdshow.inc"
