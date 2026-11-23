; post.inc - the power-on self test (POST) of the card: the steps init (s3trio64.asm) runs
; before it sets mode 03h.
;
; Steps, in the order init calls them (the order is spec A's, POST-40, because each step needs
; the one before; T32/64 section 11, "Software Setup", gives the chip's own start-up order):
;   post_wake      wake the chip up and open its registers         (POST-2, POST-3, POST-35)
;   post_pci       turn on the card's PCI I/O and memory decoding  (POST-1, POST-9)
;   post_linear    linear addressing off                            (POST-11, POST-13)
;   post_mclk      program the memory clock                         (POST-21 to POST-27)
;   mem_size       DRAM power-up, find the memory size              (POST-41, POST-14 to POST-17)
;   post_engine    reset and idle the graphics engine               (POST-30 to POST-33)
;   engine_close   close the engine registers once it is idle       (POST-33, MODE-149)
;   post_s3_state  the S3 registers after POST                      (POST-36)
;   post_bda       BIOS data area, vectors and tables               (POST-37)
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
        call s3_vga_writable    ; POST-35
        ret

; ---------------------------------------------------------------------------
; post_pci: if the device at the PCI address the system BIOS passed in AX is ours (vendor 5333h,
; device 8811h, PCI-IDS), set its command register bits 0 and 1 (I/O and memory space decoding)
; and keep every other bit (POST-1, POST-9; PCI 2.3 6.2.2 "Device Control"). If another device
; is there the PCI side is left as found. Only the low 16-bit command word is written: the
; status word above it has write-1-to-clear bits that must not be touched.
; In: BX = the PCI address (bus in BH, device/function in BL). Clobbers: EAX, CL, DX.
; ---------------------------------------------------------------------------
post_pci:
        xor cl, cl
        call pci_read           ; register 00h: vendor (bits 15-0), device (31-16)
        cmp eax, 0x88115333
        jne .done
        mov cl, 0x04
        call pci_read           ; register 04h: command (bits 15-0), status (31-16)
        mov dx, ax
        and dx, 0x0003
        cmp dx, 0x0003
        je .done                ; already on
        or ax, 0x0003
        mov dx, PCI_CONFIG_DATA
        out dx, ax              ; the command word alone
.done:  ret

; ---------------------------------------------------------------------------
; post_linear: CR5A bits 6-0 = 0 (bit 7 mirrors BAR0 bit 23 and is kept; CR59 is not written);
; CR58 bits 7, 4, 3 = 0: no linear addressing, the strapped RAS timing, no VL-Bus delay
; (POST-11, POST-13; T32/64 CR58, CR59, CR5A). Clobbers: AX, BL.
; ---------------------------------------------------------------------------
post_linear:
        MOD_CR 0x5A, 0x7F, 0x00
        MOD_CR 0x58, 0x98, 0x00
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
;   4. SR15 bit 0 written 1, then 0, loads them (POST-24).
; No settling wait is needed (spec A, open question 6, answered). Clobbers: AX, BL, DX.
; ---------------------------------------------------------------------------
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
        ret

; ---------------------------------------------------------------------------
; mem_size: the DRAM power-up and the memory size (POST-41, POST-14 to POST-17; T32/64 section 7).
;
; Power-up: the DRAM data sheet asks for 200 us after power-on, then eight RAS cycles before the
; memory is relied on (V53C16256H "Power-On", primary extract v53c16256h-power-up-and-refresh.md).
; The pause is measured on the PIT: 600 counts last at least 250 us whether channel 0 counts by
; 1 or by 2. The eight cycles are eight reads 8 KB apart, so each falls in a different DRAM row
; and needs a new RAS cycle (a read inside an open row would not; decision A-1).
;
; Size: 4 MB is tried, then 2 MB, then 1 MB (mem_try; POST-15). If none holds, the 1 MB code
; stays (decision A-5b). 4 MB is fast page memory only (T64-MEM-3): with EDO (CR36 bit 2 = 0) it
; is not tried. For it pin 50 must be RAS1, the upper 2 MB, so SRA bit 6 = 1 while it is tried,
; and 0 again if it does not hold; on a 2 MB board pin 50 is an output enable (POST-17; T32/64
; 7.1, SRA). The 4 MB candidate was left out until 23 November 2026 (issue #44).
;
; How the memory is reached: memory on (MISC bit 1), chain 4 with all planes written, a 64 KB
; window at A0000h, and the S3 "enhanced" mapping (CR31 bit 3) with the 64 KB page in CR6A
; (CR31 bit 0) so any page of the card's memory can be put in the window (T32/64 CR31, CR6A).
; CR31 and CR6A are 00h again afterwards; CR36 bits 4-0 (the strapped memory type) are kept.
; Clobbers: EAX, BX, CX, DX, SI, DI, ES.
; ---------------------------------------------------------------------------
mem_size:
        mov cx, 600             ; the DRAM power-up pause
        call pit_delay
        mov dx, MISC_READ       ; MISC bit 1 = 1: the CPU reaches video memory
        in al, dx
        or al, 0x02
        mov dx, MISC_WRITE
        out dx, al
        SET_SR 0x02, 0x0F       ; all planes
        SET_SR 0x04, 0x0E       ; chain 4, extended memory, no odd/even
        mov si, mem_size_gr     ; plain writes to a 64 KB window at A0000h
        call gr_table
        SET_CR 0x31, 0x09       ; enhanced mapping, the page from CR6A
        SET_CR 0x6A, 0x00       ; page 0
        mov ax, 0xA000
        mov es, ax
        xor si, si              ; eight reads 8 KB apart: the DRAM initialisation cycles
.ras:   mov al, [es:si]
        add si, 0x2000
        jnz .ras
        mov al, 0x36            ; fast page (CR36 bit 2 = 1, POST-14)?
        call cr_get
        test ah, 0x04
        jz .two
        MOD_SR 0x0A, 0x00, 0x40 ; SRA bit 6 = 1: pin 50 is RAS1 (POST-17)
        mov ax, 0x3F00          ; 4 MB: CR36 code 000b, last page 63
        call mem_try
        jnc .found
        MOD_SR 0x0A, 0x40, 0x00 ; not 4 MB: SRA bit 6 = 0 again (POST-17)
.two:   mov ax, 0x1F80          ; 2 MB: CR36 code 100b, last page 31
        call mem_try
        jnc .found
        mov ax, 0x0FC0          ; 1 MB: code 110b, last page 15; kept even if it fails (A-5b)
        call mem_try
.found: SET_CR 0x31, 0x00       ; back to the POST values
        SET_CR 0x6A, 0x00
        ret

; The graphics controller for the memory test: GR01 = 00h no set/reset, GR03 = 00h no rotate
; and no logical function, GR05 = 00h write mode 0, GR06 = 05h graphics at A0000h-AFFFFh,
; GR08 = FFh every bit written (Ferraro 10.5).
mem_size_gr:
        db 0x01, 0x00
        db 0x03, 0x00
        db 0x05, 0x00
        db 0x06, 0x05
        db 0x08, 0xFF
        db 0xFF

; mem_try: does the candidate size hold? In: AL = its CR36 bits 7-5 code, AH = its last 64 KB
; page; ES = A000h. Out: CF = 0 if it holds. Clobbers: EAX, BX, CX.
; The test: pattern A goes to the last page first, then pattern B (its complement) to the middle
; page (the last page of the next smaller size) and to page 0; then all three are read back. The
; order matters on a card with less memory: a page that is not there may echo what the data bus
; last carried, which is B, not A; and a last page that wraps onto the middle page or page 0 has
; been overwritten with B. Either way the last page no longer reads A.
MEM_PATTERN_LO equ 0x5AA5C33C
MEM_PATTERN_HI equ 0x0FF0E11E

mem_try:
        mov cx, ax              ; CL = the code, CH = the last page
        mov ax, 0xE036          ; CR36 bits 7-5 = the code, bits 4-0 kept
        mov bl, cl
        call cr_mod
        mov ah, ch              ; the last page: pattern A
        call .page
        mov dword [es:0], ~MEM_PATTERN_LO
        mov dword [es:4], ~MEM_PATTERN_HI
        mov ah, ch              ; the middle page, (last + 1) / 2 - 1: pattern B
        inc ah
        shr ah, 1
        dec ah
        mov cl, ah              ; CL = the middle page from here on
        call .page
        call .write_b
        xor ah, ah              ; page 0: pattern B
        call .page
        call .write_b
        mov ah, ch              ; the last page must still hold A
        call .page
        cmp dword [es:0], ~MEM_PATTERN_LO
        jne .no
        cmp dword [es:4], ~MEM_PATTERN_HI
        jne .no
        mov ah, cl              ; the middle page and page 0 must still hold B
        call .page
        call .is_b
        jne .no
        xor ah, ah
        call .page
        call .is_b
        jne .no
        clc
        ret
.no:    stc
        ret
.page:  mov al, 0x6A            ; CR6A = AH: the page in the A0000h window
        jmp cr_set
.write_b:
        mov dword [es:0], MEM_PATTERN_LO
        mov dword [es:4], MEM_PATTERN_HI
        ret
.is_b:  cmp dword [es:0], MEM_PATTERN_LO        ; ZF = 1: pattern B in the window
        jne .ret
        cmp dword [es:4], MEM_PATTERN_HI
.ret:   ret

; ---------------------------------------------------------------------------
; post_engine: the graphics engine (POST-30 to POST-33; T32/64 section 13 and the command
; registers of section 18; primary extract trio32-64-enhanced-mode-graphics-engine.md).
; CR40 bit 0 = 1 opens the engine registers. The engine is reset (42E8h bits 15-14 = 10b), then
; enabled (01b), with its interrupts off (bits 11-8 = 0) and their status cleared (bits 3-0 = 1);
; 4AE8h = 0 (VGA, no linear addressing, no MMIO); BEE8h index Dh and Eh at their power-on
; values. CR40 bit 0 goes back to 0 only once the engine reports idle (9AE8h bit 9 = 0) within a
; bounded number of reads (POST-8); if it never does, CR40 bit 0 stays 1 rather than hang
; (POST-33). Clobbers: AX, BL, CX, DX.
; ---------------------------------------------------------------------------
post_engine:
        MOD_CR 0x40, 0x00, 0x01
        OUTW S3_SUBSYS_CTRL, 0x800F     ; reset
        OUTW S3_SUBSYS_CTRL, 0x400F     ; enable
        OUTW S3_ADV_FUNC, 0x0000
        OUTW S3_MULTIFUNC, 0xD000
        OUTW S3_MULTIFUNC, 0xE000
        ; fall through

; engine_close: CR40 bit 0 = 0, the engine registers closed, once the engine reports idle (9AE8h
; bit 9 = 0) within a bounded number of reads; if it never does, CR40 bit 0 stays 1 rather than
; hang (POST-33; T32/64 11.2.2). POST and every VGA mode set end with it (MODE-149).
; Clobbers: AX, BL, CX, DX.
engine_close:
        mov dx, S3_GP_STAT
        mov cx, 10000
.idle:  in ax, dx
        test ax, 0x0200
        jz .lock
        dec cx
        jnz .idle
        ret                     ; never idle: CR40 bit 0 stays 1
.lock:  MOD_CR 0x40, 0x01, 0x00
        ret

; ---------------------------------------------------------------------------
; post_s3_state: the S3 registers after POST that no step above set (POST-36, rows b to z: the
; data book's power-on values, T32/64 sections 15-17). The mode set (modeset.inc) writes the
; rest. Clobbers: AX, BX, DX, SI.
; ---------------------------------------------------------------------------
post_s3_state:
        call crtc_port
        mov si, post_cr
        call reg_table
        mov dx, SEQ_INDEX
        mov si, post_sr
        call reg_table
        ret

; Rows: index, bits to clear, bits to set; FFh ends the table. The letter is the POST-36 row.
post_cr:
        db 0x31, 0xFF, 0x00     ; CR31 = 00h: IBM mapping, no display start bits (36i)
        db 0x32, 0xFF, 0x00     ; CR32 = 00h: no interrupt generation (36j)
        db 0x33, 0xFF, 0x00     ; CR33 = 00h (36k)
        db 0x35, 0xFF, 0x00     ; CR35 = 00h (36k)
        db 0x34, 0x17, 0x00     ; CR34 bits 4, 2-0 = 0 (36l)
        db 0x3A, 0xBF, 0x00     ; CR3A bits 7, 5-0 = 0: bursts on, VGA path, 3 refreshes (36m)
        db 0x40, 0xC0, 0x20     ; CR40 bits 7-6 = 0, bit 5 = 1, bit 4 kept (36n)
        db 0x42, 0xFF, 0x00     ; CR42 = 00h: non-interlaced (36o)
        db 0x43, 0xFF, 0x00     ; CR43 = 00h (36o)
        db 0x45, 0xFF, 0x00     ; CR45 = 00h: hardware cursor off (36p)
        db 0x50, 0xFF, 0x00     ; CR50 = 00h (36q)
        db 0x51, 0xFF, 0x00     ; CR51 = 00h (36q)
        db 0x53, 0xFF, 0x00     ; CR53 = 00h: no MMIO (36r)
        db 0x55, 0xFF, 0x00     ; CR55 = 00h: 3C8h reads the RAMDAC (36t)
        db 0x56, 0xFF, 0x00     ; CR56 = 00h (36u)
        db 0x57, 0xFF, 0x00     ; CR57 = 00h (36u)
        db 0x63, 0xFF, 0x00     ; CR63 = 00h (36u)
        db 0x66, 0xC0, 0x00     ; CR66 bits 7-6 = 0: no disconnects, pixel bus driven (36x)
        db 0x67, 0xFF, 0x00     ; CR67 = 00h: colour mode 0 (36s)
        db 0x69, 0xFF, 0x00     ; CR69 = 00h (36y)
        db 0x6A, 0xFF, 0x00     ; CR6A = 00h (36y)
        db 0xFF
post_sr:
        db 0x09, 0xFF, 0x00     ; SR09 = 00h (36b)
        db 0x0A, 0x3F, 0x00     ; SRA bits 5-0 = 0; bit 6 as mem_size left it, 1 for 4 MB (36c)
        db 0x0B, 0xFF, 0x00     ; SRB = 00h (36d)
        db 0x0D, 0xFF, 0x00     ; SRD = 00h: syncs normal, feature connector off (36e)
        db 0x14, 0xFF, 0x00     ; SR14 = 00h: both PLLs on (36g)
        db 0x18, 0xFF, 0x00     ; SR18 = 00h (36h)
        db 0xFF

; ---------------------------------------------------------------------------
; post_bda: the VGA fields of the BIOS data area and the video vectors (POST-37). The mode set
; fills the fields that belong to a mode; these are the ones that describe the adapter.
;   0087h = 60h: 256 KB (bits 6-5, POST-19), colour display (bit 1 = 0, POST-42), cursor
;           emulation on (bit 0 = 0), the video system active (BDA-14)
;   0088h = 09h: switch setting 9h, no feature connector bits (BDA-15)
;   0089h = 11h: 400 lines for the text modes (bits 7, 4 = 01b), VGA active (bit 0); default
;           palette loading on, grey summing off, colour display (bits 3-1 = 0) (BDA-16)
;   008Ah = 00h: DCC table entry 0 (BDA-18)
;   00A8h: the save pointer table in the ROM (BDA-19, TAB-16; tables.inc)
; INT 1Fh: the 8x8 glyphs of codes 80h-FFh; INT 43h: the 8x8 font (TAB-28).
; INT 6Dh: our INT 10h entry (TAB-30). INT 42h was set when init hooked INT 10h.
; Clobbers: AX.
; ---------------------------------------------------------------------------
post_bda:
        push ds
        mov ax, BDA_SEG
        mov ds, ax
        mov byte [BDA_VIDEO_CTL], 0x60
        mov byte [BDA_SWITCHES], 0x09
        mov byte [BDA_VGA_FLAGS], 0x11
        mov byte [BDA_DCC_INDEX], 0x00
        mov word [BDA_SAVE_PTR], save_ptr_table
        mov word [BDA_SAVE_PTR+2], ROMSEG
        xor ax, ax
        mov ds, ax
        pushf
        cli                     ; no interrupt may see a half-written vector
        mov word [VEC_INT1F], font8x8 + 128*8
        mov word [VEC_INT1F+2], ROMSEG
        mov word [VEC_INT43], font8x8
        mov word [VEC_INT43+2], ROMSEG
        mov word [VEC_INT6D], int10
        mov word [VEC_INT6D+2], ROMSEG
        popf
        pop ds
        ret
