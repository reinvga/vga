; font.inc - fonts: the ROM font a text mode set loads into video memory, and INT 10h AH=11h
; (load a text font, select the character blocks, set the graphics font, report the fonts).
;
; Background: in a VGA text mode the character generator reads the glyphs from plane 2 of video
; memory, not from ROM: the BIOS copies them there at every mode set. Each glyph has a 32-byte
; slot (one byte per scan line, up to 32 lines), 256 slots make a block (Ferraro 6.4.4 "Fonts in
; Display Memory", 6.7.2, 6.7.11 "Loading Character Sets Into Display Memory"). In the 9-dot
; modes a few glyphs (the ones drawn better nine columns wide) are replaced by wider forms from
; the alternate tables (TAB-10; Ferraro 6.2.8, 6.2.10; which glyphs: src/rom/gilfonts.py).
; The fonts themselves are at the end of the image (s3trio64.asm).
;
; AH=11h lets a program put glyphs of its own into plane 2 (a system BIOS POST seen on a real
; mainboard draws its logo in text mode this way, as characters whose glyphs it loads), load
; another ROM font with the rows and the CRTC recalculated for its height (43- and 50-line text,
; MODE-16), choose the blocks of plane 2 the characters come from (SR03), point the graphics
; modes at another font (INT 43h, INT 1Fh), and find the ROM fonts (AX=1130h). Reading: Ferraro
; 11.12 (one section per AL); RBIL INT 10/AH=11h; the rules B1100-n to B1130-n, B11-1.
;
; Routines: font_load, font_overrides; i10_font, font_text, font_recalc, font_block, font_graphics,
; font_info; plane2_open, plane2_close, font_copy, set_vector.

; font_load: the ROM font of the entry's character height into block 0 of plane 2 (B00-14):
; 8x16, 8x14 or 8x8; in a 9-dot mode (the entry's SR01 bit 0 = 0, MODE-12) the 9x16 or 9x14
; alternates over their glyphs. The caller writes SR02-04 and GR00-08 of the mode again after.
; In: ES:SI = the entry; DF = 0. Clobbers: AX, BX, CX, DX, DI, FS.
font_load:
        call plane2_open
        push si
        mov bh, [es:si+PT_CHAR_HEIGHT]  ; BH = 16, 14 or 8, the bytes of a glyph
        mov dl, [es:si+PT_SEQ]  ; DL bit 0 = SR01 bit 0: 1 = 8-dot characters
        push dx
        push cs
        pop fs                  ; FS:SI = the font in the ROM
        mov si, font8x16
        cmp bh, 16
        je .copy
        mov si, font8x14
        cmp bh, 14
        je .copy
        mov si, font8x8         ; 200 lines: always 8-dot (SR01 bit 0 = 1), no alternates
.copy:  xor bl, bl              ; block 0 ...
        xor dx, dx              ; ... from code 00h ...
        mov cx, 256             ; ... all 256 glyphs
        call font_copy
        pop dx
        test dl, 0x01           ; 8-dot characters: no alternates
        jnz .done
        mov si, alt9x16
        cmp bh, 16
        je .alt
        mov si, alt9x14
.alt:   movzx dx, byte [cs:si]  ; a code byte, 00h ends the table
        or dx, dx
        jz .done
        inc si
        mov cx, 1
        call font_copy          ; the wide glyph over the narrow one; SI to the next code byte
        jmp .alt
.done:  pop si
        ret

; font_overrides: the character set overrides a program may install in the save pointer table,
; after the mode's own font and BIOS data, each only in the modes its list holds (B00-15, B00-16,
; TAB-25). A text mode: the alphanumeric override (TAB-18, TAB-19) is loaded as AX=1110h loads a
; font, its glyphs into its block and the rows, BIOS data and CRTC recalculated for its height
; (font_recalc); a row count other than FFh then gives 0040:0084h = rows - 1. Then the second
; alphanumeric override (TAB-23): its 256 glyphs into its block, which SR03 selects for the
; characters with attribute bit 3 set, block 0 staying for the others (B1103-1), so 512
; characters show. A graphics mode: the graphics override (TAB-20) sets INT 43h, 0040:0085h and
; 0040:0084h = rows - 1.
; Project choices for the open questions 13-15 of the AH=00h rules, each the reading that adds
; no condition the tables do not state: an override is loaded whatever its height and the scan
; line choice; the graphics override applies in 04h-06h too; a height of 0 loads nothing, as
; AX=1110h with BH = 0 (font_text).
; In: ES:SI = the entry, DS = 0040h; DF = 0. Kept: ES, SI. Clobbers: AX, BX, CX, DX, DI, FS.
font_overrides:
        push es
        push si
        call current_mode_row
        test byte [cs:di+TM_FLAGS], TM_GRAPHICS
        jnz .graphics
        mov bx, SPT_ALPHA
        mov cx, AO_MODES
        call override_get       ; ES:DI = the override (modeset.inc)
        jc .second
        cmp byte [es:di+AO_HEIGHT], 0
        je .second
        call plane2_open
        mov bh, [es:di+AO_HEIGHT]
        mov bl, [es:di+AO_BLOCK]
        mov cx, [es:di+AO_COUNT]
        mov dx, [es:di+AO_FIRST]
        mov al, [es:di+AO_ROWS]
        push ax
        lfs si, [es:di+AO_FONT]
        call font_copy
        call mode_entry         ; ES:SI = the parameter table entry again
        call plane2_close
        call font_recalc        ; with BH = the height
        pop ax
        cmp al, 0xFF
        je .second
        dec al
        mov [BDA_LAST_ROW], al
.second:
        mov bx, SP2_ALPHA2
        mov cx, A2_MODES
        call override2_get
        jc .done
        cmp byte [es:di+A2_HEIGHT], 0
        je .done
        call plane2_open
        mov bh, [es:di+A2_HEIGHT]
        mov bl, [es:di+A2_BLOCK]
        and bl, 0x07
        mov cx, 256
        xor dx, dx
        lfs si, [es:di+A2_FONT]
        call font_copy
        mov ah, bl              ; SR03 bits 3-2 = the block's bits 1-0, bit 5 = its bit 2
        and ah, 0x03
        shl ah, 2
        test bl, 0x04
        jz .sr03
        or ah, 0x20
.sr03:  mov al, 0x03
        call sr_set
        call mode_entry
        call plane2_close
        jmp .done
.graphics:
        mov bx, SPT_GRAPHICS
        mov cx, GO_MODES
        call override_get
        jc .done
        mov ax, [es:di+GO_HEIGHT]
        mov [BDA_CHAR_HEIGHT], ax
        mov al, [es:di+GO_ROWS]
        dec al
        mov [BDA_LAST_ROW], al
        mov ax, [es:di+GO_FONT]
        mov dx, [es:di+GO_FONT+2]
        mov di, VEC_INT43
        call set_vector
.done:  pop si
        pop es
        ret

; plane2_open: plane 2 for the CPU at A000h, byte for byte: SR02 = 04h write plane 2 only, SR04 =
; 07h no odd/even, no chain 4, extended memory, and the graphics controller of font_load_gr.
; Clobbers: AX, DX.
plane2_open:
        SET_SR 0x02, 0x04
        SET_SR 0x04, 0x07
        push si
        mov si, font_load_gr
        call gr_table
        pop si
        ret

; The graphics controller for writing plane 2 byte for byte (Ferraro 10.5): GR04 = 02h read
; plane 2, GR05 = 00h write mode 0, GR06 = 04h A0000h with no odd/even, GR01 = 00h no
; set/reset, GR03 = 00h no rotate and replace, GR08 = FFh every bit from the CPU. A program may
; have left any of them changed; a stale bit mask would keep most of each glyph byte from the
; latches.
font_load_gr:
        db 0x04, 0x02
        db 0x05, 0x00
        db 0x06, 0x04
        db 0x01, 0x00
        db 0x03, 0x00
        db 0x08, 0xFF
        db 0xFF

; plane2_close: the text mode's own access again (B1100-5): SR02, SR04 and GR00-08 from the
; entry. SR03 is left as it is, so the blocks a program chose with AX=1103h stay chosen.
; In: ES:SI = the entry. Clobbers: AX, CX, DX, DI.
plane2_close:
        mov al, 0x02
        mov ah, [es:si+PT_SEQ+1]
        call sr_set
        mov al, 0x04
        mov ah, [es:si+PT_SEQ+3]
        call sr_set
        mov dx, GC_INDEX
        mov cx, 0x0900
        lea di, [si+PT_GC]
        call load_regs
        ret

; font_copy: CX glyphs of BH bytes each, from FS:SI on, into block BL (0-7) of plane 2, the first
; at code DX: glyph k into the 32-byte slot of code DX + k (B1100-2). Blocks 0-3 start at 0, 16,
; 32 and 48 KB, blocks 4-7 8 KB above them, where SR03 finds character map n (B1100-3).
; Glyphs whose height is a multiple of 4 (8 and 16, the usual ones) from a source aligned to 4
; (the ROM fonts are, s3trio64.asm) are copied as dwords, a quarter of the moves and of the bus
; transfers into video memory (REP MOVSD, i486 PRM); with SR04 = 07h (plane2_open) a dword goes
; to four consecutive bytes of plane 2 as bytes would. Any other source goes byte by byte: an
; unaligned dword could cross offset FFFFh, which faults in real mode on a 386 or later (i486
; PRM, interrupt 13), where bytes wrap.
; In: plane 2 open (plane2_open); DF = 0. Out: SI after the last glyph.
; Kept: BX, DX. Clobbers: AX, CX, DI.
font_copy:
        push es
        push ds
        push word 0xA000
        pop es
        push fs
        pop ds                  ; DS:SI = the glyphs
        movzx di, bl
        and di, 3
        shl di, 14              ; blocks 0-3 ...
        test bl, 4
        jz .slot
        add di, 0x2000          ; ... and 4-7
.slot:  mov ax, dx
        shl ax, 5
        add di, ax              ; DI = the slot of code DX
        test cx, cx
        jz .done
        test bh, 3
        jnz .glyph
        test si, 3
        jz .dwords
.glyph: push cx                 ; any height: byte by byte
        push di
        movzx cx, bh
        rep movsb
        pop di
        pop cx
        add di, 32
        dec cx
        jnz .glyph
        jmp .done
.dwords:
        movzx ax, bh
        shr ax, 2               ; AX = the dwords of a glyph
.dglyph:
        push cx
        push di
        mov cx, ax
        rep movsd
        pop di
        pop cx
        add di, 32
        dec cx
        jnz .dglyph
.done:  pop ds
        pop es
        ret

; set_vector: the interrupt vector at 0000:DI = DX:AX, written with interrupts off so that no
; interrupt sees half of it. Kept: everything.
set_vector:
        push ds
        push word 0
        pop ds
        pushf
        cli
        mov [di], ax
        mov [di+2], dx
        popf
        pop ds
        ret

; ---------------------------------------------------------------------------
; AH=11h (B11-1; Ferraro 11.12): AL selects the function. The high nibble is the group: 00h load
; a text font, 10h load a text font and recalculate the rows, 20h set the graphics font, 30h get
; font information; the low nibble the font: 0 the caller's, 1 ROM 8x14, 2 ROM 8x8, 4 ROM 8x16 in
; the text groups (3 in group 00h: select the blocks), 0 INT 1Fh, 1 the caller's, 2 ROM 8x14, 3
; ROM 8x8, 4 ROM 8x16 in group 20h. Any other AL changes nothing (B11-1).
; ---------------------------------------------------------------------------
i10_font:
        mov al, [bp+CALLER_AL]
        cmp al, 0x03
        je font_block
        cmp al, 0x30
        je font_info
        mov ah, al
        and ah, 0xF0            ; AH = the group
        and al, 0x0F            ; AL = the font
        cmp al, 0x04
        ja int10_return
        cmp ah, 0x20
        je font_graphics
        cmp al, 0x03
        je int10_return         ; 13h: no function
        cmp ah, 0x10
        jbe font_text
        jmp int10_return

; ---------------------------------------------------------------------------
; AX=1100h-1102h, 1104h (B1100-1 to B1100-6) and 1110h-1112h, 1114h (B1110-1 to B1110-9), text
; modes only (B1100-5): glyphs into block BL of plane 2, the caller's (AL = 00h, 10h: CX glyphs
; of BH bytes at ES:BP, the first at code DX) or all 256 of a ROM font; the text in planes 0 and
; 1 stays. The 8x14 font is the plain table, without the 9x14 alternates (B1100-7 leaves it open;
; project choice). Then the mode's own plane access again (plane2_close), and in group 10h the
; rows and the CRTC for the new height (font_recalc). AX=1110h with BH = 0 changes nothing: there
; are no rows of height 0 (project choice). The index registers come back as found (CONV-9).
; In: AH = the group (00h, 10h), AL = the font (0, 1, 2, 4).
; ---------------------------------------------------------------------------
font_text:
        cmp ax, 0x1000
        jne .text
        cmp byte [bp+CALLER_BH], 0
        je int10_return
.text:  push ax                 ; [bp-2]: AL = the font, [bp-1] = AH, the group
        call text_seg
        jc .end
        mov dx, SEQ_INDEX       ; the index registers as found (CONV-9)
        in al, dx
        push ax
        mov dx, GC_INDEX
        in al, dx
        push ax
        call crtc_port
        in al, dx
        push ax
        call plane2_open
        mov bl, [bp+CALLER_BL]  ; BL = the block
        mov al, [bp-2]
        or al, al
        jnz .rom
        mov fs, [bp+CALLER_ES]  ; the caller's glyphs
        mov si, [bp+CALLER_BP]
        mov cx, [bp+CALLER_CX]
        mov dx, [bp+CALLER_DX]
        mov bh, [bp+CALLER_BH]
        jmp .load
.rom:   push cs                 ; a ROM font, all 256 glyphs (B1100-4)
        pop fs
        mov cx, 256
        xor dx, dx
        mov si, font8x14
        mov bh, 14
        cmp al, 0x01
        je .load
        mov si, font8x8
        mov bh, 8
        cmp al, 0x02
        je .load
        mov si, font8x16
        mov bh, 16
.load:  call font_copy
        call mode_entry         ; ES:SI = the parameter table entry of the mode
        call plane2_close
        cmp byte [bp-1], 0x10
        jne .index
        call font_recalc        ; with BH = the height
.index: pop ax                  ; the index registers as found
        call crtc_port
        out dx, al
        pop ax
        mov dx, GC_INDEX
        out dx, al
        pop ax
        mov dx, SEQ_INDEX
        out dx, al
.end:   pop ax
        jmp int10_return

; font_recalc: the text geometry for characters BH (1-32) lines high, at the scan lines the mode
; was set with, the entry's rows x character height (400, 350 or 200):
;   0040:0085h = H (B1110-3); rows = scan lines / H, 0040:0084h = rows - 1 (B1110-4);
;   0040:004Ch = rows x columns x 2 (B1110-8); CR09 bits 4-0 = H - 1 (B1110-5);
;   vertical display end = rows x H - 1, or rows x H x 2 - 1 in a double-scanned 200-line mode
;   (the entry's CR09 bit 7), in CR12 and CR07 bits 1 (bit 8) and 6 (bit 9) (B1110-6);
;   the cursor at the bottom of the cell, CR0A bits 4-0 = H - 2, CR0B bits 4-0 = H - 1 (B1110-7).
; CR07 is write-protected while CR11 bit 7 = 1 (Ferraro 10.4.18); CR11 comes back as found.
; In: BH = H, ES:SI = the entry, DS = 0040h. Clobbers: AX, BX, CX, DX, DI.
font_recalc:
        movzx di, bh            ; DI = H
        mov [BDA_CHAR_HEIGHT], di
        mov al, [es:si+PT_LAST_ROW]
        inc al
        mul byte [es:si+PT_CHAR_HEIGHT] ; AX = the mode's scan lines
        xor dx, dx
        div di                  ; AX = rows
        mov cx, ax
        dec al
        mov [BDA_LAST_ROW], al
        mov ax, cx
        mul word [BDA_COLUMNS]
        add ax, ax
        mov [BDA_PAGE_SIZE], ax
        mov ax, cx
        mul di                  ; AX = rows x H
        test byte [es:si+PT_CRTC+0x09], 0x80
        jz .end_line
        add ax, ax              ; double scan: each line shown twice
.end_line:
        dec ax
        mov cx, ax              ; CX = the vertical display end
        mov al, 0x12
        mov ah, cl
        call cr_set
        mov al, 0x11
        call cr_get
        push ax                 ; CR11 as found
        MOD_CR 0x11, 0x80, 0x00
        xor bl, bl
        test ch, 0x01
        jz .bit9
        or bl, 0x02             ; bit 8 into CR07 bit 1
.bit9:  test ch, 0x02
        jz .cr07
        or bl, 0x40             ; bit 9 into CR07 bit 6
.cr07:  MOD_CR 0x07, 0x42, bl
        pop ax
        mov al, 0x11
        call cr_set
        mov bx, di
        dec bl                  ; BL = H - 1
        MOD_CR 0x09, 0x1F, bl
        MOD_CR 0x0B, 0x1F, bl
        dec bl
        and bl, 0x1F            ; BL = H - 2
        MOD_CR 0x0A, 0x1F, bl
        ret

; ---------------------------------------------------------------------------
; AX=1103h (B1103-1): SR03 (character map select) = BL; the sequencer index comes back as found
; (CONV-9).
; ---------------------------------------------------------------------------
font_block:
        mov dx, SEQ_INDEX
        in al, dx
        push ax
        mov al, 0x03
        mov ah, [bp+CALLER_BL]
        call sr_set
        pop ax
        out dx, al
        jmp int10_return

; ---------------------------------------------------------------------------
; AX=1120h-1124h (B1120-1, B1120-2, B1121-1 to B1121-4): only pointers and BIOS data change.
; 1120h: INT 1Fh = ES:BP (the 8x8 glyphs of codes 80h-FFh). 1121h-1124h: INT 43h = the caller's
; font ES:BP of CX lines, or the ROM 8x14, 8x8, 8x16 font; 0040:0085h = its height; 0040:0084h =
; rows - 1, the rows BL = 01h 14, 02h 25, 03h 43, 00h DL. Another BL leaves 0040:0084h as it is
; (project choice: no public source names more).
; In: AL = the font (0-4).
; ---------------------------------------------------------------------------
font_graphics:
        or al, al
        jnz .font
        mov ax, [bp+CALLER_BP]
        mov dx, [bp+CALLER_ES]
        mov di, VEC_INT1F
        call set_vector
        jmp int10_return
.font:  mov bx, [bp+CALLER_BP]  ; 1121h: the caller's font
        mov dx, [bp+CALLER_ES]
        mov cx, [bp+CALLER_CX]
        cmp al, 0x01
        je .set
        mov dx, ROMSEG          ; the ROM fonts, as POST points at them (TAB-28)
        mov bx, font8x14
        mov cx, 14
        cmp al, 0x02
        je .set
        mov bx, font8x8
        mov cx, 8
        cmp al, 0x03
        je .set
        mov bx, font8x16
        mov cx, 16
.set:   mov ax, bx
        mov di, VEC_INT43
        call set_vector
        mov [BDA_CHAR_HEIGHT], cx
        mov al, [bp+CALLER_DX]  ; DL: the rows when BL = 00h
        mov ah, [bp+CALLER_BL]
        or ah, ah
        jz .rows
        mov al, 14
        cmp ah, 0x01
        je .rows
        mov al, 25
        cmp ah, 0x02
        je .rows
        mov al, 43
        cmp ah, 0x03
        jne int10_return
.rows:  dec al
        mov [BDA_LAST_ROW], al
        jmp int10_return

; ---------------------------------------------------------------------------
; AX=1130h (B1130-1 to B1130-5): ES:BP = the font BH names: 00h the INT 1Fh vector, 01h the INT 43h
; vector (their contents now), 02h ROM 8x14, 03h ROM 8x8, 04h its codes 80h-FFh, 05h the 9x14
; alternates, 06h ROM 8x16, 07h the 9x16 alternates; CX = 0040:0085h, the height on the screen
; now; DL = 0040:0084h, rows - 1. BH above 07h changes nothing (project choice, as B11-1).
; ---------------------------------------------------------------------------
font_info:
        movzx bx, byte [bp+CALLER_BH]
        cmp bx, 0x07
        ja int10_return
        cmp bl, 0x01
        ja .rom
        mov di, VEC_INT1F
        jb .vector
        mov di, VEC_INT43
.vector:
        push ds
        push word 0
        pop ds
        mov ax, [di]
        mov dx, [di+2]
        pop ds
        jmp .out
.rom:   add bx, bx
        mov ax, [cs:font_ptrs+bx-4]
        mov dx, ROMSEG
.out:   mov [bp+CALLER_BP], ax
        mov [bp+CALLER_ES], dx
        mov ax, [BDA_CHAR_HEIGHT]
        mov [bp+CALLER_CX], ax
        mov al, [BDA_LAST_ROW]
        mov [bp+CALLER_DX], al
        jmp int10_return

; The ROM fonts of AX=1130h BH=02h-07h.
font_ptrs:
        dw font8x14, font8x8, font8x8 + 128*8, alt9x14, font8x16, alt9x16
