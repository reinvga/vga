; palette.inc - INT 10h AH=10h, the calls that set and read the palette registers and the DAC.
;
; Background: a pixel or text attribute becomes a colour in two steps, the attribute
; controller's palette registers AR00-0Fh and then the DAC (modepal.inc says more; Ferraro 8.1,
; 8.3). AH=10h lets a program change both: AL=00h-09h the attribute controller's registers,
; AL=10h-1Bh the DAC. Reading: Ferraro 11.10 (palette registers) and 11.11 (colour registers,
; the DAC), 10.6 (the attribute controller registers) and 10.7 (the DAC ports); RBIL INT
; 10/AX=1000h-101Bh. The rules are B10-n and B10xx-n of bios-rules.md.
;
; Routines: i10_palette (AH=10h) and one routine per subfunction; pal_write (an attribute
; register and its copy in the dynamic save area). The attribute controller access (attr_get,
; attr_set, attr_done) is in regs.inc; dac_rgb and dac_grey are in modepal.inc.

; ---------------------------------------------------------------------------
; AH=10h: the subfunction is in AL (B10-1). Only the registers a subfunction names as outputs
; change (B10-2: the caller frame, int10.inc). Default palette loading (0040:0089h bit 3) is for
; mode sets only: every subfunction writes with it off as well (B10-12).
;
; The attribute controller has one port for index and data, and a flip-flop says which a write
; to 3C0h is; reading input status 1 sets it to "index" (B10-4; Ferraro 10.6.1). Bit 5 of the
; index, the palette address source (PAS), gives the palette to the host (0) or to the display
; (1). The palette registers are written with PAS = 0, and every subfunction that selects an
; attribute register sets PAS = 1 again before it returns, or the screen shows no picture
; (B10-3; Ferraro 10.6.1).
;
; The EGA's registers cannot be read, so programs find the last values written in the dynamic
; save area, when the save pointer table has one (B10-5, TAB-17). This ROM's own table has none
; (tables.inc); a program may install a RAM copy with one.
;
; Project choices where the specification leaves a question open (bios-rules.md, "Open
; questions" of AH=10h), each the reading that changes the least:
;   AL=00h, 07h with BL above 14h: nothing written or returned, as for an unsupported AL (15).
;   AL=00h, 02h, 13h in mode 13h: carried out like in every other mode (13, 21).
;   AL=00h with BL=10h-14h: only the overscan, BL=11h, goes into the save area, at offset 10h,
;     where AX=1001h puts it (14); AR10 and AR12-14 have no place there (TAB-17).
;   AL=03h, 13h with BL other than 00h/01h: nothing (16, 21); AX=1013h BL=00h uses BH bit 0, and
;     the page of BL=01h is masked to the 2 or 4 bits of the paging mode (21).
;   AL=10h, 12h, 15h, 17h, 1Bh: BL is the DAC entry and BH is ignored, as the DAC has 256 (17).
;   AL=12h, 17h, 1Bh with CX = 0: nothing (18). A count past entry FFh continues at 00h, as the
;     DAC's own index does (B1012-2).
;   No wait for the vertical retrace and no screen blanking (11, 12): the hardware takes the
;     writes at any time (Ferraro 10.6.1, 10.7).
; ---------------------------------------------------------------------------
i10_palette:
        mov al, [bp+CALLER_AL]
        cmp al, 0x1B
        ja int10_return         ; B10-1: an AL outside the list changes nothing
        movzx bx, al
        add bx, bx
        jmp [cs:.table+bx]
.table: dw pal_set_reg          ; 00h
        dw pal_set_border       ; 01h
        dw pal_set_all          ; 02h
        dw pal_blink            ; 03h
        dw int10_return         ; 04h-06h: not in the list (B10-1)
        dw int10_return
        dw int10_return
        dw pal_get_reg          ; 07h
        dw pal_get_border       ; 08h
        dw pal_get_all          ; 09h
        dw int10_return         ; 0Ah-0Fh: not in the list
        dw int10_return
        dw int10_return
        dw int10_return
        dw int10_return
        dw int10_return
        dw dac_set_one          ; 10h
        dw int10_return         ; 11h: not in the list
        dw dac_set_block        ; 12h
        dw pal_paging           ; 13h
        dw int10_return         ; 14h: not in the list
        dw dac_get_one          ; 15h
        dw int10_return         ; 16h: not in the list
        dw dac_get_block        ; 17h
        dw dac_set_mask         ; 18h
        dw dac_get_mask         ; 19h
        dw pal_get_paging       ; 1Ah
        dw dac_grey_block       ; 1Bh
        dw 0                    ; the table's end, for src/emu/codemap.py (int10.inc)

; pal_write: the attribute register AL (00h-14h) = AH through attr_set, and the value into the
; dynamic save area when there is one (B10-5, TAB-17; RBIL #M0045): AR00-0Fh at offsets
; 00h-0Fh, the overscan AR11 at offset 10h. 0040:00A8h points at the save pointer table, whose
; dword at 04h is the area, 0 for none. In: DS = 0040h. Kept: everything.
pal_write:
        call attr_set
        push es
        push bx
        push dx
        push di
        movzx bx, al
        cmp al, 0x10
        jb .area
        cmp al, 0x11
        jne .done               ; AR10, AR12-14: no place in the area (project choice, above)
        dec bx                  ; the overscan at offset 10h
.area:  les di, [BDA_SAVE_PTR]
        les di, [es:di+SPT_DYN_SAVE]    ; ES:DI = the dynamic save area
        mov dx, es
        or dx, di
        jz .done                ; none
        mov [es:di+bx], ah
.done:  pop di
        pop dx
        pop bx
        pop es
        ret

; AL=00h (B1000-1, B1000-2; Ferraro 11.10.1): the attribute register BL = BH.
pal_set_reg:
        mov ax, [bp+CALLER_BX]  ; AL = BL, the register; AH = BH, the value
        cmp al, 0x14
        ja int10_return         ; no attribute register above 14h (project choice, above)
        call pal_write
        call attr_done
        jmp int10_return

; AL=01h (B1001-1; Ferraro 11.10.2): the overscan (border) register AR11 = BH.
pal_set_border:
        mov al, 0x11
        mov ah, [bp+CALLER_BH]
        call pal_write
        call attr_done
        jmp int10_return

; AL=02h (B1002-1; Ferraro 11.10.3): ES:DX -> 17 bytes, AR00-0Fh, then AR11.
pal_set_all:
        mov es, [bp+CALLER_ES]
        mov si, [bp+CALLER_DX]
        xor al, al
.next:  mov ah, [es:si]
        call pal_write
        inc si
        inc al
        cmp al, 0x10
        jb .next
        mov ah, [es:si]
        mov al, 0x11
        call pal_write
        call attr_done
        jmp int10_return

; AL=03h (B1003-1, B1003-2; Ferraro 11.10.4): BL=00h intensity, AR10 bit 3 = 0; BL=01h blink,
; AR10 bit 3 = 1. 0040:0065h bit 5 follows the state. The other AR10 bits are kept.
pal_blink:
        mov bl, [bp+CALLER_BL]
        cmp bl, 0x01
        ja int10_return         ; project choice (above)
        mov al, 0x10
        call attr_get           ; AH = AR10
        and ah, 0xF7
        and byte [BDA_CGA_MODE], 0xDF
        or bl, bl
        jz .set
        or ah, 0x08
        or byte [BDA_CGA_MODE], 0x20
.set:   call attr_set
        call attr_done
        jmp int10_return

; AL=07h (B1007-1; Ferraro 11.10.5): BH = the attribute register BL.
pal_get_reg:
        mov al, [bp+CALLER_BL]
        cmp al, 0x14
        ja int10_return         ; project choice (above)
        call attr_get
        call attr_done
        mov [bp+CALLER_BH], ah
        jmp int10_return

; AL=08h (B1008-1; Ferraro 11.10.6): BH = the overscan register AR11.
pal_get_border:
        mov al, 0x11
        call attr_get
        call attr_done
        mov [bp+CALLER_BH], ah
        jmp int10_return

; AL=09h (B1009-1; Ferraro 11.10.7): ES:DX -> 17 bytes = AR00-0Fh, then AR11.
pal_get_all:
        mov es, [bp+CALLER_ES]
        mov di, [bp+CALLER_DX]
        xor al, al
.next:  call attr_get
        mov [es:di], ah
        inc di
        inc al
        cmp al, 0x10
        jb .next
        mov al, 0x11
        call attr_get
        mov [es:di], ah
        call attr_done
        jmp int10_return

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
; triples at ES:DX; grey with grey summing on (dac_rgb). The DAC's write index steps by itself
; after each triple (Ferraro 10.7.1). With grey summing off and at most 256 entries (the DAC's
; size: the usual call, a whole palette or part of one) the triples go out as one REP OUTSB
; (src/assembly.md "Port I/O"); a longer count, or grey summing, goes entry by entry.
dac_set_block:
        mov di, [bp+CALLER_CX]  ; DI = the count
        test di, di
        jz int10_return         ; project choice (above)
        mov dx, DAC_WRITE_INDEX
        mov al, [bp+CALLER_BL]
        out dx, al
        mov dx, DAC_DATA
        mov es, [bp+CALLER_ES]
        mov si, [bp+CALLER_DX]
        test byte [BDA_VGA_FLAGS], VGA_FLAGS_GREY
        jnz .next
        cmp di, 256
        ja .next
        mov cx, di
        add cx, cx
        add cx, di              ; 3 bytes an entry
        push es
        pop ds                  ; DS:SI = the triples (int10_return restores DS)
        rep outsb
        jmp int10_return
.next:  mov al, [es:si]
        mov ah, [es:si+1]
        mov ch, [es:si+2]
        call dac_rgb
        add si, 3
        dec di
        jnz .next
        jmp int10_return

; AL=13h (B1013-1, B1013-2; Ferraro 11.11.3, 10.6.3): BL=00h the paging mode, AR10 bit 7 = BH
; (0 four pages of 64 entries, 1 sixteen of 16); BL=01h the page BH, in AR14 bits 3-2 with four
; pages, bits 3-0 with sixteen. The other bits of AR10 and AR14 are kept.
pal_paging:
        mov bx, [bp+CALLER_BX]
        cmp bl, 0x01
        ja int10_return         ; project choice (above)
        mov al, 0x10
        call attr_get           ; AH = AR10
        or bl, bl
        jnz .page
        and ah, 0x7F
        test bh, 0x01
        jz .set
        or ah, 0x80
        jmp .set
.page:  mov cl, ah              ; CL = AR10
        mov al, 0x14
        call attr_get           ; AH = AR14
        test cl, 0x80
        jnz .sixteen
        and ah, 0xF3            ; four pages: bits 3-2
        and bh, 0x03
        shl bh, 2
        or ah, bh
        jmp .set
.sixteen:
        and ah, 0xF0            ; sixteen pages: bits 3-0
        and bh, 0x0F
        or ah, bh
.set:   call attr_set
        call attr_done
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

; AL=1Ah (B101A-1, B101A-2; Ferraro 11.11.6): BL = the paging mode (AR10 bit 7), BH = the page
; (AR14 bits 3-2 with four pages, bits 3-0 with sixteen), from the registers.
pal_get_paging:
        mov al, 0x10
        call attr_get
        mov bl, ah              ; BL = AR10
        mov al, 0x14
        call attr_get
        call attr_done
        mov bh, ah              ; BH = AR14
        and bh, 0x0F
        test bl, 0x80
        mov bl, 0x01            ; sixteen pages
        jnz .store
        shr bh, 2               ; four pages
        xor bl, bl
.store: mov [bp+CALLER_BX], bx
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
