; MEMSOAK.COM - the long video memory test, with the reads that can lock up a card (DOS, 386+)
;
; Purpose
;   A soak run of S3TESTS's 'VRAM under load' (src/tools/common/vramload.inc: the CPU writes all memory, the engine
;   copies it and draws text, the CPU reads it back, with six patterns) that also reads through the linear window, as a
;   Windows display driver does. With 1-cycle EDO (CR36 bits 3-2 = 00b) that locks up the STB Powergraph 64 at
;   once, and the Hercules Terminator 64 now and then, both Trio64V+ (1 January 2027): only a reset helps. The Hercules also locks
;   up in these reads with 2-cycle EDO at 45 MHz, not at 51.01. V+ 7.4 says that CPU accesses
;   through the linear window are not supported with 1-cycle EDO and use 2-cycle EDO by themselves (VP-MEM-1). So
;   these reads are here and not in S3TESTS, which RUNTESTS runs. Use it after a change of memory clock, memory type or
;   RAS times, and on a card suspected of wrong reads or writes.
;
;   The linear window is at the card's PCI BAR0 (T32/64 13.1). A real-mode program cannot address it, so each block
;   of 32 KB is copied by INT 15h AH=87h (mmsxfer, streams.inc). Where there is no BAR0 or the call is refused, every read is
;   through A0000h and the line says so.
;
; Usage
;   MEMSOAK [n] [/C] [/W] [/P p] [/O reg] [/S] > MEMSOAK.LOG
;   n     the rounds, 1 to 9999 (default 200). A round is the six patterns with two passes over all memory each.
;   /C    the CPU alone: no engine fill, copy or text
;   /W    every read through A0000h, as S3TESTS: no linear window
;   /P p  pattern p alone, 0 to 5 (msptab, vramload.inc); /P -p  all but p
;   /O    a register override after the mode set, as S3TESTS /O: /O CR36+08 is 2-cycle EDO on a Trio64V+ that runs 1-cycle
;   /S    silent: no start notice, no key press
;   /H, /?  this help
;   /C, /W and /P are there to find what a lock-up or an error needs.
;   Esc ends the run after the pattern in progress, with the result so far.
;   MEMSOAK.DBG, the debug log (src/tools/common/vdebug.inc), is always written, as S3TESTS /V writes its own. Each step
;   is in the file before it starts (D:MSP; after the first round only the writes and the two reads, msstep). So after a lock-up and
;   a reset its last D:MSP line tells where it was; the next MEMSOAK writes over the file, so copy it first.
;   It stops at 10000 errors.
;
; Output: one result line, PASS or FAIL with the fail bits of vramload.inc (1 wrong writes, 2 wrong reads, 4 the
;   engine did not finish), then the summary. Exit code 0 = no FAIL, 1 = a FAIL or a bad argument, 2 = no test ran: the
;   environment check failed (toolbox.inc), too little memory, or the reason is in a SKIP line.
;
; Expected on the current ROM: PASS in the emulator (tool.memsoak.run). On the cards, with S3TESTS's test build of 1 January
;   2027, tools.md, "MEMSOAK".
;
bits 16
org 0x100
%include "version.inc"
%include "vdebug.mac"
%include "testkit.mac"

MS_ROUNDS equ 200
MS_MAXERR equ 10000                     ; a card with a wrong read now and then still gets its rounds

start:  cld
        mov byte [vreq],1               ; the debug log, always
        mov si,0x81
        call msargs
        jnc tk_main                     ; toolbox.inc: the options, the notice, the log, then tool_run
        mov dx,s_badarg
        mov ah,9
        int 0x21
        mov ax,0x4C01
        int 0x21

; msargs: n, the one argument that is no option, from the command line at SI into [msrounds]; tk_main reads the options and skips
; it. The word after /O or /P is the option's. CF = 1: not a number from 1 to 9999, or a second one.
msargs: lodsb
        cmp al,' '
        je msargs
        cmp al,9
        je msargs
        cmp al,13
        je .end
        cmp al,'/'
        je .opt
        cmp byte [msgotn],0
        jne .bad
        xor bx,bx
.d:     sub al,'0'
        cmp al,9
        ja .bad
        cmp bx,999
        ja .bad                         ; a fifth digit
        imul bx,bx,10
        xor ah,ah
        add bx,ax
        lodsb
        call .delim
        jne .d
        dec si
        or bx,bx
        jz .bad
        mov [msrounds],bx
        mov byte [msgotn],1
        jmp msargs
.opt:   lodsb
        cmp al,13
        je .end
        and al,0xDF
        cmp al,'O'
        je .arg
        cmp al,'P'
        jne msargs
.arg:   lodsb                           ; the spaces before its word, then the word
        cmp al,' '
        je .arg
        cmp al,9
        je .arg
.a:     call .delim
        je .ad
        lodsb
        jmp .a
.ad:    dec si
        jmp msargs
.end:   clc
        ret
.bad:   stc
        ret
.delim: cmp al,' '                      ; ZF = 1: AL ends a word
        je .dr
        cmp al,9
        je .dr
        cmp al,'/'
        je .dr
        cmp al,13
.dr:    ret

; tool_opt: an option letter of tk_main in AL, SI at the text after it. CF = 1: a bad argument.
tool_opt:
        cmp al,'O'
        je ovparse                      ; regover.inc
        cmp al,'P'
        je .pat
        cmp al,'S'                      ; tk_main took it
        je .ok
        cmp al,'C'
        jne .w
        mov byte [mscpu],1
.ok:    clc
        ret
.w:     cmp al,'W'
        jne .bad
        mov byte [mswin],1
        clc
        ret
.pat:   lodsb
        cmp al,' '
        je .pat
        cmp al,9
        je .pat
        xor ah,ah                       ; AH = FFh: all but it
        cmp al,'-'
        jne .p
        dec ah
        lodsb
.p:     sub al,'0'
        cmp al,MSPATN
        jae .bad
        mov cl,al
        mov al,1
        shl al,cl
        xor al,ah
        mov [mspsel],al
        mov al,[si]
        call msargs.delim
        je .ok
.bad:   stc
        ret

; tool_run: the chip, the header, the memory size from 4F00h, then the test (tk_main).
tool_run:
        call save_locks                 ; SR08, CR38, CR39 as found: put back at exit (tool_done)
        call chipfind
        call ovhook                     ; /O: the INT 10h hook, on top of the log's
        PS 'MEMSOAK ',VERSION,' - long video memory test under load, with reads through the linear window',13,10
        PS 'Chip: '
        call chipname
        call psd
        PS 13,10
        call envrep                     ; the environment check (toolbox.inc): failed, no test
        jc .r
        call ovprint
        PS 'Rounds: '
        movzx eax,word [msrounds]
        call pdec
        PS ', patterns:'
        xor bx,bx
.p:     bt [mspsel],bx
        jnc .n
        mov al,' '
        call putc
        mov al,bl
        add al,'0'
        call putc
.n:     inc bx
        cmp bx,MSPATN
        jb .p
        cmp byte [mscpu],0
        je .e
        PS ', the CPU alone (/C)'
.e:     cmp byte [mswin],0
        je .l
        PS ', every read through A0000h (/W)'
.l:     PS 13,10
        mov word [banks],0
        mov dword [vbeinfo],'VESA'
        mov ax,0x4F00
        mov di,vbeinfo
        int 0x10
        cmp ax,0x004F
        jne .t
        mov ax,[vbeinfo+0x12]
        mov [banks],ax
.t:     call mslfb
        call vram_load
        cmp word [nskip],0              ; a SKIP line: no test ran, exit code 2 as for a failed check
        je .r
        mov byte [enverr],1
.r:     ret

tool_done:
        call ovunhook                   ; /O: before vdone, which puts back the vector it found
        jmp restore_locks

; mspattern: the steps of pattern [mspat] when /P has it (vramload.inc). CF = 1: stop, the engine hangs or
; MS_MAXERR errors.
mspattern:
        mov cx,[mspat]
        bt [mspsel],cx
        cmc
        jnc .go
        clc
        ret
.go:    call msbuild
        MSTEP 'W'
        call mswrite
        cmp byte [mscpu],0
        jne .r1
        call mstext
        jc .f
.r1:    MSTEP 'R'
        call msread
        jc .r
        cmp byte [mscpu],0
        jne mslread
        call msblt
        jc .f
        call mstext
        jnc mslread
.f:     mov byte [msfail],1
.r:     ret

; msgoon: after a pattern. CF = 1: Esc ends the run; not looked at after one that /P leaves out.
msgoon: mov cx,[mspat]
        bt [mspsel],cx
        jnc .go
        mov ah,1
        int 0x16
        jz .go
        xor ah,ah
        int 0x16
        cmp al,27
        jne .go
        mov byte [msesc],1
        stc
        ret
.go:    clc
        ret

msnote: cmp byte [msesc],0
        je .l
        PS ' (Esc)'
.l:     cmp byte [mswin],0
        jne .r
        cmp byte [mslfbok],0
        jne .r
        PS ', no linear copy'
.r:     ret

; mslfb: the linear window's address, the card's PCI BAR0 (T32/64 13.1; CR59/CR5A follow it), into [mslfba], by
; the PCI BIOS as mmsread does it (our ROM offers no linear mode, so 4F01h has no address). [mslfbok] = 1 when
; there is one.
mslfb:  mov byte [mslfbok],0
        mov bx,[chipbx]
        mov di,0x10
        mov ax,0xB10A                   ; read a configuration dword
        int 0x1A
        jc .r
        and ecx,0xFFFFFFF0
        jz .r
        mov [mslfba],ecx
        mov byte [mslfbok],1
.r:     ret

; mslread: msread through the linear window, or through A0000h with /W or without a window. CF as msread.
; Its steps in the log (msstep): L linear addressing turned on, N the first block read, M the others.
mslread:
        cmp byte [mswin],0
        jne .win
        cmp byte [mslfbok],0
        je .win
        MSTEP 'L'
        mov al,0x58                     ; linear addressing on, the 4 MB window (T32/64 CR58 bits 4, 1-0)
        call rdcr
        mov [mscr58],ah
        or ah,0x13
        mov al,0x58
        mov dx,0x3D4
        out dx,ax
        mov word [msgetb],mslinb
        mov word [msget1],mslin1
        mov byte [mslin],1
        MSTEP 'N'
        call msread
        pushf
        call msloff
        popf
        ret
.win:   MSTEP 'R'
        jmp msread

; msloff: CR58 as mslread found it, and the reads through A0000h again. Nothing when they are. Clobbers AX, DX.
msloff: cmp byte [mslin],0
        je .r
        mov byte [mslin],0
        mov word [msgetb],mswinb
        mov word [msget1],mswin1
        mov dx,0x3D4
        mov al,0x58
        mov ah,[mscr58]
        out dx,ax
.r:     ret

; mslinb: [msgetb], block [msblk] through the linear window. A refused INT 15h ends the linear reads for good.
mslinb: cmp word [msblk],1
        jne .b
        MSTEP 'M'
.b:     xor si,si                       ; CR31 bit 0 = 1: the chip adds CR6A to the linear address too, so bank 0
        call msbank                     ;   (seen on both Trio64V+ cards, 1 January 2027)
        movzx eax,word [msblk]
        shl eax,15
        add eax,[mslfba]
        movzx edx,word [msbufb]
        shl edx,4
        mov cx,MS_BLOCK/2
        call mmsxfer
        jnc .r
        call msloff
        mov byte [mslfbok],0
        jmp mswinb
.r:     ret

; mslin1: [msget1], the dword at address EBX again, to its place SI in [msbufb] and EAX.
mslin1: mov eax,ebx
        add eax,[mslfba]
        movzx edx,word [msbufb]
        shl edx,4
        movzx ecx,si
        add edx,ecx
        mov cx,2
        call mmsxfer
        mov es,[msbufb]
        mov eax,[es:si]
        ret

%include "toolbox.inc"
%include "scroff.inc"
%include "vdebug.inc"
%include "chip.inc"
%include "streams.inc"
%include "s3regs.inc"
%include "regover.inc"
%include "vramload.inc"

; ---- data ----
grptab  dw 0                            ; no test groups (toolbox.inc, /G)
mswin   db 0                            ; /W
mscpu   db 0                            ; /C
mspsel  dw 0x3F                         ; /P: the patterns that run, a bit each
msgotn  db 0                            ; msargs: n was given
msesc   db 0                            ; Esc ended the run
mslfbok db 0                            ; 1: reads through the linear window work
mscr58  db 0
align 4
mslfba  dd 0                            ; the linear window
s_vname db 'MEMSOAK.DBG',0
s_badarg db 'MEMSOAK ',VERSION,': bad argument. MEMSOAK /H for help.',13,10,'$'
s_start db 'MEMSOAK ',VERSION,': the long video memory test. Esc ends it.',13,10
        db 'It can lock up the machine, a Trio64V+ most of all with 1-cycle EDO, and then only',13,10
        db 'a reset helps.',13,10
        db 'Press any key to continue, Esc to cancel.',13,10
s_start_len equ $-s_start
s_help  db 'MEMSOAK ',VERSION,' - long video memory test under load (S3 Trio64 family)',13,10
        db '  MEMSOAK [n] [/C] [/W] [/P p] [/O reg] [/S] > MEMSOAK.LOG',13,10
        db '  n         rounds, 1 to 9999 (default 200); Esc ends the run',13,10
        db '  /C        the CPU alone, without the graphics engine',13,10
        db '  /W        every read through A0000h, none through the linear window',13,10
        db '  /P p      pattern p alone, 0 to 5; /P -p all but p',13,10
        db '  /O CR36+08  a register change after the mode set, as S3TESTS /O',13,10
        db '  /S        silent: no start notice, no key press',13,10
        db '  /H, /?    this help',13,10
        db 'It can lock up the machine, a Trio64V+ most of all with 1-cycle EDO, in the reads through',13,10
        db 'the linear window. After the reset the last D:MSP line of MEMSOAK.DBG tells where;',13,10
        db 'copy the file before the next run. Exit code 0 = no FAIL, 1 = a FAIL,',13,10
        db '2 = no test ran (a resident program hooks INT 10h, too little memory, no VESA BIOS).',13,10,'$'
align 4
vbeinfo times 512 db 0

obuf:   ; the output buffer: last, so it can grow to the top of the segment
