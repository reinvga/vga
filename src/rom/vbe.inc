; vbe.inc - INT 10h AH=4Fh, the VESA BIOS Extension (VBE) 1.2: 4F00h controller information,
; 4F01h mode information, 4F02h set a VESA mode, 4F05h the memory window and its far entry (the
; window function); and the data of VESA mode 101h, the one VESA mode of milestone 4
; (cleanroom/milestone-calls.md: Chris's 3D Benchmark at 640x480).
;
; For a newcomer: a VGA reaches its memory through a 64 KB window at A0000h, enough for 320x200 at
; a byte a pixel (mode 13h) but not for 640x480 (307200 bytes). VBE gives such modes numbers of
; 100h and up and lets a program move the window over video memory one bank at a time (VBE 1.2,
; standards/vesa/vbe12.txt: 4 mode numbers, 5 windows, 6 the functions; VBE 2.0 4.2-4.3 for the
; two information blocks, the same layout in 1.2). On the Trio64 the window is the "enhanced"
; memory mapping, CR31 bit 3, with the bank in CR6A (CR31 bit 0); the older bank fields CR35 bits
; 3-0 and CR51 bits 3-2 count when CR6A is 0 (T32/64 CR31, CR35, CR51, CR6A). The mode set itself is
; modeset.inc's: VESA mode 101h is this ROM's mode 40h there (modes.inc, vesa_101_row).
;
; What this ROM offers (spec C, milestones 1-4):
;   4F00h  the VbeInfoBlock: version 1.2, the mode list 101h only (VBE-10, VBE-20 to VBE-27)
;   4F01h  the ModeInfoBlock of 101h, and of 100h, which is listed nowhere and not settable (D0 =
;          0; decision Q100): VBE-30 to VBE-37
;   4F02h  set 101h, banked (VBE-40 to VBE-47); AH=00h AL=40h sets the same mode (VBE-45)
;   4F05h  set or get the bank of window A, in mode 101h only (VBE-50 to VBE-57); the window
;          function does the same by a far call
;   others AX = 0100h: AL is not 4Fh, the function is not supported (VBE-1, VBE-3); this covers
;          4F03h and 4F04h, which milestone 4 does not take
; The status (VBE-1): AX = 004Fh success, 014Fh failure, and a failed call changes nothing
; (VBE-2). The int10 frame gives every register a function does not name back as the caller gave
; it (CONV-4, spec C "General rule"); no function here enables interrupts (VBE-4).
;
; The two information blocks are written a byte at a time where they may cross the end of the
; caller's segment: a 256-byte buffer at ES:FF80h goes on at ES:0000h, as the 16-bit offset wraps
; (a word or dword write across FFFFh would fault on a 386 or later, i486 PRM, real-address mode).
;
; Routines: i10_vbe (the dispatch), vbe_info, vbe_mode_info, vbe_set_mode, vbe_window,
; vbe_window_far (the window function), window_ctl, vram_blocks, vbe_block.

VBE_LIST_END equ 0xFFFF         ; ends the mode list (VBE-25)

; ---------------------------------------------------------------------------
; AH=4Fh: the function in AL.
; ---------------------------------------------------------------------------
i10_vbe:
        movzx bx, byte [bp+CALLER_AL]
        cmp bl, VBE_LAST
        ja vbe_unsupported
        add bx, bx
        jmp [cs:vbe_table+bx]

vbe_table:
        dw vbe_info             ; 00h
        dw vbe_mode_info        ; 01h
        dw vbe_set_mode         ; 02h
        dw vbe_unsupported      ; 03h: not in milestones 1-4 (VBE-3)
        dw vbe_unsupported      ; 04h: not in milestones 1-4 (VBE-3)
        dw vbe_window           ; 05h
VBE_LAST equ ($ - vbe_table) / 2 - 1
        dw 0                    ; not an entry: the table's end for src/emu/codemap.py

; The three ends of a VBE function.
vbe_unsupported:
        mov word [bp+CALLER_AX], 0x0100 ; AL = 00h, not 4Fh: not supported (VBE-3)
        jmp int10_return
vbe_fail:
        mov word [bp+CALLER_AX], 0x014F ; supported, failed (VBE-1)
        jmp int10_return
vbe_ok:
        mov word [bp+CALLER_AX], 0x004F ; supported, done (VBE-1)
        jmp int10_return

; ---------------------------------------------------------------------------
; 4F00h (VBE 1.2 6.2): the VbeInfoBlock, 256 bytes at ES:DI, whatever signature the caller put in
; it (VBE-21: a 1.2 BIOS writes no 512-byte VBE 2.0 block). Works in every mode and changes no
; video state (VBE-27).
; ---------------------------------------------------------------------------
vbe_info:
        mov si, vbe_info_head
        mov cx, VBE_INFO_HEAD
        call vbe_block
        call vram_blocks        ; 12h: TotalMemory, the 64 KB blocks found at POST (VBE-26)
        mov [es:di+0x12], al
        mov [es:di+0x13], ah
        jmp vbe_ok

; ---------------------------------------------------------------------------
; 4F01h (VBE 1.2 6.3): the ModeInfoBlock of mode CX, 256 bytes at ES:DI. CX = 0100h or 0101h, bit
; 15 accepted too (VBE-30, project extension); any other number, or reserved bits 9-14 set: AX =
; 014Fh and the buffer untouched. The two modes differ in YResolution (400, 480), the pages and
; D0: 100h is never settable here (VBE-31, decision Q100), 101h when one image fits (VBE-11; it
; always does in the 1, 2 and 4 MB of a Trio64). NumberOfImagePages: the complete images in
; video memory minus 1, at most 255 (VBE-34).
; ---------------------------------------------------------------------------
vbe_mode_info:
        mov ax, [bp+CALLER_CX]
        and ah, 0x7F
        mov bx, 400
        cmp ax, 0x0100
        je .mode
        mov bx, 480
        cmp ax, 0x0101
        jne vbe_fail
.mode:  push ax
        mov si, vbe_mode_head
        mov cx, VBE_MODE_HEAD
        call vbe_block
        mov [es:di+0x14], bl    ; 14h: YResolution
        mov [es:di+0x15], bh
        call vram_blocks
        movzx eax, ax
        shl eax, 16             ; EAX = the installed memory in bytes
        movzx ecx, bx
        imul ecx, ecx, 640      ; ECX = one image: BytesPerScanLine x YResolution
        xor edx, edx
        div ecx                 ; EAX = the complete images
        pop cx
        mov bl, VBE_ATTR_101    ; 00h: ModeAttributes (VBE-31)
        cmp cx, 0x0100
        jne .fit
        mov bl, VBE_ATTR_100
.fit:   sub eax, 1
        jae .pages
        and bl, 0xFE            ; no complete image: not supported (VBE-12)
        xor eax, eax
.pages: cmp eax, 255
        jbe .put
        mov al, 255
.put:   mov [es:di+0x1D], al    ; 1Dh: NumberOfImagePages
        mov [es:di+0x00], bl
        jmp vbe_ok

; ---------------------------------------------------------------------------
; 4F02h (VBE 1.2 6.4): set mode BX bits 8-0; bit 15 = 1 keeps video memory; bits 14-9 reserved.
; Only BX = 0101h or 8101h sets a mode (VBE-41); anything else, 0100h included (Q100): AX = 014Fh,
; nothing changed (VBE-2). The mode set is the AH=00h one of mode 40h (modeset.inc), which also
; keeps or clears the memory and sets 0040:0087h bit 7 as the bit 15 says (VBE-43).
; ---------------------------------------------------------------------------
vbe_set_mode:
        mov bx, [bp+CALLER_BX]
        mov ax, bx
        and ah, 0x7F
        cmp ax, 0x0101
        jne vbe_fail
        mov al, VESA_101
        test bh, 0x80
        jz .set
        or al, VIDEO_CTL_KEEP_MEM       ; AL bit 7: keep memory, as AH=00h takes it (B00-4)
.set:   call set_mode
        jmp vbe_ok

; ---------------------------------------------------------------------------
; 4F05h (VBE 1.2 6.7): BH = 00h set window BL to the bank DX, 01h get its bank into DX. The work
; is window_ctl's; a refusal is AX = 014Fh with nothing changed.
; ---------------------------------------------------------------------------
vbe_window:
        mov bx, [bp+CALLER_BX]
        mov dx, [bp+CALLER_DX]
        call window_ctl
        jc vbe_fail
        mov [bp+CALLER_DX], dx  ; the bank after a get; a set gives DX back as it came
        jmp vbe_ok

; vbe_window_far: the window function, WinFuncPtr of 4F01h (VBE-37, VBE-56): a far CALL with BH,
; BL, DX as for 4F05h, returning by RETF. AX = 004Fh or 014Fh, as 4F05h (VBE-56 allows it; VBE
; 1.2 callers take AX as destroyed), DX = the bank after a get; every other register is kept, and
; it works with any DS and ES and leaves IF alone. The window cannot report an error to a VBE
; 1.2 caller: a bank out of range leaves CR6A as it is (VBE-54, open question 9).
vbe_window_far:
        call window_ctl
        mov ax, 0x004F
        jnc .done
        mov ax, 0x014F
.done:  retf

; window_ctl: what 4F05h and the window function do (VBE-50 to VBE-57). Only in mode 101h (VBE-6,
; VBE-57) and only window A, BL = 00h (VBE-50: there is no window B, VBE-32).
;   set (BH = 00h): DX below the installed banks (VBE-51, VBE-54); CR6A bits 5-0 = DX, bits 7-6
;       kept; for bank 0 also CR35 bits 3-0 and CR51 bits 3-2 = 0, as a program may have banked
;       through them itself, and they count while CR6A is 0 (VBE-53)
;   get (BH = 01h): CR6A bits 5-0 when not 0, else CR35 bits 3-0 with CR51 bits 3-2 as bits 5-4
;       (VBE-55): the bank a program set through either is found
; The CRTC index and the CR38/CR39 keys come back as found (VBE-5, CONV-8, CONV-9); the sequencer
; is not touched. Programs call the window function per 64 KB of drawing, so it does only what it
; needs: no SR08 key, one read-modify-write per register.
; In: BH, BL, DX. Out: CF = 0 and DX = the bank (a get) or as it came (a set); CF = 1 refused,
; nothing changed. Any DS, ES. Kept: everything but AX, DX.
window_ctl:
        push ds
        push word BDA_SEG
        pop ds
        cmp byte [BDA_MODE], VESA_101
        pop ds
        jne .refuse
        test bl, bl
        jnz .refuse
        cmp bh, 1
        ja .refuse
        je .open
        call vram_blocks
        cmp dx, ax
        jae .refuse
.open:  push bx
        push cx
        mov cx, dx              ; CX = the bank
        call crtc_port
        in al, dx
        push ax                 ; the CRTC index as found
        mov al, 0x38
        call cr_get
        push ax                 ; CR38 and CR39 as found
        mov al, 0x39
        call cr_get
        push ax
        SET_CR 0x38, 0x48       ; CR35 needs CR38 open, CR51 and CR6A CR39 (T32/64 11.2.1)
        SET_CR 0x39, 0xA5
        test bh, bh
        jnz .get
        MOD_CR 0x6A, 0x3F, cl
        test cx, cx
        jnz .close
        MOD_CR 0x35, 0x0F, 0x00
        MOD_CR 0x51, 0x0C, 0x00
        jmp .close
.get:   mov al, 0x6A
        call cr_get
        and ah, 0x3F
        movzx cx, ah            ; (MOVZX leaves the flags of the AND)
        jnz .close
        mov al, 0x35
        call cr_get
        and ah, 0x0F
        mov cl, ah
        mov al, 0x51
        call cr_get
        and ah, 0x0C
        shl ah, 2
        or cl, ah
.close: pop ax
        mov al, 0x39
        call cr_set
        pop ax
        mov al, 0x38
        call cr_set
        pop ax
        call crtc_port
        out dx, al
        mov dx, cx
        pop cx
        pop bx
        clc
        ret
.refuse:
        stc
        ret

; ---------------------------------------------------------------------------
; vram_blocks: AX = the installed video memory in 64 KB blocks, from the size code POST wrote to
; CR36 bits 7-5 (POST-14 to POST-17; T64-MEM-5: 000b 4 MB, 100b 2 MB, 110b 1 MB, 111b 0.5 MB on a
; Trio32; a reserved code counts as 1 MB, the smallest Trio64 size, project choice). CR36 needs
; the CR38 key; the CRTC index and CR38 come back as found (CONV-8, CONV-9). Any DS.
; Kept: everything but AX.
; ---------------------------------------------------------------------------
vram_blocks:
        push bx
        push dx
        call crtc_port
        in al, dx
        push ax                 ; the CRTC index as found
        mov al, 0x38
        call cr_get
        push ax                 ; CR38 as found
        SET_CR 0x38, 0x48
        mov al, 0x36
        call cr_get
        shr ah, 5
        movzx bx, ah
        pop ax
        mov al, 0x38
        call cr_set
        pop ax
        out dx, al
        movzx ax, byte [cs:vram_size_blocks+bx]
        pop dx
        pop bx
        ret

; vbe_block: an information block of 256 bytes at the caller's ES:DI: the CX bytes at CS:SI, then
; 00h to the end (VBE12 6.3 notes: unused fields zero, exactly 256 bytes; VBE-21). Byte moves, so
; a buffer that crosses the end of its segment wraps as the caller's offsets do (above).
; Out: ES:DI = the caller's buffer. Clobbers: AX, CX, SI.
vbe_block:
        mov es, [bp+CALLER_ES]
        mov di, [bp+CALLER_DI]
        push di
        push ds
        push cs
        pop ds
        mov ax, 256
        sub ax, cx
        rep movsb
        pop ds
        mov cx, ax
        xor al, al
        rep stosb
        pop di
        ret

; ---------------------------------------------------------------------------
; The data (in the mode data section, s3trio64.asm).
; ---------------------------------------------------------------------------
section modedata

; The installed 64 KB blocks by the CR36 bits 7-5 code (vram_blocks).
vram_size_blocks:
        db 64, 16, 16, 16, 32, 16, 16, 8

; The VbeInfoBlock up to TotalMemory (VBE 1.2 6.2); vbe_info puts TotalMemory in, the 236
; reserved bytes are 00h.
vbe_info_head:
        db "VESA"               ; 00h: VESASignature (VBE-22)
        dw 0x0102               ; 04h: VESAVersion 1.2 (VBE-22)
        dw vbe_oem_string, ROMSEG       ; 06h: OEMStringPtr (VBE-23)
        dd 0                    ; 0Ah: Capabilities: a 6-bit DAC, fixed (VBE-24)
        dw vbe_mode_list, ROMSEG        ; 0Eh: VideoModePtr, the list in the ROM (VBE-25)
VBE_INFO_HEAD equ $ - vbe_info_head     ; 12h: TotalMemory follows

; The OEM string: this ROM's own words, naming the chip maker and the chip (VBE-23, open question
; 3: programs look for "Trio64" and "S3" in it; ROM-10).
vbe_oem_string:
        db "reinVGA S3 Trio64", 0

; The mode list (VBE-10, VBE-25): 101h; 100h is not listed (Q100).
vbe_mode_list:
        dw 0x0101, VBE_LIST_END

; The ModeInfoBlock of 101h up to DirectColorModeInfo (VBE 1.2 6.3; offsets of VBE 2.0 4.3 and
; VGADOC VESA.TXT, spec C "Sources disagree"); vbe_mode_info puts in the attributes, YResolution
; and the pages of the mode asked for, the reserved bytes 28h-FFh are 00h.
VBE_ATTR_101 equ 0x1B           ; D0 supported, D1 extended information, D3 colour, D4 graphics;
VBE_ATTR_100 equ 0x1A           ;   D2 = 0: the BIOS text output does not draw in them (VBE-31)
vbe_mode_head:
        dw VBE_ATTR_101         ; 00h: ModeAttributes
        db 0x07                 ; 02h: WinAAttributes: there, readable, writeable (VBE-32)
        db 0x00                 ; 03h: WinBAttributes: no window B
        dw 64                   ; 04h: WinGranularity, KB: CR6A counts 64 KB pages (T32/64 CR6A)
        dw 64                   ; 06h: WinSize, KB: the fixed 64 KB map (T32/64 CR31 bit 3)
        dw 0xA000               ; 08h: WinASegment
        dw 0x0000               ; 0Ah: WinBSegment
        dw vbe_window_far, ROMSEG       ; 0Ch: WinFuncPtr, never 0 (VBE-37)
        dw 640                  ; 10h: BytesPerScanLine (MODE-125)
        dw 640                  ; 12h: XResolution
        dw 480                  ; 14h: YResolution
        db 8                    ; 16h: XCharSize (VBE-33)
        db 16                   ; 17h: YCharSize: the 8x16 font divides 400 and 480 (VBE-33)
        db 1                    ; 18h: NumberOfPlanes
        db 8                    ; 19h: BitsPerPixel
        db 1                    ; 1Ah: NumberOfBanks: no scan line banks
        db 0x04                 ; 1Bh: MemoryModel: packed pixel
        db 0                    ; 1Ch: BankSize
        db 0                    ; 1Dh: NumberOfImagePages (put in, VBE-34)
        db 1                    ; 1Eh: reserved, always 1 in VBE 1.2
        times 8 db 0            ; 1Fh-26h: no colour fields in a packed mode (VBE-35)
        db 0                    ; 27h: DirectColorModeInfo (VBE-36)
VBE_MODE_HEAD equ $ - vbe_mode_head
%if VBE_MODE_HEAD != 0x28
%error "vbe_mode_head: the ModeInfoBlock fields end at 27h"
%endif

; The standard registers of mode 101h in the layout of a video parameter table entry (PT_*,
; defs.inc), so modeset.inc loads them as it loads a standard mode (mode_entry). The values follow
; spec B's derivation for DMT 640x480 at 60 Hz (the timing table, MODE-104 to MODE-117): in
; character clocks of 8 pixels HT = 100, HA = 80, sync 82-94, blank 80-98; in lines total 525,
; active 480, sync 490-492, blank 479-524. The sequencer, attribute and graphics controller values
; are MODE-133's 256-colour set.
; The blank ends at HT - 2, not at HT - 1 as MODE-112 says (project choice, issue #50): on the
; 764-P card the 6-bit blank end of HT - 1 (23h) never matched in the line's last character
; clock, so blanking ran on into the next line up to character clock 35 and the left 280 pixels
; stayed black (VBESHOW 101, PC Player Benchmark, Chris's 3D Benchmark). With HT - 2 (22h) the
; card shows all 640 pixels; it is the end every standard mode with HT = 100 has (VGATEST, CR03 =
; 82h with CR05 bit 7 = 1). 86Box shows either value in full.
vesa_101_parms:
        db 80                   ; 00h: columns, 640 / 8 (VBE-45)
        db 29                   ; 01h: rows - 1, 480 / 16 - 1 (VBE-45)
        db 16                   ; 02h: character height, YCharSize (VBE-33)
        dw 0                    ; 03h: page length: 307200 bytes do not fit the word (project
                                ;   choice: 0; 4F01h reports the pages)
        db 0x01, 0x0F, 0x00, 0x0E       ; 05h: SR01-SR04: 8-dot clock, every plane, chain 4
                                        ;   (MODE-108, MODE-133)
        db 0xEF                 ; 09h: MISC: 2Fh, negative HSYNC and VSYNC (MODE-106); clock
                                ;   select 3, the DCLK of SR12/SR13 (mode_101_sr, MODE-119)
        db 0x5F                 ; CR00: horizontal total, HT - 5 (MODE-111)
        db 0x4F                 ; CR01: display end, HA - 1
        db 0x50                 ; CR02: blank start, HA (MODE-112)
        db 0x82                 ; CR03: blank end bits 4-0 of HT - 2 (98 = 62h; above), bit 7 = 1
        db 0x52                 ; CR04: sync start, 82
        db 0x9E                 ; CR05: blank end bit 5 in bit 7; sync end bits 4-0 of 94
        db 0x0B                 ; CR06: vertical total, 525 - 2 = 20Bh (MODE-115)
        db 0x3E                 ; CR07: overflow: total bit 9, display end bit 8, sync start
                                ;   bit 8, blank start bit 8, line compare bit 8
        db 0x00                 ; CR08: no preset row scan (MODE-117)
        db 0x40                 ; CR09: line compare bit 9; one scan line a row (MODE-116, -117)
        db 0x00, 0x00           ; CR0A, CR0B: no cursor (MODE-117)
        db 0x00, 0x00           ; CR0C, CR0D: display start 0 (MODE-128)
        db 0x00, 0x00           ; CR0E, CR0F: cursor location
        db 0xEA                 ; CR10: vertical sync start, 490 = 1EAh
        db 0x8C                 ; CR11: sync end bits 3-0 of 492; CR00-CR07 protected (MODE-117)
        db 0xDF                 ; CR12: display end, 479 = 1DFh
        db 0x50                 ; CR13: offset, 640 bytes in doublewords (MODE-125)
        db 0x00                 ; CR14: underline location (MODE-117)
        db 0xDF                 ; CR15: blank start, 479
        db 0x0C                 ; CR16: blank end, bits 7-0 of 524
        db 0xE3                 ; CR17: mode control (MODE-117)
        db 0xFF                 ; CR18: line compare 7FFh, no split screen (MODE-116)
        db 0x00, 0x01, 0x02, 0x03, 0x04, 0x05, 0x06, 0x07       ; AR00-AR0F: the identity
        db 0x08, 0x09, 0x0A, 0x0B, 0x0C, 0x0D, 0x0E, 0x0F       ;   palette (MODE-133)
        db 0x41, 0x00, 0x0F, 0x00       ; AR10-AR13: graphics, 8-bit colour; black overscan;
                                        ;   every plane; no panning (MODE-133)
        db 0x00, 0x00, 0x00, 0x00, 0x00 ; GR00-GR04 (MODE-133)
        db 0x40, 0x05, 0x0F, 0xFF       ; GR05-GR08: 256-colour shift, graphics at A0000h
%if $ - vesa_101_parms != PT_ENTRY_SIZE
%error "vesa_101_parms: one parameter table entry"
%endif
section .text
