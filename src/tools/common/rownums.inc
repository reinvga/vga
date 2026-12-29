; rownums.inc - the row numbers of a text picture (VBESHOW; stdshow.inc: CGASHOW, EGASHOW, VGASHOW)
;
; rownums: the number of every row, from 00, as two digits inside both ends of the row (columns 1-2 and
; columns - 3, columns - 2), so that a cut off or missing row, or a band below the last one, can be told by
; eye. In normal video (07h); in the first and last row, the white frame, black on light grey (70h).
; In: ES = the text segment, BX = rows (at most 100), CX = columns, SI = bytes a row. Clobbers AX, DX, DI.
rownums:
        xor dl,dl                       ; DL = the row
.row:   movzx ax,dl
        push dx
        mul si
        pop dx
        mov di,ax                       ; its first cell
        mov dh,0x70                     ; DH = the attribute
        or dl,dl
        jz .put
        mov al,dl
        inc al
        cmp al,bl
        je .put
        mov dh,0x07
.put:   mov al,dl
        aam                             ; AH = tens, AL = units
        add ax,'00'
        push ax
        mov al,ah
        call .digit
        pop ax
        inc di
        inc di
        call .digit
        inc dl
        cmp dl,bl
        jb .row
        ret
; the digit AL one column in from DI's, and at the same place of the number at the right end
.digit: mov ah,dh
        mov [es:di+2],ax
        push di
        add di,cx
        add di,cx
        mov [es:di-6],ax
        pop di
        ret
