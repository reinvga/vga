; gfx.inc - INT 10h text output in the graphics modes 12h and 13h: AH=06h/07h scroll, 08h read
; character, 09h/0Ah write character, 0Eh teletype, 13h write string, the characters drawn as
; pixels.
;
; Background: mode 12h (640x480, 16 colours) has no text buffer. Video memory is four planes
; behind A0000h, one bit of each pixel's colour in each plane, 8 pixels a byte with the leftmost
; in bit 7, 80 bytes a scan line (Ferraro 7.4.10-7.4.14). The CPU reaches the planes through the
; graphics controller and the sequencer's map mask SR02 (Ferraro 10.5, 10.3): with write mode 0 a
; byte goes into each plane SR02 enables; a read loads the four latches, which write mode 1
; writes back to all four planes at once, and which the XOR function (GR03 = 18h) combines with
; the CPU's byte; read mode 1 returns, for each of a byte's 8 pixels, whether its colour equals
; GR02 in the planes GR07 names (colour compare). A character is drawn from the graphics font,
; INT 43h (the 8x16 ROM font after the mode set, B00-16), one font byte per scan line of its
; cell, a cell being 8 pixels wide and 0040:0085h lines high, 80 columns by 30 rows (MODE-5;
; Ferraro 7.1.5-7.1.7, 11.7.2).
;
; Mode 13h (320x200, 256 colours) is simpler: one byte a pixel, 320 bytes a scan line at A0000h,
; chain 4 putting each byte in the plane its address picks without the program seeing planes
; (Ferraro 7.4.15-7.4.16), 40 columns by 25 rows of 8x8 cells (MODE-5). A cell is 8 bytes wide;
; the colour BL is all 8 bits and there is no XOR (B09-8); a scroll fills with the byte BH
; (B06-7). These paths write video memory with plain CPU moves and change no register.
;
; Why it is here: a program that draws in mode 12h, a system BIOS setup or logo screen among them,
; prints its text with AH=09h and 0Eh (project choice: mode 12h first of the graphics modes);
; programs check the text calls in 13h as well (VGATEST test 5 scrolls and reads back in every
; mode). Modes 12h and 13h have one page (MODE-7), so a page in BH selects no memory; the cursor
; used is still that of page BH (B02-5, B09-1).
;
; The functions keep the caller's sequencer and graphics controller state (gfx_save,
; gfx_restore): a program drawing on its own may call them between its own register writes,
; as CONV-9 has it for the index registers (project choice extending CONV-9 to the data
; registers these functions change).
;
; One routine per memory model where the model changes the work (TM_PLANAR, TM_256 in
; modes.inc): draw_planar and draw_256 draw a glyph, and gfx_scroll_window moves and fills the
; lines of each model its own way. A new graphics model (the CGA modes 04h-06h, MODE-2) gets
; routines of its own beside them. Where a cell is: modes.inc (gfx_mode, gfx_cw, gfx_cell).
;
; Speed: a character is 8 to 16 scan lines of video memory writes, so the loops keep the scan
; line step in a register and read video memory only where the latches must be loaded (the XOR
; draw, the planar scroll, AH=08h). Mode 13h draws without a branch per pixel (draw_256) and
; moves and fills 4 bytes at a time; the planar scroll must go byte by byte, as each byte read
; loads the four latches that its write then stores (Ferraro 10.5, write mode 1).
;
; Routines: gfx_scroll, gfx_read_char, gfx_write_char, gfx_teletype, gfx_write_string;
; gfx_save, gfx_restore, gfx_draw, draw_planar, draw_256, gfx_scroll_window.

; ---------------------------------------------------------------------------
; gfx_save: keep the state these functions change in the GFX_SAVED bytes below BP, which the
; function has reserved (sub sp, GFX_SAVED): the sequencer and graphics controller indexes, SR02
; and the graphics controller registers of gfx_regs. gfx_restore writes them back.
; In: BP = the INT 10h frame. Both kept: everything but AX.
; ---------------------------------------------------------------------------
gfx_regs:                       ; set/reset enable, colour compare, function, mode, colour
        db 0x01, 0x02, 0x03, 0x05, 0x07, 0x08   ; don't care, bit mask
GFX_NGR equ $ - gfx_regs
GFX_GR equ -3 - GFX_NGR         ; [bp-1] SR index, [bp-2] GR index, [bp-3] SR02, [bp+GFX_GR] on
GFX_SAVED equ 10                ;   the GRs of gfx_regs: 3 + GFX_NGR bytes, rounded up to words

gfx_save:
        push dx
        push si
        mov dx, SEQ_INDEX
        in al, dx
        mov [bp-1], al
        mov dx, GC_INDEX
        in al, dx
        mov [bp-2], al
        mov al, 0x02
        call sr_get
        mov [bp-3], ah
        xor si, si
.next:  mov al, [cs:gfx_regs+si]
        call gr_get
        mov [bp+si+GFX_GR], ah
        inc si
        cmp si, GFX_NGR
        jb .next
        pop si
        pop dx
        ret

gfx_restore:
        push dx
        push si
        xor si, si
.next:  mov al, [cs:gfx_regs+si]
        mov ah, [bp+si+GFX_GR]
        call gr_set
        inc si
        cmp si, GFX_NGR
        jb .next
        mov al, 0x02
        mov ah, [bp-3]
        call sr_set
        mov dx, GC_INDEX
        mov al, [bp-2]
        out dx, al
        mov dx, SEQ_INDEX
        mov al, [bp-1]
        out dx, al
        pop si
        pop dx
        ret

; ---------------------------------------------------------------------------
; gfx_draw: character AL in colour BL at the cell at DI (B09-5 to B09-8), its glyph from the
; graphics font, INT 43h (B09-5), one byte per scan line, bit 7 the leftmost pixel; drawn by
; the routine of the mode's memory model. In: ES = A000h, DS = 0040h. Kept: BX, DX, DI.
; Clobbers: AX, CX, SI, FS.
; ---------------------------------------------------------------------------
gfx_draw:
        push ds
        push word 0
        pop ds
        lfs si, [VEC_INT43]     ; FS:SI = the graphics font (B09-5)
        pop ds
        mul byte [BDA_CHAR_HEIGHT]
        add si, ax              ; FS:SI = the glyph of AL
        push di
        call current_mode_row
        test byte [cs:di+TM_FLAGS], TM_256
        pop di
        jnz draw_256
        jmp draw_planar

; draw_planar: the glyph at FS:SI in colour BL at the cell at DI, a planar mode (12h): write
; mode 0, no set/reset, every bit from the CPU, SR02 choosing the planes (Ferraro 10.5, 10.3).
; BL bit 7 = 0: the whole cell is replaced, font bit 1 gives colour BL bits 3-0, font bit 0
; colour 0 (B09-6): the planes of the colour get the glyph, then the other planes get 00h.
; BL bit 7 = 1: the colour is XORed into the pixels whose font bit is 1, the others keep theirs
; (B09-7): with the XOR function (GR03 = 18h) each glyph byte is combined with the latches a read
; just loaded, in the planes of the colour. Only this path reads video memory; replacing needs
; no latches. In: ES = A000h, DS = 0040h. Kept: BX, DX, DI. Clobbers: AX, CX, SI.
draw_planar:
        push dx
        push di
        SET_GR 0x05, 0x00       ; write mode 0
        SET_GR 0x01, 0x00       ; no set/reset
        SET_GR 0x08, 0xFF       ; every bit from the CPU
        mov ah, bl
        and ah, 0x0F
        mov al, 0x02            ; SR02 = the planes of the colour
        call sr_set
        mov dx, [BDA_COLUMNS]   ; DX = the bytes of a scan line, one a cell
        movzx cx, byte [BDA_CHAR_HEIGHT]
        test bl, 0x80
        jnz .xor
        SET_GR 0x03, 0x00       ; replace
.glyph: mov al, [fs:si]         ; the glyph bytes, one per scan line
        inc si
        mov [es:di], al
        add di, dx
        dec cx
        jnz .glyph
        mov ah, bl
        not ah
        and ah, 0x0F
        mov al, 0x02            ; SR02 = the other planes ...
        call sr_set
        pop di
        push di
        movzx cx, byte [BDA_CHAR_HEIGHT]
.zero:  mov byte [es:di], 0     ; ... get 00h
        add di, dx
        dec cx
        jnz .zero
        jmp .done
.xor:   SET_GR 0x03, 0x18       ; XOR with the latches
.xline: mov al, [es:di]         ; load the latches
        mov al, [fs:si]
        inc si
        mov [es:di], al
        add di, dx
        dec cx
        jnz .xline
.done:  pop di
        pop dx
        ret

; draw_256: the glyph at FS:SI in colour BL at the cell at DI, the 256-colour mode (13h): each of
; the cell's 8 bytes a scan line gets BL for font bit 1 or 0 for font bit 0 (B09-6, B09-8; no
; XOR in this mode). No branch per pixel: ADD AH,AH moves the next font bit into CF, SBB AL,AL
; makes it FFh or 00h and AND AL,BL the pixel, 1 clock each on a 486 (i486 PRM), where a branch
; on the font bit would be taken half the time (3 clocks) and mispredicted on a Pentium (P5
; opt). The 8 pixels of a scan line are unrolled. In: ES = A000h, DS = 0040h.
; Kept: BX, DX, DI. Clobbers: AX, CX, SI.
draw_256:
        push dx
        push di
        mov dx, [BDA_COLUMNS]
        shl dx, 3
        sub dx, 8               ; DX = from the end of the cell's scan line to the next one
        movzx cx, byte [BDA_CHAR_HEIGHT]
.line:  mov ah, [fs:si]         ; AH = the glyph byte, bit 7 the leftmost pixel
        inc si
%rep 8
        add ah, ah              ; CF = the next font bit
        sbb al, al              ; AL = FFh or 00h
        and al, bl              ; AL = the colour or 0
        mov [es:di], al
        inc di
%endrep
        add di, dx
        dec cx
        jnz .line
        pop di
        pop dx
        ret

; ---------------------------------------------------------------------------
; AH=06h/07h in modes 12h and 13h (B06-6, B06-7), from i10_scroll with the window clipped to the
; screen:
; CH, CL = top, left; DH, DL = bottom, right; BH = the lines to scroll (1 to the window's
; height). The cells move with all their scan lines and planes; the new lines get colour BH.
; ---------------------------------------------------------------------------
gfx_scroll:
        call gfx_mode
        jc int10_return
        sub sp, GFX_SAVED
        call gfx_save
        push word 0xA000
        pop es
        mov ah, [bp+CALLER_BH]  ; AH = the colour of the new lines
        mov bl, [bp+CALLER_AH]  ; BL = 06h up, 07h down
        call gfx_scroll_window
        call gfx_restore
        jmp int10_return

; gfx_scroll_window: scroll_window (text.inc) for modes 12h and 13h, in scan lines: a text row
; is 0040:0085h scan lines, a cell gfx_cw bytes of each. In: CH, CL = top, left; DH, DL =
; bottom, right (on the screen, not empty); BH = the text rows to scroll, 1 to the window's
; height; BL = 06h up or 07h down; AH = the colour of the new lines; ES = A000h; DS = 0040h;
; DF = 0.
; Planar (12h): the lines move with write mode 1, which copies the four latches a read loaded
; into the four planes (Ferraro 10.5), so byte by byte; the new lines are filled as B06-7 says:
; FFh in the planes of the colour, 00h in the others. 256-colour (13h): plain moves, the new
; lines' bytes all the colour; a cell is 8 bytes, so a line moves and fills as dwords.
; Clobbers: AX, BX, CX, DX, SI, DI; the registers gfx_save keeps.
GS_COLOUR equ -1                ; [bp+GS_COLOUR]: the colour of the new lines
GS_CW     equ -4                ; [bp+GS_CW]: the bytes a cell is wide, 1 or 8
GS_WIDTH  equ -6                ; [bp+GS_WIDTH]: the window's width in bytes
GS_LINE   equ -8                ; [bp+GS_LINE]: the bytes in a scan line
GS_HEIGHT equ -10               ; [bp+GS_HEIGHT]: the scan lines of a text row

gfx_scroll_window:
        push bp
        mov bp, sp
        push ax                 ; GS_COLOUR (AH)
        call gfx_cw
        push ax                 ; GS_CW
        mov al, dl
        sub al, cl
        inc al
        movzx ax, al
        imul ax, [bp+GS_CW]
        push ax                 ; GS_WIDTH
        mov ax, [BDA_COLUMNS]
        imul ax, [bp+GS_CW]
        push ax                 ; GS_LINE
        movzx ax, byte [BDA_CHAR_HEIGHT]
        push ax                 ; GS_HEIGHT
        push dx
        mov dx, cx
        call gfx_cell           ; DI = the window's top left byte
        pop dx
        mov al, dh
        sub al, ch
        inc al
        sub al, bh
        mul byte [bp+GS_HEIGHT]
        mov cx, ax              ; CX = the scan lines that move
        movzx ax, bh
        mul byte [bp+GS_HEIGHT]
        mov dx, ax              ; DX = the scan lines that come in
        imul ax, [bp+GS_LINE]   ; AX = the distance from a line to its source, in bytes
        cmp bl, 0x07
        mov bx, [bp+GS_LINE]    ; BX = the step from line to line, one scan line down
        je .down
        mov si, di              ; up: the source is below
        add si, ax
        jmp .move
.down:  push ax                 ; down: start at the bottom scan line, step up
        mov ax, cx
        add ax, dx
        dec ax
        imul ax, bx
        add di, ax              ; DI = the window's bottom scan line
        pop ax
        mov si, di              ; the source is above
        sub si, ax
        neg bx
.move:  test cx, cx
        jz .blank
        push ds
        push es
        pop ds                  ; DS:SI = the source in A000h
        cmp byte [bp+GS_CW], 1
        jne .dline
        push dx
        SET_GR 0x05, 0x01       ; write mode 1: the latches into the four planes
        SET_SR 0x02, 0x0F
        pop dx
.pline: push cx                 ; planar: a byte at a time, each read loads the latches and
        push si                 ; its write stores them
        push di
        mov cx, [bp+GS_WIDTH]
        rep movsb
        pop di
        pop si
        pop cx
        add si, bx
        add di, bx
        dec cx
        jnz .pline
        pop ds
        jmp .blank
.dline: push cx                 ; 256 colours: a dword at a time (the width is 8 bytes a cell)
        push si
        push di
        mov cx, [bp+GS_WIDTH]
        shr cx, 2
        rep movsd
        pop di
        pop si
        pop cx
        add si, bx
        add di, bx
        dec cx
        jnz .dline
        pop ds
.blank: cmp byte [bp+GS_CW], 1
        je .planes
        mov al, [bp+GS_COLOUR]  ; 256 colours: every byte of the new lines = the colour
        call .fill
        jmp .end
.planes:
        push dx
        SET_GR 0x05, 0x00       ; write mode 0, every bit from the CPU, replace
        SET_GR 0x01, 0x00
        SET_GR 0x03, 0x00
        SET_GR 0x08, 0xFF
        mov ah, [bp+GS_COLOUR]
        and ah, 0x0F
        mov al, 0x02            ; SR02 = the planes of the colour ...
        call sr_set
        pop dx
        mov al, 0xFF            ; ... get FFh
        call .fill
        mov ah, [bp+GS_COLOUR]
        not ah
        and ah, 0x0F
        mov al, 0x02            ; SR02 = the other planes ...
        call sr_set
        xor al, al              ; ... get 00h
        call .fill
.end:   mov sp, bp
        pop bp
        ret
.fill:  push dx                 ; AL into DX scan lines from DI on, step BX: 4 bytes at a
        push di                 ; time, then what is left of the width (in write mode 0 a
        mov ah, al              ; dword goes into every enabled plane as bytes do)
        push ax
        shl eax, 16
        pop ax                  ; EAX = AL in all four bytes
.fline: push di
        mov cx, [bp+GS_WIDTH]
        shr cx, 2
        rep stosd
        mov cx, [bp+GS_WIDTH]
        and cx, 3
        rep stosb
        pop di
        add di, bx
        dec dx
        jnz .fline
        pop di
        pop dx
        ret

; ---------------------------------------------------------------------------
; AH=08h in modes 12h and 13h (B08-2 to B08-5): AL = the code of the first glyph of the graphics
; font (INT 43h, 256 codes) whose pattern equals the cell at the cursor of page BH, a pixel
; counting as set when its colour is not 0; AL = 00h when none matches. AH is not defined
; (B08-6) and comes back as given. In mode 12h the cell's pattern is read with read mode 1,
; comparing with colour 0 in all four planes, and inverted; in mode 13h a bit is 1 for each
; byte not 0. The pattern is kept on the stack below the saved registers.
; ---------------------------------------------------------------------------
GFX_PATTERN equ -GFX_SAVED - 32 ; [bp+GFX_PATTERN]: the cell's pattern, up to 32 lines

gfx_read_char:
        call gfx_mode
        jc int10_return
        sub sp, GFX_SAVED + 32
        call gfx_save
        push word 0xA000
        pop es
        call caller_page
        call cursor_of_page
        call gfx_cell
        movzx dx, byte [BDA_CHAR_HEIGHT]        ; DX = the bytes of a glyph
        mov cx, dx
        lea si, [bp+GFX_PATTERN]
        call gfx_cw
        cmp al, 8
        je .bytes
        SET_GR 0x05, 0x08       ; read mode 1
        SET_GR 0x02, 0x00       ; compare with colour 0 ...
        SET_GR 0x07, 0x0F       ; ... in all four planes
.line:  mov al, [es:di]         ; a bit = 1 for each pixel of colour 0 ...
        not al                  ; ... so 1 for each pixel of the character
        mov [ss:si], al
        inc si
        add di, [BDA_COLUMNS]
        dec cx
        jnz .line
        jmp .match
.bytes: mov bx, [BDA_COLUMNS]   ; mode 13h
        shl bx, 3               ; BX = the bytes in a scan line
.bline: push cx
        push di
        mov cx, 8
.pixel: cmp byte [es:di], 1     ; CF = 1 for a pixel of colour 0 ...
        cmc                     ; ... so 1 for a pixel of the character
        adc ah, ah              ; shifted in from the right (ADC 1 clock, RCL 3: i486 PRM)
        inc di
        dec cx
        jnz .pixel
        mov [ss:si], ah
        inc si
        pop di
        pop cx
        add di, bx
        dec cx
        jnz .bline
.match: push ds
        push word 0
        pop ds
        les di, [VEC_INT43]     ; ES:DI = the graphics font
        push ss
        pop ds                  ; DS:SI = the pattern
        xor bx, bx              ; BL = the code
.code:  lea si, [bp+GFX_PATTERN]
        mov cx, dx
        push di
        repe cmpsb
        pop di
        je .found
        add di, dx              ; the next glyph
        inc bl
        jnz .code               ; after FFh: none matched, BL = 00h
.found: pop ds
        mov [bp+CALLER_AL], bl
        call gfx_restore
        jmp int10_return

; ---------------------------------------------------------------------------
; AH=09h, 0Ah in modes 12h and 13h (B09-5 to B09-10, B0A-2): the character AL in colour BL, CX
; times from the cursor of page BH on, the cells following each other to the right (B09-9); the
; cursor stays. 0Ah draws exactly as 09h.
; ---------------------------------------------------------------------------
gfx_write_char:
        call gfx_mode
        jc int10_return
        sub sp, GFX_SAVED
        call gfx_save
        push word 0xA000
        pop es
        call caller_page
        call cursor_of_page
        call gfx_cell
        call gfx_cw
        mov dx, ax              ; DX = the bytes a cell is wide
        mov cx, [bp+CALLER_CX]
        test cx, cx
        jz .done
        mov bl, [bp+CALLER_BL]
.next:  push cx
        mov al, [bp+CALLER_AL]
        call gfx_draw
        pop cx
        add di, dx              ; the next cell to the right
        dec cx
        jnz .next
.done:  call gfx_restore
        jmp int10_return

; ---------------------------------------------------------------------------
; AH=0Eh in modes 12h and 13h (B0E-1, B0E-4 to B0E-10, B0E-12): AL at the cursor of the active page,
; drawn in colour BL as AH=09h with CX = 1 draws it; CR, LF, BS, BEL and the cursor as in a text
; mode (tty_control, tty_advance; below the last row the screen scrolls up, scroll_page_up).
; ---------------------------------------------------------------------------
gfx_teletype:
        call gfx_mode
        jc int10_return
        sub sp, GFX_SAVED
        call gfx_save
        push word 0xA000
        pop es
        movzx bx, byte [BDA_ACTIVE_PAGE]
        and bx, 7
        call cursor_of_page     ; DX = the cursor
        xor di, di              ; the page starts at A000:0000h (one page)
        mov al, [bp+CALLER_AL]
        call tty_control
        jnc .cursor
        push bx
        push di
        call gfx_cell
        mov bl, [bp+CALLER_BL]
        call gfx_draw
        pop di
        pop bx
        call tty_advance
.cursor:
        call set_cursor         ; the BIOS data only: no hardware cursor in graphics
        call gfx_restore
        jmp int10_return

; ---------------------------------------------------------------------------
; AH=13h in modes 12h and 13h (B13-1 to B13-7, B13-9): as in a text mode (i10_write_string), the
; characters drawn as AH=09h draws them, in colour BL or in the string's attribute byte.
; ---------------------------------------------------------------------------
gfx_write_string:
        call gfx_mode
        jc int10_return
        sub sp, GFX_SAVED
        call gfx_save
        push word 0xA000
        pop es
        mov gs, [bp+CALLER_ES]  ; GS:SI = the string, the caller's ES:BP (FS is the font's)
        mov si, [bp+CALLER_BP]
        call caller_page        ; BX = page BH, for its cursor
        mov dx, [bp+CALLER_DX]  ; DH, DL = row, column
        mov cx, [bp+CALLER_CX]
        test cx, cx
        jz .end
.next:  mov al, [gs:si]
        inc si
        xor di, di              ; the page starts at A000:0000h (one page)
        call tty_control
        jnc .loop
        mov ah, [bp+CALLER_BL]  ; the colour BL ...
        test byte [bp+CALLER_AL], 0x02
        jz .put
        mov ah, [gs:si]         ; ... or the string's attribute byte
        inc si
.put:   pusha
        mov bl, ah
        call gfx_cell
        call gfx_draw
        popa
        xor di, di
        call tty_advance
.loop:  dec cx
        jnz .next
.end:   test byte [bp+CALLER_AL], 0x01
        jz .done
        call set_cursor         ; the cursor of page BX = DX
.done:  call gfx_restore
        jmp int10_return
