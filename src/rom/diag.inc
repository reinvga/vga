; diag.inc - the diagnostic build only (make vbios-86c764-diag, NASM -DDIAG): a register check
; for a real card, shown on the screen at every INT 10h call in mode 03h. Not part of the clean
; ROM image: s3trio64.asm includes this file only with DIAG defined.
;
; ---------------------------------------------------------------------------
; diag: in mode 03h, at every INT 10h call, compares the registers that decide
; where a CPU access to the text buffer lands with the values mode 03h set
; (diag_tab), and logs the calls. Everything is kept in RAM at 0000:0300h-036Fh (the vectors of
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
        cmp byte [BDA_MODE], 0x03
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
        mov al, [bp+CALLER_AH]
        mov [fs:D_LOG+bx], al
        mov al, [bp+CALLER_AL]
        mov [fs:D_LOG+bx+1], al
        mov al, [bp+CALLER_BL]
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
        mov bl, [bp+CALLER_AH]    ; this call's AH
        mov bh, [fs:D_COUNT]
        mov [fs:D_FROZEN+2], bx
        mov byte [fs:D_FROZEN+4], 1
.next:  add si, 8
        add di, 2
        cmp byte [cs:si], 0xFF
        jne .reg
        mov bl, [bp+CALLER_AH]    ; this call is the next one's previous
        mov bh, [bp+CALLER_BL]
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
