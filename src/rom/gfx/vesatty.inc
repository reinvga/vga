; gfx/vesatty.inc - INT 10h AH=0Eh, the teletype, in the VESA packed and direct colour modes
; (TM_TTY in mode/modes.inc: 100h, 101h, 103h, 105h and 107h at 8 bits a pixel, 10Dh-117h at 15,
; 16 and 32), so that what DOS prints there is seen (issues #74 and #77).
;
; Background: VBE 1.2 makes the BIOS output functions optional in a VESA mode (VBE12 6.3,
; ModeAttributes D2), and this ROM reports D2 = 0 for these modes (VBE-31; Q-2026-11-25-6 for the
; 256-colour ones), so AH=06h-0Dh and 13h draw nothing in them (gfx_mode, mode/modes.inc). But the
; DOS kernel prints its console output through AH=0Eh (RBIL INT 29h, the fast console output;
; issue #77 saw it in MS-DOS 7.10), so a program that ends or crashes in such a mode would leave
; every later message unseen (a game's error message on exit in 101h, issue #74). AH=0Eh alone
; draws here (project choice, the owner's, issues #77 and #74; D2 stays 0 as the other output
; functions do not):
;   - the character: its glyph from INT 43h (the 8x16 or 8x8 font the mode set installs, B00-16),
;     a 1 bit in colour BL, a 0 bit pixel value 0 (black), as 13h draws a character (gfx/col256.inc);
;     BL bit 7 is part of the colour, no XOR, as in 13h (B0C-2)
;   - the colour: BL is a DAC entry, as in 13h. At 8 bits a pixel it is the pixel; in a direct
;     colour mode its red, green and blue are packed into a pixel by the mode's RedMaskSize to
;     BlueFieldPosition (VBE12 6.3; vbe/vesaparm.inc), so DOS's 07h is light grey and 0Fh white as
;     in a text mode (project choice, the owner's, issue #77)
;   - where: the cell's lines from video memory offset 0: row x 0040:0085h lines x the bytes of a
;     line (the CRTC offset, as 4F06h reads it), plus column x 8 pixels, through the 64 KB window at
;     A0000h with the bank in CR6A (T32/64 CR6A), set again where an address crosses into the next
;     64 KB. The display start (4F07h) is not followed (project choice, as 102h draws from bank 0)
;   - below the last row the text rows move up by one with the graphics engine (vesa_scroll)
; The caller's CR6A, CR35, CR51, CR40, CR50, the CRTC index and the S3 keys come back as found
; (CONV-8, CONV-9). The DAC read index is left after entry BL, as AH=10h 15h leaves it (palette/
; dac.inc), and the engine's drawing registers as the scroll left them (project choice: a program
; that draws with the engine does not print through DOS in the middle of a command).
;
; Speed: a character is 8 or 16 lines of 8 pixels, written by the CPU as bytes, words or dwords;
; the bank is set only when it changes, which for a cell is at most once a line (port I/O is the
; dear part, src/assembly.md). A line feed on the last row is one BitBLT and one fill in the engine
; instead of a CPU copy through the banks (BitBLT of 640x464 at 8 bits a pixel about 2 ms on the
; 764 cards, measured in issue #74; about 4 ms against about 370 ms for 640x480 at 16 bits a pixel,
; both estimated from the card runs in issue #76).
;
; Routines: vesa_teletype, vesa_char, vesa_next, vesa_bank, direct_colour, vesa_scroll,
; vesa_rect.

DT_KEYS   equ -4                ; [bp+DT_KEYS]: dword, ESI of s3_open (the CRTC index and the keys)
DT_CR6A   equ -5                ; the caller's CR6A, CR35 and CR51
DT_CR35   equ -6
DT_CR51   equ -7
DT_BANK   equ -8                ; the 64 KB bank in CR6A now, FFh before the first
DT_STEP   equ -12               ; dword: the bytes of a line
DT_LINES  equ -13               ; the lines of the glyph left to draw
DT_WIDE   equ -14               ; FFh at 8 bits a pixel, 0 at 15 and 16, 1 at 32
DT_LOCALS equ 14

; ---------------------------------------------------------------------------
; AH=0Eh in a packed or direct colour mode (B0E-1, B0E-4 to B0E-10, B0E-12; the header above):
; from gfx_teletype, which finds no BIOS output in a VESA mode (gfx_mode) and comes here for TM_TTY;
; any other mode returns. As gfx_teletype: CR, LF, BS, BEL and the cursor as in a text mode
; (tty_control, tty_advance; below the last row scroll_page_up, which comes to vesa_scroll).
; ---------------------------------------------------------------------------
vesa_teletype:
        call gfx_model
        test al, TM_TTY
        jz int10_return
        sub sp, DT_LOCALS
        call s3_open
        mov [bp+DT_KEYS], esi
        mov al, 0x6A
        call cr_get
        mov [bp+DT_CR6A], ah
        mov al, 0x35
        call cr_get
        mov [bp+DT_CR35], ah
        mov al, 0x51
        call cr_get
        mov [bp+DT_CR51], ah
        MOD_CR 0x35, 0x0F, 0x00 ; the old bank fields 0, so CR6A alone banks, also bank 0 (VBE-53)
        MOD_CR 0x51, 0x0C, 0x00
        mov byte [bp+DT_BANK], 0xFF
        movzx bx, byte [BDA_ACTIVE_PAGE]
        and bx, 7
        call cursor_of_page     ; DX = the cursor
        mov di, [BDA_PAGE_START]
        mov al, [bp+CALLER_AL]
        call tty_control
        jnc .cursor
        pusha
        call vesa_char
        popa
        call tty_advance
.cursor:
        call set_cursor         ; the BIOS data only, as in every graphics mode
        mov ah, [bp+DT_CR51]
        mov al, 0x51
        call cr_set
        mov ah, [bp+DT_CR35]
        mov al, 0x35
        call cr_set
        mov ah, [bp+DT_CR6A]
        mov al, 0x6A
        call cr_set
        mov esi, [bp+DT_KEYS]
        call s3_close
        jmp int10_return

; ---------------------------------------------------------------------------
; vesa_char: the character CALLER_AL in colour CALLER_BL at the cell of cursor DX (the header
; above). A line of a cell is 8, 16 or 32 bytes from an address that is a multiple of 8 (4F06h
; counts lines in 8 bytes, the cell's column in 8, 16 or 32), so no word or dword crosses a 64 KB
; bank; where a line itself crosses one (a 4F06h line that is no multiple of 32 bytes), the offset
; comes back to 0 and the next bank is set. In: the locals of vesa_teletype, DS = 0040h.
; Clobbers: EAX, EBX, ECX, EDX, SI, DI, ES, FS.
; ---------------------------------------------------------------------------
vesa_char:
        push dx                 ; the cursor
        call vbe_geometry       ; SI = the ModeInfoBlock head, CL = log2 of the bits of a pixel
        movzx ebx, byte [bp+CALLER_BL]  ; EBX = the pixel at 8 bits
        cmp cl, 3
        je .colour
        push cx
        mov al, bl
        call direct_colour      ; EBX = the pixel
        pop cx
.colour:
        call line_bytes         ; EAX = the bytes of a line (CH = 3 from vbe_geometry)
        mov [bp+DT_STEP], eax
        mov al, cl
        sub al, 4
        mov [bp+DT_WIDE], al    ; CL = 3: 8 bits, 4: 15 or 16 bits, 5: 32 bits
        pop dx
        movzx eax, dh
        imul ax, [BDA_CHAR_HEIGHT]
        imul eax, [bp+DT_STEP]  ; EAX = the cell's top line: row x lines x bytes
        movzx edi, dl
        shl edi, cl             ; 8 pixels a column: 2^CL bytes
        add edi, eax
        mov al, [BDA_CHAR_HEIGHT]
        mov [bp+DT_LINES], al
        movzx ax, byte [bp+CALLER_AL]
        mul byte [BDA_CHAR_HEIGHT]
        push ds
        push word 0
        pop ds
        lfs si, [VEC_INT43]     ; FS:SI = the font (B09-5)
        pop ds
        add si, ax              ; FS:SI = the glyph
        mov edx, edi            ; EDX = the line's address in video memory
        push word 0xA000
        pop es
.line:  mov eax, edx
        shr eax, 16             ; AL = its bank
        cmp al, [bp+DT_BANK]
        je .inbank
        call vesa_bank
.inbank:
        mov di, dx
        mov cl, [fs:si]         ; CL = the glyph's line, bit 7 the leftmost pixel
        inc si
        mov ch, 8
        cmp byte [bp+DT_WIDE], 0
        jg .px32
        jl .px8
.px16:  add cl, cl              ; CF = the pixel's bit
        sbb eax, eax            ; 0 or all ones (SBB, not SETcc, src/assembly.md)
        and eax, ebx
        mov [es:di], ax
        add di, 2
        jz .wrap16              ; the line runs into the next bank
.next16:
        dec ch
        jnz .px16
        jmp .down
.wrap16:
        call vesa_next
        jmp .next16
.px32:  add cl, cl
        sbb eax, eax
        and eax, ebx
        mov [es:di], eax
        add di, 4
        jz .wrap32
.next32:
        dec ch
        jnz .px32
        jmp .down
.wrap32:
        call vesa_next
        jmp .next32
.px8:   add cl, cl
        sbb al, al
        and al, bl
        mov [es:di], al
        inc di
        jz .wrap8
.next8: dec ch
        jnz .px8
        jmp .down
.wrap8: call vesa_next
        jmp .next8
.down:  add edx, [bp+DT_STEP]
        dec byte [bp+DT_LINES]
        jnz .line
        ret

; vesa_next: the bank after the one in CR6A, where a line of the glyph crosses into it.
; vesa_bank: CR6A bits 5-0 = the bank AL (bits 7-6 kept, T32/64 CR6A), and DT_BANK = AL.
; Kept: everything.
vesa_next:
        push ax
        mov al, [bp+DT_BANK]
        inc al
        call vesa_bank
        pop ax
        ret

vesa_bank:
        push ax
        push bx
        mov [bp+DT_BANK], al
        mov bl, al
        and bl, 0x3F
        mov ax, 0x3F6A          ; CR6A bits 5-0
        call cr_mod
        pop bx
        pop ax
        ret

; ---------------------------------------------------------------------------
; direct_colour: EBX = the pixel of DAC entry AL in the current direct colour mode. The DAC holds
; 6 bits of red, green and blue (VBE-24); each is read (3C7h, then three reads of 3C9h, Ferraro
; 10.7.2), widened to 8 bits with its top bits repeated below (3Fh is FFh, 00h stays 00h: project
; choice, so white stays white at every mask size), its top MaskSize bits put at its
; FieldPosition (VBE12 6.3: RedMaskSize at 1Fh to BlueFieldPosition at 24h, in DAC order).
; In: SI = the ModeInfoBlock head (vbe/vesaparm.inc). Clobbers: EAX, CX, DX, SI.
; ---------------------------------------------------------------------------
direct_colour:
        mov dx, DAC_READ_INDEX
        out dx, al
        mov dx, DAC_DATA
        xor ebx, ebx
        add si, 0x1F            ; RedMaskSize, RedFieldPosition, then green, then blue
        mov ch, 3
.part:  in al, dx
        and al, 0x3F
        mov ah, al
        shl al, 2
        shr ah, 4
        or al, ah               ; AL = the 6 bits as 8
        mov cl, 8
        sub cl, [cs:si]
        shr al, cl              ; the top MaskSize bits
        movzx eax, al
        mov cl, [cs:si+1]
        shl eax, cl
        or ebx, eax
        add si, 2
        dec ch
        jnz .part
        ret

; ---------------------------------------------------------------------------
; vesa_scroll: the text rows up by one, as the teletype scrolls below the last row (B0E-10), and
; the last row to pixel value 0 (the background, as scroll_page_up has it for every graphics mode).
; The graphics engine copies and fills by x and y (T32/64 13.3.3.3 the fill, 13.3.3.6 BitBLT), so
; video memory is taken as lines of one of CR50's widths at 1 byte a pixel: the widest w that
; divides the bytes of a scan line, which is then k = bytes / w engine lines (640 bytes: one line
; 640 wide; 2560: two lines 1280 wide; 2048: two 1024 wide). At 1 byte a pixel a pixel of any
; depth moves as its bytes, and that is the engine setup engine_clear runs on both 764 cards
; (mode/clear.inc; MODE-151); the engine's own 16 and 32 bits a pixel are not tried on a card yet
; (issue #76). The text rows are then (0040:0084h + 1) x 0040:0085h x k lines from line 0: one
; BitBLT moves the rows 1 to the last to line 0 (+Y, +X: the destination above the source, so
; every line is read before it is written), one fill clears the last row.
; Not scrolled (project choice: the text drawn on, rather than the CPU through the banks): a line
; no width divides (4F06h, which counts 8 bytes), rows that reach past video memory or past the
; engine's 4096 lines, and an engine that never goes idle (reset then, as engine_clear does).
; In: DS = 0040h, the S3 registers open. Clobbers: EAX, EBX, ECX, EDX, SI, DI.
; ---------------------------------------------------------------------------
DS_W1   equ -2                  ; [bp+DS_W1]: the engine width - 1
DS_ROW  equ -4                  ; the engine lines of a text row
DS_MOVE equ -6                  ; the lines that move
DS_CR50 equ -8                  ; CR50 for the width

vesa_scroll:
        push bp
        mov bp, sp
        sub sp, 8
        call vbe_geometry       ; CH = 3
        call line_bytes         ; EAX = the bytes of a line
        mov si, engine_widths
.width: movzx ebx, word [cs:si] ; EBX = w
        test bx, bx
        jz .done                ; no width divides the line
        push eax
        xor edx, edx
        div ebx                 ; EAX = k
        mov ecx, eax
        pop eax
        add si, 4
        test edx, edx
        jnz .width
        mov al, [cs:si-2]       ; the width's CR50: bit 0, bits 7-6; bits 5-4 = 00b, 1 byte a pixel
        mov [bp+DS_CR50], al
        movzx eax, word [BDA_CHAR_HEIGHT]
        imul ecx, eax
        mov [bp+DS_ROW], cx     ; the engine lines of a text row
        movzx eax, byte [BDA_LAST_ROW]
        imul eax, ecx
        mov [bp+DS_MOVE], ax    ; the lines that move, and the last row's first line
        lea edx, [eax+ecx]      ; EDX = the lines of the text rows
        cmp edx, 4096
        ja .done
        imul edx, ebx
        dec bx
        mov [bp+DS_W1], bx      ; MAJ_AXIS_PCNT: w - 1
        call vram_blocks
        movzx eax, ax
        shl eax, 16
        cmp edx, eax
        ja .done                ; past video memory
        mov al, 0x40
        call cr_get
        push ax                 ; CR40 as found
        mov al, 0x50
        call cr_get
        push ax                 ; CR50 as found
        mov ah, [bp+DS_CR50]
        mov al, 0x50
        call cr_set
        MOD_CR 0x40, 0x00, 0x01 ; the engine registers open
        call engine_idle
        jc .reset
        mov si, engine_fill_regs        ; scissors 0-4095, FRGD_MIX: FRGD_COLOR 0 (mode/clear.inc)
        call port_words
        cmp word [bp+DS_MOVE], 0
        je .fill                ; one row: nothing moves
        OUTW S3_FRGD_MIX, 0x0067        ; the colour source display memory (bits 6-5 = 11b), NEW
        OUTW S3_DESTX, 0        ; to 0,0 ...
        OUTW S3_DESTY, 0
        mov ax, [bp+DS_ROW]     ; ... from line DS_ROW
        mov cx, [bp+DS_MOVE]
        mov dx, 0xC0B1          ; BitBLT (bits 15-13 = 110b), +Y +X, draw, bit 0 (T64-ENG-1)
        call vesa_rect
        jc .reset
        OUTW S3_FRGD_MIX, 0x0027        ; FRGD_COLOR again
.fill:  mov ax, [bp+DS_MOVE]
        mov cx, [bp+DS_ROW]
        mov dx, 0x40B1          ; rectangle fill, as engine_clear's
        call vesa_rect
        jnc .back
.reset: call engine_abort
.back:  pop ax
        mov al, 0x50
        call cr_set             ; CR50 back
        pop ax
        mov al, 0x40
        call cr_set             ; CR40 back
.done:  mov sp, bp
        pop bp
        ret

; vesa_rect: the engine command DX on the rectangle 0, AX, [bp+DS_W1] + 1 wide and CX lines
; high (CUR_X, CUR_Y, MAJ_AXIS_PCNT, BEE8h index 0 MIN_AXIS_PCNT, then the command; T32/64 18),
; then engine_idle: CF = 1 when it did not finish. Clobbers: AX, BX, ECX, DX.
vesa_rect:
        push dx
        push ax
        OUTW S3_CUR_X, 0
        pop ax
        mov dx, S3_CUR_Y
        out dx, ax
        mov ax, [bp+DS_W1]
        mov dx, S3_MAJ_AXIS
        out dx, ax
        lea ax, [ecx-1]         ; bits 15-12 = 0: index 0
        mov dx, S3_MULTIFUNC
        out dx, ax
        pop ax
        mov dx, S3_GP_STAT
        out dx, ax
        jmp engine_idle

; The engine widths of CR50 at 1 byte a pixel (T32/64 CR50: bit 0, bits 7-6 = 110b 1600, 011b
; 1280, 100b 1152, 000b 1024, 010b 800, 001b 640), the widest first: (width, CR50).
section modedata
engine_widths:
        dw 1600, 0x81, 1280, 0xC0, 1152, 0x01, 1024, 0x00, 800, 0x80, 640, 0x40, 0
section .text
