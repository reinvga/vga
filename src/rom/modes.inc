; modes.inc - the standard modes this ROM sets, and what the rest of the ROM asks about the
; current mode: is it text or graphics, where is its video memory, where is a cell in it.
;
; Background: a VGA BIOS mode is more than its register values (those are the video parameter
; table, vgaparm.inc). The BIOS must also know the memory model of each mode, because the text
; calls work differently in each (Ferraro 7.1 "Graphics Modes" and the memory organization of
; each mode, 7.4.4-7.4.16; 6.4.8 for the text modes):
;   text            two bytes a cell, character then attribute, at B800h (B000h in mode 07h)
;   CGA graphics    2 or 1 bits a pixel, at B800h, the even and odd lines in two halves (04h-06h)
;   planar          four planes behind A0000h, one bit of a pixel's colour in each (0Dh-12h)
;   256-colour      a byte a pixel at A0000h, chain 4 (13h)
; std_modes holds that per mode, so every function asks this one table instead of testing
; mode numbers itself, and a new mode is one row here plus its parameter table entries.
;
; Routines:
;   mode_row, current_mode_row   the std_modes row of a mode, or of the current mode
;   text_seg                     the text buffer of the current mode, or CF = 1 in graphics
;   gfx_mode                     CF = 0 if the text calls draw in the current graphics mode
;   caller_page, page_start, cell_offset    text modes: pages and cells in the text buffer
;   gfx_cw, gfx_cell             graphics modes: a character cell in video memory

; ---------------------------------------------------------------------------
; The standard modes (MODE-1 to MODE-5, TAB-15, BDA-10, BDA-11). One 8-byte row per mode number
; 00h-13h, so the row of mode n is at std_modes + 8 n; the numbers 08h-0Ch, which no VGA sets
; (RBIL INT 10/AH=00h: PCjr and reserved modes), have rows whose TM_MODE is FFh. Columns:
; ---------------------------------------------------------------------------
TM_MODE     equ 0               ; the mode number (FFh: not a mode)
TM_ENTRY400 equ 1               ; its parameter table entry at 400 scan lines (TAB-15)
TM_ENTRY350 equ 2               ; its entry at 350 scan lines
TM_ENTRY200 equ 3               ; its entry at 200 scan lines
TM_CGA_MODE equ 4               ; 0040:0065h, the CGA mode select copy (BDA-10; IBM's state
                                ;   blocks via VGATEST, vgaref.inc)
TM_CGA_PAL  equ 5               ; 0040:0066h, the CGA colour select copy (B0B-8)
TM_FLAGS    equ 6               ; the memory model and the palette, below
TM_STATE    equ 7               ; colours, pages and scan lines for AH=1Bh (info.inc), below
TM_ROW      equ 8               ; bytes per row
TM_ROW_SHIFT equ 3              ; log2 TM_ROW
TM_LAST     equ 0x13            ; the highest mode number with a row
TM_MONO     equ 0x01            ; TM_FLAGS: monochrome (07h, 0Fh): CRTC at 3B4h, the mono palette
TM_PLANAR   equ 0x02            ; TM_FLAGS: a planar graphics mode: four planes at A000h
TM_256      equ 0x04            ; TM_FLAGS: mode 13h: a byte a pixel at A000h (chain 4), 256 colours
TM_CGA      equ 0x08            ; TM_FLAGS: a CGA graphics mode (04h-06h): B800h (MODE-2)
TM_CGA_DAC  equ 0x10            ; TM_FLAGS: the CGA palette in the DAC (04h-06h, 0Dh, 0Eh; B00-10)
TM_DRAW     equ 0x20            ; TM_FLAGS: the text calls draw in this graphics mode (gfx.inc)
TM_VESA     equ 0x40            ; TM_FLAGS: VESA mode 101h, 640x480 a byte a pixel through the banked
                                ;   64 KB window (vbe.inc): its registers come from vbe.inc, not
                                ;   from the video parameter table
TM_GRAPHICS equ TM_PLANAR | TM_256 | TM_CGA
; TM_STATE: the AH=1Bh state block bytes 27h-2Ah of the mode (B1B-7 to B1B-9). Bits 7-4: the
; colours as a power of two (0: monochrome, 0000h); bits 3-2: the scan line code of a graphics
; mode (a text mode's comes from the CRTC, as it has three); bits 1-0: the pages as a power of two.
ST_MONO     equ 0x00            ; 0000h colours: monochrome (B1B-7)
ST_COL2     equ 0x10
ST_COL4     equ 0x20
ST_COL16    equ 0x40
ST_COL256   equ 0x80
ST_200      equ 0x00            ; scan line code 00h: 200 lines (B1B-9)
ST_350      equ 0x04            ; 01h: 350
ST_480      equ 0x0C            ; 03h: 480
ST_PAGES1   equ 0x00            ; pages (B1B-8)
ST_PAGES2   equ 0x01
ST_PAGES4   equ 0x02
ST_PAGES8   equ 0x03
; Modes 00h-03h at 200 lines are entries 00h-03h (8x8 cells, Ferraro Table 9.6; vgaparm.py
; text200). Mode 07h at 350 lines is entry 07h (720x350, 9x14 cells; vgaparm.py builds it);
; 07h has no 200-line form (MODE-3, B12.30-4), so the 200-line choice sets it at 400 lines. A
; graphics mode has one entry whatever the scan line choice (MODE-13), so all three columns
; name it: 0Fh and 10h use entries 11h and 12h, those of a VGA with more than 64 KB, and 11h
; uses 1Ah (TAB-15). The CGA copies of the graphics modes are IBM's state block bytes 20h and
; 21h (vgaref.inc).
section modedata                ; the mode data sits below the fonts (s3trio64.asm)
std_modes:
        db 0x00, 0x17, 0x13, 0x00, 0x2C, 0x30, 0, ST_COL16 | ST_PAGES8
        db 0x01, 0x17, 0x14, 0x01, 0x28, 0x30, 0, ST_COL16 | ST_PAGES8
        db 0x02, 0x18, 0x15, 0x02, 0x2D, 0x30, 0, ST_COL16 | ST_PAGES8
        db 0x03, 0x18, 0x16, 0x03, 0x29, 0x30, 0, ST_COL16 | ST_PAGES8
        db 0x04, 0x04, 0x04, 0x04, 0x2A, 0x30, TM_CGA | TM_CGA_DAC, ST_COL4 | ST_200 | ST_PAGES1     ; 320x200
        db 0x05, 0x05, 0x05, 0x05, 0x2E, 0x30, TM_CGA | TM_CGA_DAC, ST_COL4 | ST_200 | ST_PAGES1     ; 320x200
        db 0x06, 0x06, 0x06, 0x06, 0x1E, 0x3F, TM_CGA | TM_CGA_DAC, ST_COL2 | ST_200 | ST_PAGES1     ; 640x200
        db 0x07, 0x19, 0x07, 0x19, 0x29, 0x30, TM_MONO, ST_MONO | ST_PAGES8
        times 5 db 0xFF, 0, 0, 0, 0, 0, 0, 0                                            ; 08h-0Ch: none
        db 0x0D, 0x0D, 0x0D, 0x0D, 0x1E, 0x3F, TM_PLANAR | TM_CGA_DAC, ST_COL16 | ST_200 | ST_PAGES8 ; 320x200
        db 0x0E, 0x0E, 0x0E, 0x0E, 0x1E, 0x3F, TM_PLANAR | TM_CGA_DAC, ST_COL16 | ST_200 | ST_PAGES4 ; 640x200
        db 0x0F, 0x11, 0x11, 0x11, 0x29, 0x30, TM_PLANAR | TM_MONO, ST_MONO | ST_350 | ST_PAGES2     ; 640x350
        db 0x10, 0x12, 0x12, 0x12, 0x1E, 0x3F, TM_PLANAR, ST_COL16 | ST_350 | ST_PAGES2              ; 640x350
        db 0x11, 0x1A, 0x1A, 0x1A, 0x1E, 0x3F, TM_PLANAR, ST_COL2 | ST_480 | ST_PAGES1               ; 640x480
        db 0x12, 0x1B, 0x1B, 0x1B, 0x1E, 0x3F, TM_PLANAR | TM_DRAW, ST_COL16 | ST_480 | ST_PAGES1    ; 640x480
        db 0x13, 0x1C, 0x1C, 0x1C, 0x1E, 0x3F, TM_256 | TM_DRAW, ST_COL256 | ST_200 | ST_PAGES1      ; 320x200
%if $ - std_modes != (TM_LAST + 1) * TM_ROW
%error "std_modes: one row per mode number 00h-13h"
%endif
; VESA mode 101h (spec C VBE-45, decision Q0F): 40h is this ROM's own AH=00h/AH=0Fh number for it,
; not a vendor mode number. A packed 256-colour mode like 13h (the 13h palette, VBE-44; the CGA
; copies of 13h, project choice), but TM_DRAW is not set: the text calls draw nothing in it. One
; display page in AH=1Bh (TM_STATE; project choice: 4F01h reports the pages, VBE-34).
vesa_101_row:
        db VESA_101, 0, 0, 0, 0x1E, 0x3F, TM_256 | TM_VESA, ST_COL256 | ST_480 | ST_PAGES1
section .text

; mode_row: DI = the row of mode AL in std_modes (or vesa_101_row for 40h); CF = 1 if this ROM
; does not set mode AL.
; current_mode_row: the same for the mode in 0040:0049h (DS = 0040h).
; Kept: everything but DI (and AL for current_mode_row).
current_mode_row:
        mov al, [BDA_MODE]
mode_row:
        cmp al, TM_LAST
        ja .vesa
        movzx di, al
        shl di, TM_ROW_SHIFT
        add di, std_modes
        cmp al, [cs:di+TM_MODE]
        jne .none               ; 08h-0Ch
        clc
        ret
.vesa:  cmp al, VESA_101
        jne .none
        mov di, vesa_101_row    ; CF = 0 (equal)
        ret
.none:  stc
        ret

; ---------------------------------------------------------------------------
; text_seg: AX = the text buffer of the current mode, B800h, or B000h in a monochrome text mode
; (07h); CF = 1 in a graphics mode (or a mode this ROM does not set). In: DS = 0040h.
; Clobbers: AX.
; ---------------------------------------------------------------------------
text_seg:
        push di
        call current_mode_row
        jc .done
        test byte [cs:di+TM_FLAGS], TM_GRAPHICS
        jnz .graphics
        mov ax, 0xB800
        test byte [cs:di+TM_FLAGS], TM_MONO     ; CF = 0
        jz .done
        mov ax, 0xB000
        jmp .done
.graphics:
        stc
.done:  pop di
        ret

; ---------------------------------------------------------------------------
; gfx_mode: CF = 0 if the current mode is a graphics mode the text calls draw in (TM_DRAW: 12h,
; 13h), else CF = 1; the other graphics modes are mode sets only (modeset.inc). In: DS = 0040h.
; Kept: everything but AL, DI.
; ---------------------------------------------------------------------------
gfx_mode:
        call current_mode_row
        jc .done
        test byte [cs:di+TM_FLAGS], TM_DRAW     ; CF = 0
        jnz .done
        stc
.done:  ret

; ---------------------------------------------------------------------------
; Text modes: a page is a slice of the text buffer 0040:004Ch bytes long, and a cell two bytes,
; row after row (Ferraro 6.4.8 "Determining a Physical Memory Address", 6.4.9).
; caller_page: BX = the caller's BH, the page, 0-7 (eight pages, B02-4). Kept: everything else.
; page_start:  AX = the offset of page BX in the buffer, BX x 0040:004Ch. Kept: everything else.
; cell_offset: DI = AX + 2 x (row DH x columns + column DL): the cell's byte offset in the
;              buffer, AX = the start of its page. The columns are a BIOS data field
;              (0040:004Ah) a program may change, so no shift or LEA chain fits every value: one
;              MUL (13-18 clocks on a 486, i486 PRM) per call, outside every loop.
;              Kept: everything but DI.
; ---------------------------------------------------------------------------
caller_page:
        movzx bx, byte [bp+CALLER_BH]
        and bx, 7
        ret

page_start:
        mov ax, bx
        imul ax, [BDA_PAGE_SIZE]
        ret

cell_offset:
        push ax
        mov al, dh
        mul byte [BDA_COLUMNS]  ; AX = row x columns
        movzx di, dl
        add di, ax
        add di, di              ; two bytes per cell
        pop ax
        add di, ax
        ret

; ---------------------------------------------------------------------------
; Graphics modes (the TM_DRAW ones): a character cell is 8 pixels wide and 0040:0085h scan lines
; high (Ferraro 7.1.5-7.1.7, 11.7.2). Mode 12h is 80 columns of cells, 8 pixels a byte, so a
; cell is 1 byte of each scan line; mode 13h is 40 columns, a byte a pixel, so a cell is 8 bytes.
; gfx_cw:   AX = the bytes a cell is wide in the current mode: 8 in the 256-colour mode, else
;           1. In: DS = 0040h. Kept: everything but AX.
; gfx_cell: DI = the offset in A000h of the top scan line of the cell at row DH, column DL:
;           (DH x columns x character height + DL) x the bytes a cell is wide (the bytes per
;           scan line are the columns, 0040:004Ah, times that). In: DS = 0040h.
;           Kept: everything but DI.
; ---------------------------------------------------------------------------
gfx_cw: push di
        call current_mode_row
        mov ax, 1
        test byte [cs:di+TM_FLAGS], TM_256
        jz .done
        mov al, 8
.done:  pop di
        ret

gfx_cell:
        push ax
        push cx
        call gfx_cw
        mov cx, ax              ; CX = the bytes a cell is wide
        mov al, [BDA_COLUMNS]
        mul byte [BDA_CHAR_HEIGHT]
        imul ax, cx             ; AX = the bytes of one text row
        movzx di, dh
        imul di, ax
        movzx ax, dl
        imul ax, cx
        add di, ax
        pop cx
        pop ax
        ret
