; post/chip.inc - the power-on self test (POST) of the card: the steps init (s3trio64.asm) runs
; before it sets mode 03h, and the first of them, which bring the chip up.
;
; Steps, in the order init calls them (the order is spec A's, POST-40, because each step needs
; the one before; T32/64 section 11, "Software Setup", gives the chip's own start-up order):
;   (init first waits the power-up pause, at least 2 ms, s3trio64.asm; POST-41)
;   post_wake      wake the chip up and open its registers         (POST-2, POST-3, POST-35,
;                  POST-46)
;   post_pci       turn on the card's PCI I/O and memory decoding  (POST-1, POST-9)
;   post_linear    linear addressing off                            (POST-11, POST-13)
;   post_engine_wait  wait for a running engine command (warm boot) (project choice)
;                  post/s3state.inc
;   post_mclk      program the memory clock, then a pause           (POST-21 to POST-27, POST-29)
;   mem_size       DRAM power-up, find the memory size              (POST-41, POST-14 to POST-17)
;                  post/memsize.inc
;   post_engine    reset and idle the graphics engine               (POST-30 to POST-33)
;   engine_close   close the engine registers once it is idle       (POST-33, MODE-149)
;   post_s3_state  the S3 registers after POST                      (POST-36)
;   post_bda       BIOS data area, vectors and tables               (POST-37)
;                  the last four: post/s3state.inc
;   post_dclk      mode 03h's pixel clock, then a pause             (project choice, issue #182)
; After the mode set and the sign-on (post/signon.inc), post_lock (post/s3state.inc) locks the
; S3 registers and leaves the index registers on standard registers (POST-8, CONV-14).
;
; A newcomer's map: what a video BIOS must do at POST is not one standard but the sum of
; several. PCI 2.3 section 6.3 says how the system BIOS finds and calls the ROM; the chip's data
; book says how to bring the chip up (T32/64 section 11; memory section 7; clocks section 9);
; the IBM BIOS Interface Technical Reference and RBIL say which BIOS data and vectors a VGA BIOS
; must leave behind (Ferraro 9.3 for an overview). Spec A (cleanroom-facts/s3/cleanroom/
; spec-a-post.md) collects all of them as rules with their sources.

; ---------------------------------------------------------------------------
; post_wake: wake the chip, unlock the S3 registers, make the VGA registers writable.
; The wake-up sequence is the data book's (POST-2; T32/64 11.1 "Chip Wakeup", 14.6): setup mode,
; "respond" in the setup option register, then operational mode with the decoders on
; (vga_enable, which also wakes a board whose setup register is 3C3h, issue #58).
; A Trio64V+ wakes by 3C3h = 01h (video subsystem enabled; V+ 13.1, its book has no setup mode),
; and POST-46 asks for 3C3h bit 0 = 1 after POST on it whatever the sequencer answered before, so
; once the unlock lets is_vplus tell, a Trio64V+ gets the write. A Trio64 gets it only from
; vga_enable when it does not answer: 3C3h may reach a second VGA card (spec A open question 3).
; Clobbers: AX, BL, DX.
; ---------------------------------------------------------------------------
post_wake:
        mov dx, S3_SUBSYS_ENABLE
        mov al, 0x10            ; setup mode
        out dx, al
        mov dx, S3_SETUP_OPTION
        mov al, 0x01            ; the chip responds
        out dx, al
        call vga_enable         ; operational mode, address decoders on
        call s3_unlock          ; POST-3
        call is_vplus
        jnz .vga
        mov dx, VGA_ENABLE
        mov al, 0x01            ; video subsystem enabled (POST-46)
        out dx, al
.vga:   call s3_vga_writable    ; POST-35
        ret

; ---------------------------------------------------------------------------
; is_vplus: ZF = 1 on a Trio64V+ in LPB mode, the chip the Trio64V+ rows of spec A are for
; (POST-44): CR30 = E1h and CR2E = 11h, as on a Trio64, and CR2F bit 6 = 1 (a Trio64 reads 0;
; every CR2F with bit 6 set is a Trio64V+, the two boards read 41h and 54h), then CR6F bit 0 = 0
; (strapped: 0 LPB mode; 1 the Trio64-compatible mode, which takes the Trio64 rows, VP-SYS-1).
; In: the S3 registers unlocked (CR39 = A5h also opens CR6F, POST-45). Clobbers: AX.
; ---------------------------------------------------------------------------
is_vplus:
        mov al, 0x30
        call cr_get
        cmp ah, 0xE1
        jne .done
        mov al, 0x2E
        call cr_get
        cmp ah, 0x11
        jne .done
        mov al, 0x2F
        call cr_get
        not ah                  ; bit 6 = 0 on a Trio64V+
        test ah, 0x40
        jnz .done               ; a Trio64: ZF = 0
        mov al, 0x6F
        call cr_get
        test ah, 0x01           ; ZF = 1: LPB mode
.done:  ret

; ---------------------------------------------------------------------------
; post_pci: if the device at the PCI address the system BIOS passed in AX is ours (vendor 5333h,
; device 8811h, PCI-IDS), set its command register bits 0 and 1 (I/O and memory space decoding)
; and keep every other bit (POST-1, POST-9; PCI 2.3 6.2.2 "Device Control"). If another device
; is there, or none (FFFFFFFFh), the PCI side is left as found and the base address is unknown:
; CF = 1 tells post_linear to leave CR5A as found too (POST-1). Only the low 16-bit command word
; is written: the status word above it has write-1-to-clear bits that must not be touched.
; In: BX = the PCI address (bus in BH, device/function in BL). Out: CF = 1 if it is not our
; device. Clobbers: EAX, CL, DX.
; ---------------------------------------------------------------------------
post_pci:
        xor cl, cl
        call pci_read           ; register 00h: vendor (bits 15-0), device (31-16)
        cmp eax, 0x88115333
        stc
        jne .done               ; not ours: CF = 1
        mov cl, 0x04
        call pci_read           ; register 04h: command (bits 15-0), status (31-16)
        mov dx, ax
        and dx, 0x0003
        cmp dx, 0x0003
        je .done                ; already on (CF = 0)
        or ax, 0x0003           ; CF = 0
        mov dx, PCI_CONFIG_DATA
        out dx, ax              ; the command word alone
.done:  ret

; ---------------------------------------------------------------------------
; post_linear: CR5A bits 6-0 = 0 (bit 7 mirrors BAR0 bit 23 and is kept; CR59 is not written);
; CR58 bits 7, 4, 3 = 0: no linear addressing, the strapped RAS timing, no VL-Bus delay
; (POST-11, POST-13; T32/64 CR58, CR59, CR5A). With CF = 1 from post_pci (AX did not address
; our device) the base is unknown and CR5A stays as found (POST-1). Clobbers: AX, BL.
; ---------------------------------------------------------------------------
post_linear:
        jc .cr58
        MOD_CR 0x5A, 0x7F, 0x00
.cr58:  MOD_CR 0x58, 0x98, 0x00
        ret

; ---------------------------------------------------------------------------
; post_mclk: the memory clock (MCLK), loaded at every POST (POST-21 to POST-27; T32/64 9.1 "Clock
; Synthesis", 9.2 "Clock Reprogramming", SR10, SR11, SR15).
; MCLK = 14.31818 MHz x (M + 2) / ((N + 2) x 2^R) (PLL-1). The MCLK is a build input (POST-23):
; build.py --mclk (make MCLK=, 50 to 70 MHz) computes the nearest PLL setting and passes it as
; MCLK_SR10/MCLK_SR11. The default, 41h/28h (N = 1, R = 2, M = 40), gives 50.11 MHz, under the data
; book's 60 MHz maximum; above 60 MHz is the project's optional board overclock (POST-22).
;   1. a fixed VGA pixel clock is selected first (MISC bit 3 = 0: 25.175 or 28.322 MHz), so
;      the pixel clock stays above half the PCI clock while the MCLK changes (POST-26);
;   2. SR15 = 02h (POST-25);
;   3. SR10, SR11 = the PLL values (POST-23);
;   4. SR15 bit 0 written 1, then 0, loads them (POST-24);
;   5. a pause of MCLK_PAUSE, 600 counts of PIT channel 0: at least 250 us, 500 us when channel 0
;      counts by 1 (pit_delay, hw/timer.inc), before the memory test uses the new clock (POST-29).
; The pause is a project choice (owner, 28 November 2026, issue #182): no book gives a settling
; time, and on the 764-P VI-940 none was needed (spec A, open question 6), but nobody has measured
; one on a Trio64V+. ROMs before 0.7.4 had the same 600 counts at the start of mem_size.
; Clobbers: AX, BX, CX, DX, DI.
; ---------------------------------------------------------------------------
MCLK_PAUSE equ 600              ; PIT counts: at least 250 us in mode 3, 500 us in mode 2
%ifndef MCLK_SR10
%define MCLK_SR10 0x41          ; 50.11 MHz (POST-23)
%define MCLK_SR11 0x28
%endif
post_mclk:
        mov dx, MISC_READ
        in al, dx
        and al, 0xF7            ; MISC bit 3 = 0
        mov dx, MISC_WRITE
        out dx, al
        MOD_SR 0x15, 0xFD, 0x02 ; SR15: bit 1 = 1, every other bit 0
        SET_SR 0x10, MCLK_SR10  ; N bits 4-0, R bits 6-5
        SET_SR 0x11, MCLK_SR11  ; M bits 6-0
        MOD_SR 0x15, 0x00, 0x01 ; load the new values ...
        MOD_SR 0x15, 0x01, 0x00 ; ... and back to 0
        mov cx, MCLK_PAUSE
        jmp pit_delay

; ---------------------------------------------------------------------------
; post_dclk: select the pixel clock (DCLK) of POST's mode 03h before init sets the mode, and wait
; for it to settle, so the mode set's first attribute palette and DAC writes come on a settled
; clock. Project choice (owner, 28 November 2026, issue #182): on the Hercules Terminator 64
; (Trio64V+) the attribute palette and the DAC take no write at most cold boots, from POST on
; until the next power-off (spec A, open question 15). The mode set changes the clock in its MISC
; write (MODE-141) a few dozen port writes before the first AR and DAC writes. A LUT write takes
; 2 DCLKs on the V+ (V+ SR18 bit 6), and neither book gives a settling time for a new clock (V+
; SR15, T32/64 9.2: "delayed for a short but variable period of time").
;   1. the sequencer is held in reset while MISC changes the clock, as in the mode set (MODE-141);
;   2. MISC bits 3-2 = 01b, the 28.322 MHz clock of the 400-line mode 03h (MISC 67h; post_bda
;      leaves 400 lines, POST-34); the mode set writes the same clock again;
;   3. a pause of DCLK_PAUSE, 4800 counts of PIT channel 0: at least 2 ms, 4 ms when channel 0
;      counts by 1 (pit_delay), the same as the power-up pause (s3trio64.asm).
; Only init waits: on good boots every later mode set changes the clock and loads the palette at
; once, and VALIDATE's palette and DAC tests pass on every card after many of them.
; Clobbers: AX, BX, CX, DX, DI.
; ---------------------------------------------------------------------------
DCLK_PAUSE equ 4800             ; PIT counts: at least 2 ms in mode 3, 4 ms in mode 2
post_dclk:
        SET_SR 0x00, 0x01       ; synchronous reset while the clock changes
        mov dx, MISC_READ
        in al, dx
        and al, 0xF3
        or al, 0x04             ; MISC bits 3-2 = 01b: 28.322 MHz
        mov dx, MISC_WRITE
        out dx, al
        SET_SR 0x00, 0x03       ; the sequencer runs again
        mov cx, DCLK_PAUSE
        jmp pit_delay
