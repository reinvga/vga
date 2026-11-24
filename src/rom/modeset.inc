; modeset.inc - INT 10h AH=00h (set video mode) for the standard VGA modes 00h-07h and 0Dh-13h,
; and AH=0Fh (get mode).
;
; A newcomer's map of a VGA mode set: every standard mode is one 64-byte entry of the video
; parameter table (tables.inc, PT_* in defs.inc): the values of the miscellaneous output register
; and of the sequencer, CRT controller, attribute controller and graphics controller registers,
; plus the text geometry for the BIOS data area. Setting a mode is writing those registers in a
; safe order (screen off, sequencer held in reset around MISC), loading the colour palette (DAC)
; and, in a text mode, the font into plane 2, clearing the screen, and filling the BIOS data area.
; Last come the optional tables a program may have installed through 0040:00A8h: the dynamic
; save area gets a copy of the palette registers, and font and palette overrides that list the
; mode replace the defaults (Ferraro 9.2.2; RBIL MEM 0040:00A8h).
; Reading: Ferraro 11.2.1 (AH=00h) and chapter 10 (the registers, one section each); chapter 6
; (text modes: 6.4 display memory and planes, 6.5 the text modes, 6.7 fonts); chapter 7 (graphics
; modes: 7.4.10-7.4.14 the planar modes, four planes behind A0000h, 8 pixels a byte); RBIL INT
; 10/AH=00h.
; The S3 chip adds its own registers, which must be put back to VGA values (T32/64 12.1 "VGA
; Compatibility"; spec B, "Return to a standard VGA mode").
;
; The same mode set also sets the VESA modes (4F02h, or AH=00h with the ROM's own numbers 40h-55h
; and 6Ah; spec B, spec C VBE-44/VBE-45, vesaparm.py): the standard registers of each are one
; entry in the parameter table's layout (vesaparm.inc), its S3 registers a common list (below)
; and a list of its own, and the clear of a graphics one covers all of video memory through the
; banked window.
;
; The rules: bios-rules B00-n (AH=00h), MODE-1 to MODE-16, TAB-13 to TAB-15; spec B MODE-104 to
; MODE-149 for the S3 registers, the VESA modes' timings and the order of the programming.
;
; Every standard graphics mode (MODE-1): the CGA modes 04h-06h, the EGA and VGA planar modes
; 0Dh-12h and the 256-colour mode 13h. AH=00h programs their parameter table entry, palette, INT
; 43h font, video memory and BIOS data area as the B00 rules say; the text calls draw in all of
; them (gfx.inc), and AH=0Ch/0Dh set and read their pixels (pixel.inc).

; The modes and their memory models: modes.inc (std_modes). The routines here, in the order of
; a mode set: i10_set_mode, set_mode, program_mode; mode_entry, load_regs, load_seq_misc,
; load_crtc, load_attr, clear_buffer, mode_bda; the optional tables of 0040:00A8h,
; override_get and override2_get. The palette steps are in modepal.inc, the font steps in
; font.inc.
;
; Speed: a mode set is mostly port writes, the slowest thing the BIOS does (regs.inc), so the
; register blocks go out as one 16-bit OUT per register (index and data together) and the S3
; tables select the CRTC port once (reg_table). Everything else here runs once per mode set and
; is written plainly.

; ---------------------------------------------------------------------------
; AH=00h: set mode AL (bits 6-0); AL bit 7 = 1 keeps video memory (B00-1, B00-4).
; ---------------------------------------------------------------------------
i10_set_mode:
        mov al, [bp+CALLER_AL]
        and al, 0x7F
        call mode_row
        jc int10_return         ; not a mode of std_modes: returns as it came
        test byte [cs:di+TM_FLAGS], TM_VESA
        jz .set
        call vesa_fits          ; a VESA mode whose picture does not fit: returns as it came, as
        jc int10_return         ;   4F02h refuses it (spec C VBE-12; project choice for AH=00h)
.set:   mov al, [bp+CALLER_AL]
        call set_mode
        jmp int10_return

; ---------------------------------------------------------------------------
; AH=0Fh (B0F-1, B0F-2; Ferraro 11.9.4): AL = the mode (0040:0049h) with bit 7 from 0040:0087h
; bit 7 (the last mode set kept memory), AH = columns, BH = the active page.
; ---------------------------------------------------------------------------
i10_get_mode:
        mov al, [BDA_VIDEO_CTL]
        and al, VIDEO_CTL_KEEP_MEM
        or al, [BDA_MODE]
        mov ah, [BDA_COLUMNS]
        mov [bp+CALLER_AX], ax
        mov al, [BDA_ACTIVE_PAGE]
        mov [bp+CALLER_BH], al
        jmp int10_return

; ---------------------------------------------------------------------------
; set_mode: set a mode of std_modes. In: AL = the mode, bit 7 = keep video memory;
; DS = 0040h. The index registers and the S3 locks come back as found (CONV-8, CONV-9): a
; program may be in the middle of its own register accesses when it calls us.
; Clobbers: EAX, EBX, ECX, EDX, ESI, EDI, ES, FS.
; ---------------------------------------------------------------------------
set_mode:
        mov bl, al
        and al, 0x7F
        mov [BDA_MODE], al      ; the mode (BDA-2); from here on the row is found through it
        and byte [BDA_VIDEO_CTL], ~VIDEO_CTL_KEEP_MEM & 0xFF
        and bl, VIDEO_CTL_KEEP_MEM
        or [BDA_VIDEO_CTL], bl  ; 0087h bit 7 = this mode set keeps memory (B00-4)
%ifdef DIAG
        call diag_reset
%endif
        mov dx, SEQ_INDEX       ; save the index registers (CONV-9) ...
        in al, dx
        push ax
        mov dx, GC_INDEX
        in al, dx
        push ax
        call crtc_port
        in al, dx
        push ax
        mov al, 0x08            ; ... and the S3 keys (CONV-8)
        call sr_get
        push ax
        mov al, 0x38
        call cr_get
        push ax
        mov al, 0x39
        call cr_get
        push ax

        call program_mode

        pop ax                  ; the S3 keys as found
        mov al, 0x39
        call cr_set
        pop ax
        mov al, 0x38
        call cr_set
        pop ax
        mov al, 0x08
        call sr_set
        pop ax                  ; the index registers as found (the CRTC at its new port)
        call crtc_port
        out dx, al
        pop ax
        mov dx, GC_INDEX
        out dx, al
        pop ax
        mov dx, SEQ_INDEX
        out dx, al
        ret

; program_mode: the mode set proper, in the order spec B and the B00 rules require.
; In: DS = 0040h, 0040:0049h = the mode. Clobbers: EAX, EBX, ECX, EDX, ESI, EDI, ES, FS.
program_mode:
        call s3_unlock          ; MODE-139
        call s3_vga_writable    ; POST-35
        MOD_SR 0x01, 0x00, 0x20 ; screen off (SR01 bit 5) until the end (MODE-140)
        call mode_entry         ; ES:SI = the parameter table entry
        call load_seq_misc      ; MISC and the sequencer (MODE-141, B00-8)
        call load_crtc          ; CR00-CR18
        call load_s3            ; the S3 registers, a VESA mode's clock, 4AE8h
        call load_attr          ; AR00-AR14 (B00-7, B00-9, B00-10)
        call save_area_fill     ; their copy in the dynamic save area (B00-12; modepal.inc)
        call load_palette       ; the DAC (B00-10, B00-11; modepal.inc)
        call current_mode_row
        test byte [cs:di+TM_FLAGS], TM_GRAPHICS
        jnz .regs               ; text modes only (B00-14); graphics modes use INT 43h (B00-16)
        call font_load          ; plane 2: the font (B00-14; font.inc)
.regs:  mov dx, SEQ_INDEX       ; SR02-04 and GR00-08 from the entry: font_load changed them
        mov cx, 0x0502
        lea di, [si+PT_SEQ+1]
        call load_regs
        mov dx, GC_INDEX
        mov cx, 0x0900
        lea di, [si+PT_GC]
        call load_regs
        mov dx, ATTR_PORT       ; video on: palette address source (AR index bit 5) = 1 (B00-8)
        mov al, 0x20
        out dx, al
        test byte [BDA_VIDEO_CTL], VIDEO_CTL_KEEP_MEM
        jnz .keep
        call clear_buffer       ; B00-5
.keep:  call mode_bda           ; B00-17 to B00-19
        call font_overrides     ; the character set overrides (B00-15, B00-16; font.inc)
        call pal_profile        ; the user palette profile (B00-13; modepal.inc)
        mov al, 0x01            ; screen on: SR01 from the entry (B00-8)
        mov ah, [es:si+PT_SEQ]
        call sr_set
        ret

; mode_entry: ES:SI = the parameter table entry of the current mode, read through 0040:00A8h at
; every call so a RAM copy of the tables takes effect (B00-21): the row's entry for the scan
; line choice in 0040:0089h bits 7 and 4 (BDA-16): 01b 400 lines, 10b 200, 00b 350; with bit 4
; set the 400-line entry whatever bit 7 says (project choice: 11b has no meaning in BDA-16, and
; 400 lines is the VGA default). A VESA mode has one entry, in the ROM (its row's VM_PARMS): the
; parameter table holds the standard modes only (TAB-15), so a RAM copy does not change it, and
; the scan line choice does not apply to it (as to every graphics mode, MODE-13; the VESA text
; modes have their own line counts, VBE12 4).
; Clobbers: AX, DI.
mode_entry:
        call current_mode_row
        test byte [cs:di+TM_FLAGS], TM_VESA
        jz .table
        push cs
        pop es
        mov si, [cs:di+VM_PARMS]
        ret
.table: les si, [BDA_SAVE_PTR]  ; ES:SI = the save pointer table (BDA-19)
        les si, [es:si+SPT_PARMS]       ; ES:SI = the parameter table (TAB-16)
        movzx ax, byte [cs:di+TM_ENTRY400]
        test byte [BDA_VGA_FLAGS], VGA_FLAGS_400
        jnz .entry
        movzx ax, byte [cs:di+TM_ENTRY200]
        test byte [BDA_VGA_FLAGS], VGA_FLAGS_200
        jnz .entry
        movzx ax, byte [cs:di+TM_ENTRY350]
.entry: imul ax, ax, PT_ENTRY_SIZE
        add si, ax
        ret

; override_get, override2_get: ES:DI = an optional table of the save pointer table (TAB-16) or of
; the secondary save pointer table (TAB-21), found through 0040:00A8h at every call (B00-21),
; when its pointer is not 0 and its mode list holds the current mode (TAB-25); CF = 1 when not.
; A secondary table whose length word (TAB-21) does not reach the pointer has none (project
; choice: a program's shorter copy). In: BX = the offset of the pointer in its table, CX = the
; offset of the mode list in the table it points to, DS = 0040h. Clobbers: AX.
override2_get:
        les di, [BDA_SAVE_PTR]
        les di, [es:di+SPT_SECONDARY]
        lea ax, [bx+4]
        cmp ax, [es:di+SP2_LENGTH]
        ja override_none
        jmp override_ptr
override_get:
        les di, [BDA_SAVE_PTR]
override_ptr:
        les di, [es:di+bx]
        mov ax, es
        or ax, di
        jz override_none
        push di
        add di, cx
        mov al, [BDA_MODE]
.next:  mov ah, [es:di]
        cmp ah, 0xFF
        je .unlisted
        inc di
        cmp ah, al
        jne .next
        pop di
        clc
        ret
.unlisted:
        pop di
override_none:
        stc
        ret

; load_regs: the registers CL to CH-1 behind the index port DX = the bytes at ES:DI on.
; Clobbers: AX, CL, DI.
load_regs:
.next:  mov al, cl
        mov ah, [es:di]
        out dx, ax
        inc di
        inc cl
        cmp cl, ch
        jb .next
        ret

; load_seq_misc: the sequencer is held in synchronous reset (SR00 = 01h) while MISC changes the
; clock and the CRTC address (MODE-141; Ferraro 10.3.1 "Reset Register"), then SR01 (screen still
; off), SR02-04 from the entry, and the sequencer runs again (SR00 = 03h). In: ES:SI = the entry.
; Clobbers: AX, CX, DX, DI.
load_seq_misc:
        SET_SR 0x00, 0x01
        mov al, [es:si+PT_MISC]
        mov dx, MISC_WRITE
        out dx, al              ; the CRTC is at its new port from here on
        mov ah, [es:si+PT_SEQ]
        or ah, 0x20
        mov al, 0x01
        call sr_set
        mov dx, SEQ_INDEX
        mov cx, 0x0502
        lea di, [si+PT_SEQ+1]
        call load_regs
        SET_SR 0x00, 0x03
        ret

; load_crtc: CR00-CR18 from the entry. CR11 bit 7 protects CR00-CR07 and is cleared first
; (Ferraro 10.4.18, "Vertical Retrace End Register"); the entry's CR11 sets it again.
; In: ES:SI = the entry. Clobbers: AX, BL, CX, DX, DI.
load_crtc:
        MOD_CR 0x11, 0x80, 0x00
        call crtc_port
        mov cx, 0x1900
        lea di, [si+PT_CRTC]
        call load_regs
        ret

; load_attr: the attribute controller. Its index and data share port 3C0h and a flip-flop says
; which comes next; reading input status 1 sets it to "index" (B00-9; Ferraro 10.6.1; regs.inc).
; The index is written without bit 5 (palette address source), which blanks the screen until
; the mode set ends. With default palette loading off (0040:0089h bit 3) the palette AR00-0Fh
; and the overscan AR11 are left as they are (B00-12, B12.31-2). AR14 = 00h (B00-7).
; In: ES:SI = the entry. Clobbers: AX, BX, CX, DX.
load_attr:
        call crtc_port
        add dx, CRTC_TO_STATUS1
        in al, dx               ; the flip-flop to "index"
        mov dx, ATTR_PORT
        test byte [BDA_VGA_FLAGS], VGA_FLAGS_NO_PAL
        jnz .mode
        mov cx, 0x1000          ; AR00-0Fh: the palette
        call .range
.mode:  mov cx, 0x1110          ; AR10: mode control
        call .range
        test byte [BDA_VGA_FLAGS], VGA_FLAGS_NO_PAL
        jnz .rest
        mov cx, 0x1211          ; AR11: the overscan colour
        call .range
.rest:  mov cx, 0x1412          ; AR12-13: colour plane enable, horizontal pixel panning
        call .range
        mov al, 0x14            ; AR14 = 00h: colour select
        out dx, al
        xor al, al
        out dx, al
        ret
.range: movzx bx, cl            ; AR(CL) to AR(CH - 1) from the entry: index, then data
.next:  mov al, bl
        out dx, al
        mov al, [es:si+PT_ATTR+bx]
        out dx, al
        inc bx
        cmp bl, ch
        jb .next
        ret

; clear_buffer: erase video memory as the mode needs (B00-5). A text mode: the buffer's 32 KB to
; blanks 0720h (space, light grey on black), B800:0000-7FFF, or B000:0000-7FFF in mode 07h. A
; CGA graphics mode (04h-06h): B800:0000-7FFF to 00h, pixel value 0. A planar mode: all four
; planes of A000:0000-FFFF to 00h, pixel value 0; the entry's SR02 = 0Fh (every plane), GR05 =
; 00h (write mode 0), GR01 = GR03 = 00h and GR08 = FFh are loaded by now, so each byte written
; goes into the four planes as it is (Ferraro 10.5). Mode 13h: A000:0000-FFFF
; to 00h the same way; with chain 4 (the entry's SR04 = 0Eh) each byte goes to the plane of its
; address bits 1-0, so the 64 KB written are every pixel of the screen and more.
; A VESA graphics mode: all of video memory to 00h, every 64 KB bank of it in turn through the
; window at A0000h (CR6A, CR31 bit 0 = 1 by now), and bank 0 in the window again at the end
; (VBE-43: project choice, all M bytes, so the pages off the screen are clean too; MODE-128). In
; a planar mode a window holds 64 KB of each plane, 256 KB of video memory, 4 of CR6A's 64 KB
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
        jz .text
        jmp .vesa
.std:   test byte [cs:di+TM_FLAGS], TM_CGA
        jnz .cga
        test byte [cs:di+TM_FLAGS], TM_GRAPHICS
        jz .text
        push es
        push word 0xA000
        pop es
        xor di, di
        xor eax, eax
        mov cx, 0x10000 / 4
        rep stosd
        pop es
        ret
.cga:   push es
        push word 0xB800
        pop es
        xor di, di
        xor eax, eax
        mov cx, 0x8000 / 4
        rep stosd
        pop es
        ret
.text:  push es
        call text_seg
        mov es, ax
        xor di, di
        mov eax, 0x07200720
        mov cx, 0x8000 / 4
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
.pages: call vram_blocks        ; AX = the 64 KB pages (vbe.inc)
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

; mode_bda: the BIOS data of the mode (B00-17 to B00-19, BDA-1 to BDA-13).
; In: ES:SI = the entry, DS = 0040h. Clobbers: EAX, DX, DI.
mode_bda:
        movzx ax, byte [es:si+PT_COLUMNS]
        mov [BDA_COLUMNS], ax
        mov ax, [es:si+PT_PAGE_SIZE]
        mov [BDA_PAGE_SIZE], ax
        mov word [BDA_PAGE_START], 0
        xor eax, eax            ; the eight cursor positions
        mov [BDA_CURSOR_POS], eax
        mov [BDA_CURSOR_POS+4], eax
        mov [BDA_CURSOR_POS+8], eax
        mov [BDA_CURSOR_POS+12], eax
        mov al, [es:si+PT_CRTC+0x0B]    ; cursor end (0060h) = CR0B
        mov ah, [es:si+PT_CRTC+0x0A]    ; cursor start (0061h) = CR0A
        mov [BDA_CURSOR_SHAPE], ax
        mov byte [BDA_ACTIVE_PAGE], 0
        call crtc_port
        mov [BDA_CRTC_PORT], dx ; 3D4h, or 3B4h in mode 07h (BDA-9, MODE-14)
        call current_mode_row
        mov al, [cs:di+TM_CGA_MODE]
        mov [BDA_CGA_MODE], al
        mov al, [cs:di+TM_CGA_PAL]
        mov [BDA_CGA_PALETTE], al               ; BDA-11, B0B-8
        mov al, [es:si+PT_LAST_ROW]
        mov [BDA_LAST_ROW], al
        movzx ax, byte [es:si+PT_CHAR_HEIGHT]
        mov [BDA_CHAR_HEIGHT], ax
        and byte [BDA_EQUIPMENT], 0xCF  ; equipment bits 5-4 (BDA-1): 10b colour 80x25,
        mov al, 0x20                    ; 11b for mode 07h (monochrome)
        test byte [cs:di+TM_FLAGS], TM_MONO
        jz .equip
        mov al, 0x30
.equip: or [BDA_EQUIPMENT], al
        test byte [cs:di+TM_FLAGS], TM_GRAPHICS
        jz .done
        mov ax, font8x16        ; a graphics mode: INT 43h = the ROM font of the cell height,
        cmp byte [es:si+PT_CHAR_HEIGHT], 16     ; 8x16 in 11h and 12h, 8x14 in 0Fh and 10h,
        je .int43               ; 8x8 in the others (B00-16); AH=09h draws from it (gfx.inc)
        mov ax, font8x14
        cmp byte [es:si+PT_CHAR_HEIGHT], 14
        je .int43
        mov ax, font8x8
.int43: push ds
        push word 0
        pop ds
        pushf
        cli                     ; no interrupt may see a half-written vector
        mov word [VEC_INT43], ax
        mov word [VEC_INT43+2], ROMSEG
        popf
        pop ds
.done:  ret

; load_s3: the S3 registers of the mode, after CR00-CR18 (the registers to set: the tables
; below), and the graphics engine's mode register 4AE8h, which is written only while CR40 bit 0
; opens the engine registers (T32/64 11.2.2, 4AE8h; MODE-132, MODE-146):
;   packed and direct colour VESA modes (TM_VESA with TM_256): the enhanced list (mode_enh_cr,
;              mode_enh_sr), then the mode's own (its row's VM_CR, VM_SR); 4AE8h = 0001h
;              (enhanced, 8 or more bits a pixel, no linear addressing, no MMIO), and CR40 bit 0
;              stays 1, so a program may use the engine at once (MODE-132; MQ-7, answered: left 1)
;   the other modes: the VGA list (mode_vga_cr, mode_vga_sr), then, in a planar or text VESA
;              mode, the mode's own (its clock, mapping and overflow bits); 4AE8h = 0000h, then
;              CR40 bit 0 = 0 again once the engine is idle (MODE-146, MODE-149; MQ-7: a text
;              mode set closes it), as POST leaves it (engine_close). The planar VESA modes run on
;              the VGA's 4-bit path: the graphics engine does not draw in them (T32/64 12.2)
; In: DS = 0040h, the S3 registers unlocked. Kept: ES, SI. Clobbers: AX, BX, CX, DX, DI.
load_s3:
        push si
        call current_mode_row
        mov cl, [cs:di+TM_FLAGS]
        and cl, TM_VESA | TM_256
        call crtc_port
        mov si, mode_vga_cr
        cmp cl, TM_VESA | TM_256
        jne .cr
        mov si, mode_enh_cr
.cr:    call reg_table
        test cl, TM_VESA
        jz .sr
        mov si, [cs:di+VM_CR]
        call reg_table
.sr:    mov dx, SEQ_INDEX
        mov si, mode_vga_sr
        cmp cl, TM_VESA | TM_256
        jne .sr2
        mov si, mode_enh_sr
.sr2:   call reg_table
        test cl, TM_VESA
        jz .engine
        mov si, [cs:di+VM_SR]
        call reg_table
.engine:
        MOD_CR 0x40, 0x00, 0x01 ; the engine registers open
        mov dx, S3_ADV_FUNC
        xor ax, ax
        cmp cl, TM_VESA | TM_256
        jne .vga
        inc ax                  ; 0001h: enhanced mode (MODE-132)
        out dx, ax
        pop si
        ret
.vga:   out dx, ax              ; 0000h: VGA (MODE-146)
        call engine_close       ; MODE-149 (post.inc)
        pop si
        ret

; The S3 registers of a standard VGA mode (MODE-145 to MODE-148), rows of (index, bits to
; clear, bits to set): no colour mode, no clock doubling, the VGA memory mapping with the 256 KB
; wrap, no extended timing, the display FIFO. Register meanings: T32/64 sections 15-17.
section modedata
mode_vga_cr:
        db 0x67, 0xFF, 0x00     ; CR67 = 00h: colour mode 0 (MODE-145)
        db 0x33, 0x08, 0x00     ; CR33 bit 3 = 0: VCLK as the VGA modes need (MODE-145)
        db 0x31, 0xFF, 0x00     ; CR31 = 00h: IBM mapping (MODE-146)
        db 0x32, 0xFF, 0x40     ; CR32 = 40h: wrap at 256 KB (MODE-146)
        db 0x35, 0x0F, 0x00     ; CR35 bits 3-0 = 0 (MODE-146)
        db 0x51, 0xFF, 0x00     ; CR51 = 00h (MODE-146)
        db 0x69, 0xFF, 0x00     ; CR69 = 00h (MODE-146)
        db 0x6A, 0xFF, 0x00     ; CR6A = 00h (MODE-146)
        db 0x58, 0x10, 0x00     ; CR58 bit 4 = 0: no linear addressing (MODE-146)
        db 0x50, 0xFF, 0x00     ; CR50 = 00h (MODE-146)
        db 0x43, 0xFF, 0x00     ; CR43 = 00h (MODE-146)
        db 0x5D, 0xFF, 0x00     ; CR5D = 00h (MODE-147)
        db 0x5E, 0xFF, 0x00     ; CR5E = 00h (MODE-147)
        db 0x42, 0xFF, 0x00     ; CR42 = 00h (MODE-147)
        db 0x3C, 0xFF, 0x00     ; CR3C = 00h (MODE-147)
        db 0x34, 0x10, 0x00     ; CR34 bit 4 = 0: the VGA's own fetch start (MODE-147)
        db 0x3A, 0x3F, 0x00     ; CR3A bits 5-2 = 0: 4-bit path, 3 refreshes (MODE-147); bits
                                ;   1-0 = 0, as POST leaves them (they count only with bit 2 = 1,
                                ;   which the enhanced VESA modes set): the same state as from
                                ;   power-on (MODE-144)
        db 0x54, 0xFF, 0xF8     ; CR54 = F8h: M = 31 (MODE-148, screen off)
        db 0x60, 0xFF, 0xFF     ; CR60 = FFh (MODE-148)
        db 0xFF
mode_vga_sr:
        db 0x15, 0x71, 0x02     ; SR15 bits 6, 5, 4, 0 = 0, bit 1 = 1 (MODE-145)
        db 0x18, 0x80, 0x00     ; SR18 bit 7 = 0: no clock doubling (MODE-145)
        db 0x0B, 0xF8, 0x00     ; SRB bits 7-3 = 0 (MODE-145)
        db 0xFF

; The S3 registers every packed and direct colour VESA mode shares (spec B MODE-104 to MODE-136;
; part C VBE-44): with each mode's own list (vesaparm.inc: CR67, CR51, CR50, CR5D, CR5E, CR3B,
; CR3A, CR54, the clock) every register of the VGA table above is set, so the result does not
; depend on the mode before (VBE-47, MODE-144 the other way round).
mode_enh_cr:
        db 0x33, 0x08, 0x00     ; CR33 bit 3 = 0, as in the VGA modes (CR3A bit 4 = 1 keeps the
                                ;   VCLK undivided, MODE-133)
        db 0x31, 0xFF, 0x09     ; CR31 = 09h: enhanced mapping, the fixed 64 KB window at A0000h,
                                ;   the bank from CR6A (MODE-127)
        db 0x32, 0xFF, 0x00     ; CR32 = 00h: no wrap at 256 KB (MODE-129)
        db 0x35, 0x0F, 0x00     ; CR35 bits 3-0 = 0: bank 0 (MODE-128, VBE-53)
        db 0x69, 0xFF, 0x00     ; CR69 = 00h: display start 0 (MODE-128)
        db 0x6A, 0xFF, 0x00     ; CR6A = 00h: bank 0 in the window (MODE-128, VBE-44)
        db 0x58, 0x10, 0x00     ; CR58 bit 4 = 0: banked, no linear addressing (MODE-131)
        db 0x43, 0xFF, 0x00     ; CR43 = 00h: no horizontal counter doubling (MODE-110)
        db 0x42, 0xFF, 0x00     ; CR42 = 00h: not interlaced (MODE-105)
        db 0x3C, 0xFF, 0x00     ; CR3C = 00h (MODE-105)
        db 0x34, 0x10, 0x10     ; CR34 bit 4 = 1: the FIFO fetch start of CR3B on (MODE-134)
        db 0x60, 0xFF, 0xFF     ; CR60 = FFh: N (MODE-135)
        db 0xFF
mode_enh_sr:
        db 0x18, 0x80, 0x00     ; SR18 bit 7 = 0: no clock doubling (MODE-122; 107h sets it again)
        db 0x0B, 0xFF, 0x00     ; SRB = 00h (MODE-123)
        db 0xFF
section .text
