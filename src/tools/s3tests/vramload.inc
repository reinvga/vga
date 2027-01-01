; vramload.inc - S3TESTS: 'VRAM under load', the video memory test that works as a desktop does
;
; The VRAM test (vram_test) writes and reads one dword at a time in 640x480x8 with the engine idle. The
; cards that read wrong in WRENCH under Windows 98 (1-cycle EDO above 50 MHz, issue #627) passed it: there the wrong
; dwords came in block reads of the screen at 16 bits a pixel, after the graphics engine had drawn text, and a
; second read was right. This test makes that load in DOS:
;   - 16 bits a pixel with the picture on, so the display takes memory cycles: 114h (800x600) from 2 MB,
;     else 111h (640x480), the largest whose picture leaves the rest of 1 MB to the CPU and the engine;
;   - six patterns of two colours (msptab): every data line changes from one 16-bit pixel, dword or 64-bit
;     word to the next, or at random;
;   - for each pattern two passes over all memory, each a block write, engine text, and a block read:
;       1  the CPU writes every 64 KB bank with REP MOVSD; the read is through the window at A0000h
;       2  the engine fills half the memory with MS_DIRT and copies the other half over it (BitBLT);
;          the read is through the linear window, as a Windows driver reads the screen, by INT 15h AH=87h
;     the text is a strip of 16 lines, filled with MS_DIRT and then drawn from CPU data by colour
;     expansion (T32/64 13.3.3.5), at another place in each pass.
; The engine's lines are 2048 bytes (CR50), and the pattern repeats every 16 lines = 32 KB. So a copy by
; whole blocks, and text with the pattern's own bits, leave every 32 KB block equal to the pattern: one
; buffer is the expected data for everything.
; MS_ROUNDS rounds of the six patterns, or until MS_TICKS have passed (so RUNTESTS stays short); with /M n
; n rounds and no time limit, for a long run on the bench, which Esc ends. It stops early at MS_MAXERR errors.
;
; A dword that differs is read once more the same way: right now = a wrong read (the memory holds the right
; data), still wrong = a wrong write (or a read that fails each time).
;   fail 1  wrong writes      fail 2  wrong reads      fail 4  the engine did not finish in 1 s
; The line gives the memory size, the mode, the passes, and with errors their number and the first address.
; 'no linear copy': no BAR0 or INT 15h AH=87h refused, so every read was through A0000h. SKIP: no VESA BIOS, a chip
; without the Trio64's engine, less than 64 KB + 2 KB of DOS memory free above the tool's own, mode refused.
; /V: D:MSP before each step, in the file before the step starts, so that the log of a card that locks up ends at
; the step that did it (the STB, 1 January 2027); D:MSR for the first 16 errors, D:MSS a summary (vdebug.inc). The banks go through CR6A and not 4F05h, so
; that a resident VGALOG or /V does not log a thousand calls.

MS_ROUNDS equ 5
MS_TICKS  equ 146                       ; 8 s of the 18.2 Hz BIOS tick
MS_MAXERR equ 64
MS_BLOCK  equ 0x8000                    ; bytes of a block: 16 engine lines of 2048 bytes
MS_MONO   equ MS_BLOCK/2/8              ; its pixels as one bit each
MS_DIRT   equ 0x5A3C                    ; the colour under the text and the copy: in no pattern
MS_SEG    equ 0x5000                    ; the buffers: above the /V buffer (cs+4000h at most, 64 KB)
ENG_DESTY   equ 0x8AE8                  ; T32/64 section 18, as the ports of t_efill
ENG_DESTX   equ 0x8EE8
ENG_BCOLOR  equ 0xA2E8
ENG_BMIX    equ 0xB6E8
ENG_PIX     equ 0xE2E8

%macro EOUT 2                           ; engine port, value
        mov ax,%2
        mov dx,%1
        out dx,ax
%endmacro

%macro MSTEP 1                          ; /V: the step that starts now, one letter (msstep)
        push ax
        mov al,%1
        call msstep
        pop ax
%endmacro

; The arms of /M, to find what a lock-up needs (the STB, 1 January 2027): a letter right after the number.
;   W  the engine, and every read through A0000h: no linear window, no INT 15h
;   C  the CPU alone: no fill, copy or text, the reads as always
;   B  as W, and after each pattern the pattern itself copied 32 times from one buffer to the other by INT 15h
;      AH=87h: the BIOS call with this data and without the card
;   V  the CPU alone, and the second read by INT 15h AH=87h from A0000h: the BIOS call, the data and the card, but
;      not the linear window
; After the letter a digit 0 to 5 (msptab): that pattern alone; after the letter or the number - and a digit: every
; pattern but that one.
; Last an F: after the writes to a bank one dword of it is read, so that writes still waiting in the chipset
; reach the card before the next bank is set (the lost writes of issue #646, CR66 bit 7 = 1).
; msparse: /M n (tool_opt): SI at the text after the M. Out: SI past the number, CF = 1 for no number from
; 1 to 9999. Clobbers AX, BX, CX.
msparse:
        xor bx,bx
.sp:    lodsb
        cmp al,' '
        je .sp
        cmp al,':'
        je .sp
.d:     sub al,'0'
        cmp al,9
        ja .e
        cmp bx,999
        ja .bad                         ; a fifth digit
        imul bx,bx,10
        xor ah,ah
        add bx,ax
        lodsb
        jmp .d
.e:     dec si                          ; the character after the number
        or bx,bx
        jz .bad
        mov al,[si]                     ; the arm: a letter right after the number
        and al,0xDF
        cmp al,'W'
        je .arm
        cmp al,'C'
        je .arm
        cmp al,'V'
        je .arm
        cmp al,'B'
        jne .noarm
.arm:   mov [msarm],al
        inc si
.noarm: xor ah,ah                       ; then a digit: that pattern alone, or - and a digit: all but that one
        mov al,[si]
        cmp al,'-'
        jne .pd
        dec ah
        inc si
        mov al,[si]
.pd:    sub al,'0'
        cmp al,MSPATN
        jae .np
        inc si
        mov cl,al
        mov al,1
        shl al,cl
        xor al,ah
        mov [mspsel],al
        jmp .pok
.np:    or ah,ah                        ; a - without a pattern
        jnz .bad
.pok:   mov al,[si]                     ; last an F: a read of the card after each bank of writes
        and al,0xDF
        cmp al,'F'
        jne .nof
        mov byte [msflush],1
        inc si
.nof:
        mov [msrounds],bx
        mov byte [mslong],1
        clc
        ret
.bad:   stc
        ret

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
        push bx
        call mslfb
        pop bx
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
.pat:   mov cl,[mspat]
        mov al,[mspsel]
        shr al,cl
        test al,1
        jz .next
        call mspattern
        jc .end
        cmp byte [mslong],0
        jne .long
        call mselaps
        cmp eax,MS_TICKS
        jae .end
.next:  inc word [mspat]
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
.long:  mov ah,1                        ; /M: Esc ends the test
        int 0x16
        jz .next
        xor ah,ah
        int 0x16
        cmp al,27
        jne .next
        mov byte [msesc],1
        jmp .end

; mspattern: the two passes of pattern [mspat]. CF = 1: stop (the engine hangs, or MS_MAXERR errors).
mspattern:
        call msbuild
        MSTEP 'W'
        call mswrite
        cmp byte [msarm],'C'
        je .c1
        cmp byte [msarm],'V'
        je .c1
        call mstext
        jc .f
.c1:    mov byte [mslin],0
        call msread
        jc .r
        cmp byte [msarm],'C'
        je .c2
        cmp byte [msarm],'V'
        je .c2
        call msblt
        jc .f
        call mstext
        jc .f
.c2:    mov al,[mslfbok]
        cmp byte [msarm],'W'
        je .win
        cmp byte [msarm],'B'
        jne .set
.win:   xor al,al
.set:   mov [mslin],al
        cmp byte [msarm],'V'
        jne .rd
        mov byte [mslin],0
        mov byte [msvia],1
.rd:    call msread
        mov byte [msvia],0
        jc .r
        cmp byte [msarm],'B'
        jne .ok
        call msram
.ok:    clc
.r:     ret
.f:     mov byte [msfail],1
        ret                             ; CF as it came

; msstep: /V's D:MSP, written to the file at once. Every step of the first round, then only the W that starts
; each pattern: a long run stays a load on the card and not on the disk. AL = the step:
;   O  the engine opened (msopen)               R  the read through A0000h
;   W  the CPU writes all memory                B  the engine fills half the memory
;   F  the engine fills the text strip          C  the engine copies the other half over it
;   T  the text: 8 registers, then CPU data     L  linear addressing turned on
;   X  the BIOS refused INT 15h (arms B, V)     N  the first block read through it by INT 15h
;                                               M  the other blocks
; Keeps every register and the flags. Never between a command that waits for CPU data and the data.
msstep: pushf
        cmp byte [cs:vflag],1
        jne .x
        pushad
        cmp al,'W'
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

; msopen: the engine for 1024 pixels of 2 bytes a line, as t_efill opens it; [msfail] = 1 when it is not idle.
msopen: mov al,0x31
        call rdcr
        mov [efcr31],ah
        mov al,0x40
        call rdcr
        mov [efcr40],ah
        mov al,0x50
        call rdcr
        mov [efcr50],ah
        mov dx,0x3D4
        mov al,0x40                     ; the engine registers open (CR40 bit 0)
        mov ah,[efcr40]
        or ah,0x01
        out dx,ax
        call mswait                     ; idle before its width changes (ENG-3)
        jc .f
        mov dx,0x3D4
        mov al,0x31                     ; CR31 bit 1 = 0: 1024 reads as 1024 (T32/64 CR31)
        mov ah,[efcr31]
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
.r:     ret

; msclose: the engine reset when it hung (POST-30), and its registers as found.
msclose:
        cmp byte [msfail],0
        je .b
        mov dx,0x42E8
        mov ax,0x800F
        out dx,ax
        mov ax,0x400F
        out dx,ax
.b:     mov dx,0x3D4
        mov al,0x50
        mov ah,[efcr50]
        out dx,ax
        mov al,0x31
        mov ah,[efcr31]
        out dx,ax
        mov al,0x40
        mov ah,[efcr40]
        out dx,ax
        ret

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
        cmp byte [msflush],0
        je .nf
        mov eax,[es:0]
.nf:    pop si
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

; msread: all memory read block by block and compared with the pattern, through A0000h, or with [mslin] = 1
; through the linear window. CF = 1: MS_MAXERR errors, stop.
msread: push es
        inc dword [mspass]
        cmp byte [mslin],0
        jne .lin
        MSTEP 'R'
        jmp .go
.lin:   MSTEP 'L'
        mov al,0x58                     ; linear addressing on, the 4 MB window (T32/64 CR58 bits 4, 1-0)
        call rdcr
        mov [mscr58],ah
        or ah,0x13
        mov al,0x58
        mov dx,0x3D4
        out dx,ax
        MSTEP 'N'
.go:    mov word [msblk],0
.b:     mov si,[msblk]
        shr si,1
        cmp byte [mslin],0
        je .bk
        xor si,si                       ; CR31 bit 0 = 1: the chip adds CR6A to the linear address too, so bank 0
.bk:    call msbank
        call msrdblk
        cmp byte [mslin],0
        je .cmp
        cmp word [msblk],0
        jne .cmp
        MSTEP 'M'
.cmp:   xor si,si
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
        call .off
        clc
        pop es
        ret
.stop:  call .off
        stc
        pop es
        ret
.off:   cmp byte [mslin],0
        je .o
        mov dx,0x3D4
        mov al,0x58
        mov ah,[mscr58]
        out dx,ax
.o:     ret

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

; msram: the pattern from [msbufa] to [msbufb], 32 times 32 KB, by the same INT 15h as the linear reads.
msram:  xor bx,bx
.l:     push bx
        movzx eax,word [msbufa]
        shl eax,4
        movzx edx,word [msbufb]
        shl edx,4
        mov cx,MS_BLOCK/2
        call mmsxfer
        pop bx
        jc .x
        inc bx
        cmp bx,32
        jb .l
        ret
.x:     MSTEP 'X'
        ret

; msrdblk: block [msblk] to [msbufb]. A refused INT 15h ends the linear reads for good.
msrdblk:
        cmp byte [msvia],0
        je .nv
        movzx eax,word [msblk]          ; arm V: the block in the window at A0000h
        and ax,1
        shl eax,15
        add eax,0xA0000
        movzx edx,word [msbufb]
        shl edx,4
        mov cx,MS_BLOCK/2
        call mmsxfer
        jnc .r
        MSTEP 'X'
        mov byte [msvia],0
        jmp .w
.nv:    cmp byte [mslin],0
        je .w
        movzx eax,word [msblk]
        shl eax,15
        add eax,[mslfba]
        movzx edx,word [msbufb]
        shl edx,4
        mov cx,MS_BLOCK/2
        call mmsxfer
        jnc .r
        call msread.off
        mov byte [mslin],0
        mov byte [mslfbok],0
.w:     push ds
        mov es,[msbufb]
        xor di,di
        mov si,[msblk]
        shl si,15                       ; the odd block of a bank is its upper half
        mov ax,0xA000
        mov ds,ax
        mov cx,MS_BLOCK/4
        rep movsd
        pop ds
.r:     ret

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
        cmp byte [mslin],0
        je .w
        push ebx
        mov eax,ebx
        add eax,[mslfba]
        movzx edx,word [msbufb]
        shl edx,4
        movzx ecx,si
        add edx,ecx
        mov cx,2
        call mmsxfer
        pop ebx
        mov es,[msbufb]
        mov eax,[es:si]
        jmp .g
.w:     mov ax,0xA000
        mov es,ax
        mov eax,[es:bx]
.g:     mov [msagain],eax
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
        PS ' passes'
        cmp byte [msesc],0
        je .t
        PS ' (Esc)'
.t:     PS ' '
        mov eax,[msstart]               ; 18.2 ticks a second
        imul eax,eax,10
        xor edx,edx
        mov ebx,182
        div ebx
        call pdec
        PS ' s'
        cmp byte [mslfbok],0
        jne .lin
        PS ', no linear copy'
.lin:   cmp byte [msfail],0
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
mslfba  dd 0                            ; the linear window
msbufa  dw 0                            ; segments
msbufb  dw 0
msmono  dw 0
msmode  dw 0
msround dw 0
msrounds dw MS_ROUNDS                  ; /M n
mspat   dw 0
msstrip dw 0
mstxty  dw 0
msdst   dw 0
msseed  dw 0
msblk   dw 0
msfg    dw 0
msbg    dw 0
msfail  db 0                            ; 1: the engine did not get idle
mslong  db 0                            ; 1: /M, no time limit
msesc   db 0
mslin   db 0
msflush db 0                            ; 1: a read after each bank of writes
msvia   db 0                            ; 1: arm V's second read, by INT 15h from A0000h
mspsel  db 0xFF                         ; the patterns that run, a bit each
msarm   db 0                            ; the arm of /M, 0 = all of it
mslfbok db 0
mscr58  db 0
