; regs.inc - access to the VGA and S3 registers and to PCI configuration space.
;
; Routines:
;   crtc_port          DX = the CRTC index port the hardware decodes now (3D4h or 3B4h)
;   cr_get, cr_set, cr_mod     CRTC registers      (AL = index; AH = value or bits to clear;
;   sr_get, sr_set, sr_mod     sequencer registers   BL = bits to set for the _mod forms)
;   gr_get, gr_set     graphics controller registers (AL = index; AH = value)
;   reg_table          apply a table of (index, clear, set) rows through cr_mod or sr_mod
;   gr_table           write a table of (index, value) pairs to the graphics controller
;   s3_unlock, s3_lock the S3 register keys (POST-3, POST-8)
;   s3_vga_writable    clear the S3 write protections of the standard registers (POST-35)
;   pci_read           read a PCI configuration dword (PCI 2.3 3.2.2.3.2, mechanism 1)
;
; Background: the S3 registers are locked at power-up and need "keys" written to CR38, CR39
; and SR08 before they can be read or written (T32/64 11.2, "Register Access"; primary extracts
; trio32-64-14.2-sr8-lock.md). The CRTC moves between 3B4h and 3D4h with MISC bit 0, so the
; port is read from MISC each time instead of being assumed (Ferraro 10.2.1).

; crtc_port: DX = the CRTC index port, 3D4h when MISC bit 0 = 1, else 3B4h (MISC is 00h at
; power-on, so before the first mode set the CRTC is at 3B4h). Kept: everything but DX.
crtc_port:
        push ax
        mov dx, MISC_READ
        in al, dx
        mov dx, CRTC_MONO
        test al, 0x01
        jz .done
        mov dx, CRTC_COLOR
.done:  pop ax
        ret

; cr_get / sr_get / gr_get: AH = the register AL. Kept: everything but AH.
gr_get: push dx
        mov dx, GC_INDEX
        jmp reg_get
cr_get: push dx
        call crtc_port
        jmp reg_get
sr_get: push dx
        mov dx, SEQ_INDEX
reg_get:                        ; DX = index port (DX of the caller on the stack)
        out dx, al
        inc dx
        xchg al, ah
        in al, dx
        xchg al, ah
        pop dx
        ret

; cr_set / sr_set / gr_set: the register AL = AH, one 16-bit write (index, then data at
; index + 1). Kept: everything.
cr_set: push dx
        call crtc_port
        out dx, ax
        pop dx
        ret
sr_set: push dx
        mov dx, SEQ_INDEX
        out dx, ax
        pop dx
        ret
gr_set: push dx
        mov dx, GC_INDEX
        out dx, ax
        pop dx
        ret

; cr_mod / sr_mod: read-modify-write: the register AL = (value and not AH) or BL. Used where
; only some bits of a register belong to us and the rest must be kept. Kept: everything.
cr_mod: push ax
        push cx
        mov ch, ah
        not ch                  ; CH = the bits to keep
        call cr_get
        and ah, ch
        or ah, bl
        call cr_set
        pop cx
        pop ax
        ret
sr_mod: push ax
        push cx
        mov ch, ah
        not ch
        call sr_get
        and ah, ch
        or ah, bl
        call sr_set
        pop cx
        pop ax
        ret

; reg_table: apply the rows (index, bits to clear, bits to set) at CS:SI through the routine at
; DI (cr_mod or sr_mod), up to the index FFh. A table keeps a long list of register settings
; readable, one register per line with its source. In: SI, DI. Clobbers: AX, BL, SI.
reg_table:
.next:  mov al, [cs:si]
        cmp al, 0xFF
        je .done
        mov ah, [cs:si+1]
        mov bl, [cs:si+2]
        call di
        add si, 3
        jmp .next
.done:  ret

; gr_table: write the (index, value) pairs at CS:SI to the graphics controller, up to the
; index FFh. Clobbers: AX, DX, SI.
gr_table:
        mov dx, GC_INDEX
.next:  mov ax, [cs:si]
        cmp al, 0xFF
        je .done
        out dx, ax
        add si, 2
        jmp .next
.done:  ret

; s3_unlock: write the keys that open the S3 registers (POST-3; T32/64 11.2.1; CR38, CR39, SR8):
; CR38 = 48h opens CR30-CR3F, CR39 = A5h opens CR40-CR6C, SR08 = 06h opens SR09-SR18.
; Clobbers: AX.
s3_unlock:
        SET_CR 0x38, 0x48
        SET_CR 0x39, 0xA5
        SET_SR 0x08, 0x06
        ret

; s3_lock: SR08, CR38, CR39 = 00h, the power-on (locked) state POST leaves (POST-8).
; Clobbers: AX.
s3_lock:
        SET_SR 0x08, 0x00
        SET_CR 0x38, 0x00
        SET_CR 0x39, 0x00
        ret

; s3_vga_writable: clear the S3 write protections a warm boot may leave set, before any
; standard VGA register is written (POST-35; T32/64 11.2.3 table 11-1): CR33 bits 6, 4, 1 = 0
; (palette, RAMDAC and CR07 writes as on a VGA), CR35 bits 5-4 = 0 (timing registers writable).
; Needs s3_unlock first. Clobbers: AX, BL.
s3_vga_writable:
        MOD_CR 0x33, 0x52, 0x00
        MOD_CR 0x35, 0x30, 0x00
        ret

; pci_read: EAX = the configuration dword at register CL (a multiple of 4) of the device BX (bus
; in BH, device/function in BL, the form the system BIOS passes in AX at the ROM's init, PCI 2.3
; 6.3.3.1.2). Mechanism 1: address with bit 31 set to 0CF8h, data at 0CFCh. Leaves 0CF8h
; pointing at the register, so a write to 0CFCh that follows goes to it. Clobbers: EAX, DX.
pci_read:
        movzx eax, bx
        shl eax, 8              ; bus in bits 23-16, device/function in bits 15-8
        mov al, cl
        or eax, 0x80000000      ; the enable bit
        mov dx, PCI_CONFIG_ADDR
        out dx, eax
        mov dx, PCI_CONFIG_DATA
        in eax, dx
        ret
