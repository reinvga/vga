; s3-trio64/state/svga.inc - the Super VGA class of VBE 4F04h (CX bit 3, VBE12 6.6): the S3
; registers a mode set writes (s3-trio64/mode/s3regs.inc, s3-trio64/vbe/vesaregs.inc), saved into and
; restored from the S3 block (SVGA_STATE_BYTES in s3-trio64/defs.inc). The function is
; vga/vbe/vbe.inc's, the buffer and the other three classes are vga/state/state.inc's: AH=1Ch saves the
; VGA's registers only, and VBE 1.2 adds this class so that CX = 000Fh saves the whole state but
; video memory (VBE12 6.6).
; Layer: S3 Trio64 family
;
; What is in the block (project choice: VBE 1.2 leaves the contents to the BIOS):
;   the registers of s3_state_regs, a byte each in the list's order: every S3 register the
;     mode sets and POST give a value that may differ between modes, the graphics engine's
;     register lock CR40, the DPMS syncs SR0D and SRA (its bit 7, the 2-MCLK writes, set by
;     POST, s3-trio64/post/s3state.inc) among them (T32/64 sections 15-17)
;   the value the last mode set wrote to the graphics engine's 4AE8h: 01h in a packed or direct
;     colour VESA mode, else 00h (MODE-132, MODE-146), from the mode in 0040:0049h. The data
;     book has 4AE8h read/write (T32/64 18), but no card run has read it back yet, and a wrong
;     value restored could turn on linear addressing or MMIO (bits 4, 5), so the block keeps
;     what this ROM wrote (project choice).
; Not in it: the S3 keys SR08, CR38, CR39 (a save and a restore leave them as found, as every
; call does, CONV-8), the hardware cursor (CR45-CR4F: reading CR45 moves the cursor's stack
; pointer, T32/64 CR45, so the save would change the state; this ROM never uses the cursor), CR66 (the
; restore sets its PCI disconnect bits from the 4AE8h value, as a mode set does; pci_disconnects),
; the PLL and memory clock registers POST sets once (SR10, SR11, SR14), and the graphics engine's
; drawing registers.
;
; Saving changes nothing: the registers are only read, and the indexes and keys go back as
; found (chip_open_call). The restore runs with the screen off (state_restore, vga/state/state.inc),
; as CR54 and CR60 need (MODE-138; T32/64 7.4). It waits for an idle graphics engine, writes 4AE8h
; while CR40 bit 0 is open (MODE-132), then the list, CR40 as saved among it, and loads the pixel
; clock of SR12 and SR13 with a pulse of SR15 bit 5 (MODE-121, REG-1: the bit never stays 1).
;
; Routines: chip_state_save, chip_state_restore (hooks of vga/hooks.inc), s3_regs_save,
; s3_regs_restore, s3_list_save, s3_list_load.

; chip_state_save / chip_state_restore: the S3 block at ES:DI to / from the registers.
; In: DS = 0040h. Kept: DI. Clobbers: AX, BX, ECX, DX, SI.
chip_state_save:
        mov bx, s3_regs_save
        jmp chip_open_call      ; s3-trio64/hw/ext.inc
chip_state_restore:
        mov bx, s3_regs_restore
        jmp chip_open_call

s3_regs_save:
        push di
        call s3_list_save
        push di
        call current_mode_row
        mov al, [cs:di+TM_FLAGS]
        pop di
        and al, TM_VESA | TM_256
        cmp al, TM_VESA | TM_256
        sete [es:di]            ; 4AE8h as chip_mode_ext set it (s3-trio64/mode/s3regs.inc)
        pop di
        ret

; s3_regs_restore: the idle wait first, as a program may restore while a command still draws: CR40
; bit 0 may go to 0 only when the engine is not busy (T32/64 11.2.2, V+ 13.2.2; MODE-149), and the
; list changes the memory mapping under it. The wait is bounded, and an engine still busy after it is
; reset, as in POST (post_engine_wait; POST-33, POST-30). 4AE8h comes before the other registers, as
; in a mode set (load_engine). In: the screen off, the S3 registers open. Kept: DI. Clobbers: AX, BX,
; ECX, DX, SI.
s3_regs_restore:
        push di
        call engine_open
        call engine_idle        ; s3-trio64/hw/engine.inc
        jnc .idle
        call engine_abort
.idle:  mov dx, S3_ADV_FUNC
        movzx ax, byte [es:di+S3_STATE_REGS]    ; 4AE8h follows the list in the block
        out dx, ax
%if PCI_DISCONNECT
        call pci_bus_mode       ; CR3A bit 7, CR66 bits 7 and 3 as the restored mode has them
%endif
        call s3_list_load       ; CR40 as saved among them
        mov al, 0x15            ; the clock of SR12, SR13 in (MODE-121, REG-1)
        call sr_get
        or ah, 0x20
        call sr_set
        and ah, ~0x20 & 0xFF
        call sr_set
        pop di
        ret

; s3_list_save / s3_list_load: the registers of s3_state_regs into / from the bytes at ES:DI
; on; DI ends after them. Clobbers: AX, DX, SI.
s3_list_save:
        call crtc_port
        mov si, s3_state_regs
.next:  mov al, [cs:si]
        inc si
        cmp al, 0xFF
        je .sr
        out dx, al
        inc dx
        in al, dx
        dec dx
        mov [es:di], al
        inc di
        jmp .next
.sr:    cmp dx, SEQ_INDEX
        je .done
        mov dx, SEQ_INDEX       ; the second list: the sequencer
        jmp .next
.done:  ret

s3_list_load:
        call crtc_port
        mov si, s3_state_regs
.next:  mov al, [cs:si]
        inc si
        cmp al, 0xFF
        je .sr
        mov ah, [es:di]
        inc di
        out dx, ax
        jmp .next
.sr:    cmp dx, SEQ_INDEX
        je .done
        mov dx, SEQ_INDEX
        jmp .next
.done:  ret

section modedata
; The registers of the S3 block: the CRTC's, FFh, the sequencer's, FFh. The write protections
; CR33 and CR35 come last of the CRTC's, so a restore writes them after the registers they could
; guard (T32/64 11.2.3 table 11-1); SR15 after SR12 and SR13, whose clock it loads.
s3_state_regs:
        db 0x31, 0x32, 0x34, 0x3A, 0x3B, 0x3C, 0x40, 0x42, 0x43, 0x50, 0x51, 0x53, 0x54, 0x55
        db 0x58, 0x5D, 0x5E, 0x60, 0x67, 0x69, 0x6A, 0x33, 0x35, 0xFF
        db 0x0A, 0x0B, 0x0D, 0x12, 0x13, 0x15, 0x18, 0xFF
S3_STATE_REGS equ $ - s3_state_regs - 2
section .text
