; Open PCI option ROM: a POST-time identity banner for any conventional PCI card
; (PCI 2.1 and later; the image follows the expansion ROM header and PCI data
; structure of PCI Local Bus Specification 2.1/2.3, section 6.3, and the
; project's option ROM rules ROM-1 to ROM-4, docs/cleanroom/spec-a-post.md).
; The BIOS maps the ROM, copies the image to RAM, far-calls the entry point
; at offset 3 and the code prints its identity banner on the INT 10h teletype
; (the name and version, then the card's vendor:device IDs read from the PCI
; data structure, like a VGA BIOS printing its signoff) and
; beeps high-low high-low (four tones: 1200 Hz, 600 Hz, 1200 Hz, 600 Hz) on
; the PC speaker, holds the text for about 1 s more (the string is up for
; about 2.5 s in all) and returns with CF=0.
;
; Entry (init): AX = bus number in AH, device/function in AL; the routine
; preserves every register and returns by RETF, status in CF (0 = success,
; 1 = error). Called in real mode only, from the RAM copy. The entry does
; not test CF: not every system BIOS calls with CF=1 (the emulator starts
; a ROM with CF=0, and so do BIOSes without the old PCI BIOS double call),
; so the work runs on the first call whatever CF says.
;
; The work runs once per machine, not once per image copy: a 64 KB part
; carries the 32 KB image once plus FFh padding (PAD=64) and a BIOS that
; scans the ROM window for 55h AAh (or calls the entry twice, the old PCI
; BIOS CF=0 convention) would otherwise run every copy and beep again. The
; done flag
; therefore lives in the BIOS data area at 0040:00FFh (the inter-application
; communication area), which all shadow copies of the image share. The
; image itself is never written: the port 61h value is kept on the stack,
; and the image sum stays 00h (ROM-6).
;
; The image is exactly 32 KB (the Initialization Size byte 02h and the PCIR
; Image Length say so; build.py pads with 00h and fixes the checksum at
; offset 6, ROM-3), meant to be flashed twice into a 64 KB EEPROM: a board
; may map either half (ROM-4). The vendor/device IDs are S3's Trio64,
; 5333h:8811h (pci.ids: 5333 "S3 Graphics Ltd.", 8811 "86c764/765
; [Trio32/64/64V+]"; ROM-2); build.py --vendor/--device overwrite them in
; the PCI data structure. A PCI 2.1 POST skips an image whose IDs do not
; match the card (section 6.3.2), so build another card's ROM with its IDs.
;
; Beep via PIT channel 2 (ports 43h/42h/61h). The tone waits latch-read PIT
; channel 0 (counter latch command, the channel is never reprogrammed) and
; need no interrupt and no BIOS tick: the system BIOS may call the ROM with
; interrupts off (CONV-6). Assembler: NASM 3.02, -f bin (src/rom/build.py).
;
; INT 10h, a first skeleton: the init points the INT 10h vector at int10 below (before it
; prints, so the banner already goes through it), and int10 only counts the calls, in the
; doubleword at 0040:00F8h (the inter-application area, next to the done flag; 0 after the
; init), and returns with every register and flag as the caller gave them. No function is
; carried out yet. The count shows from outside that the handler runs (86Box: memr 0x4F8 4).
; Real-mode code for a 486 or later (ROM-7): 32-bit registers where they fit, written plainly,
; with nothing that is slow on a Pentium (no LOOP, ENTER or LEAVE).
bits 16
cpu 486
org 0

; ---------------------------------------------------------------------------
; Expansion ROM header, PCI 2.1/2.3 section 6.3.3.1 (PC-compatible). The
; checksum byte at 06h is patched by build.py so the sum of all 32768 image
; bytes is 0 mod 256. The pointer to the PCI data structure is at 18h-19h
; (PCI 2.1 moved it from the old 10h); 06h-17h is application data.
; ---------------------------------------------------------------------------
        db 0x55, 0xAA           ; 00h: signature
        db 0x40                 ; 02h: Initialization Size, 512-byte units (32 KB)
        jmp near init           ; 03h: init entry point (3 bytes, to 06h)
        db 0                    ; 06h: checksum (patched by build.py)
        times 17 db 0           ; 07h-17h: reserved (application unique data)
        dw pcir                 ; 18h: offset of the PCI data structure
        times 6 db 0            ; 1Ah-1Fh: pad to the DWORD-aligned PCIR

; ---------------------------------------------------------------------------
; PCI data structure ("PCIR"), PCI 2.1/2.3 section 6.3.1.2: 18h bytes, DWORD
; aligned. Image length and code type say: one 32 KB x86 image, the last
; (only) one in the file. The IDs are the Trio64's, 5333h:8811h (ROM-2). The class code is 030000h, a VGA-compatible display
; controller, the chip's hardwired class (ROM-2): the system BIOS takes the
; image for the card's video BIOS, copies it to C0000h and runs it first. The vendor/device IDs must match the card (the POST
; checks them, section 6.3.2); build.py --vendor/--device overwrite +04h/+06h.
; ---------------------------------------------------------------------------
pcir:   db "PCIR"               ; 00h: signature
        dw 0x5333               ; 04h: vendor ID, S3 (build.py --vendor overrides)
        dw 0x8811               ; 06h: device ID, 86c764 Trio64 (build.py --device overrides)
        dw 0                    ; 08h: reserved (VPD pointer in PCI 2.0)
        dw 0x18                 ; 0Ah: length of this data structure
        db 0                    ; 0Ch: revision of this data structure
        db 0x00                 ; 0Dh: class code, programming interface 00h (VGA)
        db 0x00                 ; 0Eh: class code, sub-class 00h (VGA-compatible)
        db 0x03                 ; 0Fh: class code, base class 03h (display controller)
        dw 0x40                 ; 10h: Image Length, 512-byte units (32 KB)
        dw 0                    ; 12h: revision level of the code
        db 0                    ; 14h: Code Type 0 = Intel x86, PC-AT compatible
        db 0x80                 ; 15h: Indicator: last image
        dw 0                    ; 16h: reserved

; ---------------------------------------------------------------------------
; Init entry. The work runs on the first call, whatever CF says (not every
; BIOS sets CF=1 for the init call). The done flag is 0040:00FFh in the BIOS
; data area, shared by every shadow copy of every image in the part, so a
; second call - or a second copy of the image that a BIOS scanning the ROM
; window also found - returns at once. All registers preserved,
; status in CF. The image is never written (ROM-6): the port 61h value is
; kept on the stack, not in a data byte inside the image.
; ---------------------------------------------------------------------------
init:   pusha
        push ds
        push es
        push cs
        pop ds                  ; DS = ROM segment, strings are org 0 offsets
        push ds
        mov ax, 0x0040
        mov ds, ax              ; DS = 0040h: the BIOS data area
        mov al, [0x00FF]        ; the done flag (inter-application area, 0040:00FFh)
        mov byte [0x00FF], 1
        pop ds
        or al, al
        jnz .ret                ; already ran on this machine
        push ds
        xor ax, ax
        mov ds, ax              ; DS = 0000h: the interrupt vectors
        mov dword [0x0400+I10COUNT], 0  ; the call count (0040:00F8h) starts at 0
        pushf
        cli                     ; no INT 10h through a half-written vector
        mov eax, [0x10*4]       ; INT 42h = the system BIOS's INT 10h handler we replace
        mov [0x42*4], eax       ; (TAB-30)
        mov word [0x10*4], int10
        mov [0x10*4+2], cs      ; INT 10h = our handler, in the copy the BIOS runs
        popf
        pop ds
        mov bp, sp              ; [bp+18] = AX at entry: the card's PCI bus, device/function
        push word 0             ; [bp-2] = POST flags (PF_ below)
        call post_chip          ; wake the chip, unlock and identify it (POST-1 to 5, 35)
        call post_init          ; the data book's start-up: PCI, MCLK, memory, engine, S3 state
        call post_bda           ; the BIOS data area, the vectors and the tables (POST-37)
        call s3_lock            ; POST leaves the S3 registers locked (POST-8)
        in al, 0x61             ; remember the speaker gate as found
        push ax                 ; on the stack, not in the image
        mov si, banner
        call puts
        mov si, card            ; "Card "
        call puts
        mov ax, [pcir+4]        ; the vendor ID the image was built for
        call puthex
        mov al, ':'
        call putc
        mov ax, [pcir+6]        ; the device ID
        call puthex
        mov si, crlf
        call puts
        mov si, tones           ; four tones: high, low, high, low
        mov di, 4
.beep:  lodsw                   ; AX = PIT channel 2 divisor
        call speaker_on
        mov cx, 5               ; tone: about 275 ms (5 PIT wraps of 54.9 ms)
        call wait_pit
        call speaker_off
        mov cx, 2               ; gap: about 110 ms
        call wait_pit
        dec di
        jnz .beep
        pop ax                  ; the speaker gate as found
        out 0x61, al
        mov cx, 18              ; hold the text on screen: about 1 s (18 PIT
        call wait_pit           ; wraps of 54.9 ms), after the about 1.5 s of
                                ; beeps: readable, and no more than 1.5 s added
        mov sp, bp              ; drop the POST flags
.ret:   pop es
        pop ds
        popa
        clc                     ; CF=0: success
        retf

; ---------------------------------------------------------------------------
; speaker_on: PIT channel 2 to square wave, gate on.
; In: AX = divisor (1193182 / Hz). Out: nothing. Kept: BX, CX, SI, BP, DS.
; The control word goes to port 43h first: it selects channel 2, mode 3 and
; the low-then-high byte order (and resets the byte pointer), so the count
; bytes that follow land in channel 2. Writing the count first would depend
; on channel 2's byte order as the BIOS left it, which is undefined when the
; BIOS never programmed channel 2.
; ---------------------------------------------------------------------------
speaker_on:
        push ax
        mov al, 0xB6            ; channel 2, mode 3 (square wave), both bytes
        out 0x43, al
        pop ax
        out 0x42, al            ; count low
        mov al, ah
        out 0x42, al            ; count high
        in al, 0x61             ; gate and output on (bits 0 and 1)
        or al, 3
        out 0x61, al
        ret

; ---------------------------------------------------------------------------
; speaker_off: PIT channel 2 gate off.
; In: nothing. Out: nothing. Kept: BX, CX, SI, BP, DS.
; ---------------------------------------------------------------------------
speaker_off:
        push ax
        in al, 0x61
        and al, 0xFC
        out 0x61, al
        pop ax
        ret

; ---------------------------------------------------------------------------
; wait_pit: wait CX wraps of the PIT channel 0 counter, each 54.9 ms
; (channel 0 runs at 1193182/65536 Hz). The counter is latch-read only
; (command 00h to port 43h), never reprogrammed, and the wait needs no
; interrupt and no BIOS tick: the system BIOS may call the ROM with
; interrupts off (CONV-6). A wrap is the count jumping up as it wraps
; past zero; channel 0 counts down.
; In: CX = wraps. Out: nothing. Kept: SI, BP, DS.
; Clobbers: AX, BX, CX.
; ---------------------------------------------------------------------------
wait_pit:
        call pit_read
        mov bx, ax              ; baseline count
.wl:    call pit_read
        cmp ax, bx              ; not below: the counter wrapped past zero (or
        jb .wl                  ; stopped counting; a wait must not hang on it)
        mov bx, ax
        loop .wl
        ret

; ---------------------------------------------------------------------------
; pit_read: AX = the current PIT channel 0 count, latch-read.
; In: nothing. Out: AX = count. Kept: BX, CX, DX, SI, BP, DS.
; Clobbers: nothing but AX.
; ---------------------------------------------------------------------------
pit_read:
        mov al, 0x00            ; counter latch command, channel 0
        out 0x43, al
        in al, 0x40             ; least significant byte first
        mov ah, al
        in al, 0x40
        xchg al, ah             ; AX = MSB in AH, LSB in AL
        ret

; ---------------------------------------------------------------------------
; POST, step 1: the chip. post_chip wakes the chip (POST-2), unlocks the S3
; registers (POST-3), identifies it (POST-5: CR30 bits 7-4 = Eh, then CR2E =
; 11h for a Trio64; PF_TRIO64 in the POST flags) and clears the write locks a
; warm boot may leave (POST-35). s3_lock locks the registers again (POST-8).
; In: BP = the init frame. Out: [bp-2] PF_TRIO64. Clobbers: AX, BX, DX.
; ---------------------------------------------------------------------------
PF_TRIO64 equ 0x0001            ; POST flags: the chip is a Trio64 (POST-5)
PF_PCI    equ 0x0002            ; the PCI address in AX at entry is a 5333h:8811h (POST-1)

post_chip:
        mov dx, 0x46E8          ; wake-up (T32/64 11.1, 14.6): setup mode,
        mov al, 0x10
        out dx, al
        mov dx, 0x0102          ; the chip responds,
        mov al, 0x01
        out dx, al
        mov dx, 0x46E8          ; operational mode with the decoders on
        mov al, 0x08
        out dx, al
        mov ax, 0x4838          ; CR38 = 48h: CR30-CR3F open
        call cr_set
        mov ax, 0xA539          ; CR39 = A5h: CR40-CR6C open
        call cr_set
        mov ax, 0x0608          ; SR08 = 06h: SR09-SR18 open
        call sr_set
        mov al, 0x30            ; CR30 bits 7-4 = Eh: CR2D-CR2F hold the chip ID
        call cr_get
        and ah, 0xF0
        cmp ah, 0xE0
        jne .locks
        mov al, 0x2E            ; CR2E = 11h: a Trio64 (10h: a Trio32)
        call cr_get
        cmp ah, 0x11
        jne .locks
        or word [bp-2], PF_TRIO64
.locks: mov ax, 0x5233          ; CR33 bits 6, 4, 1 = 0: palette, RAMDAC and CR07
        xor bl, bl              ; writes as on a VGA
        call cr_mod
        mov ax, 0x3035          ; CR35 bits 5-4 = 0: the timing registers writable
        call cr_mod
        ret

s3_lock:
        mov ax, 0x0008          ; SR08 = 00h
        call sr_set
        mov ax, 0x0038          ; CR38 = 00h
        call cr_set
        mov ax, 0x0039          ; CR39 = 00h
        call cr_set
        ret

; ---------------------------------------------------------------------------
; POST, step 2: the data book's start-up, in the order its preconditions need
; (POST-40): the PCI command bits, the linear base registers, the MCLK, the
; DRAM power-up, the memory size, the graphics engine, the S3 register state.
; In: BP = the init frame, the S3 registers unlocked. Out: [bp-2] PF_PCI.
; Clobbers: EAX, BX, ECX, DX, SI, DI, ES.
; ---------------------------------------------------------------------------
post_init:
        ; POST-1, POST-9: the device at the PCI address the system BIOS gave in AX. If it is
        ; ours, I/O and memory decoding on (command bits 0 and 1), keeping every other bit
        mov bx, [bp+18]
        xor cl, cl
        call pci_read           ; vendor and device
        cmp eax, 0x88115333
        jne .clocks             ; not a Trio64 there: the PCI side is left as found
        or word [bp-2], PF_PCI
        mov cl, 0x04
        call pci_read           ; command (bits 15-0), status (31-16)
        mov dx, ax
        and dx, 3
        cmp dx, 3
        je .clocks
        or ax, 3
        mov dx, 0x0CFC
        out dx, ax              ; the command word alone (status bits are write-1-to-clear)

        ; POST-11, POST-13: CR5A bits 6-0 = 0 (bit 7 is BAR0 bit 23, kept; CR59 not written);
        ; CR58 bits 7, 4, 3 = 0 (no linear addressing, strapped RAS timing, no VL-Bus delay)
.clocks:
        mov ax, 0x7F5A
        xor bl, bl
        call cr_mod
        mov ax, 0x9858
        call cr_mod

        ; POST-21 to POST-27: the MCLK, loaded at every POST. A fixed VGA clock is selected first
        ; (MISC bit 3 = 0: 25.175 or 28.322 MHz, above half the PCI clock, POST-26); SR15 = 02h
        ; (POST-25), then SR10/SR11 = 41h/28h, 50.11 MHz (POST-23), loaded by SR15 bit 0 written
        ; 1 then 0 (POST-24). No settling wait is needed (open question 6, answered)
        mov dx, 0x03CC
        in al, dx
        and al, 0xF7
        mov dl, 0xC2
        out dx, al
        mov ax, 0xFD15          ; SR15: bit 1 = 1, every other bit 0
        mov bl, 0x02
        call sr_mod
        mov ax, 0x4110          ; SR10 = 41h: N = 1, R = 2
        call sr_set
        mov ax, 0x2811          ; SR11 = 28h: M = 40
        call sr_set
        mov ax, 0x0015          ; SR15 bit 0 = 1: load the MCLK
        mov bl, 0x01
        call sr_mod
        mov ax, 0x0115          ; and back to 0
        xor bl, bl
        call sr_mod

        call mem_size           ; POST-41, POST-14 to POST-17

        ; POST-30 to POST-33: the graphics engine. CR40 bit 0 = 1 opens the enhanced registers;
        ; reset (42E8h bits 15-14 = 10b), then enabled (01b), with the interrupts off (bits 11-8 = 0)
        ; and their status cleared (bits 3-0 = 1); 4AE8h = 0 (VGA, no linear addressing, no MMIO);
        ; BEE8h index D and E at their power-on values. CR40 bit 0 goes back to 0 only when the
        ; engine reports idle (9AE8h bit 9 = 0) within a bounded number of reads; else it stays 1
        mov ax, 0x0040
        mov bl, 0x01
        call cr_mod
        mov dx, 0x42E8
        mov ax, 0x800F
        out dx, ax
        mov ax, 0x400F
        out dx, ax
        mov dx, 0x4AE8
        xor ax, ax
        out dx, ax
        mov dx, 0xBEE8
        mov ax, 0xD000
        out dx, ax
        mov ax, 0xE000
        out dx, ax
        mov dx, 0x9AE8
        mov cx, 10000
.idle:  in ax, dx
        test ax, 0x0200
        jz .unlock
        dec cx
        jnz .idle
        jmp .state              ; never idle: CR40 bit 0 stays 1 (POST-33: no hang)
.unlock:
        mov ax, 0x0140          ; CR40 bit 0 = 0
        xor bl, bl
        call cr_mod

        ; POST-36: the S3 registers after POST (the rows not set above)
.state: mov si, post_cr
        mov di, cr_mod
        call reg_table
        mov si, post_sr
        mov di, sr_mod
        call reg_table
        ret

; reg_table: apply a table of (index, bits to clear, bits to set) through the
; routine at DI (cr_mod or sr_mod), up to the index FFh. In: SI, DI. Clobbers: AX, BL, SI.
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

; The S3 registers after POST (POST-36 rows b to z; the mode set of part B writes the rest).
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
        db 0x0A, 0x7F, 0x00     ; SRA bits 6-0 = 0: no 4 MB, so pin 50 is never RAS1 (36c)
        db 0x0B, 0xFF, 0x00     ; SRB = 00h (36d)
        db 0x0D, 0xFF, 0x00     ; SRD = 00h: syncs normal, feature connector off (36e)
        db 0x14, 0xFF, 0x00     ; SR14 = 00h: both PLLs on (36g)
        db 0x18, 0xFF, 0x00     ; SR18 = 00h (36h)
        db 0xFF

; ---------------------------------------------------------------------------
; mem_size: the DRAM power-up and the memory size (POST-41, POST-14 to 17).
; Power-up: at least 200 us since power-on (measured on the PIT here, as 600
; count units: at least 250 us whether channel 0 counts by 1 or by 2), then
; eight video memory reads before the first write relied on (decision A-1).
; Each of them is a RAS cycle: memory is enabled (MISC bit 1) and mapped as a
; 64 KB window, and the reads lie 8 KB apart, in different DRAM rows (a page
; mode access inside one row would need no new RAS).
; Size: a candidate holds when, with its code in CR36 bits 7-5, an 8-byte
; pattern written to the first 64 KB page and another to the last page of
; the candidate both read back (no wrap of the last page onto the first).
; 2 MB, then 1 MB; if neither holds, the 1 MB code (decision A-5b). No 4 MB
; candidate: no 4 MB Trio64 card was ever built and sold, so 1 and 2 MB are
; the configurations supported (owner decision, 21 November 2026, narrowing
; POST-15 and POST-17); SRA bit 6 stays 0. The pages are reached through A0000h with the
; enhanced mapping (CR31 bit 3) and the page in CR6A (CR31 bit 0); CR31 and
; CR6A are 00h again afterwards. CR36 bits 4-0 are kept (POST-14).
; Clobbers: EAX, BX, CX, DX, SI, DI, ES.
; ---------------------------------------------------------------------------
mem_size:
        mov cx, 600
        call pit_delay
        mov dx, 0x03CC          ; MISC bit 1 = 1: the CPU reaches video memory
        in al, dx
        or al, 0x02
        mov dl, 0xC2
        out dx, al
        mov ax, 0x0F02          ; SR02 = 0Fh: all planes
        call sr_set
        mov ax, 0x0E04          ; SR04 = 0Eh: chain 4, extended memory, no odd/even
        call sr_set
        mov si, mem_gr          ; GR01, 03, 05, 06, 08: plain writes to a 64 KB window at A0000h
        call gr_table
        mov ax, 0x0931          ; CR31 = 09h: enhanced mapping, the page from CR6A
        call cr_set
        mov ax, 0x006A          ; CR6A = 00h: page 0
        call cr_set
        mov ax, 0xA000
        mov es, ax
        xor si, si              ; eight reads 8 KB apart: the DRAM initialisation cycles
.ras:   mov al, [es:si]
        add si, 0x2000
        jnz .ras
        mov ax, 0x1F80          ; 2 MB: code 100b, last page 31
        call mem_try
        jnc .found
        mov ax, 0x0FC0          ; 1 MB: code 110b, last page 15
        call mem_try            ; holds or not, the 1 MB code stays (decision A-5b)
.found: mov ax, 0x0031          ; CR31 = 00h, CR6A = 00h: the POST values
        call cr_set
        mov ax, 0x006A
        call cr_set
        ret

; mem_try: AL = the CR36 bits 7-5 code, AH = the last 64 KB page of the
; candidate. Writes the code, then pattern B to page 0 and pattern A to the
; last page, and reads both back. Out: CF = 0 if the candidate holds.
; In: ES = A000h. Clobbers: EAX, BX, CX.
mem_try:
        mov cx, ax
        mov ax, 0xE036          ; CR36 bits 7-5 = the code, bits 4-0 kept
        mov bl, cl
        call cr_mod
        mov ax, 0x006A          ; page 0: pattern B
        call cr_set
        mov dword [es:0], 0x5AA5C33C
        mov dword [es:4], 0x0FF0E11E
        mov al, 0x6A            ; the last page: pattern A, the complement of B
        mov ah, ch
        call cr_set
        mov dword [es:0], ~0x5AA5C33C
        mov dword [es:4], ~0x0FF0E11E
        cmp dword [es:0], ~0x5AA5C33C
        jne .no
        cmp dword [es:4], ~0x0FF0E11E
        jne .no
        mov ax, 0x006A          ; page 0 again: still B, so the last page did not wrap onto it
        call cr_set
        cmp dword [es:0], 0x5AA5C33C
        jne .no
        cmp dword [es:4], 0x0FF0E11E
        jne .no
        clc
        ret
.no:    stc
        ret

mem_gr: db 0x01, 0x00           ; GR01 = 00h: no set/reset
        db 0x03, 0x00           ; GR03 = 00h: no rotate, no logical function
        db 0x05, 0x00           ; GR05 = 00h: write mode 0, read mode 0
        db 0x06, 0x05           ; GR06 = 05h: graphics, A0000h-AFFFFh
        db 0x08, 0xFF           ; GR08 = FFh: every bit written
        db 0xFF

; gr_table: write the (index, value) pairs at CS:SI to the graphics controller,
; up to the index FFh. Clobbers: AX, DX, SI.
gr_table:
        mov dx, 0x03CE
.next:  mov ax, [cs:si]
        cmp al, 0xFF
        je .done
        out dx, ax
        add si, 2
        jmp .next
.done:  ret

; pci_read: EAX = the PCI configuration dword CL (a multiple of 4) of the
; device BX (bus in BH, device/function in BL), through mechanism 1 (0CF8h).
; Leaves 0CF8h pointing at it. Clobbers: EAX, DX.
pci_read:
        movzx eax, bx
        shl eax, 8
        mov al, cl
        or eax, 0x80000000
        mov dx, 0x0CF8
        out dx, eax
        mov dl, 0xFC
        in eax, dx
        ret

; pit_delay: wait until PIT channel 0 has counted at least CX units (it counts
; down; a unit is 1/1193182 s, or half of that when channel 0 runs in mode 3).
; No interrupt or BIOS tick is needed (CONV-6); a counter that does not move
; ends the wait after 65535 reads. Clobbers: AX, BX, CX, DX, DI.
pit_delay:
        call pit_read
        mov bx, ax
        xor di, di
.wait:  call pit_read
        mov dx, bx
        sub dx, ax              ; units since the last read (mod 65536)
        mov bx, ax
        sub cx, dx
        jbe .done               ; counted down to (or past) zero
        dec di
        jnz .wait
.done:  ret

; ---------------------------------------------------------------------------
; POST, step 3: the VGA fields of the BIOS data area and the video vectors
; (POST-37). The mode set (AH=00h) fills the fields that belong to a mode.
; 0040:0087h = 60h: 256 KB (bits 6-5, POST-19), colour display (bit 1 = 0,
;   POST-42), cursor emulation on (bit 0 = 0), the video system active (BDA-14).
; 0040:0088h = 09h: switch setting 9h, no feature connector bits (BDA-15).
; 0040:0089h = 11h: 400 lines for the text modes (bits 7, 4 = 01b), VGA
;   active (bit 0); default palette loading on, grey summing off, colour
;   display (bits 3-1 = 0, POST-42) (BDA-16).
; 0040:008Ah = 00h: the display combination of DCC table entry 0 (BDA-18).
; 0040:00A8h: the save pointer table in the ROM (BDA-19, TAB-16).
; INT 1Fh: the 8x8 glyphs of codes 80h-FFh; INT 43h: the 8x8 font (TAB-28).
; INT 6Dh: our INT 10h entry (TAB-30). INT 42h was set when INT 10h was hooked.
; The ROM runs at C000h (PCI 2.3 6.3.3.1), so its far pointers use C000h.
; Clobbers: AX.
; ---------------------------------------------------------------------------
ROMSEG equ 0xC000

post_bda:
        push ds
        mov ax, 0x0040
        mov ds, ax
        mov byte [0x87], 0x60
        mov byte [0x88], 0x09
        mov byte [0x89], 0x11
        mov byte [0x8A], 0x00
        mov word [0xA8], savetbl
        mov word [0xAA], ROMSEG
        xor ax, ax
        mov ds, ax
        pushf
        cli
        mov word [0x1F*4], font8x8 + 128*8
        mov word [0x1F*4+2], ROMSEG
        mov word [0x43*4], font8x8
        mov word [0x43*4+2], ROMSEG
        mov word [0x6D*4], int10
        mov word [0x6D*4+2], ROMSEG
        popf
        pop ds
        ret

; The save pointer table (TAB-16): far pointers, offset first. The dynamic
; save area and the character set overrides are 0 (none installed, TAB-26).
savetbl:
        dw vgaparm, ROMSEG      ; 00h: the video parameter table
        dd 0                    ; 04h: dynamic save area: none
        dd 0                    ; 08h: alphanumeric character set override: none
        dd 0                    ; 0Ch: graphics character set override: none
        dw savetbl2, ROMSEG     ; 10h: the secondary save pointer table
        dd 0, 0                 ; 14h, 18h: reserved
; The secondary save pointer table (TAB-21).
savetbl2:
        dw 0x1A                 ; 00h: length, this word included
        dw dcctbl, ROMSEG       ; 02h: the display combination code table
        dd 0                    ; 06h: second alphanumeric character set override: none
        dd 0                    ; 0Ah: user palette profile: none
        dd 0, 0, 0              ; 0Eh, 12h, 16h: reserved
; The display combination code table (TAB-22; RBIL #M0039, #M0040): one entry,
; a VGA with an analogue colour display and no second display.
dcctbl: db 1                    ; 00h: number of entries
        db 1                    ; 01h: version
        db 0x08                 ; 02h: highest display type code in the table
        db 0                    ; 03h: reserved
        db 0x08, 0x00           ; entry 0: VGA, analogue colour (08h); none (00h)

%include "vgaparm.inc"

; ---------------------------------------------------------------------------
; Register access. The CRTC is at 3D4h when MISC bit 0 = 1 and at 3B4h
; otherwise (MISC is 00h after power-on).
; cr_get: AL = index -> AH = CRn.     cr_set: AL = index, AH = value.
; cr_mod: AL = index, AH = bits to clear, BL = bits to set.
; sr_get, sr_set, sr_mod: the same for the sequencer (3C4h).
; Kept: everything but AH (cr_get, sr_get).
; ---------------------------------------------------------------------------
crtc_port:                      ; DX = the CRTC index port
        push ax
        mov dx, 0x03CC          ; MISC, read
        in al, dx
        mov dx, 0x03B4
        test al, 1
        jz .mono
        mov dl, 0xD4
.mono:  pop ax
        ret

cr_get: push dx
        call crtc_port
        jmp reg_get
sr_get: push dx
        mov dx, 0x03C4
reg_get:                        ; DX = index port, AL = index; DX pushed
        out dx, al
        inc dx
        xchg al, ah
        in al, dx
        xchg al, ah
        pop dx
        ret

cr_set: push dx
        call crtc_port
        out dx, ax
        pop dx
        ret
sr_set: push dx
        mov dx, 0x03C4
        out dx, ax
        pop dx
        ret

cr_mod: push ax
        push cx
        mov ch, ah
        not ch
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

; ---------------------------------------------------------------------------
; int10: the INT 10h handler, a skeleton. It counts the call in the doubleword at
; 0040:00F8h and returns: no function is carried out yet, and every register and flag
; comes back as the caller gave it (IRET restores the flags INC changed).
; ---------------------------------------------------------------------------
I10COUNT equ 0x00F8            ; 0040:00F8h, the INT 10h call count (inter-application area)

int10:  push ds
        push word 0x0040
        pop ds                  ; DS = 0040h: the BIOS data area
        inc dword [I10COUNT]
        pop ds
        iret

; ---------------------------------------------------------------------------
; Data
; ---------------------------------------------------------------------------
banner: db "PoC PCI option ROM 1.0", 0x0D, 0x0A, 0
card:   db "Card ", 0
crlf:   db 0x0D, 0x0A, 0
tones:  dw 994, 1989, 994, 1989  ; 1200 Hz, 600 Hz, 1200 Hz, 600 Hz


; ---------------------------------------------------------------------------
; puts: print the 0-terminated string at DS:SI on the INT 10h teletype.
; In: SI. Out: nothing. Kept: BX, CX, BP, DS. Clobbers: AX, SI.
; ---------------------------------------------------------------------------
puts:   lodsb
        or al, al
        jz .d
        mov ah, 0x0E            ; teletype output
        mov bx, 0x0007          ; page 0, attribute 07h
        int 0x10
        jmp puts
.d:     ret

; ---------------------------------------------------------------------------
; putc: print AL on the INT 10h teletype.
; In: AL. Out: nothing. Kept: BX, CX, BP, DS. Clobbers: AH.
; ---------------------------------------------------------------------------
putc:   mov ah, 0x0E
        mov bx, 0x0007
        int 0x10
        ret

; ---------------------------------------------------------------------------
; puthex: print AX as four hex digits on the INT 10h teletype.
; In: AX. Out: nothing. Kept: BX, BP, DS. Clobbers: AX, CX.
; ---------------------------------------------------------------------------
puthex: mov cx, 4
.h:     rol ax, 4
        push ax
        and al, 0x0F
        add al, '0'
        cmp al, '9'
        jbe .o
        add al, 'A'-'9'-1       ; 0Ah-0Fh: 'A'-'F'
.o:     mov ah, 0x0E
        mov bx, 0x0007
        int 0x10
        pop ax
        loop .h
        ret

; ---------------------------------------------------------------------------
; ROM fonts: the VGA built-in fonts of Joseph (Yossi) Gil's FNTCOL16
; collection, version 1.6, fetched from its public origin and checked
; against the allowlist hashes by src/rom/gilfonts.py (build.py passes the
; folder to NASM with -i). 256 glyphs each, one byte per scan line, bit 7
; the leftmost pixel. Gil's notice, COPYLEFT.TXT, governs their use and
; ships next to the ROM. The 9-dot alternate tables (bios-rules TAB-10:
; code byte, 14 or 16 glyph bytes, ..., 00h) are NOT Gil's: they are our
; modification, glyphs of VGA-ROM.F14 widened by the rule in gilfonts.py
; (FONTS.TXT says so next to the ROM).
; They are the last bytes of the 32 KB image: they end at 7FFFh, so the
; free space of the image is one block between the code and the fonts.
; build.py passes their total size in FONT_BYTES; if the code grows into
; them, TIMES gets a negative count and the build fails.
; ---------------------------------------------------------------------------
IMAGE_BYTES equ 0x8000
        times IMAGE_BYTES - FONT_BYTES - ($ - $$) db 0
font8x8:  incbin "VGA-ROM.F08"   ; 2048 bytes
font8x14: incbin "VGA-ROM.F14"   ; 3584 bytes
font8x16: incbin "VGA-ROM.F16"   ; 4096 bytes
alt9x14:  incbin "ALT9X14.BIN"   ; 9x14 alternates (AX=1130h BH=05h)
alt9x16:  incbin "ALT9X16.BIN"   ; 9x16 alternates (AX=1130h BH=07h)
