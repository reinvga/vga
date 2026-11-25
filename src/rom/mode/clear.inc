; mode/clear.inc - the clear of video memory at a mode set (B00-5), for every memory model:
; the text buffer, the CGA buffer, the 64 KB of a planar or 256-colour mode, and all of video
; memory in a VESA graphics mode: by the graphics engine, or bank by bank by the CPU when the
; engine does not finish (Ferraro 6.4, 7.4; T32/64 CR6A, 13.3.3.3). The order of the mode set is
; in mode/modeset.inc.
;
; Routines: clear_buffer, engine_clear, engine_abort, engine_idle, port_words.

; clear_buffer: erase video memory as the mode needs (B00-5). A text mode: the buffer's 32 KB to
; blanks 0720h (space, light grey on black), B800:0000-7FFF, or B000:0000-7FFF in mode 07h. A
; CGA graphics mode (04h-06h): B800:0000-7FFF to 00h, pixel value 0. A planar mode: all four
; planes of A000:0000-FFFF to 00h, pixel value 0; the entry's SR02 = 0Fh (every plane), GR05 =
; 00h (write mode 0), GR01 = GR03 = 00h and GR08 = FFh are loaded by now, so each byte written
; goes into the four planes as it is (Ferraro 10.5). Mode 13h: A000:0000-FFFF
; to 00h the same way; with chain 4 (the entry's SR04 = 0Eh) each byte goes to the plane of its
; address bits 1-0, so the 64 KB written are every pixel of the screen and more.
; A VESA graphics mode: all of video memory to 00h (VBE-43: project choice, all M bytes, so the
; pages off the screen are clean too), by one graphics engine fill (engine_clear below; MODE-151:
; the engine writes memory inside the chip, about 10 ms for 2 MB on both 764 cards against 151 ms
; for the CPU loop, ENGPOC, 25 November 2026). When the engine does not finish, the CPU clears
; it: every 64 KB bank in turn through the window at A0000h (CR6A, CR31 bit 0 = 1 by now; bits 3
; and 6 in the packed and direct colour modes, not in the planar ones, whose window wrapped at
; 256 KB with either on the cards, issue #99), and bank 0 in the window again at the end
; (MODE-128). In a planar mode a window holds 64 KB of each plane, 256 KB of video memory, 4 of
; CR6A's 64 KB pages (T32/64 CR6A: the pages count video memory; spec C 4 of #200 as VALIDATE's
; planar pages test has it): the bank goes up by 4, and every byte written goes to the four
; planes as above; REP STOSD as for every clear (i486 PRM: about a dword per clock plus the bus).
; A VESA text mode clears its 32 KB buffer as the standard text modes do: the font is in plane 2
; by now (project choice). The standard modes keep the CPU clear: 32 to 64 KB, where the engine
; gains about a millisecond and in mode 12h was slower (ENGPOC: 5 ms against 2 ms).
; Clobbers: EAX, ECX, DI.
clear_buffer:
        call current_mode_row
        test byte [cs:di+TM_FLAGS], TM_VESA
        jz .std
        test byte [cs:di+TM_FLAGS], TM_GRAPHICS
        jnz .vesa
.std:   push es
        mov cx, 0x8000 / 4      ; 32 KB: the text and CGA buffers
        test byte [cs:di+TM_FLAGS], TM_GRAPHICS
        jz .text
        xor eax, eax            ; pixel value 0
        push word 0xB800
        pop es
        test byte [cs:di+TM_FLAGS], TM_CGA
        jnz .fill
        push word 0xA000        ; planar and 13h: the 64 KB at A0000h
        pop es
        mov cx, 0x10000 / 4
        jmp .fill
.text:  call text_seg
        mov es, ax
        mov eax, 0x07200720     ; blanks
.fill:  xor di, di
        rep stosd
        pop es
        ret
.vesa:  push es
        push bx
        push dx
        push si
        call engine_clear
        jnc .done               ; the engine cleared it
        mov bl, 1               ; BL = the CR6A pages a window holds
        test byte [cs:di+TM_FLAGS], TM_PLANAR
        jz .pages
        mov bl, 4
.pages: call vram_blocks        ; AX = the 64 KB pages (vbe/vbe.inc)
        mov dx, ax
        push word 0xA000
        pop es
        xor ah, ah              ; AH = the bank
.bank:  mov al, 0x6A
        call cr_set
        push ax
        xor eax, eax
        xor di, di
        mov cx, 0x10000 / 4
        rep stosd
        pop ax
        add ah, bl
        cmp ah, dl
        jb .bank
        SET_CR 0x6A, 0x00
.done:  pop si
        pop dx
        pop bx
        pop es
        ret

; engine_clear: all of video memory to 00h by one graphics engine rectangle fill (T32/64 13.3.3.3
; and the registers of section 18; primary extract trio32-64-enhanced-mode-graphics-engine.md).
; The engine sees memory as lines of the CR50 width: CR50 = 00h makes them 1024 pixels of 1 byte
; (CR31 bit 1 is 0 in every mode, so not 2048), 64 lines a 64 KB block, and a fill 1024 wide and
; (blocks x 64) lines high from 0,0 covers all of memory, at most 4096 lines (4 MB), the reach of
; the 12-bit height. The destination MB fields (MULT_MISC2 bits 2-0, MULT_MISC bits 1-0) are left
; at 0: on both 2 MB 764 cards a fill reached the 2nd MB by its lines only and ignored them (ENGMB,
; 25 November 2026). The engine draws only in enhanced mode (T32/64 11.4.2), so a planar mode,
; which runs with 4AE8h = 0000h (MODE-146), gets 0001h for the fill; the screen is off (MODE-140).
; Each step waits for the engine to be idle first (ENG-3), with a bound (POST-33); if it never is,
; the engine is reset (42E8h bits 15-14 = 10b, then 01b, POST-30) and CF = 1, for the CPU clear.
; Every command has bit 0 = 1 (T64-ENG-1); BEE8h index D and E are written before it (POST-32,
; ENG-1). Afterwards CR50 is the mode's again, and a planar mode has 4AE8h = 0000h and CR40 bit 0
; = 0 again (MODE-146, MODE-149); a packed or direct colour mode keeps CR40 bit 0 = 1 (MODE-132).
; In: DI = the mode's row, DS = 0040h. Out: CF = 1 when the engine did not finish.
; Clobbers: EAX, BX, ECX, DX, SI.
engine_clear:
        MOD_CR 0x40, 0x00, 0x01 ; the engine registers open
        mov al, 0x50
        call cr_get
        push ax                 ; AH = CR50 as the mode set it
        SET_CR 0x50, 0x00       ; 1024 pixels a line, 1 byte a pixel (T32/64 CR50)
        test byte [cs:di+TM_FLAGS], TM_PLANAR
        jz .idle
        OUTW S3_ADV_FUNC, 0x0001
.idle:  call engine_idle
        jc .reset
        mov si, engine_fill_regs
        call port_words
        call engine_idle        ; the FIFO empty again before the next writes (8 slots on the
        jc .reset               ;   Trio32, T32/64 9AE8h)
        call vram_blocks
        shl ax, 6               ; 64 lines of 1024 bytes a 64 KB block
        dec ax                  ; MIN_AXIS_PCNT: the lines - 1, BEE8h index 0 (bits 15-12 = 0)
        mov dx, S3_MULTIFUNC
        out dx, ax
        mov si, engine_fill_cmd
        call port_words
        call engine_idle
        jnc .back
.reset: call engine_abort
.back:  pop ax
        pushf
        mov al, 0x50
        call cr_set             ; CR50 back
        test byte [cs:di+TM_FLAGS], TM_PLANAR
        jz .ret
        OUTW S3_ADV_FUNC, 0x0000
        call engine_close       ; CR40 bit 0 = 0 once idle (post/s3state.inc)
.ret:   popf
        ret

; engine_abort: reset an engine that did not go idle (42E8h bits 15-14 = 10b, then 01b; interrupts
; off, their status cleared; POST-30). Out: CF = 1. Clobbers: AX, DX.
engine_abort:
        OUTW S3_SUBSYS_CTRL, 0x800F
        OUTW S3_SUBSYS_CTRL, 0x400F
        stc
        ret

; engine_idle: wait until the engine is idle, 9AE8h bit 9 = 0 (ENG-3). CF = 1 when it is still
; busy after about 262144 units of PIT channel 0 (110 to 220 ms, hw/timer.inc pit_delay; a 4 MB
; fill takes about 20 ms) or 65536 reads, whichever comes first, so a stopped counter cannot hang
; it (POST-33, CONV-5). Clobbers: AX, BX, ECX, DX.
engine_idle:
        push si
        call pit_read
        mov bx, ax              ; BX = the last count
        mov ecx, 0x40000        ; ECX = the units left
        xor si, si              ; SI = the reads left (65536)
.poll:  mov dx, S3_GP_STAT
        in ax, dx
        test ah, 0x02           ; bit 9: busy (TEST clears CF)
        jz .done
        call pit_read
        mov dx, bx
        sub dx, ax              ; DX = the units since the last read
        mov bx, ax
        movzx edx, dx
        sub ecx, edx
        jbe .late
        dec si
        jnz .poll
.late:  stc
.done:  pop si
        ret

; port_words: OUT DX, AX for each (port, word) at CS:SI, up to a port 0. Clobbers: AX, DX, SI.
port_words:
        mov dx, [cs:si]
        test dx, dx
        jz .end
        mov ax, [cs:si+2]
        out dx, ax
        add si, 4
        jmp port_words
.end:   ret

; The fill's registers (T32/64 18, 13.3.3.3): the scissors 0-4095 (BEE8h index 1-4), FRGD_MIX
; always (PIX_CNTL, index A = 000h), both MB fields 0 (index D, E = 000h, the power-on values,
; POST-32), every plane written (WRT_MASK), FRGD_MIX: the colour source FRGD_COLOR with the mix
; NEW (0027h), colour 0; then 0,0, 1024 wide, and the command 40B1h: rectangle fill (bits 15-13 =
; 010b, bit 11 = 0), +Y +X (bits 7-5 = 101b), draw (bit 4), bit 0 = 1 (T64-ENG-1).
section modedata
engine_fill_regs:
        dw S3_MULTIFUNC, 0x1000, S3_MULTIFUNC, 0x2000, S3_MULTIFUNC, 0x3FFF, S3_MULTIFUNC, 0x4FFF
        dw S3_MULTIFUNC, 0xA000, S3_MULTIFUNC, 0xD000, S3_MULTIFUNC, 0xE000
        dw S3_WRT_MASK, 0xFFFF, S3_FRGD_MIX, 0x0027, S3_FRGD_COLOR, 0x0000, 0
engine_fill_cmd:
        dw S3_CUR_X, 0, S3_CUR_Y, 0, S3_MAJ_AXIS, 1023, S3_GP_STAT, 0x40B1, 0
section .text
