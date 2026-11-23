; text.inc - INT 10h text output: AH=06h/07h scroll, 08h read, 09h/0Ah write, 0Eh teletype,
; 13h write string; and the text buffer helpers they share.
;
; Background: in a text mode each screen cell is two bytes in the text buffer, the character
; code then its attribute (colours, blink), row after row; the buffer is at B800h in the colour
; modes and at B000h in mode 07h, and each display page is one slice of it (Ferraro 6.3
; "Character Attributes", 6.4.8 "Determining a Physical Memory Address", 6.4.9; BIOS calls:
; Ferraro 11.6, 11.7, 11.9.3, 11.14). The teletype (AH=0Eh) is the path DOS and the system BIOS
; print through, so it interprets CR, LF, BS and BEL and scrolls at the bottom of the screen.
;
; In the graphics modes 12h and 13h these calls go on in gfx.inc, which draws the characters as
; pixels; in another graphics mode they return as they came.
;
; Where a page and a cell are in the buffer: modes.inc (text_seg, page_start, cell_offset).
;
; Speed: these are the calls DOS prints through, so they are the ROM's hot path, together with
; the scroll at the bottom of the screen. Blocks of cells move and fill 4 bytes at a time
; (move_words, fill_words: REP MOVSD and REP STOSD, 12 + 3n and 7 + 4n clocks on a 486, i486 PRM),
; and the teletype's scroll of a whole page is one block (scroll_page_up). Video memory is slow
; to reach over the bus, so a dword write is also one bus transfer where a word write is two.
;
; Routines: i10_scroll, i10_read_char, i10_write_char, i10_teletype, i10_write_string;
; text_wr, move_words, fill_words, scroll_window, scroll_page_up, tty_control, tty_advance,
; tty_line_feed.

; text_wr: text_seg for the functions that write the text buffer; in a text mode it also sets
; SR02 (map mask) to 03h, the value of every text mode, so the writes land in planes 0 and 1 only
; and never in the font in plane 2. Why: a system BIOS POST seen on a real mainboard drew its
; logo with SR02 = 0Fh in mode 03h and then printed with AH=09h; without this its text would
; overwrite the font, as any program's that leaves SR02 changed in a text mode (project choice).
; Clobbers: AX.
text_wr:
        call text_seg
        jc .done                ; a graphics mode: SR02 as it is
        push ax
        SET_SR 0x02, 0x03
        pop ax                  ; AX = the text buffer, CF = 0
.done:  ret

; move_words: CX words from DS:SI to ES:DI, forward (DF = 0); SI and DI end after them.
; fill_words: CX words = AX at ES:DI (DF = 0); DI ends after them.
; Both write the destination 4 bytes at a time once it is aligned to 4 (src/assembly.md "CPU
; targets": REP MOVSD and REP STOSD beat a word loop above about 16 bytes, i486 PRM). Aligning first also
; keeps a dword from crossing offset FFFFh, which would fault in real mode on a 386 or later
; (i486 PRM, real-address mode exceptions: interrupt 13), so a destination that wraps at the end
; of the segment wraps as REP STOSW would. Clobbers: CX (and the high word of EAX in fill_words).
move_words:
        test cx, cx
        jz .done
        test di, 2
        jz .dwords
        movsw                   ; one word to align the destination
        dec cx
.dwords:
        shr cx, 1               ; CF = an odd word left over
        rep movsd
        adc cx, cx
        rep movsw
.done:  ret

fill_words:
        push ax
        shl eax, 16
        pop ax                  ; EAX = AX in both halves
        test cx, cx
        jz .done
        test di, 2
        jz .dwords
        stosw                   ; one word to align the destination
        dec cx
.dwords:
        shr cx, 1               ; CF = an odd word left over
        rep stosd
        adc cx, cx
        rep stosw
.done:  ret

; ---------------------------------------------------------------------------
; AH=06h/07h (B06-1 to B06-5; Ferraro 11.6), text modes: scroll the window CH, CL (upper left)
; to DH, DL (lower right) of the active page up (06h) or down (07h) by AL lines; the lines that
; come in are blanks (20h) in attribute BH. AL = 0, or AL at least the window's height, blanks
; the whole window. A corner beyond the screen is taken at the screen's edge; cells outside the
; window keep their values. In modes 12h and 13h gfx_scroll moves the pixels of the window's cells.
; ---------------------------------------------------------------------------
i10_scroll:
        mov cx, [bp+CALLER_CX]  ; CH, CL = top, left
        mov dx, [bp+CALLER_DX]  ; DH, DL = bottom, right
        mov al, [BDA_COLUMNS]
        dec al
        cmp dl, al
        jbe .right
        mov dl, al              ; right edge at most the last column
.right: cmp dh, [BDA_LAST_ROW]
        jbe .bottom
        mov dh, [BDA_LAST_ROW]  ; bottom at most the last row
.bottom:
        cmp cl, dl
        ja int10_return         ; an empty window
        cmp ch, dh
        ja int10_return
        mov bl, dh
        sub bl, ch
        inc bl                  ; BL = the window's height
        mov bh, [bp+CALLER_AL]  ; BH = the lines to scroll
        or bh, bh
        jz .all
        cmp bh, bl
        jb .scroll
.all:   mov bh, bl              ; the whole window becomes blank
.scroll:
        call text_wr
        jc gfx_scroll           ; a graphics mode: gfx.inc
        mov es, ax
        mov ah, [bp+CALLER_BH]  ; AH = the blank's attribute
        mov bl, [bp+CALLER_AH]  ; BL = 06h up, 07h down
        mov di, [BDA_PAGE_START]
        call scroll_window
        jmp int10_return

; scroll_window: move the lines of a window by BH lines and blank the lines that come in.
; In: CH, CL = top, left; DH, DL = bottom, right (on the screen, not empty); BH = the lines to
; scroll, 1 to the window's height; BL = 06h up or 07h down; AH = the blanks' attribute;
; DI = the start of the page; ES = the text buffer; DS = 0040h; DF = 0.
; Up: line n + BH goes to line n, from the top down; down: line n - BH goes to line n, from the
; bottom up. Either way, once the lines have moved DI is at the first line to blank, and the
; blank lines follow it in the same direction. Each line is a block of the window's width
; (move_words, fill_words); the lines of a window narrower than the screen are not next to each
; other in the buffer. Clobbers: AX, BX, CX, DX, SI, DI.
SW_ATTR  equ -2                 ; [bp+SW_ATTR]: AH = the blanks' attribute
SW_WIDTH equ -4                 ; [bp+SW_WIDTH]: the window's width in cells
SW_ROW   equ -6                 ; [bp+SW_ROW]: the bytes in a screen row

scroll_window:
        push bp
        mov bp, sp
        push ax                 ; SW_ATTR
        mov al, dl
        sub al, cl
        inc al
        movzx ax, al
        push ax                 ; SW_WIDTH
        movzx ax, byte [BDA_COLUMNS]
        add ax, ax
        push ax                 ; SW_ROW
        mov ax, di
        push dx
        mov dx, cx
        call cell_offset        ; DI = the window's top left cell
        pop dx
        mov al, dh
        sub al, ch
        inc al
        sub al, bh
        movzx cx, al            ; CX = the lines that move
        movzx dx, bh            ; DX = the lines that come in blank
        mov ax, dx
        imul ax, [bp+SW_ROW]    ; AX = the distance from a line to its source, in bytes
        cmp bl, 0x07
        mov bx, [bp+SW_ROW]     ; BX = the step from line to line, one row down
        je .down
        mov si, di              ; up: the source is BH lines below
        add si, ax
        jmp .move
.down:  push ax                 ; down: start at the bottom line, step up
        mov ax, cx
        add ax, dx
        dec ax                  ; AX = the window's height - 1
        imul ax, bx
        add di, ax              ; DI = the bottom line
        pop ax
        mov si, di              ; the source is BH lines above
        sub si, ax
        neg bx
.move:  test cx, cx
        jz .blank
        push ds
        push es
        pop ds                  ; DS:SI = the source, in the buffer too
.line:  push cx
        push si
        push di
        mov cx, [bp+SW_WIDTH]
        call move_words
        pop di
        pop si
        pop cx
        add si, bx
        add di, bx
        dec cx
        jnz .line
        pop ds
.blank: mov ax, [bp+SW_ATTR]
        mov al, ' '
.bline: push di
        mov cx, [bp+SW_WIDTH]
        call fill_words
        pop di
        add di, bx
        dec dx
        jnz .bline
        mov sp, bp
        pop bp
        ret

; scroll_page_up: the page at DI up one line, as the teletype scrolls (B0E-10, B0E-11): the
; bottom line becomes blanks in the attribute its first cell had. In: ES = the text buffer, or
; A000h in modes 12h and 13h, where the new line is colour 0 (gfx_scroll_window). Kept: everything.
; In a text mode the lines of a whole page follow each other in the buffer, so lines 1 to the
; last move up as one block and the bottom line is one fill: the teletype scrolls at every line
; feed on the last row, the most frequent scroll there is (speed: the header of this file).
scroll_page_up:
        pusha
        call text_seg
        jc .graphics
        mov ax, di
        mov dh, [BDA_LAST_ROW]
        xor dl, dl
        push di
        call cell_offset        ; DI = the bottom line's first cell
        mov bx, di              ; BX = the bottom line
        pop di
        mov ah, [es:bx+1]       ; AH = its attribute
        movzx dx, byte [BDA_COLUMNS]    ; DX = the cells of a line
        mov si, di
        add si, dx
        add si, dx              ; SI = line 1, the first that moves
        mov cx, bx
        sub cx, di
        shr cx, 1               ; CX = the cells of lines 1 to the last
        push ds
        push es
        pop ds
        call move_words         ; DI = the bottom line
        pop ds
        mov al, ' '
        mov cx, dx
        call fill_words
        popa
        ret
.graphics:
        xor cx, cx              ; the whole screen ...
        mov dh, [BDA_LAST_ROW]
        mov dl, [BDA_COLUMNS]
        dec dl
        mov bx, 0x0106          ; ... one line up
        xor ah, ah              ; the new line in colour 0, the background (project choice)
        call gfx_scroll_window
        popa
        ret

; ---------------------------------------------------------------------------
; AH=08h (B08-1, B08-7; Ferraro 11.7.1), text modes: AL = the character, AH = the attribute of
; the cell at the cursor of page BH. Modes 12h, 13h: gfx_read_char.
; ---------------------------------------------------------------------------
i10_read_char:
        call text_seg
        jc gfx_read_char
        mov es, ax
        call caller_page
        call page_start
        call cursor_of_page
        call cell_offset
        mov ax, [es:di]
        mov [bp+CALLER_AX], ax
        jmp int10_return

; ---------------------------------------------------------------------------
; AH=09h, 0Ah (B09-1 to B09-4, B0A-1; Ferraro 11.7.2, 11.7.3), text modes: the character AL, CX
; times, from the cursor of page BH on, the cells following each other in memory (past the end
; of a row into the next); 09h with the attribute BL, 0Ah keeps each cell's attribute. Control
; codes are written as characters, and the cursor stays. Modes 12h, 13h: gfx_write_char.
; ---------------------------------------------------------------------------
i10_write_char:
        call text_wr
        jc gfx_write_char
        mov es, ax
        call caller_page
        call page_start
        call cursor_of_page
        call cell_offset
        mov cx, [bp+CALLER_CX]
        test cx, cx
        jz .done
        mov al, [bp+CALLER_AL]  ; AL = the character
        mov ah, [bp+CALLER_BL]  ; AH = the attribute (09h)
        cmp byte [bp+CALLER_AH], 0x0A
        je .char
        call fill_words
        jmp int10_return
.char:  mov [es:di], al         ; 0Ah: the character byte only
        add di, 2
        dec cx
        jnz .char
.done:  jmp int10_return

; ---------------------------------------------------------------------------
; AH=0Eh (B0E-1 to B0E-13; Ferraro 11.9.3), text modes: AL at the cursor of the active page
; (B0E-2), the character byte only (B0E-3); CR, LF, BS, BEL as a terminal does (tty_control);
; after the last column the next row; below the last row the page scrolls up one line; then the
; cursor as AH=02h sets it (B0E-12). Modes 12h, 13h: gfx_teletype.
; ---------------------------------------------------------------------------
i10_teletype:
        call text_wr
        jc gfx_teletype
        mov es, ax
        movzx bx, byte [BDA_ACTIVE_PAGE]
        and bx, 7
        call cursor_of_page     ; DX = the cursor
        mov di, [BDA_PAGE_START]
        mov al, [bp+CALLER_AL]
        call tty_control
        jnc .cursor
        push di
        mov ax, di
        call cell_offset
        mov al, [bp+CALLER_AL]
        mov [es:di], al
        pop di
        call tty_advance
.cursor:
        call set_cursor
        jmp int10_return

; ---------------------------------------------------------------------------
; AH=13h (B13-1 to B13-7; Ferraro 11.14.1), text modes: CX characters of the string at ES:BP from
; row DH, column DL of page BH. AL bit 1 = 0: each written with the attribute BL; bit 1 = 1: each
; followed in the string by its attribute. CR, LF, BS and BEL act as in AH=0Eh and are not
; written (and have no attribute byte after them). Wrap as in AH=0Eh; below the last row page BH
; scrolls up (a project choice: IBM scrolls the active page, B13-8). AL bit 0 = 1: the cursor of
; page BH is left after the last character, else it is unchanged. Modes 12h, 13h:
; gfx_write_string.
; ---------------------------------------------------------------------------
STRING_PAGE_START equ -2        ; [bp+STRING_PAGE_START]: the start of page BH

i10_write_string:
        call text_wr
        jc gfx_write_string
        mov es, ax
        mov fs, [bp+CALLER_ES]  ; FS:SI = the string, the caller's ES:BP
        mov si, [bp+CALLER_BP]
        call caller_page
        call page_start
        push ax                 ; [bp+STRING_PAGE_START]
        mov dx, [bp+CALLER_DX]  ; DH, DL = row, column
        mov cx, [bp+CALLER_CX]
        test cx, cx
        jz .end
.next:  mov al, [fs:si]
        inc si
        mov di, [bp+STRING_PAGE_START]
        call tty_control
        jnc .loop
        mov ah, [bp+CALLER_BL]  ; the attribute BL ...
        test byte [bp+CALLER_AL], 0x02
        jz .put
        mov ah, [fs:si]         ; ... or the string's attribute byte
        inc si
.put:   push ax
        mov ax, di
        call cell_offset
        pop ax
        mov [es:di], ax
        mov di, [bp+STRING_PAGE_START]
        call tty_advance
.loop:  dec cx
        jnz .next
.end:   test byte [bp+CALLER_AL], 0x01
        jz .done
        call set_cursor         ; the cursor of page BX = DX
.done:  jmp int10_return        ; which drops [bp+STRING_PAGE_START]

; ---------------------------------------------------------------------------
; The teletype rules both AH=0Eh and AH=13h follow. In: DX = the cursor (DH row, DL column),
; DI = the start of its page, ES = the text buffer, DS = 0040h.
; tty_control:   AL = CR column 0 (B0E-6), LF one row down (B0E-7), BS one column left but not
;                past column 0 (B0E-8), BEL the speaker (B0E-9). CF = 1 if AL is none of them
;                (then nothing is done). Kept: everything but DX.
; tty_advance:   one column on; after the last column, column 0 of the next row (B0E-5).
; tty_line_feed: one row down; below the last row the cursor stays on it and the page scrolls
;                up one line (B0E-10). Both kept: everything but DX.
; ---------------------------------------------------------------------------
tty_control:
        cmp al, 0x0D
        jbe .control            ; every code above CR is a character: the common case falls
        stc                     ; through (a taken jump costs 3 clocks, i486 PRM)
        ret
.control:
        je .cr
        cmp al, 0x0A
        je .lf
        cmp al, 0x08
        je .bs
        cmp al, 0x07
        je .bel
        stc                     ; 00h-06h, 09h, 0Bh, 0Ch: characters too
        ret
.cr:    xor dl, dl
        jmp .done
.lf:    call tty_line_feed
        jmp .done
.bs:    or dl, dl
        jz .done
        dec dl
        jmp .done
.bel:   pusha
        call beep
        popa
.done:  clc
        ret

tty_advance:
        inc dl
        cmp dl, [BDA_COLUMNS]
        jb .done
        xor dl, dl
        jmp tty_line_feed
.done:  ret

tty_line_feed:
        inc dh
        cmp dh, [BDA_LAST_ROW]
        jbe .done
        mov dh, [BDA_LAST_ROW]
        call scroll_page_up
.done:  ret
