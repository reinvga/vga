; gfx.inc - INT 10h text output in the graphics modes 04h-06h and 0Dh-13h: AH=06h/07h scroll,
; 08h read character, 09h/0Ah write character, 0Eh teletype, 13h write string, the characters
; drawn as pixels.
;
; Background: a graphics mode has no text buffer; the BIOS draws each character's pattern from
; the graphics font as pixels and keeps the cursor in the BIOS data area only (B02-5, B01-8;
; Ferraro 7.1.5-7.1.7, 11.7.2). A cell is 8 pixels wide and 0040:0085h scan lines high; where it
; is in video memory is in modes.inc (gfx_cell), and the modes 0Dh-10h have more than one page
; (B05-5), each 0040:004Ch bytes long (gfx_page, B09-10).
;
; This file holds the INT 10h functions, the same for every graphics mode: the cursor, the page,
; the control codes, the font. What depends on the memory model (modes.inc, TM_FLAGS) is in a
; file per model, which the functions here call: drawing a glyph, reading a cell's pattern,
; moving and blanking the lines of a scroll.
;   gfx_cga.inc      CGA (04h-06h): packed pixels at B800h, the even and odd lines in two halves
;   gfx_planar.inc   planar (0Dh-12h): four planes behind A000h
;   gfx_256.inc      256-colour (13h): a byte a pixel at A000h
; The CGA modes and 13h are plain memory to the CPU, so their scroll moves and fills bytes here
; (bytes_move, bytes_fill); the planar modes go through the latches (gfx_planar.inc).
;
; Why it is here: programs print with AH=09h and 0Eh in every graphics mode (a system BIOS setup
; or logo screen in mode 12h; CGA programs and test programs such as VGATEST, whose test 5 scrolls
; and reads back in every mode, in the others).
;
; The functions keep the caller's sequencer and graphics controller state (gfx_save,
; gfx_restore): a program drawing on its own may call them between its own register writes,
; as CONV-9 has it for the index registers (project choice extending CONV-9 to the data
; registers these functions change).
;
; Speed: a character is 8 to 16 scan lines of video memory writes, so the loops keep the scan
; line step in a register and read video memory only where the latches must be loaded (the XOR
; draw, the planar scroll, AH=08h). The plain-memory scroll moves and fills 4 bytes at a time.
;
; Routines: gfx_scroll, gfx_read_char, gfx_write_char, gfx_teletype, gfx_write_string;
; gfx_save, gfx_restore, gfx_draw, gfx_scroll_window, bytes_move, bytes_fill.

; ---------------------------------------------------------------------------
; gfx_save: keep the state these functions change in the GFX_SAVED bytes below BP, which the
; function has reserved (sub sp, GFX_SAVED): the sequencer and graphics controller indexes, SR02
; and the graphics controller registers of gfx_regs. gfx_restore writes them back.
; In: BP = the INT 10h frame. Both kept: everything but AX.
; ---------------------------------------------------------------------------
gfx_regs:                       ; set/reset, set/reset enable, colour compare, function, read
        db 0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x07, 0x08       ; map, mode, colour don't care,
GFX_NGR equ $ - gfx_regs                                        ; bit mask (pixel.inc uses 00h, 04h)
GFX_GR equ -3 - GFX_NGR         ; [bp-1] SR index, [bp-2] GR index, [bp-3] SR02, [bp+GFX_GR] on
GFX_SAVED equ 12                ;   the GRs of gfx_regs: 3 + GFX_NGR bytes, rounded up to words
%if GFX_SAVED < 3 + GFX_NGR
%error "GFX_SAVED: too small for gfx_regs"
%endif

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
; graphics font, one byte per scan line, bit 7 the leftmost pixel: INT 43h, or in the CGA modes
; INT 43h for codes 00h-7Fh and INT 1Fh for 80h-FFh (B09-5, B08-3); drawn by the routine of the
; mode's memory model. In: ES = the video memory (gfx_es), DS = 0040h. Kept: BX, DX, DI.
; Clobbers: AX, CX, SI, FS.
; ---------------------------------------------------------------------------
gfx_draw:
        mov cl, al              ; CL = the character
        call gfx_model
        mov ch, al              ; CH = the memory model
        movzx ax, cl
        push ds
        push word 0
        pop ds
        lfs si, [VEC_INT43]     ; FS:SI = the graphics font (B09-5)
        test ch, TM_CGA
        jz .glyph
        cmp al, 0x80
        jb .glyph
        lfs si, [VEC_INT1F]     ; CGA, 80h-FFh: the second half (B08-3)
        sub al, 0x80
.glyph: pop ds
        mul byte [BDA_CHAR_HEIGHT]
        add si, ax              ; FS:SI = the glyph of the character
        test ch, TM_256
        jnz draw_256
        test ch, TM_CGA
        jnz draw_cga
        jmp draw_planar

; ---------------------------------------------------------------------------
; AH=06h/07h in the graphics modes (B06-5 to B06-8), from i10_scroll with the window clipped to
; the screen: CH, CL = top, left; DH, DL = bottom, right; BH = the lines to scroll (1 to the
; window's height). The cells of the active page (B06-5) move with all their scan lines and
; planes; the new lines get colour BH.
; ---------------------------------------------------------------------------
gfx_scroll:
        call gfx_mode
        jc int10_return
        sub sp, GFX_SAVED
        call gfx_save
        call gfx_es
        mov ah, [bp+CALLER_BH]  ; AH = the colour of the new lines
        mov bl, [bp+CALLER_AH]  ; BL = 06h up, 07h down
        mov di, [BDA_PAGE_START]
        call gfx_scroll_window
        call gfx_restore
        jmp int10_return

; gfx_scroll_window: scroll_window (text.inc) for the graphics modes, in scan lines: a text row
; is 0040:0085h scan lines, a cell gfx_cw bytes of each. In: CH, CL = top, left; DH, DL =
; bottom, right (on the screen, not empty); BH = the text rows to scroll, 1 to the window's
; height; BL = 06h up or 07h down; AH = the colour of the new lines; DI = the start of the page;
; ES = the video memory (gfx_es); DS = 0040h; DF = 0.
; Planar (0Dh-12h): the lines move with write mode 1, which copies the four latches a read loaded
; into the four planes (Ferraro 10.5), so byte by byte; the new lines are filled as B06-7 says:
; FFh in the planes of the colour, 00h in the others. 256-colour (13h) and CGA (04h-06h): plain
; moves, 4 bytes at a time and the rest by bytes, and every byte of the new lines is the colour
; byte: in 13h the colour (B06-7), in the CGA modes the byte BH as it is (B06-8). A CGA mode
; scrolls each half of B800h on its own, 4 of the 8 lines of a text row being in each (B06-6).
; Clobbers: AX, BX, CX, DX, SI, DI; the registers gfx_save keeps.
GS_COLOUR equ -1                ; [bp+GS_COLOUR]: the colour of the new lines
GS_MODEL  equ -4                ; [bp+GS_MODEL]: the memory model (TM_FLAGS, gfx_model)
GS_WIDTH  equ -6                ; [bp+GS_WIDTH]: the window's width in bytes
GS_LINE   equ -8                ; [bp+GS_LINE]: the bytes in a scan line
GS_HEIGHT equ -10               ; [bp+GS_HEIGHT]: the scan lines of a text row (in each half)

gfx_scroll_window:
        push bp
        mov bp, sp
        push ax                 ; GS_COLOUR (AH)
        call gfx_model
        push ax                 ; GS_MODEL
        call gfx_cw
        mov si, ax              ; SI = the bytes a cell is wide
        mov al, dl
        sub al, cl
        inc al
        movzx ax, al
        imul ax, si
        push ax                 ; GS_WIDTH
        mov ax, [BDA_COLUMNS]
        imul ax, si
        push ax                 ; GS_LINE
        movzx ax, byte [BDA_CHAR_HEIGHT]
        test byte [bp+GS_MODEL], TM_CGA
        jz .height
        shr ax, 1               ; CGA: half the lines of a row in each half
.height:
        push ax                 ; GS_HEIGHT
        mov ax, di              ; the start of the page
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
        test byte [bp+GS_MODEL], TM_CGA
        jz .last
        pusha
        call .lines             ; the even half ...
        popa
        add di, CGA_ODD         ; ... then the odd half
.last:  call .lines
        mov sp, bp
        pop bp
        ret

; .lines: the window's scan lines from DI on: CX move, DX come in; BL = 06h or 07h. Up: line n +
; the scrolled lines goes to line n, from the top down; down: from the bottom up. Either way,
; once the lines have moved DI is at the first line to blank, and the blank lines follow it in
; the same direction (as scroll_window, text.inc).
.lines: mov ax, dx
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
        pop ds                  ; DS:SI = the source, in video memory
        mov ax, [bp+GS_WIDTH]
        test byte [bp+GS_MODEL], TM_PLANAR
        jz .plain
        call planar_scroll_move
        jmp .moved
.plain: call bytes_move         ; 256 colours, CGA
.moved: pop ds
.blank: test dx, dx
        jz .done
        mov cx, [bp+GS_WIDTH]
        mov ah, [bp+GS_COLOUR]
        test byte [bp+GS_MODEL], TM_PLANAR
        jz .bytes
        jmp planar_scroll_fill
.bytes: mov al, ah              ; every byte of the new lines = the colour byte (B06-7, B06-8)
        jmp bytes_fill
.done:  ret

; bytes_move: CX scan lines of AX bytes from DS:SI to ES:DI, the step from line to line BX
; (negative going up): 4 bytes at a time, then the rest (src/assembly.md, REP MOVSD). A line
; of the CGA modes or 13h is at most 320 bytes and stays inside its 64 KB, so no dword crosses
; offset FFFFh. Plain memory only: 13h and the CGA modes. Clobbers: CX, SI, DI.
bytes_move:
        test cx, cx
        jz .done
.line:  push cx
        push si
        push di
        mov cx, ax
        shr cx, 2
        rep movsd
        mov cx, ax
        and cx, 3
        rep movsb
        pop di
        pop si
        pop cx
        add si, bx
        add di, bx
        dec cx
        jnz .line
.done:  ret

; bytes_fill: AL into DX scan lines of CX bytes from ES:DI on, step BX: 4 bytes at a time, then
; what is left of the width (in planar write mode 0 a dword goes into every enabled plane as
; bytes do, so planar_scroll_fill uses it too). Kept: everything but EAX.
bytes_fill:
        push cx
        push dx
        push di
        mov ah, al
        push ax
        shl eax, 16
        pop ax                  ; EAX = AL in all four bytes
        test dx, dx
        jz .done
.line:  push di
        push cx
        shr cx, 2
        rep stosd
        pop cx
        push cx
        and cx, 3
        rep stosb               ; on from where the dwords ended
        pop cx
        pop di
        add di, bx
        dec dx
        jnz .line
.done:  pop di
        pop dx
        pop cx
        ret

; ---------------------------------------------------------------------------
; AH=08h in the graphics modes (B08-2 to B08-5): AL = the code of the first glyph of the graphics
; font whose pattern equals the cell at the cursor of page BH, a pixel counting as set when its
; colour is not 0; AL = 00h when none matches. The font: 256 codes at INT 43h, or in the CGA
; modes 00h-7Fh at INT 43h and 80h-FFh at INT 1Fh (B08-3). AH is not defined (B08-6) and comes
; back as given. The routine of the memory model reads the cell's pattern (planar_pattern,
; pattern_256, cga_pattern), which is kept on the stack below the saved registers.
; ---------------------------------------------------------------------------
GFX_PATTERN equ -GFX_SAVED - 32 ; [bp+GFX_PATTERN]: the cell's pattern, up to 32 lines

gfx_read_char:
        call gfx_mode
        jc int10_return
        sub sp, GFX_SAVED + 32
        call gfx_save
        call gfx_es
        call caller_page
        call gfx_page           ; AX = the start of page BH
        call cursor_of_page
        call gfx_cell
        movzx dx, byte [BDA_CHAR_HEIGHT]        ; DX = the bytes of a glyph
        mov cx, dx
        lea si, [bp+GFX_PATTERN]
        call gfx_model
        test al, TM_256
        jz .cga
        call pattern_256
        jmp .match
.cga:   test al, TM_CGA
        jz .planar
        call cga_pattern
        jmp .match
.planar:
        call planar_pattern
.match: call gfx_model
        mov ah, al              ; AH = the memory model
        push ds
        push word 0
        pop fs
        les di, [fs:VEC_INT43]  ; ES:DI = the graphics font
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
        jz .found               ; after FFh: none matched, BL = 00h
        cmp bl, 0x80
        jne .code
        test ah, TM_CGA
        jz .code
        les di, [fs:VEC_INT1F]  ; CGA: 80h-FFh from the second half (B08-3)
        jmp .code
.found: pop ds
        mov [bp+CALLER_AL], bl
        call gfx_restore
        jmp int10_return

; ---------------------------------------------------------------------------
; AH=09h, 0Ah in the graphics modes (B09-5 to B09-10, B0A-2): the character AL in colour BL, CX
; times from the cursor of page BH on, on page BH (B09-10), the cells following each other to
; the right (B09-9); the cursor stays. 0Ah draws exactly as 09h.
; ---------------------------------------------------------------------------
gfx_write_char:
        call gfx_mode
        jc int10_return
        sub sp, GFX_SAVED
        call gfx_save
        call gfx_es
        call caller_page
        call gfx_page           ; AX = the start of page BH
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
; AH=0Eh in the graphics modes (B0E-1, B0E-2, B0E-4 to B0E-10, B0E-12): AL at the cursor of the
; active page, drawn in colour BL as AH=09h with CX = 1 draws it; CR, LF, BS, BEL and the cursor
; as in a text mode (tty_control, tty_advance; below the last row the active page scrolls up,
; scroll_page_up).
; ---------------------------------------------------------------------------
gfx_teletype:
        call gfx_mode
        jc int10_return
        sub sp, GFX_SAVED
        call gfx_save
        call gfx_es
        movzx bx, byte [BDA_ACTIVE_PAGE]
        and bx, 7
        call cursor_of_page     ; DX = the cursor
        mov di, [BDA_PAGE_START]        ; DI = the start of the active page (B0E-2)
        mov al, [bp+CALLER_AL]
        call tty_control
        jnc .cursor
        push bx
        push di
        mov ax, di
        call gfx_cell
        mov al, [bp+CALLER_AL]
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
; AH=13h in the graphics modes (B13-1 to B13-7, B13-9): as in a text mode (i10_write_string), on
; page BH (B13-5), the characters drawn as AH=09h draws them, in colour BL or in the string's
; attribute byte.
; ---------------------------------------------------------------------------
gfx_write_string:
        call gfx_mode
        jc int10_return
        sub sp, GFX_SAVED
        call gfx_save
        call gfx_es
        mov gs, [bp+CALLER_ES]  ; GS:SI = the string, the caller's ES:BP (FS is the font's)
        mov si, [bp+CALLER_BP]
        call caller_page        ; BX = page BH, for its cursor
        call gfx_page
        mov di, ax              ; DI = the start of page BH
        mov dx, [bp+CALLER_DX]  ; DH, DL = row, column
        mov cx, [bp+CALLER_CX]
        test cx, cx
        jz .end
.next:  mov al, [gs:si]
        inc si
        call tty_control
        jnc .loop
        mov ah, [bp+CALLER_BL]  ; the colour BL ...
        test byte [bp+CALLER_AL], 0x02
        jz .put
        mov ah, [gs:si]         ; ... or the string's attribute byte
        inc si
.put:   pusha
        mov bl, ah              ; BL = the colour
        mov cl, al              ; CL = the character
        mov ax, di
        call gfx_cell
        mov al, cl
        call gfx_draw
        popa
        call tty_advance
.loop:  dec cx
        jnz .next
.end:   test byte [bp+CALLER_AL], 0x01
        jz .done
        call set_cursor         ; the cursor of page BX = DX
.done:  call gfx_restore
        jmp int10_return
