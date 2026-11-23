; palette.inc - INT 10h AH=0Bh, the CGA palette call, and AH=10h, the calls that set and read the
; palette registers and the DAC.
;
; Background: a pixel or text attribute becomes a colour in two steps, the attribute
; controller's palette registers AR00-0Fh and then the DAC (modepal.inc says more; Ferraro 8.1,
; 8.3). AH=10h lets a program change both: AL=00h-09h the attribute controller's registers,
; AL=10h-1Bh the DAC. Reading: Ferraro 11.10 (palette registers) and 11.11 (colour registers,
; the DAC), 10.6 (the attribute controller registers) and 10.7 (the DAC ports); RBIL INT
; 10/AX=1000h-101Bh. The rules are B10-n and B10xx-n of bios-rules.md.
;
; AH=0Bh is the CGA's colour select register (3D9h) as a BIOS call: a background or border colour
; and the choice of the two 4-colour palettes of modes 04h/05h. A VGA has no such register, so
; the BIOS puts the colours into the attribute controller's palette registers and keeps the CGA
; value in 0040:0066h (Ferraro 11.8, 9.3.2; RBIL INT 10/AH=0Bh). The rules are B0B-n.
;
; Routines: i10_cga_palette (AH=0Bh); i10_palette (AH=10h) and one routine per subfunction; pal_write (an attribute
; register and its copy in the dynamic save area). The attribute controller access (attr_get,
; attr_set, attr_done) is in regs.inc; dac_rgb and dac_grey are in modepal.inc.

; ---------------------------------------------------------------------------
; AH=0Bh (B0B-1 to B0B-12; Ferraro 11.8): BH=00h sets the colour BL, BH=01h the palette BL.
; 0040:0066h, the CGA colour select copy, takes BL bits 4-0 (BH=00h) or BL bit 0 as bit 5 (BH=01h),
; its other bits kept (B0B-7); the attribute registers get a colour in RGBI coding, BL bits 2-0
; as bits 2-0 and the intensity BL bit 3 as bit 4 (B0B-2), through pal_write, so the dynamic save
; area follows (B0B-11).
;   BH=00h, text modes: the border, AR11, only (B0B-3).
;   BH=00h, 04h/05h: the background AR00 and the border AR11 (B0B-4), and AR01-03 the colours of
;     the current palette with BL bit 4 as their intensity (B0B-5).
;   BH=01h, 04h/05h: AR01-03 = 02h/04h/06h (palette 0) or 03h/05h/07h (palette 1), plus 10h when
;     0040:0066h bit 4, the intensity, is set (B0B-6); AR00 and AR11 stay.
; Project choices where B0B-10 leaves the other graphics modes open (the function was made for
; 04h/05h):
;   BH=00h, 06h: the foreground AR01 only, as the CGA's colour select register sets the
;     foreground in 640x200 (VGADOC CGA.TXT, 3D9h "640x200 mode: ForeGround"); background and
;     border stay black, as on a CGA.
;   BH=00h, 0Dh-13h: the background AR00 and the border AR11, as RBIL INT 10/AH=0Bh/BH=00h
;     describes the graphics modes.
;   BH=01h outside 04h/05h changes 0040:0066h only, as the palettes of B0B-6 are those of modes
;     04h/05h. BH above 01h: nothing, as RBIL documents only 00h and 01h.
; Every register comes back as given (B0B-12).
; ---------------------------------------------------------------------------
i10_cga_palette:
        call current_mode_row
        jc int10_return
        mov cl, [cs:di+TM_FLAGS]        ; CL = the memory model
        mov ch, [cs:di+TM_STATE]        ; CH = the colours (ST_COL4: 04h, 05h with TM_CGA)
        mov bl, [bp+CALLER_BL]
        mov al, [BDA_CGA_PALETTE]
        cmp byte [bp+CALLER_BH], 0x01
        je .palette
        ja int10_return
        and al, 0xE0            ; BH=00h: bits 4-0 = BL bits 4-0 (B0B-7)
        mov ah, bl
        and ah, 0x1F
        or al, ah
        mov [BDA_CGA_PALETTE], al
        mov ah, bl
        and ah, 0x07            ; RGBI: BL bits 2-0 ...
        test bl, 0x08
        jz .rgbi
        or ah, 0x10             ; ... and the intensity as bit 4 (B0B-2)
.rgbi:  test cl, TM_CGA
        jz .border
        test ch, ST_COL2
        jz .border
        mov al, 0x01            ; 06h: the foreground (project choice, above)
        call pal_write
        jmp .done
.border:
        mov al, 0x11
        call pal_write          ; the border (B0B-3, B0B-4)
        test cl, TM_GRAPHICS
        jz .done                ; a text mode: the border only (B0B-3)
        mov al, 0x00
        call pal_write          ; the background (B0B-4)
        jmp .fore
.palette:
        and al, 0xDF            ; BH=01h: bit 5 = BL bit 0 (B0B-7)
        test bl, 0x01
        jz .pal0
        or al, 0x20
.pal0:  mov [BDA_CGA_PALETTE], al
.fore:  test cl, TM_CGA
        jz .done
        test ch, ST_COL4
        jz .done                ; the foreground colours are those of 04h/05h only
        mov ah, [BDA_CGA_PALETTE]
        and ah, 0x10            ; AH = the intensity, bit 4 ...
        test byte [BDA_CGA_PALETTE], 0x20
        jz .base
        inc ah                  ; ... plus 1 for palette 1 (cyan, magenta, white)
.base:  mov al, 0x01            ; AR01-03 = 02h/04h/06h or 03h/05h/07h (B0B-5, B0B-6)
.fg:    add ah, 2
        call pal_write
        inc al
        cmp al, 0x03
        jbe .fg
.done:  call attr_done
        jmp int10_return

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
