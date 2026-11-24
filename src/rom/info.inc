; info.inc - INT 10h AH=12h (alternate select), AH=1Ah (display combination code) and AH=1Bh
; (functionality/state information). AH=1Ch is in state.inc.
;
; Why these, though milestone 1 lists them as out of scope: a system BIOS asks them at POST to
; find out whether the card has a VGA BIOS of its own; with no answer it tries to set the card up
; itself (a mainboard's POST was seen turning the screen off and on with BL=36h). AX=1A00h is
; the usual VGA presence test (RBIL INT 10/AX=1A00h; Ferraro 9.5.1 "Testing for Adapters").
; Every subfunction not here returns as it came (B12-1, B1A-1).
; BL=20h installs the print-screen routine of prtsc.inc; BL=35h keeps its state with the
; routines of AH=1Ch (state.inc).
; AH=1Bh is how a program asks a VGA for its whole state at once: one 64-byte block with the mode's
; BIOS data, colours, pages and scan lines, and a pointer to what the BIOS supports (Ferraro
; 9.4.3, 9.4.4). It is not one of the milestone calls; it is a standard VGA call (B1B-1).
; Reading: Ferraro 11.13 (AH=12h, one section per BL), 11.15.1 (AH=1Ah), 9.4.6 (the DCC), 11.15.2
; and Tables 9.10-9.17 (AH=1Bh).

; ---------------------------------------------------------------------------
; AH=12h: the subfunction is in BL.
; ---------------------------------------------------------------------------
i10_alt_select:
        mov al, [bp+CALLER_BL]
        cmp al, 0x10
        je alt_ega_info
        cmp al, 0x20
        je alt_print_screen
        cmp al, 0x36
        je alt_screen
        sub al, 0x30
        cmp al, 0x35 - 0x30
        ja int10_return
        movzx bx, al
        add bx, bx
        mov ah, [bp+CALLER_AL]  ; AH = the caller's AL, the choice
        jmp [cs:.table+bx]
.table: dw alt_scan_lines       ; 30h
        dw alt_palette_loading  ; 31h
        dw alt_video_enable     ; 32h
        dw alt_grey_summing     ; 33h
        dw alt_cursor_emulation ; 34h
        dw alt_display_switch   ; 35h
        dw 0                    ; the table's end, for src/emu/codemap.py (int10.inc)

; The BL=30h-36h calls return AL = 12h when they did what was asked (B12-1).
alt_done:
        mov byte [bp+CALLER_AL], 0x12
        jmp int10_return

; BL=10h (B12.10-1 to B12.10-3; Ferraro 11.13.1), EGA information: BH = 00h with the CRTC at
; 3Dxh, 01h at 3Bxh; BL = the memory code, 0040:0087h bits 6-5 (03h, 256 KB, on a VGA);
; CH = 0040:0088h bits 7-4 (feature bits), CL = bits 3-0 (switches). AL and AH are kept.
alt_ega_info:
        xor ah, ah              ; AH = BH: 00h colour
        cmp word [BDA_CRTC_PORT], CRTC_MONO
        jne .colour
        inc ah                  ; 01h mono
.colour:
        mov al, [BDA_VIDEO_CTL]
        shr al, 5
        and al, 0x03            ; AL = BL: the memory code
        mov [bp+CALLER_BX], ax
        mov al, [BDA_SWITCHES]
        mov ah, al
        shr ah, 4               ; CH = the feature bits
        and al, 0x0F            ; CL = the switches
        mov [bp+CALLER_CX], ax
        jmp int10_return

; BL=30h (B12.30-1, B12.30-3; Ferraro 11.13.3): AL = 00h 200, 01h 350, 02h 400 scan lines for
; the next text mode set: 0040:0089h bits 7 and 4 = 10b, 00b, 01b; for 200 and 350 lines the
; switch nibble 0040:0088h bits 3-0 = 8h (CGA emulation) or 9h (EGA). In: AH = the caller's AL.
alt_scan_lines:
        cmp ah, 0x02
        ja int10_return
        mov bl, VGA_FLAGS_400   ; 02h: 400 lines, switches kept
        mov bh, 0
        je .set
        mov bl, 0x00            ; 01h: 350 lines, the EGA switch nibble 9h
        mov bh, 0x09
        cmp ah, 0x01
        je .set
        mov bl, VGA_FLAGS_200   ; 00h: 200 lines, the CGA emulation nibble 8h
        mov bh, 0x08
.set:   and byte [BDA_VGA_FLAGS], ~(VGA_FLAGS_200 | VGA_FLAGS_400) & 0xFF
        or [BDA_VGA_FLAGS], bl
        or bh, bh
        jz alt_done
        and byte [BDA_SWITCHES], 0xF0
        or [BDA_SWITCHES], bh
        jmp alt_done

; BL=31h (B12.31-1; Ferraro 11.13.4): AL = 00h, 01h: default palette loading on, off;
; 0040:0089h bit 3 = AL.
alt_palette_loading:
        cmp ah, 0x01
        ja int10_return
        and byte [BDA_VGA_FLAGS], ~VGA_FLAGS_NO_PAL & 0xFF
        shl ah, 3
        or [BDA_VGA_FLAGS], ah
        jmp alt_done

; BL=32h (B12.32-1, B12.32-2; Ferraro 11.13.5): AL = 00h, 01h: video on, off, at once.
; On: vga_enable, 46E8h = 08h and, if the chip still does not answer, 3C3h = 01h (T32/64 14.6,
; POST-2). Off: 00h to both, 46E8h and 3C3h, since CR65 bit 2 says which one the chip decodes
; and it is not read here; the 3C3h write on a 46E8h board is undone by vga_enable at the next
; "on" (issue #58).
alt_video_enable:
        cmp ah, 0x01
        ja int10_return
        jb .on
        xor al, al
        mov dx, S3_SUBSYS_ENABLE
        out dx, al
        mov dx, VGA_ENABLE
        out dx, al
        jmp alt_done
.on:    call vga_enable
        jmp alt_done

; BL=33h (B12.33-1; Ferraro 11.13.6): AL = 00h, 01h: grey summing on, off for the next mode set;
; 0040:0089h bit 1 = 1, 0 (dac_rgb, modepal.inc).
alt_grey_summing:
        cmp ah, 0x01
        ja int10_return
        or byte [BDA_VGA_FLAGS], VGA_FLAGS_GREY
        or ah, ah
        jz alt_done
        and byte [BDA_VGA_FLAGS], ~VGA_FLAGS_GREY & 0xFF
        jmp alt_done

; BL=34h (B12.34-1; Ferraro 11.13.7): AL = 00h, 01h: cursor emulation on, off;
; 0040:0087h bit 0 = AL (cursor_emulate, cursor.inc).
alt_cursor_emulation:
        cmp ah, 0x01
        ja int10_return
        and byte [BDA_VIDEO_CTL], ~VIDEO_CTL_NO_EMUL & 0xFF
        or [BDA_VIDEO_CTL], ah
        jmp alt_done

; BL=35h (B12.35-1 to B12.35-3; Ferraro 11.13.8; RBIL INT 10/AH=12h BL=35h): the display switch,
; for a system with two video systems at the same addresses (a planar video and an adapter), of
; which one at a time may decode them. AL = 00h (initial adapter video off) and 02h (switch the
; active video off): this card's state into the 128 bytes at ES:DX, then its address decoders
; off through 46E8h, as BL=32h does; AL = 03h (switch the inactive video on): the decoders on and
; the state back from ES:DX. The state is the hardware and BIOS data blocks of AH=1Ch
; (state.inc), 78h bytes (B12.35-2: no more than 128). Project choices (open question 17): AL =
; 01h (initial planar video on) returns as it came, as this card has no planar video to switch
; on; any other AL too (B12-1). In: AH = the caller's AL.
alt_display_switch:
        cmp ah, 0x03
        ja int10_return
        cmp ah, 0x01
        je int10_return
        mov es, [bp+CALLER_ES]
        mov di, [bp+CALLER_DX]
        mov cl, STATE_HW | STATE_BDA
        mov dx, S3_SUBSYS_ENABLE
        cmp ah, 0x03
        je .on
        call state_save
        mov dx, S3_SUBSYS_ENABLE
        xor al, al              ; the decoders off (T32/64 14.6)
        out dx, al
        jmp alt_done
.on:    mov al, 0x08            ; the decoders on
        out dx, al
        call state_restore
        jmp alt_done
%if HS_BYTES + BS_BYTES > 128
%error "the display switch state is larger than its 128-byte buffer (B12.35-2)"
%endif

; BL=36h (B12.36-1; Ferraro 11.13.9): AL = 00h screen on, 01h screen off: SR01 bit 5 and nothing
; else (the sequencer index comes back as found, CONV-9).
alt_screen:
        mov bl, [bp+CALLER_AL]
        cmp bl, 0x01
        ja int10_return
        mov dx, SEQ_INDEX
        in al, dx
        push ax                 ; the index as found
        mov al, 0x01
        out dx, al
        inc dx
        in al, dx
        and al, 0xDF            ; screen on ...
        shl bl, 5
        or al, bl               ; ... or off
        out dx, al
        dec dx
        pop ax
        out dx, al
        jmp alt_done

; ---------------------------------------------------------------------------
; AX=1A00h (B1A-1, B1A00-1 to B1A00-3; Ferraro 11.15.1): AL = 1Ah, BL = the active display code,
; BH = the alternate one: the pair 0040:008Ah selects in the DCC table, found through
; 0040:00A8h -> the secondary save pointer table (offset 10h) -> the DCC table (offset 02h).
; An index past the table's end gives FFh, FFh (unknown). AX=1A01h (set) is not there yet.
; ---------------------------------------------------------------------------
i10_dcc:
        cmp byte [bp+CALLER_AL], 0x00
        jne int10_return
        call dcc_get
        mov [bp+CALLER_BX], ax
        mov byte [bp+CALLER_AL], 0x1A
        jmp int10_return

; dcc_get: AL = the active display code, AH = the alternate one, from the DCC table (FFh, FFh
; past its end). In: DS = 0040h. Clobbers: BX, SI.
dcc_get:
        push es
        les si, [BDA_SAVE_PTR]  ; the save pointer table
        les si, [es:si+SPT_SECONDARY]   ; the secondary save pointer table
        les si, [es:si+SP2_DCC] ; the DCC table
        mov ax, 0xFFFF
        movzx bx, byte [BDA_DCC_INDEX]
        cmp bl, [es:si]
        jae .done               ; past the end: unknown
        add bx, bx
        mov ax, [es:si+4+bx]    ; AL = active, AH = alternate
.done:  pop es
        ret

; ---------------------------------------------------------------------------
; AH=1Bh, BX = 0000h (B1B-1 to B1B-14; Ferraro 11.15.2, Table 9.10; RBIL INT 10/AH=1Bh, #00040):
; the state of the current mode into the 64 bytes at ES:DI, and AL = 1Bh. Another BX (an
; implementation type no VGA defines) returns as it came (B1B-1). The block, by offset:
;   00h  far pointer to the static functionality table (tables.inc; B1B-2)
;   04h  0040:0049h-0066h as they are: mode, columns, page length and start, the eight cursor
;        positions, cursor type, active page, CRTC port, CGA mode and colour copies (B1B-3)
;   22h  rows (0040:0084h + 1); 23h character height, word (B1B-4, B1B-5)
;   25h  active and 26h alternate display code, as AX=1A00h (B1B-6)
;   27h  colours, word; 29h pages; 2Ah scan line code (B1B-7 to B1B-9)
;   2Bh, 2Ch  the character blocks SR03 selects (B1B-10)
;   2Dh  flags; 31h memory code; 32h save pointer state (B1B-11, B1B-13, B1B-14)
;   2Eh-30h, 33h-3Fh  00h (B1B-13)
; The block is written a byte at a time from ES:DI up, so a buffer that runs past offset FFFFh
; wraps in its segment as byte stores do, with no word access across the end (assembly.md). The
; sequencer and CRTC indexes come back as found (CONV-9).
; ---------------------------------------------------------------------------
i10_state:
        cmp word [bp+CALLER_BX], 0
        jne int10_return
        mov dx, SEQ_INDEX
        in al, dx
        push ax                 ; the sequencer index as found
        call crtc_port
        in al, dx
        push ax                 ; the CRTC index as found
        mov es, [bp+CALLER_ES]
        mov di, [bp+CALLER_DI]
        mov ax, static_func_table       ; 00h: the static functionality table
        call state_word
        mov ax, ROMSEG
        call state_word
        mov si, BDA_MODE        ; 04h-21h: the BIOS data of the mode
        mov cx, BDA_CGA_PALETTE + 1 - BDA_MODE
        rep movsb
        mov al, [BDA_LAST_ROW]  ; 22h: rows
        inc ax
        stosb
        mov ax, [BDA_CHAR_HEIGHT]       ; 23h: character height
        call state_word
        call dcc_get            ; 25h, 26h: the display codes
        call state_word
        call mode_state         ; 27h: colours, 29h: pages, 2Ah: scan lines
        mov ax, cx
        call state_word
        mov ax, dx
        call state_word
        mov al, 0x03            ; 2Bh, 2Ch: the character blocks of SR03 (B1B-10; Ferraro 10.3.4):
        call sr_get             ;   attribute bit 3 clear selects SR03 bits 4, 1, 0 ...
        mov al, ah
        and al, 0x03
        mov bl, ah
        shr bl, 2
        and bl, 0x04
        or al, bl
        stosb
        mov cl, al              ;   (kept for 32h bit 0)
        mov al, ah              ;   ... set selects bits 5, 3, 2
        shr al, 2
        and al, 0x03
        shr ah, 3
        and ah, 0x04
        or al, ah
        stosb
        xor al, cl
        mov cl, al              ; CL = 0 when one block shows all 256 characters
        mov al, 0x10            ; 2Dh: bit 5 = AR10 bit 3, attribute bit 7 blinks (B1003-3)
        call attr_get
        call attr_done
        mov al, ah
        and al, 0x08
        shl al, 2
        mov ah, [BDA_VGA_FLAGS] ;   bits 3-0 = 0040:0089h bits 3-0: all modes on all displays,
        and ah, 0x0F            ;   grey summing, mono display, no default palette (B1B-11)
        or al, ah
        test byte [BDA_VIDEO_CTL], VIDEO_CTL_NO_EMUL
        jnz .flags              ;   bit 4 = cursor emulation on (B1B-12: RBIL's and VGADOC's
        or al, 0x10             ;   meaning; IBM's state blocks show 0, VALIDATE ignores it)
.flags: stosb
        xor ax, ax              ; 2Eh-30h: 00h
        stosb
        call state_word
        mov al, [BDA_VIDEO_CTL] ; 31h: the memory code, 0040:0087h bits 6-5 (B1B-13)
        shr al, 5
        and al, 0x03
        stosb
        call save_ptr_state     ; 32h: the save pointer state (B1B-14)
        stosb
        xor al, al              ; 33h-3Fh: 00h, no flat panel (B1B-13)
        mov cx, 0x40 - 0x33
        rep stosb
        pop ax
        call crtc_port
        out dx, al              ; the CRTC index back
        pop ax
        mov dx, SEQ_INDEX
        out dx, al              ; the sequencer index back
        mov byte [bp+CALLER_AL], 0x1B
        jmp int10_return

; state_word: the word AX to ES:DI as two byte stores, DI += 2. Kept: everything but DI.
state_word:
        stosb
        xchg al, ah
        stosb
        xchg al, ah
        ret

; mode_state: the AH=1Bh bytes 27h-2Ah of the current mode (B1B-7 to B1B-9) from its std_modes
; row (TM_STATE, modes.inc): CX = the colours (0 monochrome), DL = the pages, DH = the scan line
; code (00h 200, 01h 350, 02h 400, 03h 480 lines). A text mode has three line counts, so its code
; comes from the CRTC: 350 displayed lines (CR12 with CR07 bits 1, 6; Ferraro 10.4.21, 10.4.8)
; are 01h, 480 (VESA 108h, 10Ch) 03h; 400 lines with double scanning (CR09 bit 7; Ferraro
; 10.4.10) show 200 lines, 00h; others 02h. All 0 in a mode this ROM does not set.
; In: DS = 0040h. Clobbers: AX, BX.
mode_state:
        push di
        xor cx, cx
        xor dx, dx
        call current_mode_row
        jc .done
        mov al, [cs:di+TM_STATE]
        mov cl, al
        and cl, 0x03
        mov dl, 1
        shl dl, cl              ; DL = the pages
        mov dh, al
        shr dh, 2
        and dh, 0x03            ; DH = the scan line code of a graphics mode
        xor cx, cx
        shr al, 4
        jz .lines               ; CX = 0: monochrome
        mov cl, al
        mov ax, 1
        shl ax, cl
        mov cx, ax              ; CX = 2^(bits 7-4) colours
.lines: test byte [cs:di+TM_FLAGS], TM_GRAPHICS
        jnz .done
        mov al, 0x07
        call cr_get             ; AH = CR07: bit 1 = line count bit 8, bit 6 = bit 9
        mov bh, ah
        and bh, 0x02
        shr bh, 1
        and ah, 0x40
        shr ah, 5
        or bh, ah
        mov al, 0x12
        call cr_get
        mov bl, ah              ; BX = the last displayed line
        mov dh, 0x01
        cmp bx, 350 - 1
        je .done
        mov dh, 0x03            ; 480 lines: the VESA text modes 108h and 10Ch
        cmp bx, 480 - 1
        je .done
        mov al, 0x09
        call cr_get
        mov dh, 0x02
        test ah, 0x80
        jz .done
        mov dh, 0x00
.done:  pop di
        ret

; save_ptr_state: AL = the AH=1Bh byte 32h (B1B-14; RBIL #00043): a bit for each table a
; program has installed through 0040:00A8h: 1 dynamic save area, 2 alphanumeric font override,
; 3 graphics font override, 4 user palette profile, 5 a DCC table other than the ROM's; bit 0 a
; 512-character set (two character blocks shown). 00h with the ROM's own tables. In: CL = 0 when
; one character block shows all 256 characters, DS = 0040h. Clobbers: AX, SI.
save_ptr_state:
        push es
        xor al, al
        or cl, cl
        jz .dyn
        or al, 0x01
.dyn:   les si, [BDA_SAVE_PTR]
        cmp dword [es:si+SPT_DYN_SAVE], 0
        je .alpha
        or al, 0x02
.alpha: cmp dword [es:si+SPT_ALPHA], 0
        je .gfx
        or al, 0x04
.gfx:   cmp dword [es:si+SPT_GRAPHICS], 0
        je .two
        or al, 0x08
.two:   les si, [es:si+SPT_SECONDARY]
        cmp dword [es:si+SP2_PROFILE], 0
        je .dcc
        or al, 0x10
.dcc:   cmp word [es:si+SP2_DCC], dcc_table
        jne .own
        cmp word [es:si+SP2_DCC+2], ROMSEG
        je .done
.own:   or al, 0x20
.done:  pop es
        ret
