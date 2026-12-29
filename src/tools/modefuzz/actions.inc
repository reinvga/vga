; actions.inc - MODEFUZZ /A: what a program does between two mode sets, done just before the next one.
;
; A freeze or an error may need more than the mode before it: work the card has not finished, or state a
; program or a display driver left. With /A each step first runs one to three of these actions, picked by
; the step's own numbers, in the mode the step before it left, and sets its mode at once after the last:
;
;   T  text: AH=0Eh characters with line feeds, AH=06h/07h scrolls, AH=01h, 02h, 05h (5 in text modes)
;   P  palette: all 256 DAC entries written (AX=1012h) or read (1017h), grey (101Bh), one palette
;      register (1000h)
;   F  fonts, in the standard text modes: AH=11h AL=01h, 02h, 03h, 04h, 11h, 12h, 14h
;   V  VESA, in the VESA graphics modes: the bank (4F05h), the line length (4F06h), the start (4F07h)
;   S  save and restore of the video state: AH=1Ch, 4F04h
;   M  memory: the mode's buffer written and read as fast as the CPU can, up to the mode set
;   E  the graphics engine, in the 256-colour VESA modes: a fill of 640 x 400 bytes still running
;      when the next mode is set
;   D  what a display driver leaves: a hardware cursor (CR45-CR4F), the new MMIO (CR53 bit 3) and linear
;      addressing (CR58 bit 4), on a Trio64V+ before a standard mode CR66 bit 0
;   L  a file: 512 bytes to MODEFUZZ.TMP in the current directory, committed, as CGASHOW /V does with its log
;
; The mode set after them must give what it gives after nothing: with /A every mode is set once before
; step 1 with no actions, and that is what the registers are compared with. The stage in the clock chip
; is 91h-99h while one of them runs, in the order above.
; E leaves the engine drawing, which a careful program does not do; a FAIL only with E says what the mode
; set does to a program that does.

NACT    equ 9

; actnum: a number 0 to AX-1 from the step's own generator -> AX. Keeps the other registers. (The chain's own
; generator stays two numbers a step, so /F counts along and a chain without /A is what it was.)
actnum: push ebx
        push edx
        movzx ebx,ax
        push dword [rstate]
        mov eax,[astate]
        mov [rstate],eax
        call rnd
        mov [astate],eax
        pop dword [rstate]
        shr eax,8
        xor edx,edx
        div ebx
        mov ax,dx
        pop edx
        pop ebx
        ret

; actions: this step's actions; their letters in [adone].
actions:
        mov byte [adone],0
        cmp word [amask],0
        je .x
        mov eax,[fillv]
        xor eax,0xA5C35A3C
        jnz .sd
        inc eax
.sd:    mov [astate],eax
        mov ax,3
        call actnum
        inc ax
        mov cx,ax
        mov bp,adone
.one:   mov ax,NACT
        call actnum
        mov si,ax                       ; SI = the action; the next one that is on and fits the mode
        mov dx,NACT
.try:   bt [amask],si
        jnc .no
        call actfits
        jnc .run
.no:    inc si
        cmp si,NACT
        jb .t2
        xor si,si
.t2:    dec dx
        jnz .try
        jmp .end                        ; none fits
.run:   mov al,[actlet+si]
        mov [bp],al
        inc bp
        mov byte [bp],0
        mov ax,si
        add al,0x91
        call phase
        push cx
        push bp
        shl si,1
        call [acttab+si]
        pop bp
        pop cx
        push ds
        pop es
        cld
        loop .one
.end:
.x:     ret

; actfits: CF = 0 when action SI can run in the mode now set. Keeps the other registers.
actfits:
        push ax
        call curmode                    ; AX = the mode's word
        cmp si,2
        je .f
        cmp si,3
        je .v
        cmp si,6
        je .e
        jmp .yes
.f:     test ah,1                       ; a standard text mode
        jnz .no
        cmp al,3
        jbe .yes
        cmp al,7
        je .yes
        jmp .no
.v:     test ah,0x20
        jnz .yes
        jmp .no
.e:     test ah,0x40
        jnz .yes
.no:    pop ax
        stc
        ret
.yes:   pop ax
        clc
        ret

; curmode: AX = the word of the mode now set (03h at the start).
curmode:
        push bx
        mov ax,3
        mov bx,[cur]
        cmp bx,0xFFFF
        je .x
        mov ax,[bx+E_MODE]
.x:     pop bx
        ret

actT:   mov ax,4
        call actnum
        inc ax
        mov cx,ax
.l:     push cx
        mov ax,4
        call actnum
        dec ax
        jz .scr
        dec ax
        jz .cur
        mov ax,120
        call actnum
        inc ax
        mov cx,ax
.c:     push cx
        mov ax,100
        call actnum
        mov bx,0x0007
        cmp al,4
        jae .pr
        mov al,13                       ; one in 25 a new line
        jmp .lf
.pr:    add al,0x20
        mov ah,0x0E
        int 0x10
        jmp .cn
.lf:    mov ah,0x0E
        int 0x10
        mov ax,0x0E0A
        mov bx,0x0007
        int 0x10
.cn:    pop cx
        loop .c
        jmp .n
.scr:   mov ax,4
        call actnum                     ; AL = the lines, 0 the whole window
        mov bl,al
        mov ax,2
        call actnum
        mov ah,6
        add ah,al
        mov al,bl
        mov bh,0x07
        xor cx,cx
        push es
        push 0x40
        pop es
        mov dl,[es:0x4A]
        dec dl
        mov dh,[es:0x84]
        pop es
        int 0x10
        jmp .n
.cur:   mov ax,24
        call actnum
        mov dh,al
        mov dl,al
        mov bh,0
        mov ah,2
        int 0x10
        call curmode
        test ah,1
        jnz .n
        cmp al,3
        jbe .tx
        cmp al,7
        jne .n
.tx:    mov cx,0x0307
        mov ax,0x0100
        int 0x10
        mov ax,2
        call actnum
        mov ah,5
        int 0x10
.n:     pop cx
        dec cx
        jnz .l
        ret

actP:   mov ax,4
        call actnum
        dec ax
        jz .rd
        dec ax
        jz .grey
        dec ax
        jz .one
        mov dx,0x0100                   ; the colours: this program's own bytes
        mov ax,0x1012
        jmp .blk
.rd:    mov dx,abuf
        mov ax,0x1017
.blk:   push ds
        pop es
        xor bx,bx
        mov cx,256
        int 0x10
        ret
.grey:  xor bx,bx
        mov cx,256
        mov ax,0x101B
        int 0x10
        ret
.one:   mov ax,16
        call actnum
        mov bl,al
        mov ax,64
        call actnum
        mov bh,al
        mov ax,0x1000
        int 0x10
        ret

actF:   mov ax,NFONT
        call actnum
        mov bx,ax
        mov al,[fontfn+bx]
        xor bx,bx
        cmp al,0x03
        jne .c
        mov bl,0x04                     ; character sets 0 and 1
.c:     mov ah,0x11
        int 0x10
        ret

actV:   mov ax,3
        call actnum
        dec ax
        jz .len
        dec ax
        jz .start
        mov ax,4
        call actnum                     ; banks 0-3: 256 KB, in every mode's memory
        mov dx,ax
        xor bx,bx
        mov ax,0x4F05
        int 0x10
        push es
        push 0xA000
        pop es
        xor di,di
        mov eax,[fillv]
        mov cx,0x1000
        rep stosd
        pop es
        ret
.len:   mov bl,1
        mov ax,0x4F06
        int 0x10
        cmp ax,0x004F
        jne .x
        mov ax,16
        call actnum
        shl ax,3
        add cx,ax                       ; up to 120 pixels longer; refused when it does not fit
        mov bx,0
        mov ax,0x4F06
        int 0x10
.x:     ret
.start: mov ax,16
        call actnum
        mov dx,ax
        mov ax,2
        call actnum
        shl al,7                        ; BL = 80h: in the vertical retrace
        mov bl,al
        mov bh,0
        mov cx,8
        mov ax,0x4F07
        int 0x10
        ret

actS:   push ds
        pop es
        mov ax,2
        call actnum
        dec ax
        jz .svga
        mov ax,0x1C00
        mov cx,7
        int 0x10
        cmp al,0x1C
        jne .x
        cmp bx,ABUF / 64
        ja .x
        mov ax,0x1C01
        mov cx,7
        mov bx,abuf
        int 0x10
        push ds
        pop es
        mov ax,0x1C02
        mov cx,7
        mov bx,abuf
        int 0x10
.x:     ret
.svga:  mov ax,0x4F04
        mov dl,0
        mov cx,15
        int 0x10
        cmp ax,0x004F
        jne .x
        cmp bx,ABUF / 64
        ja .x
        mov ax,0x4F04
        mov dl,1
        mov cx,15
        mov bx,abuf
        int 0x10
        push ds
        pop es
        mov ax,0x4F04
        mov dl,2
        mov cx,15
        mov bx,abuf
        int 0x10
        ret

actM:   mov bx,[cur]
        cmp bx,0xFFFF
        jne .w
        mov bx,ents                     ; the start's 03h: as the first of the list, a text mode or 03h
.w:     call window
        mov ax,3
        call actnum
        inc ax
        mov dx,ax
.l:     push ds
        push es
        mov cx,[wdw]
        mov eax,[fillv]
        mov ds,[wseg]
        push ds
        pop es
        push cx
        xor si,si
        rep lodsd                       ; read it all, then write it all
        pop cx
        xor di,di
        rep stosd
        pop es
        pop ds
        dec dx
        jnz .l
        ret

actE:   call engidle
        jc .x
        mov si,engsetup
        call .out
        call engidle
        jc .x
        mov dx,0xA6E8                   ; FRGD_COLOR
        mov ax,[fillv]
        out dx,ax
        mov si,engfill
        call .out                       ; and leave it running
.x:     ret
.out:   mov dx,[si]
        test dx,dx
        jz .x
        mov ax,[si+2]
        out dx,ax
        add si,4
        jmp .out

; engidle: wait for the engine to be idle with nothing queued, 9AE8h bits 10-9 = 10b; CF = 1 when it is not
; after 65536 reads.
engidle:
        mov dx,0x9AE8
        xor cx,cx
.l:     in ax,dx
        and ah,6
        cmp ah,4
        je .x                           ; CF = 0
        loop .l
        stc
.x:     ret

; actD: as a display driver leaves the card. The mode set clears CR45, CR53 and CR58 bit 4 (MODE-152,
; MODE-146, MODE-131) and, a standard one on a Trio64V+, CR66 bit 0 (MODE-163); no mode set writes CR46-CR4F.
actD:   call s3open
        mov si,drvcur
        mov cx,NDRVCUR
.c:     lodsw                           ; the cursor's position, colours and place in memory
        out dx,ax
        loop .c
        mov ax,0x0145                   ; CR45 bit 0: the cursor on
        out dx,ax
        mov al,0x58
        call snapshot.get
        or al,0x10
        mov ah,al
        mov al,0x58
        out dx,ax
        mov al,0x53
        call snapshot.get
        and al,0xE7
        or al,0x08
        mov ah,al
        mov al,0x53
        out dx,ax
        mov bx,[ent]
        test byte [bx+E_MODE+1],1       ; the packed modes leave CR66 as found
        jnz .x
        mov al,0x2E
        call snapshot.get
        cmp al,0x11
        jne .x
        mov al,0x2F
        call snapshot.get
        test al,0x40                    ; a Trio64V+: CR2E = 11h, CR2F bit 6 = 1
        jz .x
        mov al,0x66
        call snapshot.get
        or al,1
        mov ah,al
        mov al,0x66
        out dx,ax
.x:     jmp s3close

; s3open: the S3 CRTC registers open, DX = the CRTC port; s3close: their locks and the index as found.
s3open: mov dx,0x3CC
        in al,dx
        mov dx,0x3D4
        test al,1
        jnz .col
        mov dl,0xB4
.col:   mov [crt],dx
        in al,dx
        mov [ix_cr],al
        mov al,0x38
        call snapshot.get
        mov [l38],al
        mov al,0x39
        call snapshot.get
        mov [l39],al
        mov ax,0x4838
        out dx,ax
        mov ax,0xA539
        out dx,ax
        ret
s3close:
        mov dx,[crt]
        mov al,0x39
        mov ah,[l39]
        out dx,ax
        mov al,0x38
        mov ah,[l38]
        out dx,ax
        mov al,[ix_cr]
        out dx,al
        ret

; actL: 512 bytes to the file, from its start so it does not grow, committed.
actL:   mov bx,[tmph]
        mov ax,0x4200
        xor cx,cx
        xor dx,dx
        int 0x21
        mov dx,0x0100
        mov cx,512
        mov ah,0x40
        int 0x21
        mov ah,0x68
        int 0x21
        ret

; tmpopen: the file of L; without one (a write-protected disk) L is off, with a line. tmpclose: gone again.
tmpopen:
        test word [amask],1 << 8
        jz .x
        mov dx,s_tmp
        xor cx,cx
        mov ah,0x3C
        int 0x21
        jc .no
        mov [tmph],ax
        ret
.no:    and word [amask],~(1 << 8) & 0xFFFF
        mov si,s_notmp
        call putz
.x:     ret
tmpclose:
        mov bx,[tmph]
        test bx,bx
        jz .x
        mov ah,0x3E
        int 0x21
        mov dx,s_tmp
        mov ah,0x41
        int 0x21
.x:     ret

; refpass: every mode of the list once with no actions, its registers the reference; then mode 03h.
refpass:
        cmp word [amask],0
        je .x
        mov cx,[nents]
        mov word [ent],ents
        mov byte [keep],0
.l:     push cx
        call setmode
        call regchk
        pop cx
        add word [ent],E_SIZE
        loop .l
        mov ax,0x1202
        mov bl,0x30
        int 0x10
        mov ax,0x0003
        int 0x10
.x:     ret

; actopt: the letters after /A or /A: at SI -> [amask], all without one; SI past them. CF = a letter that
; is none of them.
actopt: cmp byte [si],':'
        jne .all
        inc si
        xor cx,cx                       ; CX = the mask
.l:     mov al,[si]
        and al,0xDF
        cmp al,'A'
        jb .end
        xor bx,bx
.f:     cmp al,[actlet+bx]
        je .hit
        inc bx
        cmp bx,NACT
        jb .f
        stc
        ret
.hit:   bts cx,bx
        inc si
        jmp .l
.end:   test cx,cx
        jz .bad
        mov [amask],cx
        clc
        ret
.all:   mov word [amask],(1 << NACT) - 1
        clc
        ret
.bad:   stc
        ret

section .data
actlet  db 'TPFVSMEDL',0
acttab  dw actT, actP, actF, actV, actS, actM, actE, actD, actL
fontfn  db 0x01, 0x02, 0x03, 0x04, 0x11, 0x12, 0x14
NFONT   equ $ - fontfn
; the fill's registers (T32/64 section 18): the scissors 0-4095, the colour source and both MB fields 0, all planes,
; the mix "new" with the foreground colour; then 640 x 400 from 0,0 and the command 40B1h, a rectangle fill
engsetup dw 0xBEE8, 0x1000, 0xBEE8, 0x2000, 0xBEE8, 0x3FFF, 0xBEE8, 0x4FFF
        dw 0xBEE8, 0xA000, 0xBEE8, 0xD000, 0xBEE8, 0xE000, 0
engfill dw 0xAAE8, 0xFFFF, 0xBAE8, 0x0027, 0x86E8, 0, 0x82E8, 0, 0x96E8, 639, 0xBEE8, 399, 0x9AE8, 0x40B1, 0
; the cursor registers (T32/64 CR46-CR4F): at 212,90, its picture at 3EFh KB; low byte the index
drvcur  db 0x46, 0x00, 0x47, 0xD4, 0x48, 0x00, 0x49, 0x5A, 0x4C, 0x03, 0x4D, 0xBF, 0x4E, 0x00, 0x4F, 0x00
NDRVCUR equ ($ - drvcur) / 2
s_tmp   db 'MODEFUZZ.TMP',0
s_notmp db 'cannot make MODEFUZZ.TMP here: action L is off',13,10,0
amask   dw 0
tmph    dw 0
section .bss
ABUF    equ 4096
abuf    resb ABUF
astate  resd 1
adone   resb 4
section .text
