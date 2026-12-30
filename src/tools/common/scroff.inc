; scroff.inc - the screen off, with the wait until it is off, and on again: for a tool that writes a
; clock (MISC, SR10-SR15), the display FIFO (CR54, CR60) or the graphics engine's mode (CR40 bit 0,
; 4AE8h) itself (issue #590). 16-bit code, 386.
;
; Why: CR54 and CR60 "should only be changed with the screen turned off" (T32/64 7.4, V+ 7.5; MODE-138),
; and SR01 bit 5 "may take up to 3 HSYNCs to take effect" (V2 4.1; V2-REG-6), so 3 lines must pass
; first. The V2 book asks the same for CR40 bit 0 and CR66 bit 0. No book asks for it before a clock
; change: a project choice, as a BIOS mode set that changed the pixel clock right after its screen off
; froze two Trio64V+ boards now and then (issue #585).

; SCR_WAIT: 3 of the slowest lines, 800 dots at 25.057 MHz (31.93 us), are 95.8 us. Channel 0 counts down
; by 2 a PIT clock in mode 3 and by 1 in mode 2, so 232 counts are at least 96 us in mode 3 and twice
; that in mode 2, whatever the CPU.
SCR_WAIT equ 232

; scr_off: the screen off (SR01 bit 5 = 1), then 3 lines. Out: AH = bit 5 as found (20h or 00h), for scr_on.
; Keeps every other register but AL, the flags, and the sequencer index; uses no data (S3TESTS calls it
; inside INT 10h).
scr_off:
        mov ah,0x20
        call scr_on                      ; AH = as found
        jmp scr_wait

; scr_on: SR01 bit 5 = AH (20h or 00h), the rest of SR01 and the sequencer index as found. Out: AH = bit 5
; as found. Keeps the other registers but AL, and the flags.
scr_on: pushf
        cli                             ; no handler between the index and the data
        push bx
        push dx
        mov dx,0x3C4
        in al,dx
        mov bl,al                       ; BL = the index as found
        mov al,0x01
        out dx,al
        inc dx
        in al,dx
        mov bh,al                       ; BH = SR01 as found
        and al,0xDF
        or al,ah
        out dx,al
        dec dx
        mov al,bl
        out dx,al
        mov ah,bh
        and ah,0x20
        pop dx
        pop bx
        popf
        ret

; scr_wait: SCR_WAIT counts of PIT channel 0. A count that went up was reloaded with a divisor that can be
; any value, so only the counts down to the reload are added: the wait may be longer, never shorter (as
; the ROM's pit_since, src/rom/vga/hw/timer.inc). A counter that stands still ends it after 65536 reads.
; Interrupts are off meanwhile. Keeps every register and the flags.
scr_wait:
        pushf
        cli
        pusha
        call .read
        mov bx,ax                       ; BX = the last count
        xor si,si                       ; SI = the counts so far
        xor cx,cx                       ; CX = the reads left (65536)
.l:     call .read
        mov dx,bx
        sub dx,ax                       ; the counts since the last read
        jnc .a
        mov dx,bx                       ; reloaded: at least those down to 0
.a:     mov bx,ax
        add si,dx
        jc .x
        cmp si,SCR_WAIT
        jae .x
        loop .l
.x:     popa
        popf
        ret
.read:  xor al,al                       ; channel 0, latched -> AX
        out 0x43,al
        in al,0x40
        mov ah,al
        in al,0x40
        xchg al,ah
        ret
