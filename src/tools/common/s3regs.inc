; s3regs.inc - the S3 registers' locks, reads and a VESA mode set for S3TESTS and MEMSOAK (needs toolbox.inc)

; Unlock the S3 extended registers: SR08 = 06h, CR38 = 48h, CR39 = A5h (T64-REG-1: T32/64 data
; book 11.2, SR8, CR38, CR39). While SR08 holds no key a write to SR09 and above is dropped (REG-5).
unlock: push ax
        push dx
        mov dx,0x3C4
        mov ax,0x0608
        out dx,ax
        mov dx,0x3D4
        mov ax,0x4838
        out dx,ax
        mov ax,0xA539
        out dx,ax
        pop dx
        pop ax
        ret

; Read CRTC register AL into AH (port 3D4h/3D5h).
rdcr:   push dx
        mov dx,0x3D4
        out dx,al
        inc dx
        in al,dx
        mov ah,al
        pop dx
        ret

; Read sequencer register AL into AH (port 3C4h/3C5h).
rdsr:   push dx
        mov dx,0x3C4
        out dx,al
        inc dx
        in al,dx
        mov ah,al
        pop dx
        ret

; setm: 4F02h with BX = the mode, then the S3 registers unlocked. Out: AX = 4F02h's status.
setm:   mov ax,0x4F02
        int 0x10
        push ax
        call unlock
        pop ax
        ret

; The S3 lock registers as the card had them before the run (SR08, CR38, CR39): the tests unlock
; them, and restore_locks writes them back at the end so the card is left locked as it was. Putting
; them back as found is the project contract CONV-8, not a data-book rule; writing the old value
; relocks, as any value without the key does (T64-REG-1).
save_locks:
        RS 0x08
        mov [olock],al
        RC 0x38
        mov [olock+1],al
        RC 0x39
        mov [olock+2],al
        ret

restore_locks:                          ; CR39, CR38, then SR08 (T64-REG-1)
        push ax
        push dx
        call crtcport
        mov al,0x39
        mov ah,[olock+2]
        out dx,ax
        mov al,0x38
        mov ah,[olock+1]
        out dx,ax
        mov dx,0x3C4
        mov al,0x08
        mov ah,[olock]
        out dx,ax
        pop dx
        pop ax
        ret

olock   db 0,0,0                        ; SR08, CR38, CR39 at start (save_locks)
