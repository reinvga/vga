; s3-trio64/hw/pcibus.inc - the PCI read bursts and disconnects of the packed and direct colour modes
; Layer: S3 Trio64 family
;
; Two build inputs, which a board profile may change for a card that is not stable on its motherboard
; (build.py; s3-trio64/hooks.inc has the defaults: bursts on, disconnects off):
;   PCI_BURST 0        build.s3.trio64.pci.burst=0: CR3A bit 7 = 1, PCI read bursts disabled; build.py turns
;                      PCI_DISCONNECT on with it
;   PCI_DISCONNECT 1   build.s3.trio64.pci.disconnect=1: CR66 bit 7 = 1, the chip may end a PCI cycle
;                      with a disconnect, and on a Trio64V+ also bit 3 = 1, which uses that for a write
;                      with the Command FIFO (or the LPB output FIFO) full and for a read with the
;                      Command FIFO not empty (V+ CR66, 6.1.2; VP-REG-2; bit 3 is reserved on a Trio64)
; They hold in the packed and direct colour modes alone: every other mode set and POST turn bursts on and
; disconnects off (POST-36m, POST-36x, POST-50e). With PCI_DISCONNECT 0, the default, this file is left
; out and no mode set writes the bits (MODE-177). With 1 a mode set departs from MODE-177, which lists
; CR66 among the registers no mode set writes.
;
; The order: CR66 bit 7 must be 1 before CR3A bit 7 is set (T64-PCI-1). Bit 3 = 1 with bit 7 = 0 "is illegal and causes a system hang" (REG-2; UV+ ER010-B
; item 1). So CR66 bit 7 goes on first and off last.
;
; The disconnects are off in every image without the profile's line, as POST-36x has them (owner decision on
; spec B MQ-20, 1 January 2027, issue #646). With them on, the STB Powergraph 64 (Trio64V+, CR2F = 41h) lost
; CPU writes to video memory: the last ones before a 4F05h bank switch, in S3TESTS' test of all banks. The
; images of ROM 1.0.33 and 1.0.35 to 1.0.41 had them on on the Trio64V+ (issue #501), as the Hercules
; Terminator 64's own BIOS has (VP-REG-2); they are no cure for the lock-up of WRENCH on that board.

; pci_bus_mode: the bits as the mode and the profile want them. The other bits of CR3A and CR66 are kept: bit 0
; of CR66 is load_engine's (MODE-163), bit 1 resets the engine. The mode's own CR3A row leaves bit 7 alone in an
; image with PCI_BURST 0 (vesaparm.py).
; In: AL = 01h in a packed or direct colour mode, 00h in the others (the value of 4AE8h); the S3
; registers unlocked. Clobbers: AX, BL.
pci_bus_mode:
        test al, al
        jz .off
        MOD_CR 0x66, 0x00, 0x80
%if HAS_PCI_DISC
        call ext_chip_match     ; a Trio64V+? This image also boots on a Trio64 (s3-trio64/post/chip.inc)
        jne .burst
        MOD_CR 0x66, 0x00, 0x08
.burst:
%endif
%if PCI_BURST == 0
        MOD_CR 0x3A, 0x00, 0x80
%endif
        ret
.off:   MOD_CR 0x3A, 0x80, 0x00
        MOD_CR 0x66, 0x08, 0x00 ; as POST, on either chip: a driver may have set it
        MOD_CR 0x66, 0x80, 0x00
        ret
