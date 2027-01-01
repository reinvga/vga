; regover.inc - /O, the register overrides of S3TESTS and MEMSOAK (needs toolbox.inc and scroff.inc): tool_opt jumps to
; ovparse, tool_run calls ovhook and ovprint, tool_done ovunhook
;
; /O applies register values after every VESA and S3 mode set of the run, for bench runs that look
; at a register the BIOS sets (CR31 bit 2 in the packed and direct colour modes; SR15 bit 7 with
; linear addressing). Ported from VALIDATE of cleanroom export 94d83ea (issue #282); here because it
; writes S3 registers, which VALIDATE does not touch (issue #253). It is a bench switch, not a test:
; S3TESTS judges what it reads with the override in place, so a register test of an overridden
; register reports the override, and the mode 03 line at the end may show an extended register that
; the BIOS's mode 03 set leaves as the override left it.
; Without /O nothing here runs and INT 10h is not hooked by it.

; ovparse - one /O token at SI (after the O, spaces skipped): SR, CR, GR or AR, a 1-2 digit hex index,
; then '=' (write the value), '+' (set the value's bits in what the register holds) or '-' (clear
; them), a 1-2 digit hex value, and a space, a tab, '/' or the end of the line. No '|' or '&': DOS's
; COMMAND.COM takes '|' as a pipe. ARxx takes '=' only (reading AR00-0F needs the palette address
; source bit clear, which blanks the screen). Up to 8 tokens, applied in the order given; [ovtab]
; holds kind letter, index, operation and value per token.
; In: SI. Out: SI on the delimiter, CF on a bad token or a ninth one. Keeps the other registers.
ovparse:
        push ax
        push bx
        push cx
        push dx
        push di
.sp:    cmp byte [si],' '
        je .sp1
        cmp byte [si],9
        jne .k
.sp1:   inc si
        jmp .sp
.k:     lodsb                           ; the kind letter
        and al,0xDF
        cmp al,'S'
        je .k1
        cmp al,'C'
        je .k1
        cmp al,'G'
        je .k1
        cmp al,'A'
        jne .bad
.k1:    mov bl,al
        lodsb                           ; 'R'
        and al,0xDF
        cmp al,'R'
        jne .bad
        call ovhex
        jc .bad
        mov bh,al                       ; the index
        lodsb                           ; the operation
        cmp al,'='
        je .o
        cmp bl,'A'
        je .bad
        cmp al,'+'
        je .o
        cmp al,'-'
        jne .bad
.o:     mov cl,al
        call ovhex
        jc .bad
        mov ch,al                       ; the value
        mov al,[si]                     ; a delimiter must follow
        cmp al,' '
        je .st
        cmp al,9
        je .st
        cmp al,'/'
        je .st
        cmp al,13
        jne .bad
.st:    movzx di,byte [ovcnt]
        cmp di,8
        jae .bad
        inc byte [ovcnt]
        shl di,2
        mov [ovtab+di],bl
        mov [ovtab+di+1],bh
        mov [ovtab+di+2],cl
        mov [ovtab+di+3],ch
        clc
        jmp .r
.bad:   stc
.r:     pop di
        pop dx
        pop cx
        pop bx
        pop ax
        ret

; ovhex - 1-2 hex digits at SI -> AL, SI on the byte after them. CF when there is no digit.
; Uses DX; keeps the other registers.
ovhex:  xor dx,dx                       ; DL the value so far, DH the digits seen
.h:     lodsb
        cmp al,'0'
        jb .e
        cmp al,'9'
        jbe .d
        and al,0xDF
        cmp al,'A'
        jb .e
        cmp al,'F'
        ja .e
        sub al,'A'-10
        jmp .n
.d:     sub al,'0'
.n:     shl dl,4
        or dl,al
        inc dh
        cmp dh,2
        jb .h
        mov al,dl
        clc
        ret
.e:     dec si                          ; the byte that ended the number
        or dh,dh
        jz .bad
        mov al,dl
        clc
        ret
.bad:   stc
        ret

; ovprint - /O: one line in the log naming the overrides, before the first test:
; "Register overrides after every VESA and S3 mode set (/O): CR31+04 SR15+80". Keeps all registers.
ovprint:
        cmp byte [ovcnt],0
        je .x
        pusha
        PS 'Register overrides after every VESA and S3 mode set (/O):'
        xor bx,bx
        movzx cx,byte [ovcnt]
.l:     mov al,' '
        call putc
        mov al,[ovtab+bx]
        call putc
        mov al,'R'
        call putc
        mov al,[ovtab+bx+1]
        call phex2
        mov al,[ovtab+bx+2]
        call putc
        mov al,[ovtab+bx+3]
        call phex2
        add bx,4
        loop .l
        PS 13,10
        popa
.x:     ret

; ovhook / ovunhook - /O: hook INT 10h with ovi10, and put the vector back. ovhook runs in tool_run,
; after vinit, so ovi10 sits on top of /V's hook; ovunhook runs in tool_done, before vdone, and puts
; /V's hook (or the BIOS's vector) back, so vdone finds the vector it set.
; Both do nothing without /O. Keep all registers.
ovhook: cmp byte [ovcnt],0
        je .x
        pusha
        push es
        mov ax,0x3510
        int 0x21
        mov [ovold10],bx
        mov [ovold10+2],es
        mov dx,ovi10
        mov ax,0x2510
        int 0x21
        mov byte [ovhooked],1
        pop es
        popa
.x:     ret

ovunhook:
        cmp byte [ovhooked],1
        jne .x
        pusha
        push ds
        lds dx,[ovold10]
        mov ax,0x2510
        int 0x21
        pop ds
        mov byte [ovhooked],0
        popa
.x:     ret

; ovi10 - /O: the INT 10h hook. Every call goes to the BIOS. After a VESA mode set (AX = 4F02h with
; BX bits 8-0 at least 100h, and AX = 004Fh back) or an S3 extended mode set (AH = 00h with AL bits 6-0
; above 13h) it applies the overrides (ovapply). The standard modes 00h-13h are never overridden.
; A mode set the BIOS makes through INT 10h inside another one (a 4F02h that calls its own AH=00h)
; is not overridden: [ovdepth] counts the mode sets under way, and only the outermost one applies
; the overrides, once the BIOS has finished all of its work.
; The caller gets the BIOS's registers and flags, with its own IF.
ovi10:  cmp ax,0x4F02
        je .v
        or ah,ah
        jnz .ch
        push ax
        and al,0x7F
        cmp al,0x13
        pop ax
        ja .go
.ch:    jmp far [cs:ovold10]
.v:     push bx
        and bx,0x01FF
        cmp bx,0x0100
        pop bx
        jb .ch
.go:    push ax                         ; the function, to judge the result
        inc byte [cs:ovdepth]
        pushf                           ; the BIOS's IRET frame, with the caller's IF as a real INT leaves
        push bp                         ; it (issue #595): [bp+2] its flags, +4 function, +6 IP, +8 CS,
        mov bp,sp                       ; +10 caller's flags
        push ax
        mov ax,[bp+10]
        and ax,0x0200
        or [bp+2],ax
        pop ax
        pop bp
        call far [cs:ovold10]           ; entered with interrupts off
        cli                             ; and off again for ovapply
        push bp
        mov bp,sp                       ; [bp+2] function, [bp+4] IP, [bp+6] CS, [bp+8] caller's flags
        pushf                           ; [bp-2]: the BIOS's flags
        dec byte [cs:ovdepth]
        jnz .na                         ; inside another mode set: that one applies them
        cmp word [bp+2],0x4F02
        jne .ap
        cmp ax,0x004F
        jne .na
.ap:    call ovapply
.na:    push ax
        mov ax,[bp-2]                   ; the BIOS's flags with the caller's IF
        and ax,0xFDFF
        test byte [bp+9],0x02
        jz .ni
        or ah,0x02
.ni:    mov [bp+8],ax
        pop ax
        add sp,2
        pop bp
        add sp,2
        iret

; ovapply - the overrides of [ovtab] on the current mode, in the order given. SR08 = 06h and CR38 =
; 48h, CR39 = A5h unlock the extended registers for the writes; the locks and the 3C4h, 3CEh and CRTC
; index registers are put back as found. The CRTC is at 3D4h or 3B4h by MISC bit 0. '=' writes the
; value; '+' and '-' read the register, set or clear the value's bits and write it back. ARxx is
; written through the 3C0h flip-flop (reset by an input status read, index bit 5 set so the screen
; stays on); the flip-flop is left at the index. The writes are made with the screen off, 3 lines after
; SR01 bit 5 = 1 (scr_off), as CR54 and CR60 need (MODE-138) and a mode set's clock writes have it; bit 5
; ends as the mode set left it, or as an override of SR01 gives it (issue #590). Uses only CS: data (it
; runs inside INT 10h).
; In: nothing. Out: nothing. Keeps all registers and the flags.
OV_SR01 equ 'S'|0x0100                  ; an ovtab entry's first word for SR01
ovapply:
        pushf
        pusha
        mov dx,0x3CC
        in al,dx
        mov dx,0x3B4
        test al,1
        jz .m
        mov dx,0x3D4
.m:     mov [cs:ov_crt],dx
        in al,dx
        mov [cs:ov_cri],al
        mov dx,0x3C4
        in al,dx
        mov [cs:ov_sri],al
        mov dx,0x3CE
        in al,dx
        mov [cs:ov_gri],al
        mov dx,0x3C4
        mov al,8
        out dx,al
        inc dx
        in al,dx
        mov [cs:ov_sr08],al
        mov al,6
        out dx,al                       ; unlock the extended SRs
        mov dx,[cs:ov_crt]
        mov al,0x38
        out dx,al
        inc dx
        in al,dx
        mov [cs:ov_cr38],al
        mov al,0x48
        out dx,al
        dec dx
        mov al,0x39
        out dx,al
        inc dx
        in al,dx
        mov [cs:ov_cr39],al
        mov al,0xA5
        out dx,al                       ; unlock the extended CRs
        call scr_off                    ; an override may be a clock, CR54 or CR60 (scroff.inc, issue #590)
        mov [cs:ov_scr],ah
        xor bx,bx
        movzx cx,byte [cs:ovcnt]
.l:     mov al,[cs:ovtab+bx]
        cmp al,'A'
        je .ar
        mov dx,0x3C4
        cmp al,'S'
        je .w
        mov dx,0x3CE
        cmp al,'G'
        je .w
        mov dx,[cs:ov_crt]
.w:     mov al,[cs:ovtab+bx+1]
        out dx,al
        inc dx
        in al,dx
        cmp word [cs:ovtab+bx],OV_SR01
        jne .v
        and al,0xDF                     ; bit 5 as the mode or an override left it, not ours
        or al,[cs:ov_scr]
.v:     mov ah,[cs:ovtab+bx+2]
        cmp ah,'='
        jne .w1
        mov al,[cs:ovtab+bx+3]
        jmp .w3
.w1:    cmp ah,'+'
        jne .w2
        or al,[cs:ovtab+bx+3]
        jmp .w3
.w2:    mov ah,[cs:ovtab+bx+3]
        not ah
        and al,ah
.w3:    cmp word [cs:ovtab+bx],OV_SR01
        jne .o
        mov ah,al
        and ah,0x20
        mov [cs:ov_scr],ah              ; the override's bit 5: from the last write on
        or al,0x20
.o:     out dx,al
        jmp .n
.ar:    mov dx,[cs:ov_crt]
        add dx,6                        ; 3DAh or 3BAh: the flip-flop to the index
        in al,dx
        mov dx,0x3C0
        mov al,[cs:ovtab+bx+1]
        or al,0x20
        out dx,al
        mov al,[cs:ovtab+bx+3]
        out dx,al
.n:     add bx,4
        dec cx
        jnz .l
        mov ah,[cs:ov_scr]              ; the screen on again, or as an SR01 override has it
        call scr_on
        mov dx,[cs:ov_crt]              ; the locks and the indexes back
        mov al,0x39
        mov ah,[cs:ov_cr39]
        out dx,ax
        mov al,0x38
        mov ah,[cs:ov_cr38]
        out dx,ax
        mov al,[cs:ov_cri]
        out dx,al
        mov dx,0x3C4
        mov al,8
        mov ah,[cs:ov_sr08]
        out dx,ax
        mov al,[cs:ov_sri]
        out dx,al
        mov dx,0x3CE
        mov al,[cs:ov_gri]
        out dx,al
        popa
        popf
        ret

; ---- data ----
ovcnt   db 0                            ; /O: the number of overrides
ovhooked db 0                           ; /O: ovi10 is on INT 10h
ovdepth db 0                            ; /O: mode sets under way in ovi10 (only the outermost applies)
ovtab   times 8*4 db 0                  ; /O: kind letter, index, '=' '+' or '-', value
ov_crt  dw 0                            ; ovapply: the CRTC index port, 3D4h or 3B4h
ov_cri  db 0                            ; ovapply: the indexes and locks as found
ov_sri  db 0
ov_scr  db 0                            ;   SR01 bit 5
ov_gri  db 0
ov_sr08 db 0
ov_cr38 db 0
ov_cr39 db 0
align 4
ovold10 dd 0                            ; /O: the INT 10h vector ovhook found
