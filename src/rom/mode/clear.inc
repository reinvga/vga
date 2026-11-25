; mode/clear.inc - the clear of video memory at a mode set (B00-5), for every memory model:
; the text buffer, the CGA buffer, the 64 KB of a planar or 256-colour mode, and all of video
; memory, bank by bank, in a VESA graphics mode (Ferraro 6.4, 7.4; T32/64 CR6A). The order of
; the mode set is in mode/modeset.inc.
;
; Routines: clear_buffer.

; clear_buffer: erase video memory as the mode needs (B00-5). A text mode: the buffer's 32 KB to
; blanks 0720h (space, light grey on black), B800:0000-7FFF, or B000:0000-7FFF in mode 07h. A
; CGA graphics mode (04h-06h): B800:0000-7FFF to 00h, pixel value 0. A planar mode: all four
; planes of A000:0000-FFFF to 00h, pixel value 0; the entry's SR02 = 0Fh (every plane), GR05 =
; 00h (write mode 0), GR01 = GR03 = 00h and GR08 = FFh are loaded by now, so each byte written
; goes into the four planes as it is (Ferraro 10.5). Mode 13h: A000:0000-FFFF
; to 00h the same way; with chain 4 (the entry's SR04 = 0Eh) each byte goes to the plane of its
; address bits 1-0, so the 64 KB written are every pixel of the screen and more.
; A VESA graphics mode: all of video memory to 00h, every 64 KB bank of it in turn through the
; window at A0000h (CR6A, CR31 bit 0 = 1 by now; bit 3, the enhanced mapping, in the packed and
; direct colour modes, not in the planar ones, whose window wrapped at 256 KB with it on the card,
; issue #99), and bank 0 in the window again at the end (VBE-43: project choice, all M bytes, so
; the pages off the screen are clean too; MODE-128).
; In a planar mode a window holds 64 KB of each plane, 256 KB of video memory, 4 of CR6A's 64 KB
; pages (T32/64 CR6A: the pages count video memory; spec C 4 of #200 as VALIDATE's planar
; pages test has it): the bank goes up by 4, and every byte written goes to the four planes as
; above. A CPU loop over the window, not the graphics engine: both conform (MODE-151), and this
; one needs no engine state; REP STOSD as for every clear (i486 PRM: about a dword per clock plus
; the bus). A VESA text mode clears its 32 KB buffer as the standard text modes do: the font is
; in plane 2 by now (project choice).
; Clobbers: EAX, CX, DI.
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
        pop dx
        pop bx
        pop es
        ret
