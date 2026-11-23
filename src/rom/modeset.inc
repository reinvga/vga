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
; The rules: bios-rules B00-n (AH=00h), MODE-1 to MODE-16, TAB-13 to TAB-15; spec B MODE-139 to
; MODE-149 for the S3 registers and the order of the programming.
;
; The planar graphics mode 12h, the VGA's own 640x480 16-colour mode, is the first graphics mode
; here (project choice: system BIOS setup and logo screens use it), and the text calls draw in it
; and in mode 13h (320x200, 256 colours; gfx.inc). The other standard graphics modes, the CGA
; modes 04h-06h and the EGA modes 0Dh-11h, are there as mode sets only (project choice, the
; first step towards MODE-1): AH=00h programs their parameter table entry, palette, INT 43h font,
; video memory and BIOS data area as the B00 rules say, and a program that draws on its own can
; use them; the text calls draw nothing in them yet and return as they came.

; ---------------------------------------------------------------------------
; The standard modes this ROM sets (MODE-1 to MODE-5, TAB-15, BDA-10, BDA-11). Columns of a row:
; ---------------------------------------------------------------------------
TM_MODE     equ 0               ; the mode number
TM_ENTRY400 equ 1               ; its parameter table entry at 400 scan lines (TAB-15)
TM_ENTRY350 equ 2               ; its entry at 350 scan lines
TM_ENTRY200 equ 3               ; its entry at 200 scan lines
TM_CGA_MODE equ 4               ; 0040:0065h, the CGA mode select copy (BDA-10; IBM's state
                                ;   blocks via VGATEST, vgaref.inc)
TM_CGA_PAL  equ 5               ; 0040:0066h, the CGA colour select copy (B0B-8)
TM_FLAGS    equ 6
TM_ROW      equ 7               ; bytes per row
TM_MONO     equ 0x01            ; TM_FLAGS: monochrome (07h, 0Fh): CRTC at 3B4h, the mono palette
TM_PLANAR   equ 0x02            ; TM_FLAGS: a planar graphics mode: four planes at A000h
TM_256      equ 0x04            ; TM_FLAGS: mode 13h: a byte a pixel at A000h (chain 4), 256 colours
TM_CGA      equ 0x08            ; TM_FLAGS: a CGA graphics mode (04h-06h): B800h (MODE-2)
TM_CGA_DAC  equ 0x10            ; TM_FLAGS: the CGA palette in the DAC (04h-06h, 0Dh, 0Eh; B00-10)
TM_DRAW     equ 0x20            ; TM_FLAGS: the text calls draw in this graphics mode (gfx.inc)
TM_GRAPHICS equ TM_PLANAR | TM_256 | TM_CGA
; Modes 00h-03h at 200 lines are entries 00h-03h (8x8 cells, Ferraro Table 9.6; vgaparm.py
; entry_200). Mode 07h at 350 lines is entry 07h (720x350, 9x14 cells; vgaparm.py builds it);
; 07h has no 200-line form (MODE-3, B12.30-4), so the 200-line choice sets it at 400 lines. A
; graphics mode has one entry whatever the scan line choice (MODE-13), so all three columns
; name it: 0Fh and
; 10h use entries 11h and 12h, those of a VGA with more than 64 KB, and 11h uses 1Ah (TAB-15).
; The CGA copies of the graphics modes are IBM's state block bytes 20h and 21h (vgaref.inc).
section modedata                ; the mode data sits below the fonts (s3trio64.asm)
std_modes:
        db 0x00, 0x17, 0x13, 0x00, 0x2C, 0x30, 0
        db 0x01, 0x17, 0x14, 0x01, 0x28, 0x30, 0
        db 0x02, 0x18, 0x15, 0x02, 0x2D, 0x30, 0
        db 0x03, 0x18, 0x16, 0x03, 0x29, 0x30, 0
        db 0x04, 0x04, 0x04, 0x04, 0x2A, 0x30, TM_CGA | TM_CGA_DAC   ; 320x200, 4 colours
        db 0x05, 0x05, 0x05, 0x05, 0x2E, 0x30, TM_CGA | TM_CGA_DAC   ; 320x200, 4 colours
        db 0x06, 0x06, 0x06, 0x06, 0x1E, 0x3F, TM_CGA | TM_CGA_DAC   ; 640x200, 2 colours
        db 0x07, 0x19, 0x07, 0x19, 0x29, 0x30, TM_MONO
        db 0x0D, 0x0D, 0x0D, 0x0D, 0x1E, 0x3F, TM_PLANAR | TM_CGA_DAC        ; 320x200, 16 colours
        db 0x0E, 0x0E, 0x0E, 0x0E, 0x1E, 0x3F, TM_PLANAR | TM_CGA_DAC        ; 640x200, 16 colours
        db 0x0F, 0x11, 0x11, 0x11, 0x29, 0x30, TM_PLANAR | TM_MONO   ; 640x350, monochrome
        db 0x10, 0x12, 0x12, 0x12, 0x1E, 0x3F, TM_PLANAR             ; 640x350, 16 colours
        db 0x11, 0x1A, 0x1A, 0x1A, 0x1E, 0x3F, TM_PLANAR             ; 640x480, 2 colours
        db 0x12, 0x1B, 0x1B, 0x1B, 0x1E, 0x3F, TM_PLANAR | TM_DRAW   ; 640x480, 16 colours
        db 0x13, 0x1C, 0x1C, 0x1C, 0x1E, 0x3F, TM_256 | TM_DRAW      ; 320x200, 256 colours
        db 0xFF
section .text

; mode_row: DI = the row of mode AL in std_modes; CF = 1 if there is none.
; current_mode_row: the same for the mode in 0040:0049h (DS = 0040h).
; Kept: everything but DI (and AL for current_mode_row).
current_mode_row:
        mov al, [BDA_MODE]
mode_row:
        mov di, std_modes
.next:  cmp byte [cs:di+TM_MODE], 0xFF
        je .none
        cmp al, [cs:di+TM_MODE]
        je .found
        add di, TM_ROW
        jmp .next
.found: clc
        ret
.none:  stc
        ret

; ---------------------------------------------------------------------------
; AH=00h: set mode AL (bits 6-0); AL bit 7 = 1 keeps video memory (B00-1, B00-4).
; ---------------------------------------------------------------------------
i10_set_mode:
        mov al, [bp+CALLER_AL]
        and al, 0x7F
        call mode_row
        jc int10_return         ; not a mode of std_modes: returns as it came
        mov al, [bp+CALLER_AL]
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
        push si                 ; the S3 registers of a VGA mode (MODE-145 to MODE-148)
        mov si, mode_vga_cr
        mov di, cr_mod
        call reg_table
        mov si, mode_vga_sr
        mov di, sr_mod
        call reg_table
        pop si
        call load_attr          ; AR00-AR14 (B00-7, B00-9, B00-10)
        call save_area_fill     ; their copy in the dynamic save area (B00-12; palette.inc)
        call load_palette       ; the DAC (B00-10, B00-11)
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
        call pal_profile        ; the user palette profile (B00-13; palette.inc)
        mov al, 0x01            ; screen on: SR01 from the entry (B00-8)
        mov ah, [es:si+PT_SEQ]
        call sr_set
        ret

; mode_entry: ES:SI = the parameter table entry of the current mode, read through 0040:00A8h at
; every call so a RAM copy of the tables takes effect (B00-21): the row's entry for the scan
; line choice in 0040:0089h bits 7 and 4 (BDA-16): 01b 400 lines, 10b 200, 00b 350; with bit 4
; set the 400-line entry whatever bit 7 says (project choice: 11b has no meaning in BDA-16, and
; 400 lines is the VGA default). Clobbers: AX, DI.
mode_entry:
        call current_mode_row
        les si, [BDA_SAVE_PTR]  ; ES:SI = the save pointer table (BDA-19)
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
; which comes next; reading input status 1 sets it to "index" (B00-9; Ferraro 10.6.1). The index
; is written without bit 5 (palette address source), which blanks the screen until the mode set
; ends. With default palette loading off (0040:0089h bit 3) the palette AR00-0Fh and the
; overscan AR11 are left as they are (B00-12, B12.31-2). AR14 = 00h (B00-7).
; In: ES:SI = the entry. Clobbers: AX, BX, CL, DX.
load_attr:
        call crtc_port
        add dx, CRTC_TO_STATUS1
        in al, dx
        mov dx, ATTR_PORT
        xor cl, cl              ; from AR00 ...
        test byte [BDA_VGA_FLAGS], VGA_FLAGS_NO_PAL
        jz .next
        mov cl, 0x10            ; ... or from AR10 when the palette is left alone
.next:  cmp cl, 0x11
        jne .write
        test byte [BDA_VGA_FLAGS], VGA_FLAGS_NO_PAL
        jnz .skip               ; AR11 belongs to the palette
.write: mov al, cl
        out dx, al
        movzx bx, cl
        mov al, [es:si+PT_ATTR+bx]
        out dx, al
.skip:  inc cl
        cmp cl, 0x14
        jb .next
        mov al, 0x14
        out dx, al
        xor al, al
        out dx, al
        ret

; load_palette: the DAC, unless default palette loading is off: entries 00h-3Fh get the CGA
; palette in 04h-06h, 0Dh and 0Eh, the EGA palette in the colour text modes and in 10h-12h
; (B00-10, B00-11), the mono palette in 07h and 0Fh; all 256 entries get the 256-colour defaults
; in 13h (B00-10; palette.inc). The colour text modes at 200 lines get the CGA palette: B00-10
; names none for them, and their entries' AR00-0Fh are the CGA values 00h-07h, 10h-17h of
; Ferraro Table 9.6, as in 0Dh and 0Eh, which B00-10 gives the CGA palette (project choice).
; Clobbers: AX, BX, CX, DX, DI.
load_palette:
        test byte [BDA_VGA_FLAGS], VGA_FLAGS_NO_PAL
        jnz .done
        call current_mode_row
        test byte [cs:di+TM_FLAGS], TM_MONO
        jnz .mono
        test byte [cs:di+TM_FLAGS], TM_256
        jnz .c256
        test byte [cs:di+TM_FLAGS], TM_CGA_DAC
        jnz .cga
        test byte [cs:di+TM_FLAGS], TM_GRAPHICS
        jnz .ega
        mov al, [BDA_VGA_FLAGS] ; a text mode: at 200 lines (bits 7 and 4 = 10b) ...
        and al, VGA_FLAGS_200 | VGA_FLAGS_400
        cmp al, VGA_FLAGS_200
        je .cga                 ; ... the CGA palette
.ega:   call dac_ega
        ret
.cga:   call dac_cga
        ret
.c256:  call dac_256
        ret
.mono:  call dac_mono
.done:  ret

; clear_buffer: erase video memory as the mode needs (B00-5). A text mode: the buffer's 32 KB to
; blanks 0720h (space, light grey on black), B800:0000-7FFF, or B000:0000-7FFF in mode 07h. A
; CGA graphics mode (04h-06h): B800:0000-7FFF to 00h, pixel value 0. A planar mode: all four
; planes of A000:0000-FFFF to 00h, pixel value 0; the entry's SR02 = 0Fh (every plane), GR05 =
; 00h (write mode 0), GR01 = GR03 = 00h and GR08 = FFh are loaded by now, so each byte written
; goes into the four planes as it is (Ferraro 10.5). Mode 13h: A000:0000-FFFF
; to 00h the same way; with chain 4 (the entry's SR04 = 0Eh) each byte goes to the plane of its
; address bits 1-0, so the 64 KB written are every pixel of the screen and more.
; Clobbers: EAX, CX, DI.
clear_buffer:
        call current_mode_row
        test byte [cs:di+TM_FLAGS], TM_CGA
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
        db 0x3A, 0x3C, 0x00     ; CR3A bits 5-2 = 0: 4-bit path, 3 refreshes (MODE-147)
        db 0x54, 0xFF, 0xF8     ; CR54 = F8h: M = 31 (MODE-148, screen off)
        db 0x60, 0xFF, 0xFF     ; CR60 = FFh (MODE-148)
        db 0xFF
mode_vga_sr:
        db 0x15, 0x71, 0x02     ; SR15 bits 6, 5, 4, 0 = 0, bit 1 = 1 (MODE-145)
        db 0x18, 0x80, 0x00     ; SR18 bit 7 = 0: no clock doubling (MODE-145)
        db 0x0B, 0xF8, 0x00     ; SRB bits 7-3 = 0 (MODE-145)
        db 0xFF
section .text
