; CGASHOW.COM - standard video mode viewer (CGA modes 00h-06h, text at 200 lines) for monitor and LCD checks of
; the Trio64-family VBIOS (386+). One of three viewers of the modes before VBE, which share their
; code (src/tools/common/stdshow.inc): CGASHOW, EGASHOW and VGASHOW.
;
; Purpose
;   The CGA modes as a VGA shows them: the text modes 00h-03h at 200 scan lines (INT 10h AH=12h
;   BL=30h AL=00h before each mode set; 8x8 cells, each line shown twice on 400 lines, MODE-3),
;   and the CGA graphics modes 04h-06h. 07h has no 200-line form (MODE-3) and is in EGASHOW and
;   VGASHOW. EGASHOW shows the EGA modes, VGASHOW the VGA ones, VBESHOW the VESA modes.
;
; Usage
;   CGASHOW                list the 7 modes with their resolution and colour depth
;   CGASHOW mode [/S]      set one mode (hex: 04, 0x04 or 04h) and show it; any key returns
;   CGASHOW /A [/S]        every mode in turn, in table order: a beep when the mode is up, any
;                          key for the next, Esc stops; a summary is printed at the end
;   CGASHOW /R [/S]        robot: as /A, but each mode stays about 0.5 s (9 BIOS ticks) and no key
;                          is needed (Esc still stops); for logs: CGASHOW /R /V > CGASHOW.LOG
;   CGASHOW /I [/S]        interactive: list of the modes on screen, arrows select, Enter shows,
;                          any key returns to the list, Esc quits
;   /V                     debug log in CGASHOW.DBG (see src/tools/common/vdebug.inc): the NASM
;                          version, the ROM version, every INT 10h call (AH=12h BL=30h and
;                          AH=00h for each mode), registers and per-frame timer counts
;   /S                     silent: no key waits (batch runs, the emulator)
;   /B                     modes 02h and 03h with blinking off (AX=1003h BL=00h): attribute bit 7
;                          then selects the bright backgrounds instead of blinking
;   /H, /?, /HELP          parameter list
;   A mode the tool does not show ends with exit 1 and "not one of the modes CGASHOW shows".
;
; The test pattern and what to expect
;   Every text mode: a white frame of full blocks (DBh) on the edge cells, all four edges visible, with the
;   number of each row inside its ends, 00-24: a band below row 24 is the monitor's or the timing's.
;   Text modes 00h and 01h: a large checker of 0xDB and space on the text segment, cursor hidden.
;   Modes 02h and 03h: the attribute chart, below. Graphics
;   modes: vertical bars, one for each colour, written directly to video memory: the interleaved
;   16 KB at B8000h, 80 bytes a line, the odd lines from BA000h: 4 bars in 04h/05h, 2 in 06h, with
;   SR02, GR05, GR06 and GR08 left as the mode set made them (up to tools 1.0.2 at A0000h, a black
;   screen, issue #167; up to tools 1.0.4 stepped stripes and a garbled info box, issue #246). On
;   top of the pattern, centred, an info box with three lines: the mode with resolution and colour
;   depth, the measured refresh in Hz, line frequency in kHz and the CRTC total lines, and the key
;   that follows. Text modes: the lines are written into the text screen; graphics modes: a black
;   box with the ROM 8x16 font in white, drawn pixel by pixel. After each mode the result line
;   prints the mode, resolution, colour depth, measured refresh, line frequency and total lines.
;   Compare with the monitor's OSD. All standard modes are at most 31.5 kHz line frequency and
;   70 Hz, safe for every VGA monitor; no monitor warning is printed.
;   Expected on the current ROM (IBM VGA timing of the 200-line modes, double-scanned): every mode
;   70.1 Hz 31.5 kHz 449 lines total; 00h/01h 320x200x16 text, 02h/03h 640x200x16 text, 04h/05h
;   320x200x4, 06h 640x200x2 graphics.
;   Modes 02h and 03h, the colour chart: every attribute byte as its two hex digits, in that attribute, as
;   in VGASHOW (its header says what to expect), but with no ninth dot rows: the characters are 8 dots
;   wide. The right half (bit 7 set) blinks, or with /B has the bright backgrounds; the cursor blinks
;   between the last two brackets, in the shape the BIOS set.
;   Blinking: use one mode or /A, since /R is too short to see it.
;
; Emulator test (src/emu/tests.py t_cgashow, stdshow_check): /R /S /V runs through the 7 modes
; without keys, each with its IBM resolution, 70 Hz (within 0.5 Hz) and 449 lines total;
; CGASHOW.DBG has AH=12h BL=30h AL=00h once before each mode set and a character height of
; 8 in the text modes; 0040:0088h-0089h are as before the run; "CGASHOW 13" is refused
; with exit 1. t_stdshow_gfx (issues #167, #246): in 04h-06h every line of the 16 KB at B8000h
; (even lines from B8000h, odd ones from BA000h) holds the bars before the info box; at the end the
; info box is centred, in black and white only; SR02, GR05, GR06 and GR08 in the /V dump are as the
; mode set left them. All PASS on the current ROMs.
;
; Cleanroom rule (AGENTS.md): CGASHOW stays cleanroom permissible, as stdshow.inc says.
bits 16
cpu 386
org 0x100
%include "version.inc"
%include "vdebug.mac"

%define TOOL 'CGASHOW'
%define TITLE 'CGA modes 00h-06h, text at 200 lines'
%define NMODES '7'
SCANSEL equ 0                       ; AH=12h BL=30h AL: 200 scan lines

; The modes, in the layout of mtab (stdshow.inc). Resolutions and colour depths are the IBM
; standard mode attributes (public); the fill patterns are ours.
;   00h/01h 40x25 and 02h/03h 80x25 with an 8x8 cell at 200 lines: 320x200, 640x200 (MODE-3;
;   Ferraro 11.2 Table 11.2, RBIL #00010); 04h-06h the IBM CGA graphics modes.
%macro MODES 0
        db 0x00, 0
        dw 320, 200
        db 16
        dw 0
        dw 0xB800
        db 0x01, 0
        dw 320, 200
        db 16
        dw 0
        dw 0xB800
        db 0x02, 0
        dw 640, 200
        db 16
        dw 0
        dw 0xB800
        db 0x03, 0
        dw 640, 200
        db 16
        dw 0
        dw 0xB800
        db 0x04, 3
        dw 320, 200
        db 4
        dw 80
        dw 0x0000
        db 0x05, 3
        dw 320, 200
        db 4
        dw 80
        dw 0x0000
        db 0x06, 3
        dw 640, 200
        db 2
        dw 80
        dw 0x0000
%endmacro
MTN     equ 7

%include "stdshow.inc"
