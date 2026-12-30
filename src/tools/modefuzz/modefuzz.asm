; MODEFUZZ.COM - random, repeatable chains of BIOS mode sets, each checked (DOS, 386+)
;
; Purpose
;   Finds freezes and errors that depend on which mode came before, for which the other tools, with
;   their fixed order, get one try a run. The case it was written for is issue #585: two Trio64V+ cards
;   froze now and then in the change from mode 03h at 200 lines to mode 04h (CGASHOW in RUNTESTS).
;   Only documented BIOS calls set the modes (AH=12h BL=30h, AH=00h, AX=4F02h); no timing register is
;   written, so the monitor gets no timing that the ROM does not have.
;
;   It runs only with our own ROM in the card (romid.inc): what a card does under its own BIOS is
;   not measured on the clean side (AGENTS.md, "Cleanroom implementation").
;
; A step
;   1  picks a mode at random from the list: 00h-03h at 200, 350 and 400 lines, 07h at 350 and 400,
;      04h-06h, 0Dh-13h, and every VESA mode of the 4F00h list that 4F01h calls supported
;   2  writes the step number to the clock chip (below), then sets the mode; one set in eight keeps
;      video memory (AL bit 7, BX bit 15)
;   3  checks the registers and the BIOS data: they must be what they were after the first set of
;      the same mode in this run, whatever came before it
;   4  checks that video memory is clear (32 KB at B800h or B000h, or the 64 KB window at A000h;
;      in a planar mode plane 0), unless the set kept it
;   5  fills that memory with a random pattern (text: characters and attributes)
;   6  one step in two, unless /W: saves the video state, sets another mode, waits 0 to /D ms, restores the
;      state (AH=1Ch with CX=7, or 4F04h with CX=15) and at once fills the first mode's memory again; its
;      registers must then be what they were (staterst, issue #590)
;   7  waits 0 to /D ms
;   With /A, one to three actions of a program come between 1 and 2 (actions.inc), and the mode is set at once
;   after them. /G runs the chain again with the next seeds.
;   Everything a step does follows from the seed (/S) and the step number, so a chain that failed can
;   be run again, and with /F and /N only the end of it.
;
; After a freeze
;   The step number survives a reset in the PC's clock chip, in the minutes and hours alarm bytes
;   (CMOS 03h low, 05h high), and what the step was doing in the seconds alarm (01h): 81h the mode
;   set, 82h the checks, 83h the fill, 84h the wait, 85h the save and the other mode of 6, 86h its restore and
;   the fill after it, 91h-99h an action of /A. The alarm bytes are outside the CMOS checksum and
;   unused while the alarm is off (register B bit 5 = 0; the tool writes nothing when it is on, or when
;   there is no such clock). Reset the PC, then MODEFUZZ /R prints them. A normal end puts back the
;   values found at the start. The debug ROM of issue #585 writes its own step numbers, 01h-3Fh, to
;   01h during a mode set while 0040:00F0h holds 0585h, which the tool sets while it runs and POST clears; /R
;   prints those as the ROM's.
;
; Usage
;   MODEFUZZ          1000 steps with seed 1
;   MODEFUZZ /S n     seed n (1-65535)
;   MODEFUZZ /N n     up to step n (1-65535)
;   MODEFUZZ /F n     from step n on; the steps before it are not run
;   MODEFUZZ /D n     waits of up to n ms after a step (1-5000; without it 20)
;   MODEFUZZ /A       actions before each mode set: text, palette, fonts, VESA calls, state, memory,
;                     the graphics engine, a driver's registers, a file
;   MODEFUZZ /A:list  only those of the letters TPFVSMEDL (actions.inc), as /A:ME
;   MODEFUZZ /G n     n rounds, each with the next seed (1-65535)
;   MODEFUZZ /C       only modes 00h-06h
;   MODEFUZZ /P       only the pair of issue #585: 03h at 200 lines, then 04h, again and again
;   MODEFUZZ /X       no VESA modes
;   MODEFUZZ /W       without the state restores
;   MODEFUZZ /R       print the step a freeze left in the clock chip
;   MODEFUZZ /H, /?   this help
;   Esc stops after the step in progress. Output on stdout: "> MODEFUZZ.LOG" keeps it, with a line
;   every 500 steps, committed. On the console the lines come after the screen is back in mode 03h.
;
; Output: the ROM, the seed and the options; a line for each of the first 40 differences; the count of
;   state restores, steps and errors. A register that is right when read again counts as a read error (WARN), as in
;   DACSOAK. Exit code 0 when nothing failed, 1 otherwise, 2 when the ROM in the card is not ours.
;
; Not compared: CR45-CR4F (hardware cursor; no mode set writes CR46-CR4F, and a read of CR45, CR4A or CR4B
;   moves the colour stack), CR6F (a read upsets CR38 and CR39 on a Trio64V+, issue #267), SR10-SR13 and
;   SR16-SR17 (clocks: the VGA modes leave SR12 and SR13 as they are; test registers), 0040:0065h-0066h
;   (kept by 0Dh-13h, B0B-8), CR3B while CR34 bit 4 = 0 (no effect), 0040:0087h and 0040:0089h (the memory bit and the line choice of the call).
;
bits 16
org 0x100
cpu 386
%include "version.inc"

MAXENT  equ 64                          ; modes in the list
MAXDIFF equ 40                          ; difference lines printed
LINEMAX equ 130
E_MODE  equ 0                           ; word: the mode, bit 8 = a VESA mode
E_LINES equ 2                           ; byte: AH=12h BL=30h AL, FFh = none
E_SEEN  equ 3                           ; byte: 1 = the reference snapshot is there
E_SIZE  equ 4

section .text
start:  cld
        mov si,0x81
.op:    lodsb
        cmp al,13
        je .opd
        cmp al,'/'
        jne .op
        lodsb
        cmp al,'?'
        je help
        and al,0xDF
        cmp al,'H'
        je help
        cmp al,'R'
        je report
        cmp al,'A'
        jne .n0
        call actopt
        jc bad
        jmp .op
.n0:    cmp al,'C'
        jne .n1
        mov byte [only],1
        jmp .op
.n1:    cmp al,'P'
        jne .n2
        mov byte [only],2
        jmp .op
.n2:    cmp al,'X'
        jne .n3
        mov byte [novesa],1
        jmp .op
.n3:    cmp al,'W'
        jne .n4
        mov byte [norest],1
        jmp .op
.n4:    mov di,seed
        cmp al,'S'
        je .num
        mov di,last
        cmp al,'N'
        je .num
        mov di,first
        cmp al,'F'
        je .num
        mov di,rounds
        cmp al,'G'
        je .num
        mov di,maxms
        cmp al,'D'
        jne bad
        call getnum
        jc bad
        cmp ax,5000
        ja bad
        mov [di],ax
        jmp .op
.num:   call getnum
        jc bad
        mov [di],ax
        jmp .op
.opd:   mov ax,[first]
        cmp ax,[last]
        ja bad
        mov ax,0x4400                   ; stdout a file? then the lines go out as they come
        mov bx,1
        int 0x21
        jc .nf
        test dl,0x80
        jnz .nf
        mov byte [tofile],1
.nf:    mov word [bp_],obuf
        mov si,s_title
        call putz
        call romline                    ; BL = 1: our ROM
        cmp bl,1
        je .ours
        mov si,s_notours
        call putz
        mov byte [tofile],1
        call flush
        mov ax,0x4C02
        int 0x21
.ours:  call mklist
        call tmpopen
        call optline
        call flush
        call cmosin
        mov cx,0x0585                   ; the debug ROM marks its steps from here on
        call romflag
        call pit2
        mov word [cur],0xFFFF
        mov word [prev],0xFFFF
        mov word [step],0
        call refpass
.round: mov ax,[seed]                   ; the generator's start: any seed gives a state that is not 0
        movzx eax,ax
        imul eax,eax,0x9E3779B1
        or eax,1
        mov [rstate],eax
        mov word [step],1
.s:     call pick                       ; [ent], [flags], [wait_], [fillv] of this step
        mov ax,[step]
        cmp ax,[first]
        jb .skip
        call onestep
        inc dword [ran]
        call esckey
        jc .stop
        mov ax,[step]
        xor dx,dx
        mov cx,500
        div cx
        test dx,dx
        jnz .skip
        call progress
.skip:  mov ax,[ent]
        mov [prev],ax
        mov ax,[step]
        cmp ax,[last]
        jae .rend
        inc word [step]
        jmp .s
.rend:  dec word [rounds]
        jz .done
        inc word [seed]
        jnz .r2
        inc word [seed]                 ; no seed 0
.r2:    mov si,s_round
        call putz
        movzx eax,word [seed]
        call pdec
        call crlf
        call flush
        jmp .round
.stop:  mov byte [stopped],1
.done:  xor cx,cx
        call romflag
        call pit3
        mov ax,0x1202                   ; 400 lines and mode 03h again
        mov bl,0x30
        int 0x10
        mov ax,0x0003
        int 0x10
        call cmosout
        call tmpclose
        cmp byte [stopped],1
        jne .sum
        mov si,s_esc
        call putz
.sum:   cmp byte [norest],1
        je .sr
        mov eax,[nrest]
        call pdec
        mov si,s_nrest
        call putz
.sr:    mov eax,[ran]
        call pdec
        mov si,s_sum1
        call putz
        movzx eax,word [step]
        call pdec
        mov si,s_sum2
        call putz
        movzx eax,word [nfail]
        call pdec
        mov si,s_sum3
        call putz
        movzx eax,word [nread]
        call pdec
        mov si,s_sum4
        call putz
        mov si,s_pass
        cmp word [nfail],0
        jne .f
        cmp word [nread],0
        je .v
        mov si,s_warn
        jmp .v
.f:     mov si,s_fail
.v:     call putz
        mov byte [tofile],1             ; the console's held lines too
        call flush
        mov ah,0x0D                     ; reset the disk (SMARTDRV)
        int 0x21
        mov ax,0x4C00
        cmp word [nfail],0
        je .x
        mov al,1
.x:     int 0x21

help:   mov dx,s_help
        mov ah,9
        int 0x21
        mov ax,0x4C00
        int 0x21
bad:    mov dx,s_bad
        mov ah,9
        int 0x21
        mov ax,0x4C01
        int 0x21

; report: /R, the bytes a freeze left.
report: mov word [bp_],obuf
        mov byte [tofile],1
        mov si,s_r1
        call putz
        mov al,0x05
        call cmosrd
        mov ah,al
        mov al,0x03
        call cmosrd
        movzx eax,ax
        call pdec
        mov si,s_r2
        call putz
        mov al,0x01
        call cmosrd
        mov bl,al
        call phex2
        mov si,s_p81
        cmp bl,0x81
        je .p
        mov si,s_p82
        cmp bl,0x82
        je .p
        mov si,s_p83
        cmp bl,0x83
        je .p
        mov si,s_p84
        cmp bl,0x84
        je .p
        mov si,s_p85
        cmp bl,0x85
        je .p
        mov si,s_p86
        cmp bl,0x86
        je .p
        mov si,s_pact
        cmp bl,0x91
        jb .q
        cmp bl,0x91+NACT-1
        jbe .act
.q:     mov si,s_prom
        test bl,bl
        jz .u
        cmp bl,0x3F
        jbe .p
.u:     mov si,s_pnone
.p:     call putz
        call crlf
        call flush
        mov ax,0x4C00
        int 0x21
.act:   call putz
        mov bh,0
        mov al,[actlet-0x91+bx]
        call putc
        call crlf
        call flush
        mov ax,0x4C00
        int 0x21

; ---------------------------------------------------------------------------------------------
; The clock chip. cmosrd: AL = its byte AL. cmoswr: byte AL = AH. Both with interrupts off between the
; index and the data. Keep the other registers.
cmosrd: pushf
        cli
        out 0x70,al
        out 0x80,al                     ; about 1 us for a slow clock chip
        in al,0x71
        popf
        ret
cmoswr: pushf
        cli
        out 0x70,al
        out 0x80,al
        xchg al,ah
        out 0x71,al
        xchg al,ah
        popf
        ret

; cmosin: keep the three alarm bytes; [cmos] = 1 when they may be used: a clock that answers (register B
; is not FFh) with its alarm off (bit 5 = 0). cmosout: put them back.
cmosin: mov al,0x0B
        call cmosrd
        cmp al,0xFF
        je .x
        test al,0x20
        jnz .x
        mov byte [cmos],1
        mov al,1
        call cmosrd
        mov [cold],al
        mov al,3
        call cmosrd
        mov [cold+1],al
        mov al,5
        call cmosrd
        mov [cold+2],al
.x:     ret
cmosout:
        cmp byte [cmos],1
        jne .x
        mov ah,[cold]
        mov al,1
        call cmoswr
        mov ah,[cold+1]
        mov al,3
        call cmoswr
        mov ah,[cold+2]
        mov al,5
        call cmoswr
.x:     ret

; romflag: 0040:00F0h (free for programs to use) = CX, while the clock chip may be used.
romflag:
        cmp byte [cmos],1
        jne .x
        push es
        push 0x40
        pop es
        mov [es:0xF0],cx
        pop es
.x:     ret

; phase: what the step is doing, AL = 81h-86h or 91h-99h, to CMOS 01h. Keeps every register.
phase:  cmp byte [cmos],1
        jne .x
        push ax
        mov ah,al
        mov al,1
        call cmoswr
        pop ax
.x:     ret

; ---------------------------------------------------------------------------------------------
; mklist: the modes at ents, [nents] of them, by the options.
mklist: push es
        mov si,stdlist
        mov di,ents
        cmp byte [only],2
        jne .c
        mov si,pairlist
.c:     mov ax,[si]
        cmp ax,0xFFFF
        je .std
        cmp byte [only],1
        jne .add
        cmp al,6
        ja .next
.add:   mov [di+E_MODE],ax
        mov al,[si+2]
        mov ah,0
        mov [di+E_LINES],ax
        add di,E_SIZE
        inc word [nents]
.next:  add si,3
        jmp .c
.std:   cmp byte [only],0
        jne .x
        cmp byte [novesa],1
        je .x
        mov dword [vbuf],'VBE2'
        push di
        push ds
        pop es
        mov di,vbuf
        mov ax,0x4F00
        int 0x10
        pop di
        cmp ax,0x004F
        jne .x
        les bx,[vbuf+14]                ; the VideoModePtr; the list may lie in vbuf, so copy it first
        xor si,si
.cp:    mov ax,[es:bx]
        mov [vlist+si],ax
        add bx,2
        add si,2
        cmp ax,0xFFFF
        je .cpd
        cmp si,2 * MAXENT
        jb .cp
        mov word [vlist+si],0xFFFF
.cpd:   xor si,si
.v:     mov cx,[vlist+si]
        cmp cx,0xFFFF
        je .x
        cmp word [nents],MAXENT
        jae .x
        add si,2
        cmp cx,0x0100                   ; 6Ah is 102h again
        jb .v
        push si
        push di
        push cx
        push ds
        pop es
        mov di,vbuf
        mov ax,0x4F01
        int 0x10
        pop cx
        pop di
        pop si
        cmp ax,0x004F
        jne .v
        test byte [vbuf],1              ; ModeAttributes D0: supported
        jz .v
        mov al,[vbuf]                   ; D4 = 0: a text mode, its buffer is at B800h
        and al,0x10
        shl al,1                        ; bit 13 of the word: graphics
        jz .txt
        cmp byte [vbuf+27],4            ; MemoryModel 4, packed (256 colours): bit 14, for the engine's fill
        jne .txt
        or al,0x40
.txt:   or ch,al
        mov [di+E_MODE],cx
        mov word [di+E_LINES],0x00FF
        add di,E_SIZE
        inc word [nents]
        jmp .v
.x:     pop es
        ret

; rnd: the next number of the generator (xorshift, 32 bits) -> EAX. Keeps the other registers.
rnd:    push ebx
        mov eax,[rstate]
        mov ebx,eax
        shl ebx,13
        xor eax,ebx
        mov ebx,eax
        shr ebx,17
        xor eax,ebx
        mov ebx,eax
        shl ebx,5
        xor eax,ebx
        mov [rstate],eax
        pop ebx
        ret

; pick: the step's choices, two numbers a step whatever the options, so /F only has to count along.
;   [ent] = the offset of the mode's entry, [keep] = 1 to keep memory, [fillv] the pattern, [wait_] ms
pick:   call rnd
        shr eax,8
        xor edx,edx
        movzx ecx,word [nents]
        div ecx                         ; EDX = the mode's place in the list
        cmp byte [only],2
        jne .n
        mov dx,[step]                   ; the pair in turn: odd steps 03h, even steps 04h
        dec dx
        and dx,1
.n:     shl dx,2                        ; E_SIZE
        add dx,ents
        mov [ent],dx
        call rnd
        mov [fillv],eax
        mov byte [keep],0
        test al,7
        jnz .w
        cmp byte [only],2
        je .w
        mov byte [keep],1
.w:     shr eax,3
        xor edx,edx
        movzx ecx,word [maxms]
        inc cx
        div ecx
        mov [wait_],dx
        ret

; onestep: the step's mode set, checks, fill, state restore and wait.
onestep:
        cmp byte [cmos],1
        jne .set
        mov ah,[step]
        mov al,3
        call cmoswr
        mov ah,[step+1]
        mov al,5
        call cmoswr
.set:   call actions
        call setmode
.chk:   mov al,0x82
        call phase
        call regchk
        mov bx,[ent]
        call window
        cmp byte [keep],1
        je .fill
        call memchk
.fill:  mov al,0x83
        call phase
        call memfill
        call staterst
        mov al,0x84
        call phase
        mov cx,[wait_]
        test cx,cx
        jz .x
        call waitms
.x:     ret

; setmode: the mode of [ent], with [keep]; [cur] = it.
setmode:
        mov bx,[ent]
        mov [cur],bx
        mov al,[bx+E_LINES]
        cmp al,0xFF
        je .m
        mov ah,0x12
        mov bl,0x30
        int 0x10
.m:     mov al,[setst]
        call phase
        mov bx,[ent]
        mov ax,[bx+E_MODE]
        test ah,1
        jnz .vesa
        cmp byte [keep],1
        jne .k
        or al,0x80
.k:     xor ah,ah
        int 0x10
        ret
.vesa:  mov bx,ax
        and bx,0x01FF
        cmp byte [keep],1
        jne .k2
        or bh,0x80
.k2:    mov ax,0x4F02
        int 0x10
        cmp ax,0x004F
        je .x
        mov si,s_ref                    ; a mode of the list refused
        call diffstart
        jc .x
        call crlf
.x:     ret

; staterst: one step in two, the state of the step's mode saved, another mode set, and the state restored:
; the restore changes the clock and the timing as a mode set does (issue #590). AH=1Ch keeps the VGA's
; registers only, so it is used between two standard modes, 4F04h with all its classes between any two. The
; memory is filled at once after the restore, the first access of the CPU after the clock change, which is
; where the mode set of issue #585 froze. With the action E on, one restore in two from a 256-colour VESA mode
; comes while the graphics engine still draws. Its numbers come from the step's pattern, as the actions' do, so
; the chain of modes and actions is the same with and without /W.
staterst:
        cmp byte [norest],1
        je .x
        mov eax,[fillv]
        xor eax,0x3C96E1B7              ; not the actions' numbers
        jnz .sd
        inc eax
.sd:    mov [astate],eax
        mov ax,2
        call actnum
        test ax,ax
        jnz .x
        mov cx,[nents]                  ; [over] = the other mode's entry, never the step's own
        mov ax,cx
        call actnum
        shl ax,2                        ; E_SIZE
        add ax,ents
        cmp ax,[ent]
        jne .o
        add ax,E_SIZE                   ; the next one, after the last the first
        shl cx,2
        add cx,ents
        cmp ax,cx
        jb .o
        mov ax,ents
.o:     mov [over],ax
        mov byte [how],2
        mov bx,ax
        mov al,[bx+E_MODE+1]
        mov bx,[ent]
        or al,[bx+E_MODE+1]
        test al,1                       ; a VESA mode among the two: 4F04h
        jnz .save
        mov ax,2
        call actnum
        inc ax
        mov [how],al
.save:  mov al,0x85
        call phase
        mov byte [rst],1                ; the lines of differences name the restore
        mov byte [eng],0
        mov dl,0
        call stcall
        jc .bad
        mov dl,1
        call stcall
        jc .bad
        push word [ent]
        mov al,[keep]
        push ax
        mov ax,[over]
        mov [ent],ax
        mov byte [keep],0
        mov byte [setst],0x85
        call setmode
        mov byte [setst],0x81
        mov bx,[ent]
        pop ax
        mov [keep],al
        pop word [ent]
        test byte [bx+E_MODE+1],0x40
        jz .wait
        bt word [amask],6               ; E
        jnc .wait
        mov ax,2
        call actnum
        test ax,ax
        jz .wait
        mov byte [eng],1
        call actE
        jmp .back
.wait:  mov ax,[maxms]
        inc ax
        call actnum
        mov cx,ax
        test cx,cx
        jz .back
        call waitms
.back:  mov bx,[ent]
        mov [cur],bx
        call window
        mov al,0x86
        call phase
        mov dl,2
        call stcall
        jc .bad
        call memfill                    ; at once, with no write to the clock chip before it
        mov al,0x82
        call phase
        inc dword [nrest]
        call regchk
.end:   mov byte [rst],0
.x:     ret
.bad:   mov si,s_stbad
        call diffstart
        jc .end
        call crlf
        jmp .end

; stcall: the state call [how], 1 AH=1Ch with CX = 7, 2 4F04h with CX = 15, function DL: 0 the size, 1 save
; to abuf, 2 restore from it. CF = 1 when the BIOS refuses or abuf is too small.
stcall: push es
        push ds
        pop es
        mov bx,abuf
        push dx
        cmp byte [how],1
        jne .vbe
        mov cx,7
        mov ah,0x1C
        mov al,dl
        int 0x10
        cmp al,0x1C
        jmp .r
.vbe:   mov cx,15
        mov ax,0x4F04
        int 0x10
        cmp ax,0x004F
.r:     pop dx
        pop es
        jne .no
        test dl,dl
        jnz .ok
        cmp bx,ABUF / 64
        ja .no
.ok:    clc
        ret
.no:    stc
        ret

; window: the buffer of the mode whose entry is BX: [wseg], [wdw] dwords, [wclr] its clear value.
window:
        mov ax,[bx+E_MODE]
        mov word [wseg],0xB800
        mov word [wdw],0x2000
        mov dword [wclr],0x07200720
        test ah,1
        jnz .vesa
        cmp al,3
        jbe .x
        cmp al,7
        je .mono
        mov dword [wclr],0
        cmp al,6
        jbe .x
.a000:  mov dword [wclr],0
        mov word [wseg],0xA000
        mov word [wdw],0x4000
.x:     ret
.vesa:  test ah,0x20
        jnz .a000
        ret
.mono:  mov word [wseg],0xB000
        ret

; memchk: the buffer holds its clear value.
memchk: push es
        mov es,[wseg]
        mov eax,[wclr]
        mov cx,[wdw]
        xor di,di
        repe scasd
        je .x
        sub di,4
        mov ebx,[es:di]
        push di
        push ebx
        mov si,s_mem
        call diffstart
        pop ebx
        pop di
        jc .x
        mov ax,[wseg]
        call phex4
        mov al,':'
        call putc
        mov ax,di
        call phex4
        mov si,s_holds
        call putz
        mov eax,ebx
        call phex8
        mov si,s_exp
        call putz
        mov eax,[wclr]
        call phex8
        call crlf
.x:     pop es
        ret

; memfill: the buffer full of the step's pattern, each dword another.
memfill:
        push es
        mov es,[wseg]
        mov eax,[fillv]
        mov cx,[wdw]
        xor di,di
.l:     mov [es:di],eax
        add di,4
        add eax,0x9E3779B1
        dec cx
        jnz .l
        pop es
        ret

; waitms: wait CX ms on PIT channel 0 (mode 2, pit2: it counts down by 1).
waitms: movzx ecx,cx
        imul ecx,ecx,1193               ; the counts
        call rdcnt
        mov bx,ax
.l:     call rdcnt
        mov dx,bx
        sub dx,ax
        mov bx,ax
        movzx edx,dx
        sub ecx,edx
        ja .l
        ret
rdcnt:  pushf
        cli
        xor al,al
        out 0x43,al
        in al,0x40
        mov ah,al
        in al,0x40
        xchg al,ah
        popf
        ret
pit2:   mov al,0x34
        jmp pitmode
pit3:   mov al,0x36
pitmode:
        pushf
        cli
        out 0x43,al
        xor al,al
        out 0x40,al
        out 0x40,al
        popf
        ret

; ---------------------------------------------------------------------------------------------
; regchk: the registers and BIOS data against the entry's reference, or the reference taken the first
; time. A difference is read again: right then, it was a read error.
regchk: mov di,snap
        call snapshot
        mov bx,[ent]
        mov ax,bx                       ; the entry's reference: refs + its number * NREGS
        sub ax,ents
        shr ax,2
        imul ax,ax,NREGS
        add ax,refs
        mov [ref],ax
        cmp byte [bx+E_SEEN],1
        je .cmp
        mov byte [bx+E_SEEN],1
        mov si,snap
        mov di,ax
        mov cx,NREGS
        push ds
        pop es
        rep movsb
        ret
.cmp:   push ds
        pop es
        mov si,snap
        mov di,ax
        mov cx,NREGS
        repe cmpsb
        je .x
        mov di,snap2
        call snapshot
        xor bx,bx
.l:     mov si,[ref]
        mov ah,[si+bx]                  ; AH = the reference
        mov al,[snap+bx]
        cmp al,ah
        je .n
        push bx
        push ax
        cmp ah,[snap2+bx]
        mov si,s_reg
        jne .bad
        mov si,s_rdreg
        call diffread
        jmp .p
.bad:   call diffstart
.p:     pop ax
        pop bx
        jc .n
        call regname
        push ax
        mov si,s_is
        call putz
        pop ax
        push ax
        call phex2
        mov si,s_exp
        call putz
        pop ax
        mov al,ah
        call phex2
        call crlf
.n:     inc bx
        cmp bx,NREGS
        jb .l
.x:     ret

; regname: print the name of register BX of the list. Keeps AX, BX.
regname:
        push ax
        push bx
        shl bx,1
        mov ax,[reglist+bx]             ; AL = the kind, AH = the index
        mov bx,ax
        mov si,s_cr
        cmp bl,K_CR
        je .p
        mov si,s_sr
        cmp bl,K_SR
        je .p
        mov si,s_gr
        cmp bl,K_GR
        je .p
        mov si,s_ar
        cmp bl,K_AR
        je .p
        mov si,s_misc
        cmp bl,K_MISC
        je .m
        mov si,s_bda
.p:     call putz
        mov al,bh
        call phex2
        jmp .x
.m:     call putz
.x:     pop bx
        pop ax
        ret

; snapshot: the registers of reglist to DS:DI. The S3 registers are opened for it (SR08 = 06h, CR38 =
; 48h, CR39 = A5h) and the locks and the three indexes put back.
snapshot:
        push es
        mov ax,0x40
        mov es,ax
        mov dx,0x3CC
        in al,dx
        mov dx,0x3D4
        test al,1
        jnz .col
        mov dl,0xB4
.col:   mov [crt],dx
        in al,dx
        mov [ix_cr],al
        mov dx,0x3C4
        in al,dx
        mov [ix_sr],al
        mov dx,0x3CE
        in al,dx
        mov [ix_gr],al
        mov dx,0x3C4
        mov al,0x08
        call .get
        mov [l08],al
        mov ax,0x0608
        out dx,ax
        mov dx,[crt]
        mov al,0x38
        call .get
        mov [l38],al
        mov al,0x39
        call .get
        mov [l39],al
        mov ax,0x4838
        out dx,ax
        mov ax,0xA539
        out dx,ax
        mov si,reglist
        mov cx,NREGS
.l:     mov bx,[si]                     ; BL = the kind, BH = the index
        add si,2
        mov al,bh
        cmp bl,K_CR
        jne .n1
        mov dx,[crt]
        call .get
        cmp bh,0x3B                     ; CR3B acts only while CR34 bit 4 = 1, and the VGA modes leave
        jne .st                         ;   it as it was: 0 here while it has no effect
        test byte [di-3],0x10           ; CR34, three places before it in reglist
        jnz .st
        xor al,al
        jmp .st
.n1:    cmp bl,K_SR
        jne .n2
        mov dx,0x3C4
        call .get
        jmp .st
.n2:    cmp bl,K_GR
        jne .n3
        mov dx,0x3CE
        call .get
        jmp .st
.n3:    cmp bl,K_AR
        jne .n4
        mov dx,[crt]
        add dx,6
        in al,dx                        ; the flip-flop to "index"
        mov dx,0x3C0
        mov al,bh                       ; the palette is read with bit 5 = 0 (the screen blank)
        cmp al,0x10
        jb .a
        or al,0x20
.a:     out dx,al
        inc dx
        in al,dx
        jmp .st
.n4:    cmp bl,K_MISC
        jne .n5
        mov dx,0x3CC
        in al,dx
        jmp .st
.n5:    movzx bx,bh
        mov al,[es:bx]
.st:    mov [di],al
        inc di
        dec cx
        jnz .l
        mov dx,[crt]
        add dx,6
        in al,dx
        mov dx,0x3C0
        mov al,0x20                     ; the screen on
        out dx,al
        mov dx,[crt]
        mov al,0x39
        mov ah,[l39]
        out dx,ax
        mov al,0x38
        mov ah,[l38]
        out dx,ax
        mov al,[ix_cr]
        out dx,al
        mov dx,0x3C4
        mov al,0x08
        mov ah,[l08]
        out dx,ax
        mov al,[ix_sr]
        out dx,al
        mov dx,0x3CE
        mov al,[ix_gr]
        out dx,al
        pop es
        ret
.get:   out dx,al                       ; the register AL of the index port DX -> AL
        inc dx
        in al,dx
        dec dx
        ret

; diffstart: count an error and begin its line, "step n: mode after mode: <text at SI>"; CF = 1 when
; MAXDIFF lines are out. diffread: the same for a read error. Keep nothing but the segment registers.
diffread:
        inc word [nread]
        jmp diffhead
diffstart:
        inc word [nfail]
diffhead:
        cmp word [ndiff],MAXDIFF
        jae .no
        inc word [ndiff]
        push si
        mov si,s_step
        call putz
        movzx eax,word [step]
        call pdec
        mov si,s_mode
        call putz
        mov bx,[ent]
        call modename
        cmp byte [rst],0
        je .aft
        mov si,s_by1c
        cmp byte [how],1
        je .by
        mov si,s_by4f
.by:    call putz
        mov bx,[over]
        call modename
        cmp byte [eng],0
        je .na
        mov si,s_eng
        call putz
        jmp .na
.aft:   mov si,s_after
        call putz
        mov bx,[prev]
        call modename
        cmp byte [adone],0
        je .na
        mov si,s_with
        call putz
        mov si,adone
        call putz
.na:    mov si,s_col
        call putz
        pop si
        call putz
        clc
        ret
.no:    stc
        ret

; modename: "04h", "03h/200" or "0101h" of the entry at BX; the start's "03h" for FFFFh.
modename:
        cmp bx,0xFFFF
        je .st
        mov ax,[bx+E_MODE]
        test ah,1
        jnz .v
        call phex2
        jmp .h
.v:     and ah,1
        call phex4
.h:     mov al,'h'
        call putc
        mov al,[bx+E_LINES]
        mov si,s_l200
        cmp al,0
        je .l
        mov si,s_l350
        cmp al,1
        je .l
        mov si,s_l400
        cmp al,2
        jne .x
.l:     call putz
.x:     ret
.st:    mov si,s_start
        jmp putz

; progress: a line every 500 steps, for a log in a file only.
progress:
        cmp byte [tofile],1
        jne .x
        mov si,s_step
        call putz
        movzx eax,word [step]
        call pdec
        mov si,s_prog
        call putz
        movzx eax,word [nfail]
        call pdec
        mov si,s_prog2
        call putz
        call flush
.x:     ret

optline:
        mov si,s_seed
        call putz
        movzx eax,word [seed]
        call pdec
        mov si,s_from
        call putz
        movzx eax,word [first]
        call pdec
        mov si,s_to
        call putz
        movzx eax,word [last]
        call pdec
        mov si,s_wait
        call putz
        movzx eax,word [maxms]
        call pdec
        mov si,s_ms
        call putz
        movzx eax,word [nents]
        call pdec
        mov si,s_modes
        call putz
        mov si,s_only1
        cmp byte [only],1
        je .o
        mov si,s_only2
        cmp byte [only],2
        je .o
        mov si,s_onlyx
        cmp byte [novesa],1
        jne .e
.o:     call putz
.e:     cmp byte [norest],1
        je .nr
        mov si,s_rests
        call putz
.nr:    cmp word [amask],0
        je .g
        mov si,s_acts
        call putz
        xor bx,bx
.a:     bt [amask],bx
        jnc .an
        mov al,[actlet+bx]
        call putc
.an:    inc bx
        cmp bx,NACT
        jb .a
.g:     cmp word [rounds],1
        je .z
        mov si,s_rounds
        call putz
        movzx eax,word [rounds]
        call pdec
.z:     jmp crlf

; getnum: the decimal number after the option letter at SI (spaces or a colon first) -> AX, SI past
; it; CF when there is none or it is 0 or over 65535.
getnum: push bx
        push cx
.s:     lodsb
        cmp al,' '
        je .s
        cmp al,':'
        je .s
        xor bx,bx
        xor cx,cx                       ; digits seen
.d:     sub al,'0'
        cmp al,9
        ja .e
        movzx ax,al
        imul bx,bx,10
        jc .bad
        add bx,ax
        jc .bad
        inc cx
        lodsb
        jmp .d
.e:     dec si
        test cx,cx
        jz .bad
        test bx,bx
        jz .bad
        mov ax,bx
        clc
        jmp .x
.bad:   stc
.x:     pop cx
        pop bx
        ret

; romline: "ROM <text>, CRC-32 xxxxxxxx" for the video ROM at C000h -> BL = 1 when it is ours
; (romid.inc), else 0.
romline:
        push ds
        mov ax,0xC000
        mov ds,ax
        call romcrc
        mov [cs:rcrc],eax
        call romidtx
        pop ds
        push si
        mov si,s_rom
        call putz
        pop si
        cmp bl,1
        jne .crc                        ; not ours: its text is not printed
        push ds
        mov ax,0xC000
        mov ds,ax
.c:     test cx,cx
        jz .d
        lodsb
        call putc_far
        dec cx
        jmp .c
.d:     pop ds
.crc:   mov si,s_crc
        cmp bl,1
        jne .x
        call putz
        mov eax,[rcrc]
        call phex8
.x:     jmp crlf

; esckey: CF = 1 when Esc is waiting; other keys are taken and dropped.
esckey: mov ah,1
        int 0x16
        jz .no
        xor ah,ah
        int 0x16
        cmp al,27
        jne .no
        stc
        ret
.no:    clc
        ret

; Output. putc appends AL at [bp_] and counts the column; flush writes the buffer to stdout and
; commits it when [tofile] (else it holds it for the end, on the console the screen is the test's).
putc:   push bx
        mov bx,[bp_]
        mov [bx],al
        inc word [bp_]
        inc byte [col]
        pop bx
        ret
putc_far:                               ; AL with DS anywhere: the buffer is in CS
        push ds
        push cs
        pop ds
        call putc
        pop ds
        ret
putz:   lodsb                           ; the 0-terminated string at SI
        test al,al
        jz .x
        call putc
        jmp putz
.x:     ret
crlf:   mov al,13
        call putc
        mov al,10
        call putc
        mov byte [col],0
        ret
phex8:  push eax
        shr eax,16
        call phex4
        pop eax
phex4:  push ax
        mov al,ah
        call phex2
        pop ax
phex2:  push ax
        shr al,4
        call .n
        pop ax
.n:     push ax
        and al,0x0F
        cmp al,10
        jb .d
        add al,7
.d:     add al,'0'
        call putc
        pop ax
        ret
pdec:   push eax                        ; EAX unsigned, decimal
        push ebx
        push edx
        push cx
        mov ebx,10
        xor cx,cx
.d:     xor edx,edx
        div ebx
        push dx
        inc cx
        test eax,eax
        jnz .d
.p:     pop ax
        add al,'0'
        call putc
        dec cx
        jnz .p
        pop cx
        pop edx
        pop ebx
        pop eax
        ret
flush:  cmp byte [tofile],1
        jne .x
        pusha
        mov cx,[bp_]
        sub cx,obuf
        jz .e
        mov dx,obuf
        mov bx,1
        mov ah,0x40
        int 0x21
        mov bx,1
        mov ah,0x68                     ; commit: the log survives a hang in the next test
        int 0x21
.e:     mov word [bp_],obuf
        popa
.x:     ret

%include "romid.inc"
%include "actions.inc"

section .data
; the standard modes: the mode, then AH=12h BL=30h AL (0 200 lines, 1 350, 2 400; FFh: the mode has one)
stdlist:
%assign m 0
%rep 4
        dw m
        db 0
        dw m
        db 1
        dw m
        db 2
%assign m m+1
%endrep
        dw 0x07
        db 1
        dw 0x07
        db 2
%macro ONE 1-*
%rep %0
        dw %1
        db 0xFF
%rotate 1
%endrep
%endmacro
        ONE 0x04, 0x05, 0x06, 0x0D, 0x0E, 0x0F, 0x10, 0x11, 0x12, 0x13
        dw 0xFFFF
pairlist:
        dw 0x03
        db 0
        dw 0x04
        db 0xFF
        dw 0xFFFF

; the registers compared: the kind, the index
K_CR    equ 0
K_SR    equ 1
K_GR    equ 2
K_AR    equ 3
K_MISC  equ 4
K_BDA   equ 5
%macro RANGE 3                          ; kind, first, last
%assign r %2
%rep %3 - %2 + 1
        db %1, r
%assign r r+1
%endrep
%endmacro
reglist:
        db K_MISC, 0
        RANGE K_SR, 0x00, 0x04
        RANGE K_SR, 0x09, 0x0B
        db K_SR, 0x0D, K_SR, 0x15, K_SR, 0x18
        RANGE K_CR, 0x00, 0x18
        RANGE K_CR, 0x31, 0x35
        RANGE K_CR, 0x3A, 0x3C
        db K_CR, 0x40, K_CR, 0x42, K_CR, 0x43
        db K_CR, 0x50, K_CR, 0x51
        RANGE K_CR, 0x53, 0x56
        db K_CR, 0x58, K_CR, 0x5D, K_CR, 0x5E
        RANGE K_CR, 0x60, 0x62
        RANGE K_CR, 0x65, 0x6A
        RANGE K_GR, 0x00, 0x08
        RANGE K_AR, 0x00, 0x14
        RANGE K_BDA, 0x49, 0x64
        RANGE K_BDA, 0x84, 0x86
NREGS   equ ($ - reglist) / 2

s_title db 'MODEFUZZ ',VERSION,' - random chains of BIOS mode sets',13,10,0
s_rom   db 'ROM ',0
s_crc   db ', CRC-32 ',0
s_notours db 'not our ROM: MODEFUZZ runs only with a reinVGA ROM in the card.',13,10,0
s_seed  db 'Seed ',0
s_from  db ', steps ',0
s_to    db ' to ',0
s_wait  db ', waits up to ',0
s_ms    db ' ms, ',0
s_modes db ' modes',0
s_only1 db ' (/C: 00h-06h)',0
s_only2 db ' (/P: 03h at 200 lines, then 04h)',0
s_onlyx db ' (/X: no VESA)',0
s_step  db 'step ',0
s_mode  db ': ',0
s_after db ' after ',0
s_col   db ': ',0
s_start db 'the start',0
s_l200  db '/200',0
s_l350  db '/350',0
s_l400  db '/400',0
s_reg   db 0
s_rdreg db 'read error (right when read again) ',0
s_is    db ' is ',0
s_exp   db ', expected ',0
s_with  db ' and ',0
s_acts  db ', actions ',0
s_rests db ', state restores',0
s_nrest db ' state restores',13,10,0
s_by1c  db ' restored by AH=1Ch over ',0
s_by4f  db ' restored by 4F04h over ',0
s_eng   db ' with the engine drawing',0
s_stbad db 'the state call failed',0
s_rounds db ', rounds ',0
s_round db 'next round, seed ',0
s_ref   db '4F02h refused the mode',0
s_mem   db 'memory not clear, ',0
s_holds db ' holds ',0
s_cr    db 'CR',0
s_sr    db 'SR',0
s_gr    db 'GR',0
s_ar    db 'AR',0
s_misc  db 'MISC',0
s_bda   db '0040:00',0
s_prog  db ' done, ',0
s_prog2 db ' errors',13,10,0
s_esc   db 'stopped by Esc',13,10,0
s_sum1  db ' steps run, the last ',0
s_sum2  db ', errors ',0
s_sum3  db ', read errors ',0
s_sum4  db ': ',0
s_pass  db 'PASS',13,10,0
s_warn  db 'WARN',13,10,0
s_fail  db 'FAIL',13,10,0
s_r1    db 'MODEFUZZ ',VERSION,': the clock chip holds step ',0
s_r2    db ', stage ',0
s_p81   db 'h, in the mode set',0
s_p82   db 'h, in the checks after the mode set',0
s_p83   db 'h, filling video memory',0
s_p84   db 'h, in the wait after the step',0
s_p85   db 'h, saving the state and setting another mode',0
s_p86   db 'h, restoring the state, or the fill right after it',0
s_pact  db 'h, in action ',0
s_prom  db 'h, a step number of the debug ROM, in the mode set',0
s_pnone db 'h, not from MODEFUZZ',0
s_bad   db 'MODEFUZZ ',VERSION,': bad option, MODEFUZZ /H lists them',13,10,'$'
s_help  db 'MODEFUZZ ',VERSION,' - random chains of BIOS mode sets',13,10
        db '  MODEFUZZ        1000 steps with seed 1',13,10
        db '  MODEFUZZ /S n   seed n (1-65535)',13,10
        db '  MODEFUZZ /N n   up to step n (1-65535)',13,10
        db '  MODEFUZZ /F n   from step n on; the steps before it are not run',13,10
        db '  MODEFUZZ /D n   waits of up to n ms after a step (1-5000, else 20)',13,10
        db '  MODEFUZZ /A     actions of a program before each mode set (/A:list only some:',13,10
        db '                  T text P palette F fonts V VESA S state M memory E engine',13,10
        db '                  D driver registers L file)',13,10
        db '  MODEFUZZ /G n   n rounds, each with the next seed',13,10
        db '  MODEFUZZ /C     only modes 00h-06h',13,10
        db '  MODEFUZZ /P     only 03h at 200 lines, then 04h, again and again',13,10
        db '  MODEFUZZ /X     no VESA modes',13,10
        db '  MODEFUZZ /W     without the state restores (AH=1Ch, 4F04h over another mode)',13,10
        db '  MODEFUZZ /R     after a freeze and a reset: the step it was in',13,10
        db '  MODEFUZZ /H     this help',13,10
        db 'Checks registers, BIOS data and cleared memory after each mode set. The same',13,10
        db 'seed gives the same chain. Only with our own ROM. Esc stops.',13,10
        db 'MODEFUZZ > MODEFUZZ.LOG keeps the log.',13,10
        db 'Exit 0 when nothing failed, 1 otherwise, 2 when the ROM is not ours.',13,10,'$'

seed    dw 1
first   dw 1
last    dw 1000
maxms   dw 20
rounds  dw 1
nents   dw 0
ran     dd 0
nfail   dw 0
nread   dw 0
ndiff   dw 0
bp_     dw 0
only    db 0                            ; 1 = /C, 2 = /P
novesa  db 0
norest  db 0                            ; 1 = /W
rst     db 0                            ; 1 = in staterst, for the lines of differences
setst   db 0x81                         ; the stage setmode writes
nrest   dd 0
cmos    db 0
tofile  db 0
stopped db 0
col     db 0

section .bss
rcrc    resd 1
rstate  resd 1
fillv   resd 1
wclr    resd 1
step    resw 1
ent     resw 1
cur     resw 1
prev    resw 1
over    resw 1                          ; staterst's other mode, as [ent]
wait_   resw 1
wseg    resw 1
wdw     resw 1
ref     resw 1
crt     resw 1
keep    resb 1
how     resb 1                          ; the state call: 1 AH=1Ch, 2 4F04h (stcall)
eng     resb 1                          ; 1 = the engine drew at the restore
cold    resb 3
ix_cr   resb 1
ix_sr   resb 1
ix_gr   resb 1
l08     resb 1
l38     resb 1
l39     resb 1
ents    resb MAXENT * E_SIZE
vlist   resw MAXENT + 1
vbuf    resb 512
snap    resb NREGS
snap2   resb NREGS
refs    resb MAXENT * NREGS
obuf    resb (MAXDIFF + 12) * LINEMAX
