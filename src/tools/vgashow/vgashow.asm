; VGASHOW.COM - standard video mode viewer (VGA modes 00h-03h, 07h at 400 lines, 11h-13h) for monitor and LCD checks of
; the Trio64-family VBIOS (386+). One of three viewers of the modes before VBE, which share their
; code (src/tools/common/stdshow.inc): CGASHOW, EGASHOW and VGASHOW.
;
; Purpose
;   The VGA modes: the text modes 00h-03h and 07h at 400 scan lines, the VGA default (INT 10h
;   AH=12h BL=30h AL=02h before each mode set; 9x16 cells, MODE-3), and the VGA graphics modes
;   11h-13h. CGASHOW shows the CGA modes (text at 200 lines, 04h-06h), EGASHOW the EGA modes (text
;   at 350 lines, 0Dh-10h), VBESHOW the VESA modes. Before the split (25 November 2026) VGASHOW
;   also showed 04h-06h and 0Dh-10h; a graphics mode does not depend on the scan line choice
;   (MODE-13), so each is now shown by the one tool of its adapter, CGASHOW or EGASHOW.
;
; Usage
;   VGASHOW                list the 8 modes with their resolution and colour depth
;   VGASHOW mode [/S]      set one mode (hex: 12, 0x12 or 12h) and show it; any key returns
;   VGASHOW /A [/S]        every mode in turn, in table order: a beep when the mode is up, any
;                          key for the next, Esc stops; a summary is printed at the end
;   VGASHOW /R [/S]        robot: as /A, but each mode stays about 0.5 s (9 BIOS ticks) and no key
;                          is needed (Esc still stops); for logs: VGASHOW /R /V > VGASHOW.LOG
;   VGASHOW /I [/S]        interactive: list of the modes on screen, arrows select, Enter shows,
;                          any key returns to the list, Esc quits
;   /V                     debug log in VGASHOW.DBG (see src/tools/common/vdebug.inc): the NASM
;                          version, the ROM version, every INT 10h call (AH=12h BL=30h and
;                          AH=00h for each mode), registers and per-frame timer counts
;   /S                     silent: no key waits (batch runs, the emulator)
;   /B                     modes 02h, 03h and 07h with blinking off (AX=1003h BL=00h): attribute bit 7
;                          then selects the bright backgrounds instead of blinking
;   /H, /?, /HELP          parameter list
;   A mode the tool does not show ends with exit 1 and "not one of the modes VGASHOW shows".
;
; The test pattern and what to expect
;   Every text mode: a white frame of full blocks (DBh) on the edge cells, all four edges visible, with the
;   number of each row inside its ends, 00-24: a band below row 24 is the monitor's or the timing's.
;   Text modes 00h and 01h: a large checker of 0xDB and space on the text segment, cursor hidden.
;   Modes 02h, 03h (colour) and 07h (monochrome): the attribute chart, below. Graphics
;   modes: 16 vertical bars (or as many as the colours), written directly to video memory:
;   A0000h, the planar modes one plane at a time so each bar shows its colour, with SR02, GR05,
;   GR06 and GR08 left as the mode set made them. On top of the pattern, centred, an info box with three lines: the mode with resolution and colour
;   depth, the measured refresh in Hz, line frequency in kHz and the CRTC total lines, and the key
;   that follows. Text modes: the lines are written into the text screen; graphics modes: a black
;   box with the ROM 8x16 font in white, drawn pixel by pixel. After each mode the result line
;   prints the mode, resolution, colour depth, measured refresh, line frequency and total lines.
;   Compare with the monitor's OSD. All standard modes are at most 31.5 kHz line frequency and
;   70 Hz, safe for every VGA monitor; no monitor warning is printed.
;   Expected on the current ROM (IBM VGA timings): 00h/01h 360x400x16 text, 02h/03h 720x400x16
;   text, 07h 720x400x2 text (measured at 3B4h/3BAh), 13h 320x200x8: 70.1 Hz 31.5 kHz 449 lines
;   total; 11h 640x480x2, 12h 640x480x16: 60.0 Hz 31.5 kHz 525 lines total.
;   Modes 02h and 03h, the colour chart: every attribute byte as its two hex digits, in that attribute.
;   Sources: VGADOC VGABIOS.TXT (AH=08h, the attribute bits), fact-base/common/bios-rules.md MODE-12, MODE-25 and
;   B1003-1. Expected:
;   - rows: backgrounds black, blue, green, cyan, red, magenta, brown, light grey; columns: the
;     foregrounds in the same order, then dark grey and the seven bright colours. Digits in the
;     colour of their background cannot be read (00, 11, ... 77);
;   - the right half has bit 7 set: the digits blink, the backgrounds do not. With /B nothing blinks and
;     the right half has the eight bright backgrounds;
;   - the ninth dot runs and the cursor as in mode 07h.
;   Mode 07h, the monochrome chart (look at it with "VGASHOW 07" or /A: /R is too short to see the
;   blinking). Sources: fact-base/common/bios-rules.md MODE-24 (AR00-0F of 07h: attribute 08h takes AR08 = 10h), MODE-25
;   (AR10), MODE-12 (the ninth dot), B1003-1 (AX=1003h); the underline attribute from VGADOC
;   VGABIOS.TXT (AH=08h note). Expected:
;   - 07h normal, 0Fh bright, 01h underlined, 09h bright and underlined, 70h reverse; 00h shows nothing
;     between the brackets. 08h is drawn with DAC entry 10h (AR08), whose value no rule gives: normal
;     video or nothing, both are accepted. The underline is one line across the whole sample;
;   - the same attributes with bit 7 set, in the right column: the sample blinks, its background does
;     not (for 70h, F0h: the background stays lit). With /B nothing blinks: F0h is black on a bright
;     background, brighter than 70h, and the other samples of the right column stand on DAC entry 10h.
;     Where that entry is not black, their field is lit and 87h, 81h and 88h can vanish in it;
;   - the runs of C4h, CDh and DBh are unbroken: the ninth dot repeats the eighth for C0h-DFh. The run
;     of 5Fh (outside that range) has a gap of one dot between the characters;
;   - the cursor blinks between the last two brackets, in the shape the BIOS set for the mode.
;
; Emulator test (src/emu/tests.py t_vgashow): the list prints the 8 modes; "VGASHOW 13" exits 0 and
; prints the result line with Hz and kHz; /R /S runs through the 8 modes without keys and prints
; the "/R results:" summary with a line per mode; /I /S with keys Down, Enter, Esc shows mode 01h
; (the /V log's D:TEST mode 0001) and quits with exit 0; /V writes VGASHOW.DBG with D:TEST mode,
; D:INF (the three info-box lines of each mode shown), D:REG and D:FRM records; stdshow_check
; (as in CGASHOW) checks each mode's resolution and timing, AL=02h, the character height 16 and
; that "VGASHOW 0D" is refused with exit 1. t_stdshow_gfx (issue #164): in 11h and 12h every
; byte of the frame holds its bar's colour in all four planes before the info box, and SR02, GR05,
; GR06 and GR08 in the /V dump are as the mode set left them. tool.stdshow.charts reads 02h, 03h
; and 07h, with and without /B, while they are shown: the chart's cells, the blink bit and the cursor.
; What the emulator cannot judge: blinking, the underline and the ninth dot, which need a look at a
; card. All PASS on the current ROMs.
;
; Cleanroom rule (AGENTS.md): VGASHOW stays cleanroom permissible, as stdshow.inc says.
bits 16
cpu 386
org 0x100
%include "version.inc"
%include "vdebug.mac"

%define TOOL 'VGASHOW'
%define TITLE 'VGA modes 00h-03h, 07h at 400 lines, 11h-13h'
%define NMODES '8'
SCANSEL equ 2                       ; AH=12h BL=30h AL: 400 scan lines

; The modes, in the layout of mtab (stdshow.inc). Resolutions and colour depths are the IBM
; standard mode attributes (public); the fill patterns are ours.
;   The text modes are the VGA ones the BIOS sets by default (400 scan lines; MODE-3: Ferraro 11.2,
;   RBIL #00010): 00h/01h 40x25 with a 9x16 cell = 360x400, 02h/03h 80x25 = 720x400, 07h 720x400.
;   Up to tools 1.0.6 they read 320x200 (00h, CGA), 640x200 (01h, no standard's value) and 640x350
;   (02h/03h, EGA).
%macro MODES 0
        db 0x00, 0
        dw 360, 400
        db 16
        dw 0
        dw 0xB800
        db 0x01, 0
        dw 360, 400
        db 16
        dw 0
        dw 0xB800
        db 0x02, 0
        dw 720, 400
        db 16
        dw 0
        dw 0xB800
        db 0x03, 0
        dw 720, 400
        db 16
        dw 0
        dw 0xB800
        db 0x07, 0
        dw 720, 400
        db 2
        dw 0
        dw 0xB000
        db 0x11, 2
        dw 640, 480
        db 2
        dw 80
        dw 0x0000
        db 0x12, 2
        dw 640, 480
        db 16
        dw 80
        dw 0x0000
        db 0x13, 1
        dw 320, 200
        db 8
        dw 320
        dw 0x0000
%endmacro
MTN     equ 8

%include "stdshow.inc"
