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
; (B06-7). These paths write video memory with plain CPU moves and change no register.;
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
; Routines: gfx_scroll, gfx_read_char, gfx_write_char, gfx_teletype, gfx_write_string;
; gfx_mode, gfx_cw, gfx_save, gfx_restore, gfx_cell, gfx_draw, gfx_scroll_window.

; ---------------------------------------------------------------------------
; gfx_mode: CF = 0 if the mode in 0040:0049h is a graphics mode these functions draw in (TM_DRAW
; in std_modes: 12h, 13h), else CF = 1; the other graphics modes are mode sets only (modeset.inc). In: DS = 0040h. Kept: everything but AL, DI.
; gfx_cw: AX = the bytes a cell is wide in the current graphics mode: 1 in a planar mode (8
; pixels a byte), 8 in mode 13h (a byte a pixel). In: DS = 0040h. Kept: everything but AX.
; ---------------------------------------------------------------------------
gfx_mode:
        call current_mode_row
        jc .done
        test byte [cs:di+TM_FLAGS], TM_DRAW     ; CF = 0
        jnz .done
        stc
.done:  ret

gfx_cw: push di
        call current_mode_row
        mov ax, 1
        test byte [cs:di+TM_FLAGS], TM_256
        jz .done
        mov al, 8
.done:  pop di
        ret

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
; gfx_cell: DI = the offset in A000h of the top scan line of the cell at row DH, column DL:
; (DH x columns x character height + DL) x the bytes a cell is wide (gfx_cw; the bytes per scan
; line are the columns, 0040:004Ah, times that). In: DS = 0040h. Kept: everything but DI.
; ---------------------------------------------------------------------------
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

; ---------------------------------------------------------------------------
; gfx_draw: character AL in colour BL at the cell at DI (B09-5 to B09-7). BL bit 7 = 0: the
; whole cell is replaced, font bit 1 gives colour BL bits 3-0, font bit 0 colour 0 (B09-6):
; first the planes of the colour get the glyph, then the other planes get 00h. BL bit 7 = 1:
; the colour is XORed into the pixels whose font bit is 1, the others keep theirs (B09-7): with
; the XOR function each glyph byte is combined with the latches a read just loaded, in the planes
; of the colour. Mode 13h: each pixel of the cell gets BL (font bit 1) or 0 (B09-6, B09-8).
; In: ES = A000h, DS = 0040h. Kept: BX, DX, DI. Clobbers: AX, CX, SI, FS.
; ---------------------------------------------------------------------------
gfx_draw:
        push ds
        push word 0
        pop ds
        lfs si, [VEC_INT43]     ; FS:SI = the graphics font (B09-5)
        pop ds
        mul byte [BDA_CHAR_HEIGHT]
        add si, ax              ; FS:SI = the glyph of AL
        call gfx_cw
        cmp al, 8
        je .bytes
        SET_GR 0x05, 0x00       ; write mode 0
        SET_GR 0x01, 0x00       ; no set/reset
        SET_GR 0x08, 0xFF       ; every bit from the CPU
        mov ah, bl
        and ah, 0x0F
        mov al, 0x02            ; SR02 = the planes of the colour
        call sr_set
        test bl, 0x80
        jnz .xor
        SET_GR 0x03, 0x00       ; replace
        call .glyph
        mov ah, bl
        not ah
        and ah, 0x0F
        mov al, 0x02            ; SR02 = the other planes ...
        call sr_set
        push di
        movzx cx, byte [BDA_CHAR_HEIGHT]
.zero:  mov byte [es:di], 0     ; ... get 00h
        add di, [BDA_COLUMNS]
        dec cx
        jnz .zero
        pop di
        ret
.xor:   SET_GR 0x03, 0x18       ; XOR with the latches
.glyph: push di                 ; the glyph bytes, one per scan line
        movzx cx, byte [BDA_CHAR_HEIGHT]
.line:  mov al, [es:di]         ; load the latches (used by the XOR function only)
        mov al, [fs:si]
        inc si
        mov [es:di], al
        add di, [BDA_COLUMNS]
        dec cx
        jnz .line
        pop di
        ret
.bytes: push di                 ; mode 13h: 8 bytes a scan line of the cell
        push dx
        mov dx, [BDA_COLUMNS]
        shl dx, 3               ; DX = the bytes in a scan line of the screen
        movzx cx, byte [BDA_CHAR_HEIGHT]
.bline: mov ah, [fs:si]         ; AH = the glyph byte, bit 7 the leftmost pixel
        inc si
        push cx
        push di
        mov cx, 8
.pixel: xor al, al
        shl ah, 1
        jnc .put
        mov al, bl
.put:   stosb
        dec cx
        jnz .pixel
        pop di
        pop cx
        add di, dx
        dec cx
        jnz .bline
        pop dx
        pop di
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
; The lines move with write mode 1, which copies the four latches a read loaded into the four
; planes (Ferraro 10.5); the new lines are filled as B06-7 says: FFh in the planes of the colour,
; 00h in the others. Mode 13h: plain byte moves, and the new lines' bytes all BH.
; Clobbers: AX, BX, CX, DX, SI, DI; the registers gfx_save keeps.
gfx_scroll_window:
        push bp
        mov bp, sp
        push ax                 ; [bp-1]: AH = the colour
        call gfx_cw
        push ax                 ; [bp-4]: the bytes a cell is wide, 1 or 8
        mov al, dl
        sub al, cl
        inc al
        movzx ax, al
        imul ax, [bp-4]
        push ax                 ; [bp-6]: the window's width in bytes
        mov ax, [BDA_COLUMNS]
        imul ax, [bp-4]
        push ax                 ; [bp-8]: the bytes in a scan line
        movzx ax, byte [BDA_CHAR_HEIGHT]
        push ax                 ; [bp-10]: the scan lines of a text row
        push dx
        mov dx, cx
        call gfx_cell           ; DI = the window's top left byte
        pop dx
        mov al, dh
        sub al, ch
        inc al
        sub al, bh
        mul byte [bp-10]
        mov cx, ax              ; CX = the scan lines that move
        movzx ax, bh
        mul byte [bp-10]
        mov dx, ax              ; DX = the scan lines that come in
        imul ax, [bp-8]         ; AX = the distance from a line to its source, in bytes
        cmp bl, 0x07
        mov bx, [bp-8]          ; BX = the step from line to line, one scan line down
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
.move:  cmp byte [bp-4], 1
        jne .copy               ; mode 13h: plain bytes
        push dx
        SET_GR 0x05, 0x01       ; write mode 1: the latches into the four planes
        SET_SR 0x02, 0x0F
        pop dx
.copy:  jcxz .blank
        push ds
        push es
        pop ds                  ; DS:SI = the source in A000h
.line:  push cx
        push si
        push di
        mov cx, [bp-6]
        rep movsb               ; planar: each byte read loads the latches, its write stores them
        pop di
        pop si
        pop cx
        add si, bx
        add di, bx
        dec cx
        jnz .line
        pop ds
.blank: cmp byte [bp-4], 1
        je .planes
        mov al, [bp-1]          ; mode 13h: every byte of the new lines = the colour
        call .fill
        jmp .end
.planes:
        push dx
        SET_GR 0x05, 0x00       ; write mode 0, every bit from the CPU, replace
        SET_GR 0x01, 0x00
        SET_GR 0x03, 0x00
        SET_GR 0x08, 0xFF
        mov ah, [bp-1]
        and ah, 0x0F
        mov al, 0x02            ; SR02 = the planes of the colour ...
        call sr_set
        pop dx
        mov al, 0xFF            ; ... get FFh
        call .fill
        mov ah, [bp-1]
        not ah
        and ah, 0x0F
        mov al, 0x02            ; SR02 = the other planes ...
        call sr_set
        xor al, al              ; ... get 00h
        call .fill
.end:   mov sp, bp
        pop bp
        ret
.fill:  push dx                 ; AL into DX scan lines from DI on, step BX
        push di
.fline: push di
        mov cx, [bp-6]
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
        rcl ah, 1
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
        jcxz .done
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
        jcxz .end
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
