; palette.inc - the default colour palettes a text mode set loads into the DAC.
;
; Background: a VGA turns a pixel or text attribute into a colour in two steps. The attribute
; controller's 16 palette registers (AR00-0Fh, from the parameter table) map the attribute to a
; 6-bit DAC index, and the DAC (256 entries of 6-bit red, green, blue) gives the colour (Ferraro
; 8.1 "Color Palette", 8.3 "Color Registers"). The EGA had no DAC: its palette registers drove
; the six colour lines rgbRGB directly. A VGA BIOS loads DAC entries 00h-3Fh with the 64 colours
; those six lines give, so the EGA and CGA palette values in AR00-0Fh show as they did on an EGA
; (B00-11; Ferraro 8.2.11, 8.2.12).
;
; Routines: dac_ega, dac_mono, dac_rgb (one entry, with grey summing).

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

; dac_rgb: one DAC entry at the data port DX: red AL, green AH, blue CH (6 bits each). With grey
; summing on (0040:0089h bit 1, B12.33-2; Ferraro 11.11.7) all three get the grey value
; 0.30 red + 0.59 green + 0.11 blue, rounded. In: DS = 0040h. Clobbers: AX, CH.
dac_rgb:
        test byte [BDA_VGA_FLAGS], VGA_FLAGS_GREY
        jz .out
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
.out:   out dx, al
        mov al, ah
        out dx, al
        mov al, ch
        out dx, al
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
