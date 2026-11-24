; palette/dac.inc - INT 10h AH=10h, AL=10h-1Bh: the subfunctions that set and read the DAC, the
; 256 colour registers of 6-bit red, green and blue (AL=13h and 1Ah, the colour paging, are in
; palette/attr.inc: they are attribute controller registers). The dispatch by AL and the project
; choices of AH=10h are in palette/attr.inc.
;
; The DAC is reached through a write index (3C8h), a read index (3C7h) and the data port (3C9h),
; red, green, blue of each entry in turn, the index stepping by itself (Ferraro 10.7). Reading:
; Ferraro 11.11; RBIL INT 10/AX=1010h-101Bh. The rules are B10-n and B10xx-n of bios-rules.md.
;
; Routines: dac_set_one, dac_set_block, dac_get_one, dac_get_block, dac_set_mask, dac_get_mask,
; dac_grey_block. dac_table, dac_rgb and dac_grey are in palette/modepal.inc.

; AL=10h (B1010-1, B10-9; Ferraro 11.11.1): DAC entry BL = red DH, green CH, blue CL; grey with
; grey summing on (dac_rgb).
dac_set_one:
        mov dx, DAC_WRITE_INDEX
        mov al, [bp+CALLER_BL]
        out dx, al
        mov dx, DAC_DATA
        mov al, [bp+CALLER_DH]
        mov ah, [bp+CALLER_CH]
        mov ch, [bp+CALLER_CL]
        call dac_rgb
        jmp int10_return

; AL=12h (B1012-1, B1012-2, B10-9; Ferraro 11.11.2): CX entries from BL = the red, green, blue
; triples at ES:DX; grey with grey summing on. The DAC's write index steps by itself after each
; triple (Ferraro 10.7.1). dac_table (palette/modepal.inc) sends them, as one REP OUTSB when it can.
dac_set_block:
        mov cx, [bp+CALLER_CX]  ; CX = the count
        test cx, cx
        jz int10_return         ; project choice (above)
        mov dx, DAC_WRITE_INDEX
        mov al, [bp+CALLER_BL]
        out dx, al
        mov dx, DAC_DATA
        mov fs, [bp+CALLER_ES]
        mov si, [bp+CALLER_DX]
        call dac_table
        jmp int10_return

; AL=15h (B1015-1; Ferraro 11.11.4): DH = red, CH = green, CL = blue of DAC entry BL, 6 bits.
dac_get_one:
        mov dx, DAC_READ_INDEX
        mov al, [bp+CALLER_BL]
        out dx, al
        mov dx, DAC_DATA
        in al, dx
        and al, 0x3F
        mov [bp+CALLER_DH], al
        in al, dx
        and al, 0x3F
        mov [bp+CALLER_CH], al
        in al, dx
        and al, 0x3F
        mov [bp+CALLER_CL], al
        jmp int10_return

; AL=17h (B1017-1, B1017-2; Ferraro 11.11.5): ES:DX -> 3 x CX bytes = red, green, blue of CX
; entries from BL. The DAC's read index steps by itself after each triple (Ferraro 10.7.2).
dac_get_block:
        mov bx, [bp+CALLER_CX]  ; BX = the count
        or bx, bx
        jz int10_return         ; project choice (above)
        mov dx, DAC_READ_INDEX
        mov al, [bp+CALLER_BL]
        out dx, al
        mov dx, DAC_DATA
        mov es, [bp+CALLER_ES]
        mov di, [bp+CALLER_DX]
.next:  in al, dx
        and al, 0x3F
        stosb
        in al, dx
        and al, 0x3F
        stosb
        in al, dx
        and al, 0x3F
        stosb
        dec bx
        jnz .next
        jmp int10_return

; AL=18h (B1018-1): the PEL mask (3C6h) = BL.
dac_set_mask:
        mov dx, DAC_MASK
        mov al, [bp+CALLER_BL]
        out dx, al
        jmp int10_return

; AL=19h (B1019-1): BL = the PEL mask; BH as given.
dac_get_mask:
        mov dx, DAC_MASK
        in al, dx
        mov [bp+CALLER_BL], al
        jmp int10_return

; AL=1Bh (B101Bh-1, B101B-2, B10-11; Ferraro 11.11.7): CX entries from BL become grey, whether
; grey summing is on or not: each entry is read, summed (dac_grey) and written back.
dac_grey_block:
        mov si, [bp+CALLER_CX]  ; SI = the count
        or si, si
        jz int10_return         ; project choice (above)
        mov bl, [bp+CALLER_BL]  ; BL = the entry
.next:  mov dx, DAC_READ_INDEX
        mov al, bl
        out dx, al
        mov dx, DAC_DATA
        in al, dx
        and al, 0x3F
        mov bh, al              ; BH = red
        in al, dx
        and al, 0x3F
        mov ah, al              ; AH = green
        in al, dx
        and al, 0x3F
        mov ch, al              ; CH = blue
        mov al, bh
        call dac_grey
        mov bh, al
        mov dx, DAC_WRITE_INDEX
        mov al, bl
        out dx, al
        mov dx, DAC_DATA
        mov al, bh
        out dx, al
        out dx, al
        out dx, al
        inc bl
        dec si
        jnz .next
        jmp int10_return
