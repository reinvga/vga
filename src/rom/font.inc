; font.inc - loading the ROM font into video memory for a text mode.
;
; Background: in a VGA text mode the character generator reads the glyphs from plane 2 of video
; memory, not from ROM: the BIOS copies them there at every mode set. Each glyph has a 32-byte
; slot (one byte per scan line, up to 32 lines), 256 slots make a block (Ferraro 6.4.4 "Fonts in
; Display Memory", 6.7.2, 6.7.11 "Loading Character Sets Into Display Memory"). In the 9-dot
; modes a few glyphs (the ones drawn better nine columns wide) are replaced by wider forms from
; the alternate tables (TAB-10; Ferraro 6.2.8, 6.2.10; which glyphs: src/rom/gilfonts.py).
; The fonts themselves are at the end of the image (s3trio64.asm).

; font_load: the ROM font of the entry's character height into block 0 of plane 2 (B00-14):
; 8x16 or 8x14; in a 9-dot mode (the entry's SR01 bit 0 = 0, MODE-12) the 9x16 or 9x14
; alternates over their glyphs. The caller writes SR02-04 and GR00-08 of the mode again after.
; In: ES:SI = the entry; DF = 0. Clobbers: AX, BX, CX, DX, DI.
font_load:
        SET_SR 0x02, 0x04       ; write plane 2 only
        SET_SR 0x04, 0x07       ; no odd/even, no chain 4, extended memory
        push si
        mov si, font_load_gr
        call gr_table
        pop si
        movzx cx, byte [es:si+PT_CHAR_HEIGHT]   ; CX = 16 or 14
        mov dl, [es:si+PT_SEQ]  ; DL bit 0 = SR01 bit 0: 1 = 8-dot characters
        push ds
        push es
        push si
        mov ax, cs
        mov ds, ax              ; DS:SI = the font in the ROM
        mov ax, 0xA000
        mov es, ax              ; ES:DI = plane 2 at A0000h
        mov si, font8x16
        cmp cl, 16
        je .copy
        mov si, font8x14
.copy:  xor di, di
        mov bx, 256             ; BX = glyphs left
.glyph: push cx
        push di
        rep movsb               ; one glyph: CX bytes
        pop di
        pop cx
        add di, 32              ; the next 32-byte slot
        dec bx
        jnz .glyph
        test dl, 0x01           ; 8-dot characters: no alternates
        jnz .done
        mov si, alt9x16
        cmp cl, 16
        je .alt
        mov si, alt9x14
.alt:   movzx di, byte [si]     ; a code byte, 00h ends the table
        or di, di
        jz .done
        shl di, 5               ; DI = its slot
        inc si
        push cx
        rep movsb               ; the wide glyph over the narrow one
        pop cx
        jmp .alt
.done:  pop si
        pop es
        pop ds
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
