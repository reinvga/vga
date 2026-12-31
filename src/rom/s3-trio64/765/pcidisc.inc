; s3-trio64/765/pcidisc.inc - the Trio64V+'s PCI bus disconnects, CR66 bits 7 and 3 (HAS_PCI_DISC)
; Layer: 86C765
;
; CR66 bit 7 (PCI DE) lets the chip end a PCI cycle with a disconnect, so the CPU tries again instead
; of being held on the bus. Bit 3 (PCI DIS) uses that for a write with the Command FIFO (or the LPB
; output FIFO) full and for a read with the Command FIFO not empty (V+ CR66, 6.1.2; VP-REG-2). Bit 3 = 1
; with bit 7 = 0 "is illegal and causes a system hang" (REG-2; UV+ ER010-B item 1), so bit 7 goes on
; first and off last, each in a write of its own.
;
; Owner decision of 31 December 2026 on spec B MQ-20 (issue #501): on in the packed and direct colour
; modes, off in every other mode and after POST (POST-36x, POST-50e), where the Hercules Terminator
; 64's own BIOS has them (VP-REG-2). They are not a fix of the Windows 98 lock-up of WRENCH on that
; board: it came with the bits set from DOS too.

; pci_disconnects: CR66 bits 7 and 3 as the mode wants them, on a Trio64V+ alone: this image also
; boots on a Trio64, where bit 3 is reserved (T32/64 CR66), and leaves CR66 there as it is. The other
; bits of CR66 are kept: bit 0 is load_engine's (MODE-163), bit 1 resets the engine.
; In: AL = 01h in a packed or direct colour mode, 00h in the others (the value of 4AE8h); the S3
; registers unlocked. Clobbers: AX, BL.
pci_disconnects:
        push ax
        call ext_chip_match     ; s3-trio64/post/chip.inc
        pop ax
        jne .done
        test al, al
        jz .off
        MOD_CR 0x66, 0x00, 0x80
        MOD_CR 0x66, 0x00, 0x08
        ret
.off:   MOD_CR 0x66, 0x08, 0x00
        MOD_CR 0x66, 0x80, 0x00
.done:  ret
