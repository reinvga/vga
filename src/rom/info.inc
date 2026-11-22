; info.inc - INT 10h AH=12h (alternate select) and AH=1Ah (display combination code).
;
; Why these, though milestone 1 lists them as out of scope: a system BIOS asks them at POST to
; find out whether the card has a VGA BIOS of its own; with no answer it tries to set the card up
; itself (a mainboard's POST was seen turning the screen off and on with BL=36h). AX=1A00h is
; the usual VGA presence test (RBIL INT 10/AX=1A00h; Ferraro 9.5.1 "Testing for Adapters").
; Every subfunction not here returns as it came (B12-1, B1A-1).
; BL=20h installs the print-screen routine of prtsc.inc.
; Reading: Ferraro 11.13 (AH=12h, one section per BL), 11.15.1 (AH=1Ah), 9.4.6 (the DCC).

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
        cmp al, 0x34 - 0x30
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
; switch nibble 0040:0088h bits 3-0 = 8h (CGA emulation) or 9h (EGA). (200 lines set the
; 400-line mode until vgaparm.inc has the 200-line entries.) In: AH = the caller's AL.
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

; BL=32h (B12.32-1, B12.32-2; Ferraro 11.13.5): AL = 00h, 01h: video on, off, at once, through
; the S3 video subsystem enable register 46E8h: 08h (address decoders on) or 00h (off;
; T32/64 14.6, POST-2).
alt_video_enable:
        cmp ah, 0x01
        ja int10_return
        mov al, 0x08
        or ah, ah
        jz .out
        xor al, al
.out:   mov dx, S3_SUBSYS_ENABLE
        out dx, al
        jmp alt_done

; BL=33h (B12.33-1; Ferraro 11.13.6): AL = 00h, 01h: grey summing on, off for the next mode set;
; 0040:0089h bit 1 = 1, 0 (dac_rgb, palette.inc).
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
        les si, [BDA_SAVE_PTR]  ; the save pointer table
        les si, [es:si+0x10]    ; the secondary save pointer table
        les si, [es:si+0x02]    ; the DCC table
        mov ax, 0xFFFF
        movzx bx, byte [BDA_DCC_INDEX]
        cmp bl, [es:si]
        jae .set                ; past the end: unknown
        add bx, bx
        mov ax, [es:si+4+bx]    ; AL = active, AH = alternate
.set:   mov [bp+CALLER_BX], ax
        mov byte [bp+CALLER_AL], 0x1A
        jmp int10_return
