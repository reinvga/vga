; S3RAS.COM - show or set the RAS low time (MM81EC bit 15) and the feature connector (SRD bits 1-0)
; of a Trio64V+ (DOS, 386+)
;
; Purpose
;   A bench utility, not a BIOS test: it prints no PASS/FAIL result line. It is for comparing the
;   card with and without two settings that a Trio64V+ board's own BIOS leaves otherwise than our
;   ROM does (black-box observations, fact-base/s3/cleanroom/spec-a-post.md, open questions 16 and 21):
;   the Hercules Terminator 64 has MM81EC = 0000B000h (bit 15 = 1) and SRD bits 1-0 = 10b, our POST
;   leaves 00003000h (POST-49, decision MM81EC-OBS) and 11b (POST-36e, decision SRD-LPB). It was
;   written to look into the lock-ups WRENCH and WRENCHR bring out on that card under Windows 98 and
;   the palette errors DACSOAK finds there (issue #571). It says nothing about the cause.
;
; The settings
;   /R   MM81EC bit 15, RAS low time control (V+ 21, VP-MEM-6): 1 = 2.5 MCLKs, 0 = as CR68 bit 2 has
;        it, 3.5 (bit 2 = 1) or 4.5 MCLKs (bit 2 = 0) (V+ CR68). The report gives the time in ns at the
;        memory clock loaded (SR10, SR11), because a DRAM part has a minimum (tRAS; 50 ns for the
;        V53C16258H50 of both Trio64V+ boards of the project): 2.5 MCLKs are 49.88 ns at 50.113 MHz
;        and 49.01 ns at 51.007 MHz, both under it. CR58 bit 7 (MEM-2, 0 after our POST) is not counted.
;   /F   SRD bits 1-0 (V+ SRD): 0 = the feature connector off, 2 = the LPB connector selected but off,
;        3 = the LPB connector on. 1 is refused: the Trio64-type connector on uses PD pins and is not
;        for a card with a 64-bit memory bus (POST-48).
;   Both last until the next POST (Ctrl-Alt-Del or a cold start): POST writes them, and no mode set
;   does (MODE-153, MODE-162, MODE-177). So: S3RAS in DOS, then WIN. A display driver may write them;
;   VGAREGS /N in a DOS box shows MM81EC under Windows, WRENCH's CHIP line shows SRD.
;
; How
;   MM81EC is read through the new MMIO by INT 15h AH=87h in VESA mode 101h, then mode 03h again
;   (common/streams.inc has why). It is written as our POST does it (s3-trio64/post/s3state.inc,
;   post_streams): one 32-bit write at A000:81ECh through the Trio64-type window (CR53 bits 5-3 =
;   010b) in mode 03h with CR40 bit 0 = 1. That window is never read: a dword read there stopped both
;   Trio64V+ boards (decision MMIO-OLD). The bits of MM81EC beside bit 15 go back as read, the reserved
;   ones (31-19, 17) as 0. The writes come with the screen off (common/scroff.inc). CR40, CR53, the
;   locks (SR08, CR38, CR39) and the indexes are put back. When MM81EC cannot be read nothing is written.
;   After a write both are read again and compared, MM81EC in the bits the book defines.
;
; Usage
;   S3RAS              report only: nothing is written (but the two mode sets clear the screen)
;   S3RAS /R1          RAS low time 2.5 MCLKs, as the boards' own BIOSes have it
;   S3RAS /R0          back to the time of CR68 bit 2, as our POST leaves it
;   S3RAS /F2          SRD bits 1-0 = 10b, as the Hercules Terminator 64's own BIOS has it
;   S3RAS /F3          SRD bits 1-0 = 11b, as our POST leaves it (/F0 = 00b)
;   S3RAS /R1 /F2      both
;   S3RAS /H           the help
;   Exit code 0 when the report is complete and what was asked for reads back, 1 otherwise: a bad
;   argument, no Trio64V+, MM81EC not read, or another value read back.
;
; Expected on the current ROM, on a Hercules Terminator 64 at 50.51 MHz, after S3RAS /R1:
;   S3RAS 1.4.1-xxxxxxxx - RAS low time and feature connector of a Trio64V+
;   Chip:              Trio64V+
;   Memory clock:      50.510 MHz (SR10=47 SR11=7D)
;   As found:          MM81EC=00003000  RAS low 3.5 MCLKs = 69.29 ns (CR68=FF)  SRD=03
;   Now:               MM81EC=0000B000  RAS low 2.5 MCLKs = 49.49 ns (CR68=FF)  SRD=03
;   Set and read back: OK. It lasts until the next restart.
;
; Checked by the emulator test tool.s3ras.run (src/emu/tests_tool_misc.py).
bits 16
org 0x100
cpu 386
%include "version.inc"
; the bits of MM81EC the data book defines: 31-19 and 17 are reserved (V+ 21). The STB Powergraph 64 reads
; bits 27-20 as 1 whatever is written (spec A open question 16), so they are not compared.
MMDEF   equ 0x0005FFFF

; ---------------- command line: 80h is the length, 81h.. the tail up to CR ----------------
start:  cld
        mov si,0x81
.a:     lodsb
        cmp al,13
        je run
        cmp al,' '
        je .a
        cmp al,9
        je .a
        cmp al,'/'
        jne bad
        lodsb
        cmp al,'?'
        je help
        and al,0xDF
        cmp al,'H'
        je help
        mov ah,al
        lodsb                           ; the digit
        sub al,'0'
        cmp ah,'R'
        je .r
        cmp ah,'F'
        jne bad
        cmp al,3
        ja bad
        cmp al,1                        ; the Trio64-type connector: not on a 64-bit memory bus
        je bad
        mov [optf],al
        jmp .e
.r:     cmp al,1
        ja bad
        mov [optr],al
.e:     mov al,[si]                     ; the end of the word must follow
        cmp al,13
        je .a
        cmp al,' '
        je .a
        cmp al,9
        je .a
        cmp al,'/'
        je .a
bad:    mov dx,s_bad
        jmp fail
help:   mov dx,s_help
        mov ah,9
        int 0x21
        mov ax,0x4C00
        int 0x21
fail:   mov ah,9                        ; DX = the message; exit code 1
        int 0x21
        mov ax,0x4C01
        int 0x21

; ---------------- the run ----------------
run:    call chipfind                   ; common/chip.inc
        mov dx,s_nochip
        jc fail
        cmp byte [chip],CHIP_T64VP
        jne fail
        call unlock
        mov si,found
        call state                      ; as found
        jc .noread
        cmp word [optr],0xFFFF          ; [optr] and [optf]: neither given
        je .report
        call setregs
        mov byte [wrote],1
        mov si,now
        call state
        jc .noread
.report:
        call relock
        call report
        cmp byte [wrote],0
        je .ok
        mov eax,[want]                  ; what was asked for, against what is there now, without the
        xor eax,[now]                   ; reserved bits (MMDEF)
        test eax,MMDEF
        jnz .diff
        mov al,[wantd]
        cmp al,[now+4]
        jne .diff
        mov dx,s_ok
        mov ah,9
        int 0x21
.ok:    mov ax,0x4C00
        int 0x21
.diff:  mov dx,s_diff
        jmp fail
.noread:                                ; nothing answered at MM81EC, or the copy failed
        call relock
        mov dx,s_noread
        cmp byte [wrote],0
        je fail
        mov dx,s_noread2
        jmp fail

; state - the settings as they are into the 6 bytes at SI: MM81EC (dword), SRD, CR68. In: the S3
; registers unlocked. Out: CF = 1 when MM81EC could not be read. Leaves mode 03h. Clobbers all but SI.
state:  mov al,0x0D
        call rdsr
        mov [si+4],al
        mov al,0x68
        call rdcr
        mov [si+5],al
        push si
        mov ax,0x4F02                   ; mode 101h, memory kept: the enhanced functions on (streams.inc)
        mov bx,0x8101
        int 0x10
        cmp ax,0x004F
        stc
        jne .m
        call unlock2                    ; a mode set leaves the locks as found; opened again in any case
        call mmsread
.m:     pushf
        mov ax,0x0003
        int 0x10
        call unlock2
        popf
        pop si
        mov eax,[mmsbuf+0x81EC-0x8180]
        mov [si],eax                    ; the flags of mmsread stay: MOV sets none
        ret

; setregs - MM81EC and SRD from [found] with the bits asked for, both to be read again into [now]; the
; values go into [want] and [wantd] first. In: mode 03h, the S3 registers unlocked. Clobbers EAX, EBX, DX.
setregs:
        mov ebx,[found]
        mov al,[found+4]
        mov [wantd],al
        cmp byte [optr],0xFF
        je .f
        and ebx,MMDEF                   ; the reserved bits 0
        and bh,0x7F
        cmp byte [optr],1
        jne .f
        or bh,0x80                      ; bit 15: the RAS low time 2.5 MCLKs
.f:     mov [want],ebx
        cmp byte [optf],0xFF
        je .s
        and al,0xFC
        or al,[optf]
        mov [wantd],al
.s:     call scr_off                    ; common/scroff.inc
        push ax                         ; AH = SR01 bit 5 as found
        pushf
        cli                             ; no handler sees the MMIO window open
        cmp byte [optf],0xFF
        je .r
        mov ah,[wantd]
        mov al,0x0D
        mov dx,0x3C4
        out dx,ax
.r:     cmp byte [optr],0xFF
        je .d
        mov al,0x40
        call rdcr
        mov [cr40],al
        mov ah,al
        or ah,0x01                      ; the enhanced registers open (V+ 15.3.1)
        mov al,0x40
        out dx,ax                       ; DX = 3D4h from rdcr
        mov al,0x53
        call rdcr
        mov [cr53],al
        mov ah,al
        and ah,0xC7                     ; bits 5-3 = 010b: the Trio64-type MMIO at A8000h-AFFFFh
        or ah,0x10
        mov al,0x53
        out dx,ax
        push es
        mov ax,0xA000
        mov es,ax
        mov [es:0x81EC],ebx             ; one 32-bit write, as POST's
        pop es
        mov ah,[cr53]
        mov al,0x53
        out dx,ax
        mov ah,[cr40]
        mov al,0x40
        out dx,ax
.d:     popf
        pop ax
        jmp scr_on

; report - the text lines
report: mov dx,s_title
        call puts
        call chipname                   ; DX -> its name
        call puts
        mov dx,s_mclk
        call puts
        mov al,[sr10]
        movzx ecx,al
        and cl,0x1F
        add cl,2                        ; N + 2
        movzx ebx,al
        shr bl,5
        and bl,3                        ; R
        movzx eax,byte [sr11]
        and al,0x7F
        add ax,2                        ; M + 2
        imul eax,eax,14318
        xor edx,edx
        div ecx
        mov cl,bl
        shr eax,cl                      ; kHz, as VALIDATE's pllcalc and pll.inc
        mov [khz],eax
        mov ebx,1000
        mov cx,3
        call pfix
        mov dx,s_sr10
        call puts
        mov al,[sr10]
        call hex2
        mov dx,s_sr11
        call puts
        mov al,[sr11]
        call hex2
        mov dx,s_found
        call puts
        mov si,found
        call line
        cmp byte [wrote],0
        je .x
        mov dx,s_now
        call puts
        mov si,now
        call line
.x:     ret

; line - the state at SI (state): the values, the RAS low time in MCLKs and in ns at [khz]
line:   mov dx,s_mm
        call puts
        mov eax,[si]
        call hex8
        mov dx,s_ras
        call puts
        mov bl,25                       ; tenths of an MCLK
        test byte [si+1],0x80
        jnz .t
        mov bl,35
        test byte [si+5],0x04           ; CR68 bit 2
        jnz .t
        mov bl,45
.t:     movzx eax,bl
        push eax
        mov ebx,10
        mov cx,1
        call pfix
        mov dx,s_mclks
        call puts
        pop eax
        imul eax,eax,10000000           ; tenths of an MCLK -> hundredths of a ns (at most 450000000)
        xor edx,edx
        div dword [khz]
        mov ebx,100
        mov cx,2
        call pfix
        mov dx,s_cr68
        call puts
        mov al,[si+5]
        call hex2
        mov dx,s_srd
        call puts
        mov al,[si+4]
        call hex2
        mov dx,s_crlf
        jmp puts

; ---------------- registers ----------------
; unlock - the locks as found into [lock08], [lock38], [lock39], the indexes into [seqi], [crti], then all
; three open; SR10 and SR11 into [sr10], [sr11]. Clobbers AX, DX.
unlock: mov dx,0x3C4
        in al,dx
        mov [seqi],al
        mov dx,0x3D4
        in al,dx
        mov [crti],al
        mov al,0x08
        call rdsr
        mov [lock08],al
        mov al,0x38
        call rdcr
        mov [lock38],al
        mov al,0x39
        call rdcr
        mov [lock39],al
        call unlock2
        mov al,0x10
        call rdsr
        mov [sr10],al
        mov al,0x11
        call rdsr
        mov [sr11],al
        ret
; unlock2 - SR08 = 06h, CR38 = 48h, CR39 = A5h. Clobbers AX, DX.
unlock2:
        mov dx,0x3C4
        mov ax,0x0608
        out dx,ax
        mov dx,0x3D4
        mov ax,0x4838
        out dx,ax
        mov ax,0xA539
        out dx,ax
        ret
; relock - the locks and the indexes as unlock found them. Clobbers AX, DX.
relock: mov dx,0x3D4
        mov ah,[lock39]
        mov al,0x39
        out dx,ax
        mov ah,[lock38]
        mov al,0x38
        out dx,ax
        mov al,[crti]
        out dx,al
        mov dx,0x3C4
        mov ah,[lock08]
        mov al,0x08
        out dx,ax
        mov al,[seqi]
        out dx,al
        ret
; rdcr, rdsr - AL = the CRTC (3D4h, colour: chipfind's card in mode 03h or 101h) or sequencer register
; AL. Out: DX = the index port. Keeps AH.
rdcr:   mov dx,0x3D4
        jmp rdidx
rdsr:   mov dx,0x3C4
rdidx:  out dx,al
        inc dx
        in al,dx
        dec dx
        ret

; ---------------- output through DOS, so it can be redirected ----------------
puts:   push ax                         ; DX -> '$' string
        mov ah,9
        int 0x21
        pop ax
        ret
putc:   push ax                         ; AL
        push dx
        mov dl,al
        mov ah,2
        int 0x21
        pop dx
        pop ax
        ret
hex8:   push eax                        ; EAX
        shr eax,16
        call hex4
        pop eax
hex4:   push ax                         ; AX
        mov al,ah
        call hex2
        pop ax
hex2:   push ax                         ; AL
        shr al,4
        call .n
        pop ax
        and al,0x0F
.n:     add al,'0'
        cmp al,'9'
        jbe putc
        add al,7
        jmp putc
; pfix - EAX / EBX with CX decimals, EBX = 10 to the power CX. Clobbers EAX, EBX, CX, EDX.
pfix:   xor edx,edx
        div ebx
        push edx
        call pdec
        mov al,'.'
        call putc
        pop edx                         ; the rest, below EBX: a digit at a time from the left
.d:     lea eax,[edx+edx*4]
        add eax,eax                     ; x 10
        xor edx,edx
        div ebx
        add al,'0'
        push edx
        call putc
        pop edx
        dec cx
        jnz .d
        ret
; pdec - EAX unsigned. Clobbers EAX, EDX.
pdec:   push ebx
        push cx
        mov ebx,10
        xor cx,cx
.d:     xor edx,edx
        div ebx
        push dx
        inc cx
        or eax,eax
        jnz .d
.p:     pop ax
        add al,'0'
        call putc
        loop .p
        pop cx
        pop ebx
        ret

%include "chip.inc"
%include "streams.inc"
%include "scroff.inc"

s_title db 'S3RAS ',VERSION,' - RAS low time and feature connector of a Trio64V+',13,10
        db 'Chip:              $'
s_mclk  db 13,10,'Memory clock:      $'
s_sr10  db ' MHz (SR10=$'
s_sr11  db ' SR11=$'
s_found db ')',13,10,'As found:          $'
s_now   db 'Now:               $'
s_mm    db 'MM81EC=$'
s_ras   db '  RAS low $'
s_mclks db ' MCLKs = $'
s_cr68  db ' ns (CR68=$'
s_srd   db ')  SRD=$'
s_crlf  db 13,10,'$'
s_ok    db 'Set and read back: OK. It lasts until the next restart.',13,10,'$'
s_diff  db 'ERROR: the card reads back another value than was written.',13,10,'$'
s_nochip db 'S3RAS ',VERSION,': ERROR: no Trio64V+ found. Nothing changed.',13,10,'$'
s_noread db 'S3RAS ',VERSION,': ERROR: MM81EC cannot be read. Nothing changed.',13,10,'$'
s_noread2 db 'S3RAS ',VERSION,': ERROR: written, but MM81EC cannot be read back. Restart the computer.',13,10,'$'
s_bad   db 'S3RAS ',VERSION,': bad argument. S3RAS /H for help.',13,10,'$'
s_help  db 'S3RAS ',VERSION,' - shows or sets the RAS low time and the feature connector of a Trio64V+',13,10
        db '  S3RAS        show both, change nothing (the screen is cleared)',13,10
        db '  S3RAS /R1    RAS low time 2.5 memory clocks (MM81EC bit 15 = 1)',13,10
        db '  S3RAS /R0    RAS low time as the card is strapped, 3.5 or 4.5 (as our ROM leaves it)',13,10
        db '  S3RAS /F2    feature connector off, LPB type selected (SRD bits 1-0 = 10b)',13,10
        db '  S3RAS /F3    feature connector on, LPB type (11b, as our ROM leaves it); /F0: 00b',13,10
        db '  S3RAS /H     this help',13,10
        db '/R and /F go together. A setting lasts until the next restart: run S3RAS, then WIN.',13,10,'$'

optr    db 0xFF                         ; /R: 0 or 1, FFh not given (with optf: one word)
optf    db 0xFF                         ; /F: 0, 2 or 3, FFh not given
wrote   db 0
lock08  db 0
lock38  db 0
lock39  db 0
seqi    db 0
crti    db 0
sr10    db 0
sr11    db 0
cr40    db 0
cr53    db 0
wantd   db 0
align 4
khz     dd 0
want    dd 0
found   times 6 db 0                    ; state: MM81EC, SRD, CR68
now     times 6 db 0
