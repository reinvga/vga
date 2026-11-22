; reinVGA, the clean-room video BIOS for the S3 Trio64 (86C764), a PCI option
; ROM (PCI Local Bus Specification 2.1/2.3, section 6.3; the option ROM rules
; ROM-1 to ROM-9 of docs/cleanroom-facts/s3/cleanroom/spec-a-post.md). The
; system BIOS maps the ROM, copies the image to RAM at C0000h and far-calls
; the entry point at offset 3. POST brings the chip up (the POST rules of
; spec A), installs INT 10h, sets mode 03h, prints the sign-on (the ROM's name
; and version; the chip, its memory and its clock, read from the chip),
; holds it on screen for about 2 s without a sound, and returns with CF=0.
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
; BIOS CF=0 convention) would otherwise run every copy again. The done flag
; therefore lives in the BIOS data area at 0040:00FFh (the inter-application
; communication area), which all shadow copies of the image share. The
; image itself is never written, and its sum stays 00h (ROM-6).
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
; Timing reads PIT channel 0 by latch (the channel is never reprogrammed) and
; needs no interrupt and no BIOS tick: the system BIOS may call the ROM with
; interrupts off (CONV-5, CONV-6). The teletype's BEL sounds PIT channel 2
; (ports 43h/42h/61h). Assembler: NASM 3.02, -f bin (src/rom/build.py).
;
; INT 10h: the init points the INT 10h vector at int10 below and sets mode 03h through it.
; int10 counts the calls, in the doubleword at 0040:00F8h (the inter-application area, next
; to the done flag; 0 after the init; 86Box: memr 0x4F8 4), and carries out the milestone 1
; set (see int10): AH=00h for the text modes 00h-03h and 07h, AH=01h-0Ah, 0Eh, 0Fh and 13h in
; the text modes, AH=12h BL=10h, 30h-34h and 36h, and AX=1A00h; every other call returns with
; every register and flag as given.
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
; window also found - returns at once, as long as INT 10h still points at
; our handler: after a warm reset the flag survives but the vector does not. All registers preserved,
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
        xor bx, bx
        mov ds, bx              ; DS = 0000h: the interrupt vectors
        or al, al
        jz .run                 ; the flag is clear: the first call
        ; The flag is set. A warm reset (Ctrl+Alt+Del) keeps RAM and the flag with it, but
        ; the system BIOS sets up the vectors again before it runs the option ROMs: so this
        ; is a second call only while INT 10h still points at an int10 in the ROM area
        ; (any copy of the image, C000h-EFFFh); otherwise the card is set up again.
        cmp word [0x10*4], int10
        jne .run
        cmp word [0x10*4+2], 0xC000
        jb .run
        cmp word [0x10*4+2], 0xF000
        jae .run
        pop ds
        jmp .ret                ; already ran since the last reset
.run:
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
        mov ax, 0x0003          ; mode 03h, cleared: the power-on mode on a colour display
        int 0x10                ; (POST-34)
%ifdef DIAG
        mov al, 1               ; P1: SR02 after the mode set
        call diag_point
%endif
        call signon             ; the chip, its memory and clock, read from it (POST-39)
%ifdef DIAG
        mov al, 2               ; P2: after the sign-on
        call diag_point
%endif
        call s3_lock            ; POST leaves the S3 registers locked (POST-8)
        mov cx, 36              ; a silent hold of 2 s (36 x 54.9 ms on PIT channel 2),
        call hold               ; so the sign-on can be read before the system BIOS
                                ; goes on and clears the screen
%ifdef DIAG
        mov al, 3               ; P3: when the init returns
        call diag_point
%endif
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
; hold: wait CX periods of 54.9 ms, measured on PIT channel 2 programmed here:
; mode 2 (rate generator) with the count 65536, so it wraps once every 65536
; input clocks of 1.193182 MHz whatever the system BIOS did with channel 0
; (whose divisor and mode vary between BIOSes and cannot be read back). The
; channel's gate is on (port 61h bit 0) and the speaker off (bit 1 = 0), so
; nothing is heard; port 61h is as found afterwards. No interrupt or BIOS
; tick is needed (CONV-6); a counter that never moves ends the hold after
; about 4 million reads. In: CX. Clobbers: EAX, BX, CX, EDX.
; ---------------------------------------------------------------------------
hold:   in al, 0x61
        push ax                 ; the speaker gate and data as found
        and al, 0xFC            ; gate off while the channel is set up
        out 0x61, al
        mov al, 0xB4            ; channel 2, low then high byte, mode 2, binary
        out 0x43, al
        xor al, al
        out 0x42, al            ; count 0000h = 65536
        out 0x42, al
        in al, 0x61
        and al, 0xFC
        or al, 0x01             ; gate on, speaker data off: counting, silent
        out 0x61, al
        mov edx, 0x400000       ; the bound on reads
        call .read
        mov bx, ax              ; the last count
.next:  call .read
        cmp ax, bx              ; not below the last count: the channel wrapped
        mov bx, ax
        jb .down
        dec cx
        jz .done
.down:  dec edx
        jnz .next
.done:  pop ax
        out 0x61, al
        ret
.read:  mov al, 0x80            ; latch channel 2
        out 0x43, al
        in al, 0x42
        mov ah, al
        in al, 0x42
        xchg al, ah             ; AX = the count
        ret

; ---------------------------------------------------------------------------
; wait_pit: wait CX wraps of the PIT channel 0 counter. How long a wrap
; takes depends on how the system BIOS programmed channel 0 (54.9 ms with
; the count 65536 in mode 2, half that in mode 3, less with a smaller
; count; 86Box's BIOS wraps in a few ms), so this is only a short, rough
; wait: the BEL of the teletype uses it. hold times exactly, on channel 2.
; The counter is latch-read only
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
; signon: the sign-on (POST-39, decision M1-SIGNON), every value read from the
; chip, the registers still unlocked; the first line is the version and the
; commit the ROM was built from (build.py: git's short SHA, "+" when src/rom
; had changes not committed):
;   reinVGA-0.1-a76af67e
;   S3 Trio64 86C764 rev 00, 2MB EDO 50.1MHz
; The chip: CR30 bits 7-4 = Eh, then CR2E (POST-5, T64-ID-1): 11h Trio64, the
; 86C764; 10h Trio32, the 86C732; any other: "S3 chip ID" and CR2D/CR2E.
; " rev nn": CR2F, the revision. No register names the part's suffix (86C764
; or 86C764X, POST-6), so none is shown. The memory: the size POST found,
; CR36 bits 7-5 (110b 1MB, 100b 2MB, POST-15); the type, CR36 bits 3-2 (10b
; EDO, 11b fast page, POST-14, T64-MEM-5). The clock: the MCLK from SR10/SR11,
; 14.31818 MHz x (M + 2) / ((N + 2) x 2^R) (PLL-1), rounded to 0.1 MHz.
; In: DS = CS. Clobbers: EAX, EBX, ECX, EDX, SI.
; ---------------------------------------------------------------------------
signon:
        mov si, banner
        call puts
        mov si, s_s3
        call puts
        mov al, 0x30            ; CR30 bits 7-4 = Eh: CR2D-CR2F hold the ID
        call cr_get
        and ah, 0xF0
        cmp ah, 0xE0
        jne .id
        mov al, 0x2E
        call cr_get
        mov si, s_t64
        cmp ah, 0x11
        je .name
        mov si, s_t32
        cmp ah, 0x10
        je .name
.id:    mov si, s_chip          ; not a Trio: its ID, CR2D and CR2E
        call puts
        mov al, 0x2D
        call cr_get
        mov bl, ah
        mov al, 0x2E
        call cr_get
        mov al, ah
        mov ah, bl
        call puthex
        jmp .rev
.name:  call puts
.rev:   mov al, 0x2F            ; CR2F: the revision
        call cr_get
        push ax
        mov si, s_rev
        call puts
        pop ax
        mov al, ah
        call puthex2
.mem:   mov al, 0x36            ; CR36 bits 7-5: the size POST found
        call cr_get
        mov bl, ah
        and ah, 0xE0
        mov si, s_1mb
        cmp ah, 0xC0
        je .size
        mov si, s_2mb
        cmp ah, 0x80
        je .size
        mov si, s_mb
.size:  push bx
        call puts               ; (puts loads BX with the teletype's page and colour)
        pop bx
        and bl, 0x0C            ; CR36 bits 3-2: the type
        mov si, s_edo
        cmp bl, 0x08
        je .type
        mov si, s_fpm
        cmp bl, 0x0C
        jne .clock              ; 00b, 01b: reserved, no type shown
.type:  call puts
.clock: mov al, ' '
        call putc
        mov al, 0x10            ; SR10: N bits 4-0, R bits 6-5
        call sr_get
        mov bl, ah
        mov al, 0x11            ; SR11: M bits 6-0
        call sr_get
        movzx eax, ah
        and al, 0x7F
        add eax, 2
        imul eax, eax, 14318180 ; fREF x (M + 2), in Hz
        movzx ecx, bl
        and cl, 0x1F
        add cx, 2               ; N + 2
        shr bl, 5
        and bl, 3
        xchg cl, bl
        xor bh, bh
        shl bx, cl              ; (N + 2) x 2^R
        movzx ebx, bx
        xor edx, edx
        div ebx                 ; EAX = the MCLK in Hz
        add eax, 50000
        xor edx, edx
        mov ecx, 100000
        div ecx                 ; EAX = the MCLK in 0.1 MHz, rounded
        xor dx, dx
        mov cx, 10
        div cx                  ; AX = MHz, DX = tenths
        push dx
        call putdec
        mov al, '.'
        call putc
        pop ax
        add al, '0'
        call putc
        mov si, s_mhz
        call puts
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
; pattern written to its last 64 KB page and the complement written to its
; middle page and to page 0 all read back (mem_try: no wrap, no echo of the
; data bus from a bank that is not there).
; 2 MB, then 1 MB; if neither holds, the 1 MB code (decision A-5b). No 4 MB
; candidate: no 4 MB Trio64 card was ever built and sold, so 1 and 2 MB are
; the configurations supported (owner decision TRIO64-MEM, 21 November 2026;
; POST-15, POST-17); SRA bit 6 stays 0 (POST-17). The pages are reached through A0000h with the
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
; candidate. Pattern A goes to the last page first, then pattern B, its
; complement, to the middle page (the last page of the next smaller size)
; and to page 0; then all three are read back. The order matters on a card
; with less memory: a read of a bank that is not there can return what the
; data bus last carried, which is then B, not A; and a last page that wraps
; onto the middle page or page 0 is overwritten with B. Out: CF = 0 if the
; candidate holds. In: ES = A000h. Clobbers: EAX, BX, CX.
mem_try:
        mov cx, ax              ; CL = the code, CH = the last page
        mov ax, 0xE036          ; CR36 bits 7-5 = the code, bits 4-0 kept
        mov bl, cl
        call cr_mod
        mov al, 0x6A            ; the last page: pattern A
        mov ah, ch
        call cr_set
        mov dword [es:0], ~0x5AA5C33C
        mov dword [es:4], ~0x0FF0E11E
        mov ah, ch              ; the middle page, (last + 1) / 2 - 1: pattern B
        inc ah
        shr ah, 1
        dec ah
        mov cl, ah              ; CL = the middle page from here on
        call cr_set
        mov dword [es:0], 0x5AA5C33C
        mov dword [es:4], 0x0FF0E11E
        xor ah, ah              ; page 0: pattern B
        call cr_set
        mov dword [es:0], 0x5AA5C33C
        mov dword [es:4], 0x0FF0E11E
        mov ah, ch              ; the last page: still A
        call cr_set
        cmp dword [es:0], ~0x5AA5C33C
        jne .no
        cmp dword [es:4], ~0x0FF0E11E
        jne .no
        mov ah, cl              ; the middle page and page 0: still B
        call cr_set
        call .b
        jne .no
        xor ah, ah
        call cr_set
        call .b
        jne .no
        clc
        ret
.no:    stc
        ret
.b:     cmp dword [es:0], 0x5AA5C33C    ; ZF = 1: pattern B in the page shown
        jne .bret
        cmp dword [es:4], 0x0FF0E11E
.bret:  ret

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
; int10: the INT 10h handler. It counts every call in the doubleword at
; 0040:00F8h, then carries out the milestone 1 set: AH=00h (text modes 00h-03h
; and 07h), AH=01h-0Ah, 0Eh, 0Fh and 13h in the text modes, AH=12h BL=10h,
; 30h-34h and 36h, and AX=1A00h; any other call returns as it came. Every register (all 32 bits),
; DS, ES and the flags come back as the caller gave them, except the outputs
; a function names (CONV-4): the registers are saved on entry (PUSHAD), a
; function writes its outputs into the saved copies, and they are restored
; on the way out.
; ---------------------------------------------------------------------------
I10COUNT equ 0x00F8            ; 0040:00F8h, the INT 10h call count (inter-application area)
F_EDI equ 4                     ; the frame: [bp+0] ES, [bp+2] DS, then PUSHAD's registers
F_ESI equ 8
F_EBP equ 12
F_EBX equ 20
F_EDX equ 24
F_ECX equ 28
F_EAX equ 32

int10:  pushad
        push ds
        push es
        mov bp, sp
        push word 0x0040
        pop ds                  ; DS = 0040h: the BIOS data area
        inc dword [I10COUNT]
        cld
%ifdef DIAG
        call diag
%endif
        cmp ah, 0x00
        je i10_mode
        cmp ah, 0x0E
        je i10_tty
        cmp ah, 0x02
        je i10_setcur
        cmp ah, 0x03
        je i10_getcur
        cmp ah, 0x01
        je i10_shape
        cmp ah, 0x05
        je i10_page
        cmp ah, 0x04
        je i10_lpen
        cmp ah, 0x06
        je i10_scroll
        cmp ah, 0x07
        je i10_scroll
        cmp ah, 0x09
        je i10_write
        cmp ah, 0x0A
        je i10_write
        cmp ah, 0x08
        je i10_read
        cmp ah, 0x0F
        je i10_getmode
        cmp ah, 0x13
        je i10_string
        cmp ah, 0x12
        je i10_alt
        cmp ah, 0x1A
        je i10_dcc
i10_done:
        pop es
        pop ds
        popad
        iret

%ifdef DIAG
; ---------------------------------------------------------------------------
; diag (the diagnostic build only, make vbios-86c764-diag): in mode 03h, at
; every INT 10h call, compares the registers that decide where a CPU access
; to the text buffer lands with the values mode 03h set (diag_tab), and logs
; the calls. Everything is kept in RAM at 0000:0300h-036Fh (the vectors of
; INT C0h-DBh, unused during POST), not in the text buffer: a wrong GR04
; makes CPU reads of B800h return planes 2/3. Every mode set clears it
; (diag_reset). Kept: the first wrong value seen per register (D_KEEP); the
; call count since the mode set, stopping at FFh; AH, AL, BL of calls 1-16
; (D_LOG); at the first wrong SR02 the call before it (AH, BL), this AH and
; the count (D_FROZEN); SR02 at the POST checkpoints 1-3 (diag_point).
; Every call shows them, with SR02 = 03h around the writes so the display
; itself does not reach the font plane:
;   row 21: the kept values, "SR02=0F GR04=02 ...", white on red
;   rows 22, 23: the call log, "AH:AL:BL", 8 per row, white on blue
;   row 24: "aXX/BB bYY #ZZ" (the frozen trace), from column 20 the
;           checkpoints "P1=03 P2=03 P3=03", a "D" in column 79
; Index registers and CR38 come back as found. In: DS = 0040h, BP = the
; INT 10h frame. Kept: everything.
; ---------------------------------------------------------------------------
D_KEEP equ 0x300                ; value, 1 = kept; two bytes per diag_tab entry
D_POINT equ 0x320               ; SR02 at checkpoint n: value, 1 = kept, at 2 * (n - 1)
D_PREV equ 0x328                ; the previous call's AH, BL
D_COUNT equ 0x32A               ; the calls since the last mode set, stops at FFh
D_FROZEN equ 0x32C              ; previous AH, previous BL, this AH, the count, 1 = kept
D_LOG equ 0x340                 ; AH, AL, BL of calls 1-16
D_END equ 0x370

; diag_reset: clear 0000:D_KEEP-D_END (the mode set). Kept: everything.
diag_reset:
        push es
        push di
        push cx
        push ax
        xor ax, ax
        mov es, ax
        mov di, D_KEEP
        mov cx, (D_END - D_KEEP) / 2
        rep stosw
        pop ax
        pop cx
        pop di
        pop es
        ret

; diag_point: SR02 now, kept for checkpoint AL (1-3). The sequencer index
; comes back as found. Kept: everything.
diag_point:
        pushad
        push fs
        push word 0
        pop fs
        movzx di, al
        dec di
        add di, di
        mov dx, 0x03C4
        in al, dx
        mov bl, al              ; BL = the index as found
        mov al, 0x02
        out dx, al
        inc dx
        in al, dx
        mov [fs:D_POINT+di], al
        mov byte [fs:D_POINT+di+1], 1
        dec dx
        mov al, bl
        out dx, al
        pop fs
        popad
        ret

diag:   pushad
        push es
        push fs
        cmp byte [0x49], 0x03
        jne .ret
        push word 0
        pop fs
        mov bl, [fs:D_COUNT]    ; the count, then the log
        cmp bl, 0xFF
        je .full
        inc bl
        mov [fs:D_COUNT], bl
.full:  movzx bx, bl
        cmp bx, 16
        ja .nolog
        dec bx
        imul bx, bx, 3
        mov al, [bp+F_EAX+1]
        mov [fs:D_LOG+bx], al
        mov al, [bp+F_EAX]
        mov [fs:D_LOG+bx+1], al
        mov al, [bp+F_EBX]
        mov [fs:D_LOG+bx+2], al
.nolog: mov dx, 0x03C4          ; the index registers as found
        in al, dx
        push ax
        mov dl, 0xCE
        in al, dx
        push ax
        mov dl, 0xD4
        in al, dx
        push ax
        mov al, 0x38            ; CR38 as found, then open (CR30-3F)
        out dx, al
        inc dx
        in al, dx
        push ax
        mov al, 0x48
        out dx, al
        mov si, diag_tab
        mov di, D_KEEP
.reg:   mov dx, [cs:si]         ; DX = the index port, 0 = MISC (3CCh)
        or dx, dx
        jz .misc
        mov al, [cs:si+2]
        out dx, al
        inc dx
        in al, dx
        jmp .cmp
.misc:  mov dx, 0x03CC
        in al, dx
.cmp:   cmp al, [cs:si+3]
        je .next
        cmp byte [fs:di+1], 1
        je .next                ; one kept already
        mov [fs:di], al
        mov byte [fs:di+1], 1
        cmp di, D_KEEP+2        ; SR02 (the second entry): freeze the trace
        jne .next
        mov bx, [fs:D_PREV]     ; the previous call's AH, BL
        mov [fs:D_FROZEN], bx
        mov bl, [bp+F_EAX+1]    ; this call's AH
        mov bh, [fs:D_COUNT]
        mov [fs:D_FROZEN+2], bx
        mov byte [fs:D_FROZEN+4], 1
.next:  add si, 8
        add di, 2
        cmp byte [cs:si], 0xFF
        jne .reg
        mov bl, [bp+F_EAX+1]    ; this call is the next one's previous
        mov bh, [bp+F_EBX]
        mov [fs:D_PREV], bx
        mov dx, 0x03C4          ; SR02 = 03h while the display is written
        mov al, 0x02
        out dx, al
        inc dx
        in al, dx
        push ax                 ; SR02 as found
        mov al, 0x03
        out dx, al
        call .show
        pop ax
        mov dx, 0x03C5
        out dx, al
        mov dx, 0x03D4          ; CR38 and the index registers back
        mov al, 0x38
        out dx, al
        inc dx
        pop ax
        out dx, al
        dec dx
        pop ax
        out dx, al
        mov dl, 0xCE
        pop ax
        out dx, al
        mov dl, 0xC4
        pop ax
        out dx, al
.ret:   pop fs
        pop es
        popad
        ret

.show:  push word 0xB800
        pop es
        mov di, 2*(21*80)       ; row 21: the kept values
        mov si, diag_tab
        mov bx, D_KEEP
        mov ah, 0x4F            ; white on red
.kept:  cmp byte [fs:bx+1], 1
        jne .knext
        mov cx, 4
.name:  mov al, [cs:si+4]
        stosw
        inc si
        dec cx
        jnz .name
        sub si, 4
        mov al, '='
        stosw
        mov cl, [fs:bx]
        call .byte
.knext: add si, 8
        add bx, 2
        cmp byte [cs:si], 0xFF
        jne .kept
        movzx cx, byte [fs:D_COUNT]     ; rows 22, 23: the log
        cmp cx, 16
        jbe .lgn
        mov cx, 16
.lgn:   mov si, D_LOG
        mov di, 2*(22*80)
        mov ah, 0x1F            ; white on blue
.lg:    jcxz .lgd
        push cx
        mov cl, [fs:si]
        call .byte2
        mov al, ':'
        stosw
        mov cl, [fs:si+1]
        call .byte2
        mov al, ':'
        stosw
        mov cl, [fs:si+2]
        call .byte
        pop cx
        add si, 3
        dec cx
        cmp di, 2*(22*80+72)
        jne .lg
        mov di, 2*(23*80)       ; call 9 on: row 23
        jmp .lg
.lgd:   mov ah, 0x4F
        cmp byte [fs:D_FROZEN+4], 1
        jne .nofrz
        mov di, 2*(24*80)       ; row 24: "aXX/BB bYY #ZZ"
        mov al, 'a'
        stosw
        mov cl, [fs:D_FROZEN]
        call .byte2
        mov al, '/'
        stosw
        mov cl, [fs:D_FROZEN+1]
        call .byte
        mov al, 'b'
        stosw
        mov cl, [fs:D_FROZEN+2]
        call .byte
        mov al, '#'
        stosw
        mov cl, [fs:D_FROZEN+3]
        call .byte
.nofrz: mov di, 2*(24*80+20)    ; the checkpoints, "P1=03 "
        mov bx, D_POINT
        mov dl, '1'
.pt:    cmp byte [fs:bx+1], 1
        jne .ptn
        mov al, 'P'
        stosw
        mov al, dl
        stosw
        mov al, '='
        stosw
        mov cl, [fs:bx]
        call .byte
.ptn:   add bx, 2
        inc dl
        cmp dl, '3'
        jbe .pt
        mov word [es:2*(24*80+79)], 0x4F44      ; "D"
        ret
.byte:  call .byte2             ; CL as two hex digits and a blank, attribute AH
        mov al, ' '
        stosw
        ret
.byte2: mov al, cl              ; CL as two hex digits, attribute AH
        shr al, 4
        call .hex
        mov al, cl
.hex:   and al, 0x0F
        add al, '0'
        cmp al, '9'
        jbe .h
        add al, 'A' - '0' - 10
.h:     stosw
        ret

; diag_tab: index port (0 = MISC), index, mode 03h value, name; FFh ends it.
; SR02 must stay the second entry (the trace freezes on it).
diag_tab:
        dw 0x03C4
        db 0x01, 0x00, "SR01"
        dw 0x03C4
        db 0x02, 0x03, "SR02"
        dw 0x03C4
        db 0x03, 0x00, "SR03"
        dw 0x03C4
        db 0x04, 0x02, "SR04"
        dw 0x03CE
        db 0x01, 0x00, "GR01"
        dw 0x03CE
        db 0x03, 0x00, "GR03"
        dw 0x03CE
        db 0x04, 0x00, "GR04"
        dw 0x03CE
        db 0x05, 0x10, "GR05"
        dw 0x03CE
        db 0x06, 0x0E, "GR06"
        dw 0x03CE
        db 0x08, 0xFF, "GR08"
        dw 0
        db 0x00, 0x67, "MISC"
        dw 0x03D4
        db 0x31, 0x00, "CR31"
        dw 0x03D4
        db 0x3A, 0x00, "CR3A"
        db 0xFF
%endif

; AH=12h, alternate select: the subfunctions a host BIOS uses at POST, which
; then sets the card up itself when it gets no answer (decision M1-IDENT;
; the EPoX MVP3 Award BIOS turns the screen off and on with BL=36h). Every
; other BL returns as it came (B12-1).
; BL=10h (B12.10-1 to B12.10-3), EGA information: BH = 00h with the CRTC at
; 3Dxh, 01h at 3Bxh; BL = the memory code, 0040:0087h bits 6-5 (03h, 256 KB,
; on a VGA); CH = 0040:0088h bits 7-4, CL = bits 3-0. AH is kept.
i10_alt:
        mov al, [bp+F_EBX]
        cmp al, 0x36
        je i10_screen
        cmp al, 0x30
        jb .ega
        cmp al, 0x34
        jbe i10_alt3x
.ega:
        cmp byte [bp+F_EBX], 0x10
        jne i10_done
        xor ah, ah              ; AH = BH: 00h colour
        cmp word [0x63], 0x03B4
        jne .colour
        inc ah                  ; 01h mono
.colour:
        mov al, [0x87]
        shr al, 5
        and al, 0x03            ; AL = BL: the memory code
        mov [bp+F_EBX], ax
        mov al, [0x88]
        mov ah, al
        shr ah, 4               ; CH = the feature connector bits
        and al, 0x0F            ; CL = the switches
        mov [bp+F_ECX], ax
        jmp i10_done

; AH=12h BL=30h-34h: AL selects; the choice is kept for the next mode set
; (30h, 31h, 33h, 34h) or takes effect at once (32h); AL = 12h. An AL the
; subfunction does not define returns as it came (B12-1).
; 30h (B12.30-1, B12.30-3): AL = 00h 200, 01h 350, 02h 400 scan lines in
;     the text modes: 0040:0089h bits 7 and 4 = 10b, 00b, 01b; for 200 and
;     350 lines the switch nibble 0040:0088h bits 3-0 = 8h (CGA emulation)
;     or 9h (EGA). (200 lines set the 400-line mode until vgaparm.inc has
;     the 200-line entries.)
; 31h (B12.31-1): AL = 00h, 01h: default palette loading on, off, 0040:0089h
;     bit 3 = AL.
; 32h (B12.32-1, B12.32-2): AL = 00h, 01h: video on, off, at once: the
;     Video Subsystem Enable register 46E8h, 08h (the address decoders on)
;     or 00h (off; T32/64 14.6, POST-2).
; 33h (B12.33-1): AL = 00h, 01h: grey summing on, off, 0040:0089h bit 1 =
;     1, 0 (dac_rgb).
; 34h (B12.34-1): AL = 00h, 01h: cursor emulation on, off, 0040:0087h bit 0
;     = AL (i10_shape).
i10_alt3x:
        mov ah, [bp+F_EAX]      ; AH = the caller's AL
        cmp al, 0x30
        jne .pal
        cmp ah, 0x02
        ja i10_done
        mov bl, 0x10            ; 400 lines: bit 4
        mov bh, 0
        cmp ah, 0x02
        je .lines
        mov bl, 0x00            ; 350 lines: 00b, the EGA switch nibble 9h
        mov bh, 0x09
        cmp ah, 0x01
        je .lines
        mov bl, 0x80            ; 200 lines: bit 7, the CGA emulation nibble 8h
        mov bh, 0x08
.lines: and byte [0x89], 0x6F
        or [0x89], bl
        or bh, bh
        jz .ok
        and byte [0x88], 0xF0
        or [0x88], bh
        jmp .ok
.pal:   cmp ah, 0x01            ; 31h-34h: AL = 00h or 01h only
        ja i10_done
        cmp al, 0x31
        jne .video
        and byte [0x89], 0xF7
        shl ah, 3
        or [0x89], ah
        jmp .ok
.video: cmp al, 0x32
        jne .grey
        mov al, 0x08            ; 46E8h: 08h decoders on, 00h off
        or ah, ah
        jz .vout
        xor al, al
.vout:  mov dx, 0x46E8
        out dx, al
        jmp .ok
.grey:  cmp al, 0x33
        jne .cursor
        or byte [0x89], 0x02    ; AL = 00h: on
        or ah, ah
        jz .ok
        and byte [0x89], 0xFD
        jmp .ok
.cursor:                        ; 34h
        and byte [0x87], 0xFE
        or [0x87], ah
.ok:    mov byte [bp+F_EAX], 0x12
        jmp i10_done

; AH=12h BL=36h (B12.36-1): AL = 00h screen on, 01h screen off, SR01 bit 5
; (screen off) and nothing else; AL = 12h. Any other AL returns as it came.
; The sequencer index comes back as found (CONV-9).
i10_screen:
        mov bl, [bp+F_EAX]
        cmp bl, 0x01
        ja i10_done
        mov dx, 0x03C4
        in al, dx
        push ax                 ; the index as found
        mov al, 0x01
        out dx, al
        inc dx
        in al, dx
        and al, 0xDF            ; screen on
        shl bl, 5               ; AL = 01h: bit 5, screen off
        or al, bl
        out dx, al
        dec dx
        pop ax
        out dx, al
        mov byte [bp+F_EAX], 0x12
        jmp i10_done

; AX=1A00h (B1A-1, B1A00-1 to B1A00-3): AL = 1Ah, BL = the active display
; code, BH = the alternate one, the pair 0040:008Ah of the display combination
; code table (0040:00A8h -> the secondary save pointer table, 02h -> TAB-22);
; an index past the table's end gives FFh, FFh (unknown). The usual VGA
; presence test (decision M1-IDENT). AX=1A01h is not there yet, and every
; other AL returns as it came (B1A-1).
i10_dcc:
        cmp byte [bp+F_EAX], 0x00
        jne i10_done
        les si, [0xA8]          ; the save pointer table
        les si, [es:si+0x10]    ; the secondary save pointer table
        les si, [es:si+0x02]    ; the DCC table
        mov ax, 0xFFFF
        movzx bx, byte [0x8A]
        cmp bl, [es:si]
        jae .set                ; past the end: unknown
        add bx, bx
        mov ax, [es:si+4+bx]    ; AL = active, AH = alternate
.set:   mov [bp+F_EBX], ax
        mov byte [bp+F_EAX], 0x1A
        jmp i10_done

; AH=04h (B04-1, decision M1-LPEN): light pen handling is ignored, a VGA has
; none: AH = 00h (not triggered), every other register as given.
i10_lpen:
        mov byte [bp+F_EAX+1], 0
        jmp i10_done

; AH=0Fh (B0F-1, B0F-2): AL = the mode (0040:0049h) with bit 7 from 0040:0087h
; bit 7 (the last mode set kept memory), AH = columns (0040:004Ah), BH = the
; active page (0040:0062h).
i10_getmode:
        mov al, [0x87]
        and al, 0x80
        or al, [0x49]
        mov ah, [0x4A]
        mov [bp+F_EAX], ax
        mov al, [0x62]
        mov [bp+F_EBX+1], al
        jmp i10_done

; AH=02h (B02-1 to B02-3): the cursor of page BH = DX (row DH, column DL); the
; hardware cursor follows when BH is the active page in a text mode.
i10_setcur:
        movzx bx, byte [bp+F_EBX+1]
        and bx, 7               ; eight pages, 0-7 (B02-4)
        mov dx, [bp+F_EDX]
        call set_cursor
        jmp i10_done

; AH=03h (B03-1, B03-2): DX = the cursor of page BH, CX = the cursor shape, both
; from the BIOS data area.
i10_getcur:
        movzx bx, byte [bp+F_EBX+1]
        and bx, 7
        add bx, bx
        mov ax, [0x50+bx]
        mov [bp+F_EDX], ax
        mov ax, [0x60]
        mov [bp+F_ECX], ax
        jmp i10_done

; AH=0Eh (B0E-1 to B0E-13), text modes: AL at the cursor of the active page
; (B0E-2), the character byte only (B0E-3); CR, LF, BS, BEL as a terminal
; does; after the last column the next row; below the last row the page
; scrolls up one line, the new line in the attribute of the bottom line's
; first cell (B0E-10, B0E-11); then the cursor as AH=02h sets it (B0E-12).
; The graphics modes are not there yet: such a call returns as it came.
i10_tty:
        call text_wr
        jc i10_done
        mov es, ax
        movzx bx, byte [0x62]   ; BX = the active page
        and bx, 7
        mov si, bx
        add si, si
        mov dx, [0x50+si]       ; DL = column, DH = row
        mov al, [bp+F_EAX]
        cmp al, 0x0D
        je .cr
        cmp al, 0x0A
        je .lf
        cmp al, 0x08
        je .bs
        cmp al, 0x07
        je .bel
        call cell_addr          ; DI = the cell at the cursor of the active page
        mov [es:di], al
        inc dl
        cmp dl, [0x4A]
        jb .set
        xor dl, dl              ; past the last column: the next row (B0E-5)
.lf:    inc dh                  ; LF: one row down (B0E-7)
        cmp dh, [0x84]
        jbe .set
        mov dh, [0x84]          ; below the last row: scroll (B0E-10)
        call scroll_up
        jmp .set
.cr:    xor dl, dl              ; CR: column 0 (B0E-6)
        jmp .set
.bs:    or dl, dl               ; BS: one column left, not past 0 (B0E-8)
        jz .set
        dec dl
.set:   call set_cursor
        jmp i10_done
.bel:   call beep               ; BEL: the speaker, the cursor stays (B0E-9)
        jmp i10_done

; AH=01h (B01-1 to B01-8): the cursor shape. CX goes to 0040:0060h as given
; (B01-2); in a text mode CR0Ah/CR0Bh get it, scaled to the character height
; when cursor emulation is on (0040:0087h bit 0 = 0, B01-4, B01-5). The
; scaling, a project choice within Ferraro 11.13.7: cursor off (CH bit 5)
; or an overbar (end line <= 3): unchanged; an underline (start + 2 >= end):
; moved to end on line height - 2 (0607h -> 0D0Eh at 16 lines, 0B0Ch at 14,
; IBM's defaults, B00-18); a full block (start <= 2): ends on the last line;
; otherwise a half block: from line height / 2 to the last line.
i10_shape:
        mov cx, [bp+F_ECX]
        mov [0x60], cx
        mov al, [0x49]          ; text modes only (B01-8)
        cmp al, 0x07
        je .text
        cmp al, 0x04
        jae i10_done
.text:  test byte [0x87], 0x01  ; emulation off: as given (B01-3)
        jnz .out
        test ch, 0x20           ; cursor off: as given
        jnz .out
        mov bl, [0x85]          ; BL = the character height
        cmp bl, 8
        jbe .out                ; an 8-line cell needs no scaling
        mov al, ch
        and al, 0x1F            ; AL = start
        mov ah, cl
        and ah, 0x1F            ; AH = end
        cmp ah, 3
        jbe .out                ; overbar
        mov dl, al
        add dl, 2
        cmp dl, ah
        jb .block
        sub ah, al              ; underline: the same thickness, ending on height - 2
        mov cl, bl
        sub cl, 2
        mov ch, cl
        sub ch, ah
        jmp .out
.block: mov cl, bl              ; a block: to the last line
        dec cl
        cmp al, 2
        jbe .out                ; full block: its start stays (CH)
        mov ch, bl              ; half block: from the middle
        shr ch, 1
.out:   mov dx, [0x63]          ; CR0Ah = CH, CR0Bh = CL, at the CRTC of 0040:0063h
        cmp dx, 0x03D4
        je .crtc
        cmp dx, 0x03B4
        jne i10_done
.crtc:  in al, dx
        push ax                 ; the CRTC index as found
        mov al, 0x0A
        mov ah, ch
        out dx, ax
        mov al, 0x0B
        mov ah, cl
        out dx, ax
        pop ax
        out dx, al
        jmp i10_done

; AH=05h (B05-1 to B05-4), text modes: the active page AL. 0040:0062h = AL,
; 0040:004Eh = AL * 0040:004Ch, the CRTC start address CR0Ch/CR0Dh =
; 0040:004Eh / 2 (word mode), and the hardware cursor at that page's cursor.
; Video memory is not changed.
i10_page:
        call text_seg
        jc i10_done
        movzx bx, byte [bp+F_EAX]
        and bx, 7
        mov [0x62], bl
        mov ax, [0x4C]
        mul bx
        mov [0x4E], ax
        shr ax, 1
        mov cx, ax
        mov dx, [0x63]
        cmp dx, 0x03D4
        je .crtc
        cmp dx, 0x03B4
        jne .cur
.crtc:  in al, dx
        push ax
        mov al, 0x0C
        mov ah, ch
        out dx, ax              ; start address high
        mov al, 0x0D
        mov ah, cl
        out dx, ax              ; start address low
        pop ax
        out dx, al
.cur:   mov si, bx
        add si, si
        mov dx, [0x50+si]
        call set_cursor         ; the hardware cursor at the new page's cursor (B05-3)
        jmp i10_done

; AH=06h/07h (B06-1 to B06-5), text modes: scroll the window CH, CL (upper
; left) to DH, DL (lower right) of the active page up (06h) or down (07h)
; by AL lines; the lines that come in are blanks (20h) in attribute BH; AL
; = 0, or AL at least the window's height, blanks the whole window. A corner
; beyond the screen is taken at the screen's edge. Cells outside the window
; keep their values.
i10_scroll:
        call text_wr
        jc i10_done
        mov es, ax
        mov cx, [bp+F_ECX]      ; CH, CL = top, left
        mov dx, [bp+F_EDX]      ; DH, DL = bottom, right
        mov al, [0x4A]
        dec al
        cmp dl, al
        jbe .r
        mov dl, al              ; right edge at most the last column
.r:     cmp dh, [0x84]
        jbe .b
        mov dh, [0x84]          ; bottom at most the last row
.b:     cmp cl, dl
        ja i10_done             ; an empty window
        cmp ch, dh
        ja i10_done
        mov bl, dh
        sub bl, ch
        inc bl                  ; BL = the window's height in lines
        mov al, [bp+F_EAX]      ; AL = the lines to scroll
        or al, al
        jz .clear
        cmp al, bl
        jb .move
.clear: mov al, bl              ; the whole window becomes blank
.move:  mov bh, al              ; BH = the lines to scroll
        movzx si, dl
        movzx ax, cl
        sub si, ax
        inc si
        push si                 ; the window's width in cells
        movzx ax, byte [0x4A]
        add ax, ax
        push ax                 ; the bytes in a screen row
        mov ah, [bp+F_EBX+1]    ; AH = the blank's attribute
        mov bl, [bp+F_EAX+1]    ; BL = 06h up, 07h down
        call scroll_win
        add sp, 4
        jmp i10_done

; scroll_win: in: CH, CL, DH, DL the window (clipped), BH the lines (1 to its
; height), BL 06h (up) or 07h (down), [sp+2] the bytes in a screen row, [sp+4]
; the window's width, AH the blank attribute; ES = the text buffer, DS = 40h.
; Clobbers: EAX, EBX, ECX, EDX, ESI, EDI.
scroll_win:
        push bp
        mov bp, sp              ; [bp+4] row bytes, [bp+6] width
        push ax                 ; [bp-2]: AH = the attribute
        mov al, ch              ; DI = the offset of the window's top left cell
        mul byte [0x4A]
        movzx di, cl
        add ax, di
        add ax, ax
        add ax, [0x4E]
        mov di, ax
        mov al, dh
        sub al, ch
        inc al                  ; AL = the window's height
        sub al, bh              ; AL = the lines that move
        movzx dx, bh            ; DX = the lines that come in blank
        movzx cx, al            ; CX = the lines that move
        cmp bl, 0x07
        je .down
        ; up: line i + lines -> line i, top to bottom; then the bottom lines blank
        mov ax, dx
        imul ax, [bp+4]
        mov si, di
        add si, ax              ; SI = the first line that moves
        jcxz .blank
.uline: call .copy
        add si, [bp+4]
        add di, [bp+4]
        dec cx
        jnz .uline
        jmp .blank
.down:  ; down: from the bottom: line i -> line i + lines; then the top lines blank
        push di                 ; the top line, where the blanks go
        movzx ax, cl            ; AX = the lines that move + the blank ones - 1
        add ax, dx
        dec ax                  ; AX = the window's height - 1
        imul ax, [bp+4]
        add di, ax              ; DI = the bottom line of the window
        mov ax, dx
        imul ax, [bp+4]
        mov si, di
        sub si, ax              ; SI = the line that moves to the bottom
        jcxz .dtop
.dline: call .copy
        sub si, [bp+4]
        sub di, [bp+4]
        dec cx
        jnz .dline
.dtop:  pop di
.blank: mov ah, [bp-2+1]        ; DX lines of blanks from DI on
        mov al, 0x20
.bline: push cx
        push di
        mov cx, [bp+6]
        rep stosw
        pop di
        pop cx
        add di, [bp+4]
        dec dx
        jnz .bline
        add sp, 2
        pop bp
        ret
.copy:  push cx                 ; one line of the window: width cells from SI to DI
        push si
        push di
        push ds
        mov cx, [bp+6]
        push es
        pop ds
        rep movsw
        pop ds
        pop di
        pop si
        pop cx
        ret

; AH=08h (B08-1, B08-7), text modes: AL = the character, AH = the attribute
; of the cell at the cursor of page BH.
i10_read:
        call text_seg
        jc i10_done
        mov es, ax
        call page_cell
        mov ax, [es:di]
        mov [bp+F_EAX], ax
        jmp i10_done

; AH=09h, 0Ah (B09-1 to B09-4, B0A-1), text modes: character AL CX times from
; the cursor of page BH, the cells following each other in memory (past the
; end of a row into the next); 09h with attribute BL, 0Ah keeps each cell's
; attribute. Control codes are written as characters, and the cursor stays.
i10_write:
        call text_wr
        jc i10_done
        mov es, ax
        call page_cell
        mov cx, [bp+F_ECX]
        jcxz .done
        mov al, [bp+F_EAX]      ; AL = the character
        mov ah, [bp+F_EBX]      ; AH = the attribute (09h)
        cmp byte [bp+F_EAX+1], 0x0A
        je .char
        rep stosw
        jmp i10_done
.char:  mov [es:di], al         ; 0Ah: the character byte only
        add di, 2
        dec cx
        jnz .char
.done:  jmp i10_done

; AH=13h (B13-1 to B13-7), text modes: CX characters of the string at ES:BP
; from row DH, column DL of page BH. AL bit 1 = 0: each written with
; attribute BL; bit 1 = 1: each followed in the string by its attribute. CR,
; LF, BS and BEL act as in AH=0Eh and are not written (no attribute byte
; after them). Wrap as in AH=0Eh; below the last row page BH scrolls up (a
; project choice: IBM scrolls the active page, B13-8). AL bit 0 = 1: the
; cursor of page BH stays after the last character, else it is unchanged.
; The graphics modes are not there yet: such a call returns as it came.
i10_string:
        call text_wr
        jc i10_done
        mov es, ax
        mov fs, [bp+0]          ; FS:SI = the string, the caller's ES:BP
        mov si, [bp+F_EBP]
        movzx bx, byte [bp+F_EBX+1]
        and bx, 7               ; BX = page BH
        mov ax, [0x4C]
        mul bx
        push ax                 ; [bp-2] = the page's start
        mov dx, [bp+F_EDX]      ; DL = column, DH = row
        mov cx, [bp+F_ECX]
        jcxz .end
.next:  mov al, [fs:si]
        inc si
        cmp al, 0x0D
        je .cr
        cmp al, 0x0A
        je .lf
        cmp al, 0x08
        je .bs
        cmp al, 0x07
        je .bel
        mov ah, [bp+F_EBX]      ; attribute BL
        test byte [bp+F_EAX], 0x02
        jz .put
        mov ah, [fs:si]         ; the string's attribute byte
        inc si
.put:   push ax
        movzx edi, dh           ; DI = the page's start + 2 * (row * columns + column)
        movzx eax, byte [0x4A]
        imul edi, eax
        movzx eax, dl
        add edi, eax
        add edi, edi
        add di, [bp-2]
        pop ax
        mov [es:di], ax
        inc dl
        cmp dl, [0x4A]
        jb .loop
        xor dl, dl              ; past the last column: the next row
.lf:    inc dh
        cmp dh, [0x84]
        jbe .loop
        mov dh, [0x84]          ; below the last row: page BH up one line
        push cx
        push si
        mov di, [bp-2]
        call scroll_page
        pop si
        pop cx
        jmp .loop
.cr:    xor dl, dl
        jmp .loop
.bs:    or dl, dl
        jz .loop
        dec dl
        jmp .loop
.bel:   push bx
        push cx
        call beep
        pop cx
        pop bx
.loop:  dec cx
        jnz .next
.end:   test byte [bp+F_EAX], 0x01
        jz .done
        call set_cursor         ; the cursor of page BX = DX
.done:  add sp, 2
        jmp i10_done

; AH=00h: the text modes of text_modes (AL bits 6-0; bit 7 = keep video
; memory, B00-1, B00-4). The graphics modes are not there yet: such a call
; returns as it came.
i10_mode:
        mov al, [bp+F_EAX]
        and al, 0x7F
        call mode_row
        jc i10_done             ; not a text mode: returns as it came
        mov al, [bp+F_EAX]
        call set_text_mode
        jmp i10_done

; mode_row: DI = the row of mode AL in text_modes; CF = 1 if there is none.
; Kept: everything but DI.
mode_row:
        mov di, text_modes
.next:  cmp byte [cs:di], 0xFF
        je .none
        cmp al, [cs:di]
        je .found
        add di, TM_ROW
        jmp .next
.found: clc
        ret
.none:  stc
        ret

; The standard text modes of milestone 1 (MODE-1 to MODE-3, TAB-15, BDA-10).
; Row: mode; parameter table entry at 400 lines; at 350 lines; 0040:0065h, the
; CGA mode select copy (BDA-10, IBM's state blocks via vgaref.inc); flags, bit
; 0 monochrome (B000h, the CRTC at 3B4h, the mono palette). Mode 07h at 350
; lines is entry 07h (720x350, 9x14 cells; vgaparm.py builds it). The modes
; at 200 lines (entries 00h-03h) have no values in vgaparm.inc yet: that scan
; line choice sets the 400-line mode, and so does it for 07h (MODE-3: 07h has
; no 200-line form).
TM_ROW equ 5
TM_MONO equ 0x01
text_modes:
        db 0x00, 0x17, 0x13, 0x2C, 0
        db 0x01, 0x17, 0x14, 0x28, 0
        db 0x02, 0x18, 0x15, 0x2D, 0
        db 0x03, 0x18, 0x16, 0x29, 0
        db 0x07, 0x19, 0x07, 0x29, TM_MONO
        db 0xFF

; ---------------------------------------------------------------------------
; Text output helpers. DS = 0040h throughout.
; text_seg: AX = the text buffer of the current mode, B800h (00h-03h) or
; B000h (07h); CF = 1 in a graphics mode. Clobbers: AX.
; text_wr: the same, in a text mode for the functions that write the text buffer (AH=06h,
; 07h, 09h, 0Ah, 0Eh, 13h); it sets SR02 (map mask) to 03h first, the value
; of every text mode, so the writes land in planes 0 and 1 only. The Award
; 4.51PG POST (EPoX MVP3GM-2) sets mode 12h, which we ignore, then draws its
; Energy Star logo itself and leaves SR02 = 0Fh; its AH=09h text that
; follows would also land in plane 2 and overwrite the font.
; TODO: implement mode 12h (640x480, 16 colours), with AH=09h/0Eh drawing
; the characters as pixels and the AH=10h palette calls, so the POST screen
; and its logo look as with any VGA card.
; ---------------------------------------------------------------------------
text_wr:
        call text_seg
        jc .out                 ; a graphics mode: SR02 as it is
        push ax
        mov ax, 0x0302          ; SR02 = 03h
        call sr_set
        pop ax                  ; AX = the text buffer, CF = 0
.out:   ret

text_seg:
        mov al, [0x49]
        cmp al, 0x07
        je .mono
        cmp al, 0x04
        jae .graph
        mov ax, 0xB800
        clc
        ret
.mono:  mov ax, 0xB000
        clc
        ret
.graph: stc
        ret

; cell_addr: DI = the offset of the cell at row DH, column DL of the active
; page: 0040:004Eh + 2 * (row * columns + column). Kept: AX, BX, DX.
cell_addr:
        push eax
        movzx edi, dh
        movzx eax, byte [0x4A]
        imul edi, eax
        movzx eax, dl
        add edi, eax
        add edi, edi
        add di, [0x4E]
        pop eax
        ret

; page_cell: DI = the offset of the cell at the cursor of page BH (from the
; frame): BH * 0040:004Ch + 2 * (row * columns + column) (B08-1, B09-4).
; Clobbers: EAX, BX, DX, DI.
page_cell:
        movzx bx, byte [bp+F_EBX+1]
        and bx, 7
        mov ax, [0x4C]
        mul bx                  ; AX = the page's start
        push ax
        add bx, bx
        mov dx, [0x50+bx]       ; DL = column, DH = row
        movzx edi, dh
        movzx eax, byte [0x4A]
        imul edi, eax
        movzx eax, dl
        add edi, eax
        add edi, edi
        pop ax
        add di, ax
        ret

; set_cursor: the cursor of page BX (0-7) = DX (BDA-6); for the active page in
; a text mode also the hardware cursor, CR0Eh/CR0Fh = 0040:004Eh / 2 + row *
; columns + column, at the CRTC of 0040:0063h, its index kept (B02-2, CONV-9).
; Kept: BX, DX. Clobbers: EAX, CX, SI.
set_cursor:
        mov si, bx
        add si, si
        mov [0x50+si], dx
        cmp bl, [0x62]
        jne .ret
        mov al, [0x49]          ; text modes only
        cmp al, 0x07
        je .hw
        cmp al, 0x04
        jae .ret
.hw:    push dx
        push edi
        call cell_addr          ; DI = 2 * the cell's position, page start included
        mov cx, di
        shr cx, 1
        pop edi
        mov dx, [0x63]
        cmp dx, 0x03D4
        je .out
        cmp dx, 0x03B4
        jne .pop                ; no CRTC port in the BIOS data area: nothing to write
.out:   in al, dx
        push ax                 ; the CRTC index as found
        mov al, 0x0E
        mov ah, ch
        out dx, ax              ; cursor location high
        mov al, 0x0F
        mov ah, cl
        out dx, ax              ; cursor location low
        pop ax
        out dx, al
.pop:   pop dx
.ret:   ret

; scroll_up: the active page up one line; scroll_page: the page at DI. Rows
; 1 to 0040:0084h move up, the bottom row becomes blanks (20h) in the
; attribute its first cell had (B0E-10, B0E-11). In: ES = the text buffer.
; Kept: BX, DX. Clobbers: EAX, ECX, SI, DI.
scroll_up:
        mov di, [0x4E]          ; the active page
scroll_page:
        push ds
        push dx
        movzx edx, byte [0x4A]  ; EDX = columns
        movzx ecx, byte [0x84]
        imul ecx, edx           ; ECX = the cells of rows 1 to the last
        mov si, cx              ; ES:DI = row 0
        add si, si
        add si, di              ; SI = the bottom row
        mov ah, [es:si+1]       ; the attribute of its first cell
        mov al, 0x20
        push ax                 ; the blank cell
        mov si, dx
        add si, si
        add si, di              ; SI = row 1
        push es
        pop ds                  ; DS:SI = row 1, in the text buffer
        shr ecx, 1              ; move the cells, two at a time
        rep movsd
        jnc .even
        movsw
.even:  pop ax                  ; DI = the bottom row: blanks
        mov si, ax
        shl eax, 16
        mov ax, si              ; EAX = two blank cells
        mov cx, dx
        shr cx, 1
        rep stosd
        jnc .done
        stosw
.done:  pop dx
        pop ds
        ret

; beep: the speaker at 896 Hz for about 110 ms (two PIT wraps), the speaker
; gate as found afterwards; no interrupt or BIOS tick needed (CONV-5).
; Clobbers: AX, BX, CX.
beep:   in al, 0x61
        push ax
        mov ax, 1331            ; 1193182 / 896
        call speaker_on
        mov cx, 2
        call wait_pit
        pop ax
        out 0x61, al
        ret

; ---------------------------------------------------------------------------
; set_text_mode: set a text mode of text_modes (B00 rules, MODE-144 to
; MODE-149). In: AL = the mode, bit 7 = keep video memory; DS = 0040h. The
; entry of the parameter table is read through 0040:00A8h at every call
; (B00-21): the row's 400-line entry, or its 350-line one when 0040:0089h
; bits 7 and 4 say 350 lines (BDA-16). S3 lock and index registers come back
; as found (CONV-8, CONV-9). Clobbers: EAX, EBX, ECX, EDX, ESI, EDI, ES.
; ---------------------------------------------------------------------------
set_text_mode:
        mov bl, al              ; BL bit 7: keep video memory
        and al, 0x7F
        mov [0x49], al          ; the mode (BDA-2): the row is found through it from here on
%ifdef DIAG
        call diag_reset
%endif
        mov dx, 0x03C4          ; the index registers as found (CONV-9)
        in al, dx
        push ax
        mov dl, 0xCE
        in al, dx
        push ax
        call crtc_port
        in al, dx
        push ax
        mov al, 0x08            ; the S3 locks as found (CONV-8)
        call sr_get
        push ax
        mov al, 0x38
        call cr_get
        push ax
        mov al, 0x39
        call cr_get
        push ax
        push bx

        mov ax, 0x4838          ; unlock (MODE-139)
        call cr_set
        mov ax, 0xA539
        call cr_set
        mov ax, 0x0608
        call sr_set
        mov ax, 0x5233          ; CR33 bits 6, 4, 1 and CR35 bits 5-4 = 0: the standard
        xor bl, bl              ; registers writable (POST-35)
        call cr_mod
        mov ax, 0x3035
        call cr_mod
        mov ax, 0x0001          ; screen off (SR01 bit 5) until the end (MODE-140)
        mov bl, 0x20
        call sr_mod

        mov al, [0x49]
        call mode_row           ; DI = the mode's row
        les si, [0xA8]          ; ES:SI = the save pointer table (BDA-19)
        les si, [es:si]         ; ES:SI = the parameter table (TAB-16 offset 00h)
        movzx ax, byte [cs:di+1]        ; the 400-line entry (TAB-15)
        test byte [0x89], 0x90
        jnz .entry              ; 400 (bit 4) or 200 (bit 7) lines
        movzx ax, byte [cs:di+2]        ; 350 lines
.entry: shl ax, 6
        add si, ax              ; ES:SI = the mode's entry
        mov ax, 0x0100          ; SR00 = 01h: sequencer reset around MISC (MODE-141)
        call sr_set
        mov al, [es:si+0x09]    ; MISC: 67h, the CRTC at 3D4h from here on
        mov dx, 0x03C2
        out dx, al
        mov ah, [es:si+0x05]    ; SR01, screen still off
        or ah, 0x20
        mov al, 0x01
        call sr_set
        mov cl, 0x02            ; SR02-04
        lea di, [si+0x06]
        call seq_from
        mov ax, 0x0300          ; SR00 = 03h: the sequencer runs (B00-8)
        call sr_set

        mov ax, 0x8011          ; CR11 bit 7 = 0 while CR00-07 are written
        xor bl, bl
        call cr_mod
        call crtc_port
        xor cl, cl              ; CR00-18 from the entry
.crtc:  mov al, cl
        movzx bx, cl
        mov ah, [es:si+bx+0x0A]
        out dx, ax
        inc cl
        cmp cl, 0x19
        jb .crtc

        push si
        mov si, mode_vga_cr     ; the S3 registers of a VGA mode (MODE-145 to MODE-148)
        mov di, cr_mod
        call reg_table
        mov si, mode_vga_sr
        mov di, sr_mod
        call reg_table
        pop si

        call crtc_port          ; the attribute controller: flip-flop to index (B00-9)
        add dl, 6               ; input status 1, 3DAh
        in al, dx
        mov dx, 0x03C0
        xor cl, cl
        test byte [0x89], 0x08  ; default palette loading disabled: AR00-0F, AR11 left
        jz .ar                  ; as they are (B00-12)
        mov cl, 0x10
.ar:    cmp cl, 0x11
        jne .arw
        test byte [0x89], 0x08
        jnz .arnext
.arw:   mov al, cl
        out dx, al
        movzx bx, cl
        mov al, [es:si+bx+0x23]
        out dx, al
.arnext:
        inc cl
        cmp cl, 0x14
        jb .ar
        mov al, 0x14            ; AR14 = 00h (B00-7)
        out dx, al
        xor al, al
        out dx, al

        test byte [0x89], 0x08  ; the DAC, entries 00h-3Fh: the EGA palette (B00-10, B00-11),
        jnz .font               ; or in mode 07h the mono default (dac_mono)
        mov al, [0x49]
        call mode_row
        test byte [cs:di+4], TM_MONO
        jnz .mono
        call dac_ega
        jmp .font
.mono:  call dac_mono

.font:  call font_load          ; plane 2: the font of the cell height (B00-14)
        mov cl, 0x02            ; SR02-04 from the entry again
        lea di, [si+0x06]
        call seq_from
        mov dx, 0x03CE          ; GR00-08 from the entry
        xor cl, cl
.gr:    mov al, cl
        movzx bx, cl
        mov ah, [es:si+bx+0x37]
        out dx, ax
        inc cl
        cmp cl, 0x09
        jb .gr
        mov dx, 0x03C0          ; video on: palette address source (PAS) = 1 (B00-8)
        mov al, 0x20
        out dx, al

        pop bx                  ; BL bit 7: keep video memory
        push bx
        test bl, 0x80
        jnz .bda
        push es                 ; clear the buffer's 32 KB to blanks 0720h (B00-5):
        call text_seg           ; B800:0000-7FFF, or B000:0000-7FFF in mode 07h
        mov es, ax
        xor di, di
        mov eax, 0x07200720
        mov cx, 0x8000/4
        rep stosd
        pop es

.bda:   movzx ax, byte [es:si+0x00]     ; the BIOS data of the mode (B00-17 to B00-19)
        mov [0x4A], ax          ; columns
        mov ax, [es:si+0x03]
        mov [0x4C], ax          ; page length
        mov word [0x4E], 0      ; page start
        xor eax, eax
        mov [0x50], eax         ; the eight cursor positions
        mov [0x54], eax
        mov [0x58], eax
        mov [0x5C], eax
        mov al, [es:si+0x0A+0x0B]
        mov ah, [es:si+0x0A+0x0A]
        mov [0x60], ax          ; cursor end (0060h), start (0061h): CR0B, CR0A
        mov byte [0x62], 0      ; active page
        call crtc_port
        mov [0x63], dx          ; 3D4h, or 3B4h in mode 07h (BDA-9, MODE-14)
        mov al, [0x49]
        call mode_row
        mov al, [cs:di+3]
        mov [0x65], al          ; the CGA mode select copy (BDA-10)
        mov byte [0x66], 0x30   ; the CGA colour select copy (BDA-11)
        mov al, [es:si+0x01]
        mov [0x84], al          ; rows - 1
        movzx ax, byte [es:si+0x02]
        mov [0x85], ax          ; character height
        and byte [0x87], 0x7F   ; bit 7: this mode set kept the memory (B00-4)
        and bl, 0x80
        or [0x87], bl
        and byte [0x10], 0xCF   ; equipment word bits 5-4 (BDA-1): 10b for the colour modes,
        mov al, 0x20            ; 11b for mode 07h
        test byte [cs:di+4], TM_MONO
        jz .equip
        mov al, 0x30
.equip: or [0x10], al

        mov al, 0x01            ; screen on: SR01 from the entry (B00-8)
        mov ah, [es:si+0x05]
        call sr_set
        pop bx
        pop ax                  ; the S3 locks as found
        mov al, 0x39
        call cr_set
        pop ax
        mov al, 0x38
        call cr_set
        pop ax
        mov al, 0x08
        call sr_set
        pop ax                  ; the index registers as found
        call crtc_port
        out dx, al
        pop ax
        mov dx, 0x03CE
        out dx, al
        pop ax
        mov dl, 0xC4
        out dx, al
        ret

; seq_from: SR(CL), SR(CL+1), SR(CL+2) = the three bytes at ES:DI.
; Clobbers: AX, CL, DI.
seq_from:
        mov ah, [es:di]
        mov al, cl
        call sr_set
        inc di
        inc cl
        cmp cl, 0x05
        jb seq_from
        ret

; dac_ega: PEL mask FFh, DAC entries 00h-3Fh = the EGA palette (B00-11): for
; entry i, red = 2Ah if bit 2 + 15h if bit 5, green = 2Ah if bit 1 + 15h if
; bit 4, blue = 2Ah if bit 0 + 15h if bit 3; grey with grey summing on
; (dac_rgb). In: DS = 0040h. Clobbers: AX, BX, CX, DX.
dac_ega:
        mov dx, 0x03C6
        mov al, 0xFF
        out dx, al
        mov dl, 0xC8            ; write index 0
        xor al, al
        out dx, al
        inc dx                  ; 3C9h: red, green, blue of each entry in turn
        xor bl, bl              ; BL = entry
.entry: mov cl, 2               ; bit 2 and bit 5: red
        call .comp
        mov bh, al
        mov cl, 1               ; bit 1 and bit 4: green
        call .comp
        mov ah, al
        xor cl, cl              ; bit 0 and bit 3: blue
        call .comp
        mov ch, al
        mov al, bh
        call dac_rgb
        inc bl
        cmp bl, 0x40
        jb .entry
        ret
.comp:  xor al, al              ; AL = 2Ah if BL bit CL, + 15h if BL bit CL+3
        bt bx, cx
        jnc .lo
        mov al, 0x2A
.lo:    add cl, 3
        bt bx, cx
        jnc .out
        add al, 0x15
.out:   ret

; dac_rgb: one DAC entry at 3C9h (DX): red AL, green AH, blue CH (6 bits).
; With grey summing on (0040:0089h bit 1, B12.33-2) all three get the grey
; value 0.30 red + 0.59 green + 0.11 blue, rounded. In: DS = 0040h.
; Clobbers: AX, CH.
dac_rgb:
        test byte [0x89], 0x02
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

; dac_mono: PEL mask FFh, DAC entries 00h-3Fh = the mono default palette, a
; grey ramp (VGATEST DAC.MON via vgaref.inc, vgaparm.inc dac_mono): the
; palette loaded in mode 07h, whose attribute values (00h, 08h, 10h, 18h)
; index it. A project choice: B00-10 names no palette for mode 07h, and this
; is IBM's published monochrome default. Clobbers: AX, CX, DX.
dac_mono:
        push si
        mov dx, 0x03C6
        mov al, 0xFF
        out dx, al
        mov dl, 0xC8
        xor al, al
        out dx, al
        inc dx
        mov si, dac_mono_tab
        mov cx, 64*3
.out:   mov al, [cs:si]
        out dx, al
        inc si
        dec cx
        jnz .out
        pop si
        ret

; font_load: the ROM font of the entry's character height into plane 2, each
; glyph in a 32-byte slot of block 0 (B00-14): 8x16 or 8x14, and in a 9-dot
; mode (the entry's SR01 bit 0 = 0, MODE-12) the 9x16 or 9x14 alternates over
; their glyphs (TAB-10: a code byte, height glyph bytes, ..., 00h). Plane 2 is reached with
; SR02 = 04h, SR04 = 07h, GR04 = 02h, GR05 = 00h, GR06 = 04h (A0000h, no
; odd/even), and the CPU byte written as it is: GR01 = 00h (no set/reset),
; GR03 = 00h (no rotate, replace), GR08 = FFh (every bit). A program may have
; left any of them (VGASHOW leaves GR08 = 10h); a stale bit mask would keep
; most of each glyph byte from the latches. The caller writes SR02-04 and
; GR00-08 of the mode again.
; In: ES:SI = the entry. Clobbers: AX, BX, CX, DX, DI.
font_load:
        mov ax, 0x0402
        call sr_set
        mov ax, 0x0704
        call sr_set
        mov dx, 0x03CE
        mov ax, 0x0204
        out dx, ax
        mov ax, 0x0005
        out dx, ax
        mov ax, 0x0406
        out dx, ax
        mov ax, 0x0001
        out dx, ax
        mov ax, 0x0003
        out dx, ax
        mov ax, 0xFF08
        out dx, ax
        movzx cx, byte [es:si+0x02]     ; CX = the character height, 16 or 14
        mov dl, [es:si+0x05]    ; DL bit 0: SR01, 1 = 8-dot characters
        push ds
        push es
        push si
        mov ax, cs
        mov ds, ax              ; DS:SI = the font in the ROM
        mov ax, 0xA000
        mov es, ax
        mov si, font8x16
        cmp cl, 16
        je .copy
        mov si, font8x14
.copy:  xor di, di              ; ES:DI = slot 0 of block 0
        xor bx, bx              ; BX = glyph
.glyph: push cx
        push di
.line:  mov al, [si]
        mov [es:di], al
        inc si
        inc di
        dec cx
        jnz .line
        pop di
        pop cx
        add di, 32
        inc bx
        cmp bx, 256
        jb .glyph
        test dl, 0x01           ; 8-dot characters: no alternates
        jnz .done
        mov si, alt9x16
        cmp cl, 16
        je .alt
        mov si, alt9x14
.alt:   movzx di, byte [si]     ; the code, 00h at the end
        or di, di
        jz .done
        shl di, 5
        inc si
        push cx
.aline: mov al, [si]
        mov [es:di], al
        inc si
        inc di
        dec cx
        jnz .aline
        pop cx
        jmp .alt
.done:  pop si
        pop es
        pop ds
        ret

; The S3 registers of a standard VGA mode (MODE-145 to MODE-148), as (index,
; bits to clear, bits to set): no colour mode, no clock doubling, the VGA
; memory mapping with the 256 KB wrap, no extended timing, the display FIFO.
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

; ---------------------------------------------------------------------------
; Data
; ---------------------------------------------------------------------------
%ifndef REIN_VERSION
%define REIN_VERSION "0.1"      ; build.py passes "0.1-<git short SHA>"
%endif
banner: db "reinVGA-", REIN_VERSION, 0x0D, 0x0A, 0
s_s3:   db "S3 ", 0
s_t64:  db "Trio64 86C764", 0
s_t32:  db "Trio32 86C732", 0
s_chip: db "chip ID ", 0
s_rev:  db " rev ", 0
s_1mb:  db ", 1MB", 0
s_2mb:  db ", 2MB", 0
s_mb:   db ", ?MB", 0
s_edo:  db " EDO", 0
s_fpm:  db " FPM", 0
s_mhz:  db "MHz", 0x0D, 0x0A, 0
crlf:   db 0x0D, 0x0A, 0


; ---------------------------------------------------------------------------
; puts: print the 0-terminated string at DS:SI on the INT 10h teletype.
; In: SI. Out: nothing. Kept: CX, BP, DS. Clobbers: AX, BX, SI.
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
; In: AL. Out: nothing. Kept: CX, BP, DS. Clobbers: AH, BX.
; ---------------------------------------------------------------------------
putc:   mov ah, 0x0E
        mov bx, 0x0007
        int 0x10
        ret

; ---------------------------------------------------------------------------
; putdec: print AX in decimal, without leading zeros, on the INT 10h teletype.
; In: AX. Kept: BP, DS. Clobbers: AX, BX, CX, DX.
; ---------------------------------------------------------------------------
putdec: xor cx, cx
        mov bx, 10
.div:   xor dx, dx
        div bx
        push dx                 ; the digits, last first
        inc cx
        or ax, ax
        jnz .div
.out:   pop ax
        add al, '0'
        mov ah, 0x0E
        mov bx, 0x0007
        int 0x10
        dec cx
        jnz .out
        ret

; puthex2: print AL as two hex digits. Clobbers: AX, BX, CX.
puthex2:
        mov ah, al
        xor al, al
        mov cx, 2
        jmp puthex.h

; ---------------------------------------------------------------------------
; puthex: print AX as four hex digits on the INT 10h teletype.
; In: AX. Out: nothing. Kept: BP, DS. Clobbers: AX, BX, CX.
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
; modification, glyphs of VGA-ROM.F14 widened by the rule in gilfonts.py.
; The 8x16 table is ROM8X16.BIN, VGA-ROM.F16 with the 18 characters Gil
; draws 8 columns wide there (and 7 in VGA-ROM.F14) narrowed by one column,
; also our modification; the 9x16 table holds Gil's unmodified wide forms of
; them. The IBM layout: 8-dot fonts, wide alternates for the 9-dot modes
; (FONTS.TXT says which tables are whose, next to the ROM).
; They are the last bytes of the 32 KB image: they end at 7FFFh, so the
; free space of the image is one block between the code and the fonts.
; build.py passes their total size in FONT_BYTES; if the code grows into
; them, TIMES gets a negative count and the build fails.
; ---------------------------------------------------------------------------
IMAGE_BYTES equ 0x8000
        times IMAGE_BYTES - FONT_BYTES - ($ - $$) db 0
font8x8:  incbin "VGA-ROM.F08"   ; 2048 bytes
font8x14: incbin "VGA-ROM.F14"   ; 3584 bytes
font8x16: incbin "ROM8X16.BIN"   ; 4096 bytes: VGA-ROM.F16, 18 glyphs narrowed (ours)
alt9x14:  incbin "ALT9X14.BIN"   ; 9x14 alternates (AX=1130h BH=05h)
alt9x16:  incbin "ALT9X16.BIN"   ; 9x16 alternates (AX=1130h BH=07h): Gil's wide glyphs
