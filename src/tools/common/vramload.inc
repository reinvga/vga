; vramload.inc - 'VRAM under load', the video memory test that works as a desktop does (S3TESTS and MEMSOAK)
;
; S3TESTS's VRAM test (vram_test) writes and reads one dword at a time in 640x480x8 with the engine idle. The
; cards that read wrong in WRENCH under Windows 98 (1-cycle EDO above 50 MHz, issue #627) passed it: there the wrong
; dwords came in block reads of the screen at 16 bits a pixel, after the graphics engine had drawn text, and a
; second read was right. This test makes that load in DOS:
;   - 16 bits a pixel with the picture on, so the display takes memory cycles: 114h (800x600) from 2 MB,
;     else 111h (640x480), the largest whose picture leaves the rest of 1 MB to the CPU and the engine;
;   - six patterns of two colours (msptab): every data line changes from one 16-bit pixel, dword or 64-bit
;     word to the next, or at random;
;   - for each pattern two passes over all memory, each a block write, engine text, and a block read:
;       1  the CPU writes every 64 KB bank with REP MOVSD
;       2  the engine fills half the memory with MS_DIRT and copies the other half over it (BitBLT)
;     the text is a strip of 16 lines, filled with MS_DIRT and then drawn from CPU data by colour
;     expansion (T32/64 13.3.3.5), at another place in each pass.
; The engine's lines are 2048 bytes (CR50), and the pattern repeats every 16 lines = 32 KB. So a copy by
; whole blocks, and text with the pattern's own bits, leave every 32 KB block equal to the pattern: one
; buffer is the expected data for everything.
;
; The tool that includes it gives what differs:
;   MS_ROUNDS  the rounds of the six patterns ([msrounds] holds them)
;   MS_MAXERR  the errors that stop the test
;   mspattern  the steps for pattern [mspat]; CF = 1 stops the test ([msfail] = 1 when the engine hangs)
;   msgoon     after each pattern: CF = 1 stops the test (a time limit, a key)
;   msnote     prints what the line is to say of the run
; S3TESTS reads through the window at A0000h alone, and RUNTESTS runs it. MEMSOAK also reads through the linear window, as
; a Windows driver does: with 1-cycle EDO that locks up the Trio64V+ cards (1 January 2027). It points [msgetb] and
; [msget1], the reads of a block and of one dword, at its own.
;
; A dword that differs is read once more the same way: right now = a wrong read (the
; memory holds the right data), still wrong = a wrong write (or a read that fails each time).
;   fail 1  wrong writes      fail 2  wrong reads      fail 4  the engine did not finish in 1 s
; The line gives the memory size, the mode, the passes, the time, and with errors their number and the first address.
; SKIP: no VESA BIOS, a chip without the Trio64's engine, less than 64 KB + 2 KB of DOS memory free above the tool's
; own, mode refused.
; /V: D:MSP before each step, in the file before the step starts, so that the log of a card that locks up ends
; near the step that did it (msstep); D:MSR for the first 16 errors, D:MSS a summary (vdebug.inc). The banks go through CR6A and not
; 4F05h, so that a resident VGALOG or /V does not log a thousand calls.
; Needs toolbox.inc, vdebug.inc, chip.inc, scroff.inc and s3regs.inc; [banks] = the memory in 64 KB (4F00h), 0 without a VESA BIOS.

MS_BLOCK  equ 0x8000                    ; bytes of a block: 16 engine lines of 2048 bytes
MS_MONO   equ MS_BLOCK/2/8              ; its pixels as one bit each
MS_DIRT   equ 0x5A3C                    ; the colour under the text and the copy: in no pattern
MS_SEG    equ 0x5000                    ; the buffers: above the /V buffer (cs+4000h at most, 64 KB)
ENG_CUR_Y   equ 0x82E8                  ; T32/64 section 18
ENG_CUR_X   equ 0x86E8
ENG_DESTY   equ 0x8AE8
ENG_DESTX   equ 0x8EE8
ENG_BCOLOR  equ 0xA2E8
ENG_BMIX    equ 0xB6E8
ENG_PIX     equ 0xE2E8
ENG_MAJ     equ 0x96E8
ENG_CMD     equ 0x9AE8                  ; written: CMD; read: GP_STAT
ENG_FCOLOR  equ 0xA6E8
ENG_WMASK   equ 0xAAE8
ENG_FMIX    equ 0xBAE8
ENG_MULTI   equ 0xBEE8
ENG_ADVFN   equ 0x4AE8

%macro EOUT 2                           ; engine port, value
        mov ax,%2
        mov dx,%1
        out dx,ax
%endmacro

vram_load:
        cmp word [banks],0
        jne .ch
        SKIPL C_S3,'VRAM under load, CPU and engine','no VESA BIOS (4F00)'
        ret
.ch:    mov al,[chip]
        cmp al,CHIP_AV
        je .mem
        cmp al,CHIP_NONE
        je .noe
        cmp al,CHIP_T64UVP
        jbe .mem
.noe:   SKIPL C_S3,'VRAM under load, CPU and engine','not a chip with the Trio64 engine'
        ret
.mem:   mov ax,cs
        add ax,MS_SEG
        mov [msbufa],ax                 ; the pattern
        add ax,MS_BLOCK/16
        mov [msbufb],ax                 ; what was read
        add ax,MS_BLOCK/16
        mov [msmono],ax                 ; the pattern's bits
        add ax,MS_MONO/16
        cmp ax,[2]                      ; the PSP's end of memory
        jbe .mode
        SKIPL C_S3,'VRAM under load, CPU and engine','not enough DOS memory'
        ret
.mode:  mov bx,0x111
        cmp word [banks],32
        jb .m1
        mov bx,0x114
.m1:    mov [msmode],bx
        call setm
        cmp ax,0x004F
        je .run
        SKIPL C_S3,'VRAM under load, CPU and engine','4F02h 111h or 114h refused'
        ret
.run:   TB C_S3,'VRAM under load, CPU and engine'
        call tdots
        xor eax,eax
        mov [msrerr],eax
        mov [mswerr],eax
        mov [mspass],eax
        mov [msround],ax
        mov [msstrip],ax
        mov [msfail],al
        mov word [msseed],0xACE1
        call vrclr                      ; the sums by data bit and byte lane (vrlane)
        mov word [mspat],0
        MSTEP 'O'
        call msregs3
        call msopen
        call mstick
        mov [msstart],eax
        cmp byte [msfail],0
        jne .end
.round: mov word [mspat],0
.pat:   call mspattern
        jc .end
        call msgoon
        jc .end
        inc word [mspat]
        cmp word [mspat],MSPATN
        jb .pat
        inc word [msround]
        mov ax,[msrounds]
        cmp [msround],ax
        jb .round
.end:   call mselaps
        mov [msstart],eax               ; the time it took
        call msclose
        call msresult
        call tend
        ret

; msstep: /V's D:MSP, written to the file at once. Every step of the first round, then only W, R and L: a long run
; stays a load on the card and not on the disk. So there W stands for W, F and T; R for R, B, C, F and T; L for L, N and M. AL = the step:
;   O  the engine opened (msopen)               R  the read through A0000h
;   W  the CPU writes all memory                B  the engine fills half the memory
;   F  the engine fills the text strip          C  the engine copies the other half over it
;   T  the text: 8 registers, then CPU data     L, N, M  MEMSOAK's linear reads (memsoak.asm)
; Keeps every register and the flags. Never between a command that waits for CPU data and the data.
msstep: pushf
        cmp byte [cs:vflag],1
        jne .x
        pushad
        cmp al,'W'
        je .l
        cmp al,'R'
        je .l
        cmp al,'L'
        je .l
        cmp word [msround],0
        jne .r
.l:     push ax
        VS 'D:MSP round='
        movzx eax,word [msround]
        call vdec
        VS ' pat='
        movzx eax,word [mspat]
        call vdec
        VS ' step='
        pop ax
        call vput
        call vnl
        call vflush
.r:     popad
.x:     popf
        ret

mstick: push es                         ; EAX = the BIOS tick count
        mov ax,0x40
        mov es,ax
        mov eax,[es:0x6C]
        pop es
        ret

mselaps:                                ; EAX = the ticks since [msstart]
        call mstick
        sub eax,[msstart]
        jnc .r
        add eax,0x1800B0                ; midnight: the count starts again at 0
.r:     ret

; msopen: the engine for 1024 pixels of 2 bytes a line, as t_efill opens it; [msfail] = 1 when it is not idle.
; The engine's mode is written with the screen off, here and in msclose (V2-REG-6, scroff.inc; issue #590).
msopen: mov al,0x31
        call rdcr
        mov [mscr31],ah
        mov al,0x40
        call rdcr
        mov [mscr40],ah
        mov al,0x50
        call rdcr
        mov [mscr50],ah
        call scr_off                    ; AH = SR01 bit 5 as found
        mov [mssr01],ah
        mov dx,0x3D4
        mov al,0x40                     ; the engine registers open (CR40 bit 0)
        mov ah,[mscr40]
        or ah,0x01
        out dx,ax
        call mswait                     ; idle before its width changes (ENG-3)
        jc .f
        mov dx,0x3D4
        mov al,0x31                     ; CR31 bit 1 = 0: 1024 reads as 1024 (T32/64 CR31)
        mov ah,[mscr31]
        and ah,0xFD
        out dx,ax
        mov ax,0x1050                   ; CR50: 1024 wide, 2 bytes a pixel
        out dx,ax
        mov dx,ENG_ADVFN                ; enhanced mode: the engine draws (T32/64 11.4.2)
        mov ax,0x0001
        out dx,ax
        mov si,msregs
.l:     mov dx,[si]
        test dx,dx
        jz .w
        mov ax,[si+2]
        out dx,ax
        add si,4
        jmp .l
.w:     call mswait
        jnc .r
.f:     mov byte [msfail],1
.r:     mov ah,[mssr01]
        jmp scr_on

; msclose: the engine reset when it hung (POST-30), and its registers as found.
msclose:
        call scr_off                    ; AH = SR01 bit 5 as found
        mov [mssr01],ah
        cmp byte [msfail],0
        je .b
        mov dx,0x42E8
        mov ax,0x800F
        out dx,ax
        mov ax,0x400F
        out dx,ax
.b:     mov dx,0x3D4
        mov al,0x50
        mov ah,[mscr50]
        out dx,ax
        mov al,0x31
        mov ah,[mscr31]
        out dx,ax
        mov al,0x40
        mov ah,[mscr40]
        out dx,ax
        mov ah,[mssr01]
        jmp scr_on

; mswait: until the engine is idle with every FIFO slot empty (GP_STAT bits 10-9 = 10b, ENG-5). CF = 1 after 1 s.
; Clobbers AX, BX, DX.
mswait: call mstick
        mov bx,ax
.p:     mov dx,ENG_CMD
        in ax,dx
        and ax,0x0600
        cmp ax,0x0400                   ; (equal: CF = 0)
        je .r
        call mstick
        sub ax,bx
        cmp ax,18
        jbe .p
        stc
.r:     ret

; msbuild: pattern [mspat]: its bits, one a pixel, to [msmono] and its pixels to [msbufa].
msbuild:
        push es
        push fs
        mov bx,[mspat]
        imul bx,bx,6
        add bx,msptab
        mov es,[msmono]
        xor di,di
        mov cx,MS_MONO/2
.b:     mov ax,[bx+4]                   ; the word itself, or 0 random, 1 random with few bits set
        cmp ax,1
        ja .w
        call msrand
        cmp word [bx+4],0
        je .w
        mov dx,ax
        call msrand
        and ax,dx
.w:     stosw
        dec cx
        jnz .b
        mov ax,[bx]                     ; the colour of a 1 bit
        mov [msfg],ax
        mov ax,[bx+2]                   ; and of a 0
        mov [msbg],ax
        mov es,[msbufa]
        mov fs,[msmono]
        xor si,si
        xor di,di
.e:     mov dx,[fs:si]                  ; bit 15 is the leftmost pixel
        add si,2
        mov cx,16
.p:     mov ax,[msbg]
        add dx,dx
        jnc .s
        mov ax,[msfg]
.s:     mov [es:di],ax
        add di,2
        dec cx
        jnz .p
        cmp si,MS_MONO
        jb .e
        pop fs
        pop es
        ret

; msrand: AX = the next of 65535 16-bit numbers (a xorshift, 7-9-8). Keeps the rest.
msrand: push dx
        mov ax,[msseed]
        mov dx,ax
        shl dx,7
        xor ax,dx
        mov dx,ax
        shr dx,9
        xor ax,dx
        mov dx,ax
        shl dx,8
        xor ax,dx
        mov [msseed],ax
        pop dx
        ret

msbank: push ax                         ; the 64 KB at A0000h = bank SI (CR6A bits 5-0, T32/64 CR6A)
        push dx
        mov ax,si
        mov ah,al
        mov al,0x6A
        mov dx,0x3D4
        out dx,ax
        pop dx
        pop ax
        ret

; mswrite: every block of memory = the pattern, by the CPU.
mswrite:
        push es
        xor si,si
.b:     call msbank
        push si
        mov ax,0xA000
        mov es,ax
        xor di,di
        mov dx,65536/MS_BLOCK
.h:     push ds
        mov ds,[msbufa]
        xor si,si
        mov cx,MS_BLOCK/4
        rep movsd
        pop ds
        dec dx
        jnz .h
        pop si
        inc si
        cmp si,[banks]
        jb .b
        pop es
        ret

; msfillr: the engine fills 1024 x CX lines from line BX with MS_DIRT. CF = 1: not idle in time.
msfillr:
        push bx
        call mswait
        pop bx
        jc .r
        EOUT ENG_CUR_X,0
        EOUT ENG_CUR_Y,bx
        EOUT ENG_MAJ,1023
        mov ax,cx                       ; MIN_AXIS_PCNT, BEE8h index 0
        dec ax
        mov dx,ENG_MULTI
        out dx,ax
        EOUT ENG_FCOLOR,MS_DIRT
        EOUT ENG_CMD,0x40B1             ; rectangle fill, +X +Y, draw, bit 0 = 1 (T64-ENG-1)
        clc
.r:     ret

; msblt: one half of memory copied over the other by the engine, the other way in the next round. CF as
; msfillr. The halves are whole blocks, so the copy is the pattern again.
msblt:  mov cx,[banks]
        shl cx,4                        ; lines in half the memory: 32 a bank
        xor bx,bx
        test byte [msround],1
        jnz .f                          ; odd rounds: to the lower half
        mov bx,cx
.f:     mov [msdst],bx
        MSTEP 'B'
        call msfillr
        jc .r
        call mswait
        jc .r
        MSTEP 'C'
        EOUT ENG_CUR_X,0
        mov bx,[msdst]
        mov ax,bx
        xor ax,cx                       ; the other half: 0 or CX
        mov dx,ENG_CUR_Y
        out dx,ax
        EOUT ENG_DESTX,0
        EOUT ENG_DESTY,bx
        EOUT ENG_MAJ,1023
        mov ax,cx
        dec ax
        mov dx,ENG_MULTI
        out dx,ax
        EOUT ENG_FMIX,0x0067            ; the source: display memory, mix NEW
        EOUT ENG_CMD,0xC0B1             ; BitBLT, +X +Y (T32/64 13.3.3.6)
        call mswait
        jc .r
        EOUT ENG_FMIX,0x0027            ; the foreground colour again
        clc
.r:     ret

; mstext: one strip of 16 lines filled, then drawn from the pattern's bits by colour expansion (T32/64
; 13.3.3.5), and the engine idle again. CF = 1: not idle in time.
mstext: mov ax,[msstrip]
        add ax,7                        ; another place each time; 7 has no factor in common with the
        mov cx,[banks]                  ;   number of strips, two a bank
        add cx,cx
        xor dx,dx
        div cx
        mov [msstrip],dx
        mov bx,dx
        shl bx,4
        mov [mstxty],bx
        mov cx,16
        MSTEP 'F'
        call msfillr
        jc .r
        call mswait
        jc .r
        MSTEP 'T'
        EOUT ENG_CUR_X,0                ; 8 writes, what the Trio32's FIFO takes
        EOUT ENG_CUR_Y,[mstxty]
        EOUT ENG_MAJ,1023
        EOUT ENG_MULTI,15
        EOUT ENG_FCOLOR,[msfg]
        EOUT ENG_BCOLOR,[msbg]
        EOUT ENG_MULTI,0xA080           ; PIX_CNTL: the CPU's bits choose the mix
        EOUT ENG_CMD,0x43B3             ; fill, across the plane, 16-bit CPU data, the high byte first
        push ds
        mov cx,MS_MONO/2
        mov dx,ENG_PIX
        mov ds,[msmono]
        xor si,si
        rep outsw
        pop ds
        call mswait
        jc .r
        EOUT ENG_MULTI,0xA000
        call mswait
.r:     ret

; msread: all memory read block by block by [msgetb] and compared with the pattern. CF = 1: MS_MAXERR errors, stop.
msread: push es
        inc dword [mspass]
        mov word [msblk],0
.b:     call [msgetb]
        xor si,si
        xor di,di
        mov cx,MS_BLOCK/4
.c:     mov es,[msbufb]
        push ds
        mov ds,[msbufa]
        repe cmpsd
        pop ds
        je .n
        call mserror
        mov eax,[msrerr]
        add eax,[mswerr]
        cmp eax,MS_MAXERR
        jae .stop
        or cx,cx
        jnz .c
.n:     inc word [msblk]
        mov ax,[banks]
        add ax,ax
        cmp [msblk],ax
        jb .b
        clc
        pop es
        ret
.stop:  stc
        pop es
        ret

; mswinb: block [msblk] to [msbufb] through the window at A0000h. Clobbers AX, CX, SI, DI, ES.
mswinb: mov si,[msblk]
        shr si,1
        call msbank
        push ds
        mov es,[msbufb]
        xor di,di
        mov si,[msblk]
        shl si,15                       ; the odd block of a bank is its upper half
        mov ax,0xA000
        mov ds,ax
        mov cx,MS_BLOCK/4
        rep movsd
        pop ds
        ret

; mswin1: EAX = the dword at address EBX, in the bank mswinb set. Clobbers ES.
mswin1: mov ax,0xA000
        mov es,ax
        mov eax,[es:bx]
        ret

; msregs3: /V's D:MSC, the registers a lock-up may depend on, after the mode set and its /O.
msregs3:
        VS 'D:MSC'
        mov si,.t
.l:     lodsb
        or al,al
        jz .e
        push ax
        VS ' CR'
        pop ax
        push ax
        call vhex2
        VS '='
        pop ax
        call rdcr
        mov al,ah
        call vhex2
        jmp .l
.e:     call vnl
        VS 'D:MSB'                      ; the host bridge (PCI 0:0.0): its ID, then 70h-7Fh, the CPU to PCI buffers
        xor di,di
        call .pci
        mov di,0x70
.b:     call .pci
        add di,4
        cmp di,0x80
        jb .b
        call vnl
        ret
.pci:   push di
        VS ' '
        mov ax,di
        call vhex2
        VS '='
        xor bx,bx
        mov ax,0xB10A                   ; read a configuration dword
        int 0x1A
        mov eax,ecx
        jnc .ok
        mov eax,-1
.ok:    call vhex8
        pop di
        ret
.t      db 0x36,0x3A,0x58,0x66,0x68,0

; mserror: the dword before SI differs: read it again and count it. Keeps CX, SI, DI.
mserror:
        pushad
        sub si,4
        mov es,[msbufa]
        mov eax,[es:si]
        mov [msexp],eax
        mov es,[msbufb]
        mov eax,[es:si]
        mov [msgot],eax
        movzx ebx,word [msblk]
        shl ebx,15
        or bx,si                        ; its address in video memory
        call [msget1]
        mov [msagain],eax
        mov edx,[msrerr]
        add edx,[mswerr]
        jnz .n1
        mov [msfirst],ebx
.n1:    cmp edx,16                      ; /V: the first 16
        jae .n2
        call msvlog
.n2:    mov ecx,[msgot]                 ; the wrong bits by dword and byte lane
        xor ecx,[msexp]
        mov di,bx
        call vrlane
        mov eax,[msagain]
        cmp eax,[msexp]
        jne .st
        inc dword [msrerr]
        jmp .r
.st:    inc dword [mswerr]
.r:     popad
        ret

; /V: D:MSR, one wrong dword at address EBX.
msvlog: VS 'D:MSR a='
        mov eax,ebx
        call vhex8
        VS ' exp='
        mov eax,[msexp]
        call vhex8
        VS ' got='
        mov eax,[msgot]
        call vhex8
        VS ' again='
        mov eax,[msagain]
        call vhex8
        VS ' pat='
        movzx eax,word [mspat]
        call vdec
        VS ' lin='
        movzx eax,byte [mslin]
        call vdec
        call vnl
        ret

; msresult: the line's details and verdict, and /V's D:MSS.
msresult:
        movzx eax,word [banks]
        shl eax,6
        call pdec
        PS 'KB '
        mov ax,[msmode]
        call phex4
        PS 'h '
        mov eax,[mspass]
        call pdec
        PS ' passes '
        mov eax,[msstart]               ; 18.2 ticks a second
        imul eax,eax,10
        xor edx,edx
        mov ebx,182
        div ebx
        call pdec
        PS ' s'
        call msnote
        cmp byte [msfail],0
        je .e
        FAILB 4
        PS ', the engine did not finish'
.e:     mov eax,[mswerr]
        or eax,eax
        jz .rd
        FAILB 1
        PS ', wrong writes '
        call pdec
.rd:    mov eax,[msrerr]
        or eax,eax
        jz .f
        FAILB 2
        PS ', wrong reads '
        call pdec
.f:     mov eax,[msrerr]
        add eax,[mswerr]
        jz .v
        PS ', first at '
        mov eax,[msfirst]
        shr eax,16
        call phex4
        mov eax,[msfirst]
        call phex4
.v:     VS 'D:MSS passes='
        mov eax,[mspass]
        call vdec
        VS ' ticks='
        mov eax,[msstart]
        call vdec
        VS ' rd='
        mov eax,[msrerr]
        call vdec
        VS ' wr='
        mov eax,[mswerr]
        call vdec
        call vrsums
        ret

; The engine registers that stay for the run, as efregs; BKGD_MIX: the background colour, mix NEW.
msregs: dw ENG_MULTI,0x1000, ENG_MULTI,0x2000, ENG_MULTI,0x3FFF, ENG_MULTI,0x4FFF
        dw ENG_MULTI,0xA000, ENG_MULTI,0xD000, ENG_MULTI,0xE000
        dw ENG_WMASK,0xFFFF, ENG_FMIX,0x0027, ENG_BMIX,0x0007, 0
; The patterns: the colour of a 1 bit, of a 0 bit, the bits of 16 pixels (0 random, 1 random with a quarter set)
msptab: dw 0xFFFF,0x0000,0              ; every pixel 0000h or FFFFh at random
        dw 0xFFFF,0x0000,1              ; white text on black
        dw 0x0000,0xFFFF,1              ; black text on white
        dw 0xFFFF,0x0000,0xCCCC         ; every data line changes with each dword
        dw 0xFFFF,0x0000,0xF0F0         ;   with each 64-bit word
        dw 0x55AA,0xAA55,0              ; neighbouring bits differ, at random which way
MSPATN  equ ($-msptab)/6

align 4
msrerr  dd 0                            ; wrong reads, wrong writes, the first address
mswerr  dd 0
msfirst dd 0
msexp   dd 0                            ; mserror
msgot   dd 0
msagain dd 0
mspass  dd 0
msstart dd 0                            ; the tick at the start, then the ticks it took
msbufa  dw 0                            ; segments
msbufb  dw 0
msmono  dw 0
msmode  dw 0
msround dw 0
msrounds dw MS_ROUNDS
mspat   dw 0
msstrip dw 0
mstxty  dw 0
msdst   dw 0
msseed  dw 0
msblk   dw 0
msfg    dw 0
msbg    dw 0
msfail  db 0                            ; 1: the engine did not get idle
mslin   db 0                            ; 1: [msgetb] reads through the linear window (MEMSOAK), for D:MSR
mscr31  db 0                            ; the registers msopen changes, as found
mssr01  db 0                            ; SR01 bit 5 as found (scr_off)
mscr40  db 0
mscr50  db 0
align 2
msgetb  dw mswinb                       ; reads block [msblk] into [msbufb]; may clobber AX, CX, DX, SI, DI, ES
msget1  dw mswin1                       ; EAX = the dword at address EBX of block [msblk] again, its offset in the block SI;
                                        ;   may clobber CX, DX, DI, ES

; vrlane: count the wrong bits ECX of the dword at address DI for vrsum. Keeps every register.
vrlane: pushad
        mov bx,di
        and bx,4                        ; address bit 2: the lower or upper dword
        or [vrx+bx],ecx
        shl bx,2                        ; lane counters 0-3 or 4-7
        mov dx,4
.lc:    test cl,cl
        jz .ln
        inc dword [vrl+bx]
.ln:    add bx,4
        shr ecx,8
        dec dx
        jnz .lc
        popad
        ret

; vrsums: /V's wrong bits and errors by byte lane, the end of D:VRS and D:MSS; then the sums start again (vrclr).
vrsums: pushad
        VS ' or='
        mov eax,[vrx+4]
        call vhex8
        VS ':'
        mov eax,[vrx]
        call vhex8
        VS ' lanes='
        xor si,si
.l:     or si,si
        jz .c
        call vsp
.c:     mov eax,[vrl+si]
        call vdec
        add si,4
        cmp si,32
        jb .l
        call vnl
        popad
vrclr:  push eax                        ; the sums to 0, the next pattern's errors start at [vrerr]
        push di
        push cx
        push es
        push ds
        pop es
        mov eax,[vrerr]
        mov [vre0],eax
        xor eax,eax
        mov di,vrx
        mov cx,2+8
        rep stosd
        pop es
        pop cx
        pop di
        pop eax
        ret

align 4
vrerr   dd 0                            ; vram_test's errors
vre0    dd 0                            ; /V: [vrerr] at the start of this pattern
vrx     dd 0,0                          ; /V: OR of the wrong bits, lower and upper dword
vrl     times 8 dd 0                    ; /V: errors per byte lane (address mod 8)
