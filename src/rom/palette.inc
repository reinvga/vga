; palette.inc - the default colour palettes a mode set loads into the DAC, and INT 10h AH=10h,
; the calls that set and read the palette registers and the DAC.
;
; Background: a VGA turns a pixel or text attribute into a colour in two steps. The attribute
; controller's 16 palette registers (AR00-0Fh, from the parameter table) map the attribute to a
; 6-bit DAC index, and the DAC (256 entries of 6-bit red, green, blue) gives the colour (Ferraro
; 8.1 "Color Palette", 8.3 "Color Registers"). The EGA had no DAC: its palette registers drove
; the six colour lines rgbRGB directly. A VGA BIOS loads DAC entries 00h-3Fh with the 64 colours
; those six lines give, so the EGA and CGA palette values in AR00-0Fh show as they did on an EGA
; (B00-11; Ferraro 8.2.11, 8.2.12).
;
; Mode 13h uses all 256 DAC entries directly (the attribute controller passes the pixel byte
; through), and its default palette is IBM's published table (B00-10; dac256.inc).
;
; AH=10h lets a program change both steps: AL=00h-09h the attribute controller's registers,
; AL=10h-1Bh the DAC. Reading: Ferraro 11.10 (palette registers) and 11.11 (colour registers,
; the DAC), 10.6 (the attribute controller registers) and 10.7 (the DAC ports); RBIL INT
; 10/AX=1000h-101Bh. The rules are B10-n and B10xx-n of bios-rules.md.
;
; Routines: dac_ega, dac_cga, dac_mono, dac_256, dac_rgb (one entry, with grey summing), dac_grey;
; i10_palette (AH=10h) and its helpers attr_get, attr_set, attr_done, pal_write; the mode set's
; save_area_fill (the dynamic save area) and pal_profile (the user palette profile).

; dac_start: PEL mask FFh (every DAC address bit used), write index 0, DX = the data port, ready
; for red, green, blue of entry 0, 1, ... (Ferraro 10.7.1, 10.7.3, 10.7.5). Clobbers: AL, DX.
dac_start:
        mov dx, DAC_MASK
        mov al, 0xFF
        out dx, al
        mov dx, DAC_WRITE_INDEX
        xor al, al
        out dx, al
        mov dx, DAC_DATA
        ret

; dac_ega: DAC entries 00h-3Fh = the EGA palette (B00-11, a formula, so no table): for entry i,
; red = 2Ah if bit 2 + 15h if bit 5, green = 2Ah if bit 1 + 15h if bit 4, blue = 2Ah if bit 0 +
; 15h if bit 3; grey with grey summing on (dac_rgb). In: DS = 0040h. Clobbers: AX, BX, CX, DX.
dac_ega:
        call dac_start
        xor bl, bl              ; BL = the entry
.entry: mov cl, 2               ; bits 2 and 5: red
        call .component
        mov bh, al
        mov cl, 1               ; bits 1 and 4: green
        call .component
        mov ah, al
        xor cl, cl              ; bits 0 and 3: blue
        call .component
        mov ch, al
        mov al, bh
        call dac_rgb
        inc bl
        cmp bl, 0x40
        jb .entry
        ret
.component:                     ; AL = 2Ah if BL bit CL, + 15h if BL bit CL+3
        xor al, al
        bt bx, cx
        jnc .low
        mov al, 0x2A
.low:   add cl, 3
        bt bx, cx
        jnc .done
        add al, 0x15
.done:  ret

; dac_cga: DAC entries 00h-3Fh = the CGA palette (B00-11, a formula): for entry i, n = 15h if
; bit 4, else 0; red = 2Ah if bit 2 + n, green = 2Ah if bit 1 + n, blue = 2Ah if bit 0 + n; but
; green = 15h when bits 4 and 2-0 are 0 and 110b (brown, Ferraro Table 8.14 entry 6). Grey with
; grey summing on (dac_rgb). In: DS = 0040h. Clobbers: AX, BX, CX, DX.
dac_cga:
        call dac_start
        xor bl, bl              ; BL = the entry
.entry: xor bh, bh              ; BH = n, the intensity
        test bl, 0x10
        jz .rgb
        mov bh, 0x15
.rgb:   xor cl, cl              ; bit 0: blue
        call .component
        mov ch, al
        mov cl, 1               ; bit 1: green
        call .component
        mov ah, bl
        and ah, 0x17
        cmp ah, 0x06            ; brown: green 15h
        jne .green
        mov al, 0x15
.green: mov ah, al
        mov cl, 2               ; bit 2: red
        call .component
        call dac_rgb
        inc bl
        cmp bl, 0x40
        jb .entry
        ret
.component:                     ; AL = BH + 2Ah if BL bit CL
        mov al, bh
        bt bx, cx
        jnc .done
        add al, 0x2A
.done:  ret

; dac_rgb: one DAC entry at the data port DX: red AL, green AH, blue CH (6 bits each). With grey
; summing on (0040:0089h bit 1, B12.33-2, B10-9; Ferraro 11.13.6) all three get the grey value of
; dac_grey. In: DS = 0040h. Clobbers: AX, CH.
dac_rgb:
        test byte [BDA_VGA_FLAGS], VGA_FLAGS_GREY
        jz .out
        call dac_grey
.out:   out dx, al
        mov al, ah
        out dx, al
        mov al, ch
        out dx, al
        ret

; dac_grey: AL, AH, CH = the grey value of red AL, green AH, blue CH (6 bits each):
; 0.30 red + 0.59 green + 0.11 blue, rounded, (30 R + 59 G + 11 B + 50) / 100 (B101B-2; Ferraro
; 11.11.7 Equation 11.1). The weights sum to 1, so a grey entry keeps its value. Kept: everything
; else.
dac_grey:
        push bx
        push dx
        movzx dx, al
        imul dx, dx, 30
        movzx bx, ah
        imul bx, bx, 59
        add dx, bx
        movzx bx, ch
        imul bx, bx, 11
        add dx, bx
        add dx, 50              ; rounded
        mov ax, dx
        mov bl, 100
        div bl                  ; AL = grey
        mov ah, al
        mov ch, al
        pop dx
        pop bx
        ret

; dac_256: DAC entries 00h-FFh = the 256-colour defaults of mode 13h, dac_col_tab (dac256.inc,
; generated by vgaparm.py --dac256), grey with grey summing on (dac_rgb). In: DS = 0040h.
; Clobbers: AX, CX, DX.
dac_256:
        push si
        call dac_start
        mov si, dac_col_tab
.entry: mov al, [cs:si]         ; red
        mov ah, [cs:si+1]       ; green
        mov ch, [cs:si+2]       ; blue
        call dac_rgb
        add si, 3
        cmp si, dac_col_tab + 256*3
        jb .entry
        pop si
        ret

; dac_mono: DAC entries 00h-3Fh = the monochrome default palette, a grey ramp (dac_mono_tab in
; vgaparm.inc, from VGATEST's DAC.MON via vgaref.inc), loaded in mode 07h, whose attribute
; values (00h, 08h, 10h, 18h) index it. A project choice: B00-10 names no palette for mode 07h,
; and this is IBM's published monochrome default. Clobbers: AX, CX, DX.
dac_mono:
        push si
        call dac_start
        mov si, dac_mono_tab
        mov cx, 64*3
.next:  mov al, [cs:si]
        out dx, al
        inc si
        dec cx
        jnz .next
        pop si
        ret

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

; attr_index: the flip-flop to "index" (read input status 1), then the index AL with PAS = 0
; (AL = 00h-14h), so the next 3C0h write is the register's data and 3C1h reads it (B10-3, B10-4;
; Ferraro 10.6.1). Kept: everything.
attr_index:
        push dx
        push ax
        call crtc_port
        add dx, CRTC_TO_STATUS1
        in al, dx
        pop ax
        mov dx, ATTR_PORT
        out dx, al
        pop dx
        ret

; attr_get: AH = the attribute register AL (00h-14h), read from the hardware (B10-8). Leaves
; PAS = 0: attr_done follows. Kept: everything but AH.
attr_get:
        call attr_index
        push dx
        mov dx, ATTR_DATA_READ
        xchg al, ah
        in al, dx
        xchg al, ah
        pop dx
        ret

; attr_set: the attribute register AL (00h-14h) = AH. Leaves PAS = 0: attr_done follows.
; Kept: everything.
attr_set:
        call attr_index
        push dx
        mov dx, ATTR_PORT
        xchg al, ah
        out dx, al
        xchg al, ah
        pop dx
        ret

; attr_done: PAS = 1, the palette back to the display (B10-3): the flip-flop to "index", then
; the index 20h. Kept: everything.
attr_done:
        push ax
        mov al, 0x20
        call attr_index
        pop ax
        ret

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

; save_area_fill: the mode's AR00-0Fh and overscan AR11 (the entry at ES:SI) into the dynamic
; save area, when there is one and default palette loading is on (B00-12, B10-7, TAB-17): what
; load_attr just wrote. In: ES:SI = the entry, DS = 0040h. Clobbers: AX, BX, CX, DI.
save_area_fill:
        test byte [BDA_VGA_FLAGS], VGA_FLAGS_NO_PAL
        jnz .done
        push fs
        lfs di, [BDA_SAVE_PTR]
        lfs di, [fs:di+SPT_DYN_SAVE]    ; FS:DI = the dynamic save area
        mov ax, fs
        or ax, di
        jz .none
        xor cx, cx
.copy:  mov bx, cx
        mov al, [es:si+PT_ATTR+bx]
        mov [fs:di+bx], al
        inc cx
        cmp cx, 0x10
        jb .copy
        mov al, [es:si+PT_ATTR+0x11]
        mov [fs:di+0x10], al    ; the overscan at offset 10h
.none:  pop fs
.done:  ret

; pal_profile: the user palette profile of the secondary save pointer table (B00-13, TAB-24),
; when it lists the mode, over the defaults the mode set loaded: the attribute registers it
; names (index 0-15 AR00-0Fh, 16 the overscan AR11), the DAC entries it names (grey with grey
; summing on, dac_rgb), and in a text mode the underline (CR14 bits 4-0): 01h on, at the bottom
; line of the cell (0040:0085h - 1), FFh off (1Fh), 00h as the mode set it (the parameter table
; has it on in the monochrome text mode only). The dynamic save area keeps the defaults (B10-7).
; Project choices for the open question 16 of the AH=00h rules: with default palette loading
; off the whole profile is left out, as the palette is (B12.31-2); "on" is the cell's last line,
; as in the parameter table's monochrome text entries (CR14 = 0Dh with 14-line cells), "off" the
; colour text entries' 1Fh; the attribute registers stop at index 16 and the DAC entries at FFh;
; a graphics mode takes the palette but has no underline.
; In: DS = 0040h. Kept: ES, SI. Clobbers: AX, BX, CX, DX, DI, FS.
pal_profile:
        test byte [BDA_VGA_FLAGS], VGA_FLAGS_NO_PAL
        jnz .ret
        push es
        push si
        mov bx, SP2_PROFILE
        mov cx, UP_MODES
        call override2_get      ; ES:DI = the profile (modeset.inc)
        jc .done
        mov bl, [es:di+UP_UNDERLINE]
        push di
        call current_mode_row
        test byte [cs:di+TM_FLAGS], TM_GRAPHICS
        pop di
        jnz .attr
        cmp bl, 0x01
        je .on
        cmp bl, 0xFF
        jne .attr
        mov bl, 0x1F            ; off: below every cell line
        jmp .ul
.on:    mov bl, [BDA_CHAR_HEIGHT]
        dec bl
.ul:    MOD_CR 0x14, 0x1F, bl
.attr:  mov cx, [es:di+UP_AR_COUNT]
        jcxz .dac
        mov bl, [es:di+UP_AR_FIRST]
        lfs si, [es:di+UP_AR_VALUES]
.areg:  cmp bl, 0x10
        ja .adone               ; past the overscan
        mov al, bl
        jb .aset
        mov al, 0x11            ; index 16: the overscan
.aset:  mov ah, [fs:si]
        call attr_set
        inc si
        inc bl
        loop .areg
.adone: call attr_done
.dac:   mov bx, [es:di+UP_DAC_COUNT]
        or bx, bx
        jz .done
        mov ax, [es:di+UP_DAC_FIRST]
        cmp ax, 0xFF
        ja .done
        add ax, bx
        cmp ax, 0x100
        jbe .count
        mov bx, 0x100           ; the entries up to FFh
        sub bx, [es:di+UP_DAC_FIRST]
.count: mov dx, DAC_WRITE_INDEX
        mov al, [es:di+UP_DAC_FIRST]
        out dx, al
        mov dx, DAC_DATA
        lfs si, [es:di+UP_DAC_VALUES]
.rgb:   mov al, [fs:si]
        mov ah, [fs:si+1]
        mov ch, [fs:si+2]
        call dac_rgb
        add si, 3
        dec bx
        jnz .rgb
.done:  pop si
        pop es
.ret:   ret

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
; after each triple (Ferraro 10.7.1).
dac_set_block:
        mov di, [bp+CALLER_CX]  ; DI = the count
        or di, di
        jz int10_return         ; project choice (above)
        mov dx, DAC_WRITE_INDEX
        mov al, [bp+CALLER_BL]
        out dx, al
        mov dx, DAC_DATA
        mov es, [bp+CALLER_ES]
        mov si, [bp+CALLER_DX]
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
