; state.inc - INT 10h AH=1Ch (save/restore video state), and the state blocks AH=12h BL=35h
; (the display switch, info.inc) keeps in its 128-byte buffer.
;
; What it is for: a program that takes the screen over for a while (a TSR, a debugger, a task
; switcher) saves the whole video state into a buffer of its own, sets whatever mode it needs,
; and later puts the old state back as if nothing had happened (Ferraro 11.15.3). CX chooses
; the classes (B1C-1): the hardware (the VGA registers and the latches), the BIOS data, the DAC.
; AX=1C00h tells how big the buffer must be, 1C01h saves, 1C02h restores. The buffer is the
; BIOS's own (B1C-6): the caller keeps it whole and restores with the CX it saved with.
; Reading: Ferraro 11.15.3; RBIL INT 10/AH=1Ch with tables #00048-#00050; for the registers,
; Ferraro chapter 10 (one section each), for the latches Ferraro 10.5 and T32/64 CR22.
;
; The buffer: the classes CX names, each right after the one before, in the order hardware,
; BIOS data, DAC (project choice: no header, the CX of the restore finds the blocks):
;   hardware   HS_BYTES (46h) bytes, RBIL #00049 (B1C-2, B1C-3; HS_* in defs.inc)
;   BIOS data  BS_BYTES (32h) bytes, bda_fields below (B1C-4)
;   DAC        DS_BYTES (304h) bytes, RBIL #00050 (B1C-5; DS_* in defs.inc)
; All three: 37Ch bytes, 14 blocks of 64 (B1C00-1, B1C00-2). Every access to the buffer is a
; byte access, so a buffer that runs past offset FFFFh wraps in its segment with no word access
; across the end (assembly.md).
;
; Project choices where bios-rules.md leaves a question open (its "Open questions" of AH=1Ch):
;   Hardware offset 09h (26): the miscellaneous output register, not SR00. It is offset 09h of a
;     parameter table entry, which the rest of the block follows byte for byte, and the restore
;     needs it: it holds the CRTC address (3B4h/3D4h) and the clock. SR00 needs no saving: the
;     restore leaves the sequencer running (03h), as every mode does.
;   The attribute index (26) is saved and restored with its palette address source bit; the
;     index/data flip-flop is left at "index", as every call here leaves it (B10-4).
;   BIOS data (28): not RBIL's 96 bytes from 0040:0049h as they are. That range holds the timer
;     count (006Ch), the keyboard buffer pointers (0080h-0083h) and the disk status bytes too, and
;     putting old values back into them would stop the clock and lose keys. Kept instead: the
;     video fields 0049h-0066h, 0084h-008Ah, the save pointer 00A8h, the equipment word's video
;     bits (0010h bits 5-4: the mode set writes them, B00-18) and the font pointers INT 1Fh and
;     INT 43h (the mode set writes INT 43h, B00-16).
;   DAC (29): the restore leaves the DAC in the saved mode with the saved pixel address; a triple
;     the caller had half read or written starts again at red.
;   CX (25): only bits 0-2 count; the reserved bits 3-15 are ignored. With none of bits 0-2 set,
;     AX=1C00h returns BX = 0 and AX=1C01h, 1C02h touch nothing; all return AL = 1Ch.
;   Saving changes nothing (27, B1C-7): every index register and the DAC state are put back.
;   The latches are read through CR22 (T32/64 14-32) without a memory read; the restore loads
;     them with a read of A000:FFFFh in planar mode and puts the four bytes there back (27).
;   The S3 registers are not saved: the classes are the VGA's (B1C-2). A state saved in a VGA mode
;     restores in any VGA mode, as each VGA mode set puts the S3 registers back to their VGA
;     values (modeset.inc); one saved in VESA mode 101h restores its VGA part only.

; ---------------------------------------------------------------------------
; AH=1Ch: AL = 00h size, 01h save, 02h restore (B1C-8: any other AL returns as it came); CX =
; the classes; ES:BX = the buffer.
; ---------------------------------------------------------------------------
i10_video_state:
        mov al, [bp+CALLER_AL]
        cmp al, 0x02
        ja int10_return
        mov cl, [bp+CALLER_CL]
        and cl, STATE_ALL       ; the reserved bits 3-15 are ignored (project choice, above)
        mov es, [bp+CALLER_ES]
        mov di, [bp+CALLER_BX]
        cmp al, 0x01
        jb .size
        je .save
        call state_restore      ; 02h (B1C02-1)
        jmp .done
.save:  call state_save         ; 01h (B1C01-1)
        jmp .done
.size:  call state_size         ; 00h: BX = the blocks of 64 bytes (B1C00-1)
        add ax, 63
        shr ax, 6
        mov [bp+CALLER_BX], ax
.done:  mov byte [bp+CALLER_AL], 0x1C
        jmp int10_return

; state_size: AX = the bytes the classes CL take. Kept: everything but AX.
state_size:
        xor ax, ax
        test cl, STATE_HW
        jz .bda
        add ax, HS_BYTES
.bda:   test cl, STATE_BDA
        jz .dac
        add ax, BS_BYTES
.dac:   test cl, STATE_DAC
        jz .done
        add ax, DS_BYTES
.done:  ret

; state_save / state_restore: the classes CL into / from the buffer at ES:DI, in the order of
; the buffer (above). In: DS = 0040h. Clobbers: EAX, BX, CX, DX, SI, DI, FS.
state_save:
        test cl, STATE_HW
        jz .bda
        push cx
        call hw_save
        pop cx
        add di, HS_BYTES
.bda:   test cl, STATE_BDA
        jz .dac
        push cx
        call bda_save
        pop cx
        add di, BS_BYTES
.dac:   test cl, STATE_DAC
        jz .done
        call dac_save
.done:  ret

state_restore:
        test cl, STATE_HW
        jz .bda
        push cx
        call hw_restore
        pop cx
        add di, HS_BYTES
.bda:   test cl, STATE_BDA
        jz .dac
        push cx
        call bda_restore
        pop cx
        add di, BS_BYTES
.dac:   test cl, STATE_DAC
        jz .done
        call dac_restore
.done:  ret

; ---------------------------------------------------------------------------
; The hardware class (B1C-2, B1C-3; RBIL #00049).
; ---------------------------------------------------------------------------

; hw_save: the hardware block at ES:DI. The index registers are read first and written back
; last, so the caller finds them as they were. Kept: DI. Clobbers: AX, BX, CX, DX.
hw_save:
        mov dx, SEQ_INDEX
        in al, dx
        mov [es:di+HS_SEQ_INDEX], al
        mov dx, GC_INDEX
        in al, dx
        mov [es:di+HS_GC_INDEX], al
        mov dx, ATTR_PORT       ; a read of 3C0h gives the index (T32/64 ATR_AD)
        in al, dx
        mov [es:di+HS_ATTR_INDEX], al
        mov dx, FEATURE_READ
        in al, dx
        mov [es:di+HS_FEATURE], al
        mov dx, MISC_READ
        in al, dx
        mov [es:di+HS_MISC], al
        call crtc_port
        in al, dx
        mov [es:di+HS_CRTC_INDEX], al
        mov [es:di+HS_CRTC_PORT], dl
        mov [es:di+HS_CRTC_PORT+1], dh
        mov cx, 0x1900          ; CR00-CR18
        lea bx, [di+HS_CRTC]
        call regs_save
        mov dx, SEQ_INDEX
        mov cx, 0x0501          ; SR01-SR04
        lea bx, [di+HS_SEQ]
        call regs_save
        mov dx, GC_INDEX
        mov cx, 0x0900          ; GR00-GR08
        lea bx, [di+HS_GC]
        call regs_save
        xor bx, bx              ; AR00-AR13
.attr:  mov al, bl
        call attr_get
        mov [es:di+bx+HS_ATTR], ah
        inc bx
        cmp bl, 0x14
        jb .attr
        xor bx, bx              ; the latches: CR22 reads the one GR04 selects (T32/64 14-32)
.latch: mov al, 0x04
        mov ah, bl
        call gr_set
        mov al, CR_LATCH
        call cr_get
        mov [es:di+bx+HS_LATCH], ah
        inc bx
        cmp bl, 4
        jb .latch
        mov al, 0x04            ; GR04 as it was
        mov ah, [es:di+HS_GC+4]
        call gr_set
        jmp hw_indexes

; hw_restore: the hardware block at ES:DI into the registers. The latches first: loading them
; needs a memory read with registers of our own, which the block then overwrites. Then the
; registers in the mode set's order (modeset.inc): the sequencer and MISC, the CRTC, the
; attribute and graphics controllers; SR01 last, as the mode set's loader leaves the screen off
; (load_seq_misc). Kept: DI. Clobbers: EAX, BX, CX, DX, SI, FS.
hw_restore:
        call latch_restore
        push di
        mov si, di
        call load_seq_misc      ; also MISC: the CRTC is at the saved port from here on
        call load_crtc
        pop di
        call crtc_port
        add dx, CRTC_TO_STATUS1
        in al, dx               ; the attribute flip-flop to "index" (Ferraro 10.6.1)
        mov al, [es:di+HS_FEATURE]
        out dx, al              ; feature control is written at input status 1's port (Ferraro 10.2.2)
        mov dx, ATTR_PORT
        xor bx, bx              ; AR00-AR13: index (palette address source 0), then data
.attr:  mov al, bl
        out dx, al
        mov al, [es:di+bx+HS_ATTR]
        out dx, al
        inc bx
        cmp bl, 0x14
        jb .attr
        push di
        mov dx, GC_INDEX
        mov cx, 0x0900          ; GR00-GR08
        add di, HS_GC
        call load_regs
        pop di
        mov al, 0x01
        mov ah, [es:di+HS_SEQ]  ; SR01: the screen on or off as saved
        call sr_set
        ; fall through: the index registers

; hw_indexes: the sequencer, CRTC, graphics and attribute indexes from the block at ES:DI, and
; the attribute flip-flop at "index" (B10-4). Kept: DI. Clobbers: AX, DX.
hw_indexes:
        mov dx, SEQ_INDEX
        mov al, [es:di+HS_SEQ_INDEX]
        out dx, al
        mov dx, GC_INDEX
        mov al, [es:di+HS_GC_INDEX]
        out dx, al
        call crtc_port
        mov al, [es:di+HS_CRTC_INDEX]
        out dx, al
        mov al, [es:di+HS_ATTR_INDEX]
        ; fall through

; attr_index_put: the attribute index = AL as it is (palette address source included), and
; the flip-flop at "index" again. Kept: everything.
attr_index_put:
        call attr_index         ; flip-flop to "index", index = AL; the flip-flop is at "data" now
        push ax
        push dx
        call crtc_port
        add dx, CRTC_TO_STATUS1
        in al, dx               ; the flip-flop to "index" (Ferraro 10.6.1)
        pop dx
        pop ax
        ret

; regs_save: the registers CL to CH-1 behind the index port DX into ES:BX on, the opposite of
; load_regs (modeset.inc). Clobbers: AL, BX, CL.
regs_save:
.next:  mov al, cl
        out dx, al
        inc dx
        in al, dx
        dec dx
        mov [es:bx], al
        inc bx
        inc cl
        cmp cl, ch
        jb .next
        ret

; latch_restore: the four latches = the bytes at HS_LATCH of the block at ES:DI. The latches
; take what a CPU read of video memory finds in the four planes, and a write in write mode 0
; with all bits enabled leaves them alone (Ferraro 10.5). So, with planar access to A0000h:
; keep the four bytes at A000:FFFFh (a read per plane, GR04), write the saved latch values there
; (a write per plane, SR02), read the address once to load the latches, and write the kept
; bytes back. The video memory ends as it was. The registers set here are the block's own
; afterwards (hw_restore). Kept: DI. Clobbers: EAX, BX, ECX, FS.
LATCH_ADDR equ 0xFFFF           ; the last byte of the 64 KB at A0000h: past the text pages and
                                ; the graphics screens of every VGA mode (MODE-1)
latch_restore:
        SET_SR 0x04, 0x06       ; planar: no chain 4, no odd/even (Ferraro 10.3.5)
        SET_GR 0x05, 0x00       ; read mode 0, write mode 0 (Ferraro 10.5.8)
        SET_GR 0x06, 0x05       ; graphics, memory at A0000h-AFFFFh (Ferraro 10.5.9)
        SET_GR 0x01, 0x00       ; no set/reset
        SET_GR 0x03, 0x00       ; no rotation, data unchanged
        SET_GR 0x08, 0xFF       ; every bit from the CPU
        push word 0xA000
        pop fs
        xor bx, bx              ; ECX = the four bytes at LATCH_ADDR, plane 0 in CL
.keep:  mov al, 0x04
        mov ah, bl
        call gr_set
        mov al, [fs:LATCH_ADDR]
        mov cl, al
        ror ecx, 8
        inc bx
        cmp bl, 4
        jb .keep
        call .planes            ; the saved latch values into the planes
        mov al, [fs:LATCH_ADDR] ; the read that loads them into the latches
        xor bx, bx              ; the kept bytes back
.back:  mov al, 0x02
        mov ah, 1
        push cx
        mov cl, bl
        shl ah, cl              ; SR02 = plane BL alone
        pop cx
        call sr_set
        mov [fs:LATCH_ADDR], cl
        ror ecx, 8
        inc bx
        cmp bl, 4
        jb .back
        ret
.planes:
        xor bx, bx
.plane: mov al, 0x02
        mov ah, 1
        push cx
        mov cl, bl
        shl ah, cl              ; SR02 = plane BL alone
        pop cx
        call sr_set
        mov al, [es:di+bx+HS_LATCH]
        mov [fs:LATCH_ADDR], al
        inc bx
        cmp bl, 4
        jb .plane
        ret

; ---------------------------------------------------------------------------
; The BIOS data class (B1C-4; the fields: the project choice above).
; ---------------------------------------------------------------------------

; bda_save / bda_restore: the fields of bda_fields to / from the block at ES:DI. The restore
; puts back the equipment word's bits 5-4 only; its other bits are the system's. In: DS =
; 0040h. Kept: DI, DS. Clobbers: AX, BX, CX, SI.
bda_save:
        push ds
        push di
        xor ax, ax
        mov ds, ax              ; the fields by their address in segment 0000h
        mov bx, bda_fields
.next:  mov si, [cs:bx]
        mov cx, [cs:bx+2]
        jcxz .equip
        rep movsb
        add bx, 4
        jmp .next
.equip: mov al, [BDA_SEG * 16 + BDA_EQUIPMENT]
        mov [es:di], al
        pop di
        pop ds
        ret

bda_restore:
        push ds
        push di
        xor ax, ax
        mov ds, ax
        mov si, di              ; DS:DI = a field, ES:SI = its bytes in the block
        mov bx, bda_fields
.next:  mov di, [cs:bx]
        mov cx, [cs:bx+2]
        jcxz .equip
.copy:  mov al, [es:si]
        mov [di], al
        inc si
        inc di
        dec cx
        jnz .copy
        add bx, 4
        jmp .next
.equip: mov al, [es:si]
        and al, 0x30
        and byte [BDA_SEG * 16 + BDA_EQUIPMENT], 0xCF
        or [BDA_SEG * 16 + BDA_EQUIPMENT], al
        pop di
        pop ds
        ret

; ---------------------------------------------------------------------------
; The DAC class (B1C-5; RBIL #00050).
; ---------------------------------------------------------------------------

; dac_save: the DAC block at ES:DI: the DAC's mode (3C7h bits 1-0: 00b write, 11b read, T32/64
; DAC_STS; Ferraro 10.7.4 has the two values the other way round, the data book is the chip's),
; the pixel address (3C8h, T32/64 DAC_WR_AD), the mask, the 256 colours, and AR14. The colours are read
; through the read index, so the mode and address are put back after (dac_state). Kept: DI.
; Clobbers: AX, CX, DX.
dac_save:
        push di
        mov dx, DAC_READ_INDEX
        in al, dx
        and al, 0x03
        mov [es:di+DS_MODE], al
        mov dx, DAC_WRITE_INDEX
        in al, dx
        mov [es:di+DS_INDEX], al
        mov dx, DAC_MASK
        in al, dx
        mov [es:di+DS_MASK], al
        mov dx, DAC_READ_INDEX
        xor al, al
        out dx, al
        mov dx, DAC_DATA
        mov cx, 256 * 3
        add di, DS_COLOURS
        rep insb                ; byte reads: the buffer may wrap at FFFFh
        pop di
        call dac_state
        mov dx, ATTR_PORT
        in al, dx               ; the attribute index, to put back
        push ax
        mov al, 0x14
        call attr_get
        mov [es:di+DS_COLOUR_SEL], ah
        pop ax
        jmp attr_index_put

; dac_restore: the DAC block at ES:DI into the DAC and AR14. Kept: DI. Clobbers: AX, CX, DX, SI.
dac_restore:
        mov dx, DAC_WRITE_INDEX
        xor al, al
        out dx, al
        inc dx                  ; DAC_DATA
        mov cx, 256 * 3
        lea si, [di+DS_COLOURS]
        push ds
        push es
        pop ds
        rep outsb               ; a table into the DAC (assembly.md, "Port I/O")
        pop ds
        mov dx, DAC_MASK
        mov al, [es:di+DS_MASK]
        out dx, al
        mov dx, ATTR_PORT
        in al, dx               ; the attribute index, to put back
        push ax
        mov al, 0x14
        mov ah, [es:di+DS_COLOUR_SEL]
        call attr_set
        pop ax
        call attr_index_put
        ; fall through: the mode and address

; dac_state: the DAC's mode and pixel address from the block at ES:DI: the address goes to the
; read index (3C7h) when the DAC was in read mode, else to the write index (3C8h) (Ferraro
; 10.7.1, 10.7.2). Kept: everything but AX, DX.
dac_state:
        mov dx, DAC_WRITE_INDEX
        cmp byte [es:di+DS_MODE], 0x03
        jne .out
        mov dx, DAC_READ_INDEX
.out:   mov al, [es:di+DS_INDEX]
        out dx, al
        ret

section modedata
; The BIOS data fields of the BIOS data class, by their address in segment 0000h, and their
; bytes; a count of 0 ends the list. 49 bytes, and the equipment byte after them: BS_BYTES.
bda_fields:
        dw BDA_SEG * 16 + BDA_MODE, 0x67 - BDA_MODE     ; 0049h-0066h: mode to CGA palette (BDA-2 to BDA-11)
        dw BDA_SEG * 16 + BDA_LAST_ROW, 0x8B - BDA_LAST_ROW     ; 0084h-008Ah: rows to DCC index (BDA-12 to BDA-18)
        dw BDA_SEG * 16 + BDA_SAVE_PTR, 4               ; the save pointer (BDA-19)
        dw VEC_INT1F, 4                                 ; INT 1Fh, INT 43h: the font pointers (TAB-28)
        dw VEC_INT43, 4
        dw 0, 0
section .text
%if (0x67 - BDA_MODE) + (0x8B - BDA_LAST_ROW) + 4 + 4 + 4 + 1 != BS_BYTES
%error "bda_fields and BS_BYTES differ"
%endif
