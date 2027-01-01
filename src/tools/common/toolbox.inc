; toolbox.inc - the test framework of VALIDATE.COM, S3TESTS.COM and MEMSOAK.COM (macros: testkit.mac)
;
; Everything these tools need identically: tk_main (options, start notice, the environment check
; envchk/envrep, /V, summary, exit code),
; the output buffer (obuf, written to stdout by the tool's main or flushed per test when stdout is a
; file), the print helpers, the PIT helpers, the PASS/FAIL/WARN/INFO/SKIP result machinery with the
; per-category counts, the BIOS tick run time, the register reads and snapshots of the standard VGA
; registers (readreg reads whatever index it is given; the S3 unlock is in s3regs.inc), the refresh
; measurement and the VBE helpers both use. No chip is named here: VALIDATE is chip-free (#253).
;
; Output: putc appends AL to the buffer at [bp_] (obuf is its start) and tracks the column in
; [col]; puts prints a '$' string at DX; putz a 0-terminated string at SI. result AL=1 PASS, 0 FAIL;
; ccount AL = 0 pass, 1 fail, 2 info, counted by category into catcnt (the category is the 5-column
; field at the start of the current line, [lst]), an info in the total ninfo too (result counts
; npass and nfail); skip prints a SKIP line (DX text, SI reason).
; flush writes the buffer to stdout and commits it when [tofile], or on the console moves it to the
; hold segment [hseg] for hout to write at the end, then restarts the buffer.

NCAT    equ 7                           ; ROM MDA CGA EGA VGA VBE S3
catnames db 'ROM  MDA  CGA  EGA  VGA  VBE  S3   '

; Print PASS (AL=1) or FAIL (AL=0) and count it.
result: push ax
        push ax
        xor al,1                        ; ccount: 0 pass, 1 fail
        call ccount
        pop ax
        or al,al
        jz .f
        inc word [npass]
        mov dx,s_pass
        jmp .p
.f:     inc word [nfail]
        mov dx,s_fail
.p:     call puts
        cmp byte [vflag],1              ; /V: copy the result line, register dump, flush
        jne .nv
        call vres
        call vregs
        call vflush
.nv:    pop ax
        ret

; Print the test name at DX, the fail bits in [tmp] and PASS (bits 0) or FAIL.
bits_result:
        call puts
        mov al,[tmp]
        call phex2
        cmp byte [tmp],0
        sete al
        call result
        ret

; Count AL (0 pass, 1 fail, 2 info) in the category of the current line ([lst]): the 5-column field
; at its start, one of catnames. catcnt: 4 words per category (PASS, FAIL, WARN, INFO).
ccount: pusha
        push es
        push ds
        pop es
        movzx bx,al
        cmp al,2
        jne .b
        mov bx,3                         ; info is the 4th word
        inc word [ninfo]                 ; and in the summary's total, as tend does (#334)
.b:     shl bx,1
        xor cx,cx
.c:     mov si,cx
        imul si,si,5
        add si,catnames
        mov di,[lst]
        push cx
        mov cx,3
        repe cmpsb
        pop cx
        je .f
        inc cx
        cmp cx,NCAT
        jb .c
        jmp .x                          ; no category (cannot happen)
.f:     imul si,cx,8
        add si,bx
        inc word [catcnt+si]
.x:     mov ax,[bp_]                    ; the next line starts after this one
        add ax,8                        ; (the result text and CR LF follow)
        mov [lst],ax
        pop es
        popa
        ret

; Summary by category, one line each with its counts ("VGA  PASS 12  FAIL 0  WARN 0  INFO 1")
catsum: xor cx,cx
.l:     mov bx,cx
        imul bx,bx,8
        mov ax,[catcnt+bx]
        or ax,[catcnt+bx+2]
        or ax,[catcnt+bx+4]
        or ax,[catcnt+bx+6]
        jz .n
        push cx
        mov si,cx
        imul si,si,5
        add si,catnames
        push es
        push ds
        pop es
        mov di,[bp_]
        mov cx,5
        rep movsb
        pop es
        mov [bp_],di
        mov dx,s_cp
        call puts
        movzx eax,word [catcnt+bx]
        call pdec
        mov dx,s_cf
        call puts
        movzx eax,word [catcnt+bx+2]
        call pdec
        mov dx,s_cw
        call puts
        movzx eax,word [catcnt+bx+4]
        call pdec
        mov dx,s_ci
        call puts
        movzx eax,word [catcnt+bx+6]
        call pdec
        mov dx,s_sum3
        call puts
        pop cx
.n:     inc cx
        cmp cx,NCAT
        jb .l
        ret

; A test or step this card does not get: "<text>  SKIP: <reason>" (DX text, SI reason). Not a result,
; not in the counts by category; counts [nskip].
skip:   call puts
        mov dx,s_skip
        call puts
        mov dx,si
        call puts
        mov dx,s_sum3
        call puts
        call vres                       ; /V: the line into the debug log too, as result does
        mov ax,[bp_]                    ; the next line starts here (ccount and /V find it by [lst]/[vls])
        mov [lst],ax
        mov [vls],ax
        inc word [nskip]
        ret

; /V: a result line's text can reach stdout before its verdict (a flush in the middle of a test),
; but its D:RES record is written after the test. vkeep saves the text from [vls] to [bp_] at the top
; of the debug buffer segment (VPEND in vdebug.inc, up to 1 KB, more is dropped), and vres writes the
; saved text and the rest of the line(s) as D:RES records, so each record holds the whole line.
; Both keep all registers and do nothing without /V.
vkeep:  cmp byte [vflag],1
        jne .r
        pusha
        push es
        mov si,[vls]
        mov cx,[bp_]
        sub cx,si
        jbe .x
        mov di,[vpn]
        mov ax,0x10000-VPEND
        sub ax,di
        cmp cx,ax
        jbe .c
        mov cx,ax
.c:     add [vpn],cx
        add di,VPEND
        mov es,[vseg]
        rep movsb
.x:     pop es
        popa
.r:     ret

vres:   cmp byte [vflag],1
        jne .r
        call vkeep
        pusha
        push ds
        mov cx,[vpn]
        mov si,VPEND
        mov ds,[vseg]
        call vcopy
        pop ds
        mov word [vpn],0
        mov ax,[bp_]
        mov [vls],ax
        popa
.r:     ret

; Write the buffer to stdout and commit it (INT 21h AH=68h) when stdout is a file ([tofile]), then
; restart the buffer, so a freeze loses nothing. On the console the text is moved to the hold
; segment ([hseg], set by the tool; hout writes it at the end, after the screen is restored): obuf,
; at the end of the program's segment, then never holds more than a test's lines. Before 25 November
; 2026 it held the whole run there, and a long run reached the stack (issue #106).
flush:  cmp byte [tofile],1
        je .f
        cmp word [hseg],0               ; console, no hold segment yet: keep it in obuf
        je .r
.f:     call vkeep                      ; /V: the start of the result line, for its D:RES record
        pusha
        mov cx,[bp_]
        sub cx,obuf
        jz .x
        cmp byte [tofile],1
        jne .h
        mov dx,obuf
        mov bx,1
        mov ah,0x40
        int 0x21
        mov bx,1
        mov ah,0x68                     ; commit file (DOS 3.3+)
        int 0x21
        jmp .x
.h:     push es                         ; console: append to the hold segment, up to 64 KB
        mov es,[hseg]
        mov di,[hlen]
        mov ax,0xFFFF
        sub ax,di
        cmp cx,ax
        jbe .hc
        mov cx,ax                       ; full: the rest is dropped
.hc:    mov si,obuf
        rep movsb
        mov [hlen],di
        pop es
.x:     mov word [bp_],obuf
        mov ax,obuf
        mov [lst],ax
        mov [vls],ax
        popa
.r:     ret

; Write the text held on the console (flush) to stdout and empty the hold segment.
hout:   pusha
        mov cx,[hlen]
        jcxz .r
        push ds
        mov ds,[hseg]
        xor dx,dx
        mov bx,1
        mov ah,0x40
        int 0x21
        pop ds
        mov word [hlen],0
.r:     popa
        ret

rdcnt:  xor al,al                       ; latch channel 0 -> AX
        out 0x43,al
        in al,0x40
        mov ah,al
        in al,0x40
        xchg al,ah
        ret
pupd:   push ax                         ; add the PIT counts since the last call to [pel] and [pwt]
        push bx
        call rdcnt
        mov bx,[pprev]
        mov [pprev],ax
        sub bx,ax
        movzx ebx,bx
        add [pel],ebx
        add [pwt],ebx
        pop bx
        pop ax
        ret

; Run time from the BIOS tick (0040:006C, 18.2 per second; a tick that falls inside a long CLI is lost).
; tickrd: EAX = the tick count. runtime: prints the time since [runt0] as "x.y s" (midnight handled).
tickrd: push es
        xor ax,ax
        mov es,ax
        pushf
        cli
        mov eax,[es:0x46C]
        popf
        pop es
        ret
runtime:
        push edx
        push ecx
        call tickrd
        sub eax,[runt0]
        jae .p
        add eax,0x1800B0                ; past midnight: ticks per day
.p:     mov ecx,655360                  ; tenths of a second: ticks * 10 * 65536 / 1193182
        mul ecx
        mov ecx,1193182
        div ecx
        call pdec10
        pop ecx
        pop edx
        ret

; Output helpers: everything goes to the buffer obuf ([bp_] is the write pointer).
putc:   push di                         ; AL -> buffer
        mov di,[bp_]
        mov [di],al
        inc word [bp_]
        cmp al,10
        jne .c
        mov byte [col],0
        mov [lst],di                    ; a newline: the next line starts here (ccount finds the
        inc word [lst]                  ; category column through [lst])
        jmp .x
.c:     cmp al,32
        jb .x
        inc byte [col]
.x:     pop di
        ret
puts:   push si                         ; DX -> '$' string
        push ax
        mov si,dx
.l:     lodsb
        cmp al,'$'
        je .e
        call putc
        jmp .l
.e:     pop ax
        pop si
        ret
putf:   push si                         ; ES:SI -> 0-terminated string, CX chars at most; DS stays
        push ax                         ; the tool's segment (putc is DS-relative)
.l:     jcxz .e
        mov al,es:[si]
        inc si
        or al,al
        jz .e
        call putc
        loop .l
.e:     pop ax
        pop si
        ret
sp1:    push ax
        mov al,' '
        call putc
        pop ax
        ret
phex4:  push ax
        mov al,ah
        call phex2
        pop ax
phex2:  push ax
        shr al,4
        call nib
        pop ax
        push ax
        and al,0x0F
        call nib
        pop ax
        ret
nib:    push ax
        add al,'0'
        cmp al,'9'
        jbe .o
        add al,7
.o:     call putc
        pop ax
        ret
pdec:   push eax                        ; EAX unsigned, kept (the VALIDATE code relies on it)
        push ebx
        push ecx
        push edx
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
        pop edx
        pop ecx
        pop ebx
        pop eax
        ret

pdec10: push eax                        ; EAX = value*10 -> "x.y", kept
        push edx
        push ebx
        xor edx,edx
        mov ebx,10
        div ebx
        push dx
        call pdec
        mov al,'.'
        call putc
        pop ax
        add al,'0'
        call putc
        pop ebx
        pop edx
        pop eax
        ret

; tk_main: the start and end of a test tool (VALIDATE, S3TESTS, MEMSOAK), jumped to from its first line.
; The options /S /Q /V /G /H (and /?), the memory check, the start notice and the /V log; then the
; tool's own tool_run (its header, gskips and its tests), PIT mode 3 and mode 03h, tool_done, the
; summary and the exit code. Any other option letter goes to the tool's tool_opt (AL the letter in
; upper case, SI after it; CF = a bad argument, else SI on the next byte to scan; a letter it does
; not know it ignores with CF clear, as tk_main always did). The tool defines tool_run, tool_done,
; tool_opt, gskips, grptab, s_help,
; s_badarg, s_start, s_start_len and s_vname (the .DBG name, ASCIIZ).
tk_main:
        cld
        call tickrd
        mov [runt0],eax
        mov word [bp_],obuf
        mov word [lst],obuf
        mov word [vls],obuf
        mov si,0x81                     ; options
.op:    lodsb
        cmp al,13
        je .opd
        cmp al,'/'
        jne .op
        lodsb
        cmp al,'?'
        je .hlp
        and al,0xDF
        cmp al,'H'
        je .hlp
        cmp al,'S'
        jne .o2
        mov byte [silent],1
.o2:    cmp al,'Q'
        jne .o3
        mov byte [quick],1
.o3:    cmp al,'V'
        jne .o4
        mov byte [vreq],1
        jmp .op
.o4:    cmp al,'G'
        je .g1
        call tool_opt                   ; the tool's own options (S3TESTS /O)
        jc .nbad
        jmp .op
.g1:    lodsb                           ; the tags, after any spaces or a colon
        cmp al,' '
        je .g1
        cmp al,':'
        je .g1
        dec si
.g2:    call grpname                    ; AX = the group's bit, 0 = no such tag
        or ax,ax
        jz .nbad
        or [gsel],ax
        lodsb                           ; a comma: another tag follows
        cmp al,','
        je .g2
        dec si
        jmp .op
.nbad:  mov dx,s_badarg
        mov ah,9
        int 0x21
        mov ax,0x4C01
        int 0x21
.hlp:   mov dx,s_help                   ; /H, /?: the parameters and the monitor note
        mov ah,9
        int 0x21
        mov ax,0x4C00
        int 0x21
.opd:   mov ax,[gsel]                   ; /G: only the groups named, else all
        or ax,ax
        jz .ga
        mov [groups],ax
.ga:    mov ax,0x4400                   ; stdout a file? then write + commit after every test step
        mov bx,1
        int 0x21
        jc .nf
        test dl,0x80
        jnz .nf
        mov byte [tofile],1
.nf:    mov ax,cs                        ; screen save segment cs+2000h; with /V also the 64 KB
        add ax,0x2000                   ; debug buffer at cs+3000h (cs+4000h when there is room)
        mov [scrseg],ax
        add ax,0x1000
        cmp ax,[2]
        jbe .mok
        mov dx,s_nomem
        mov ah,9
        int 0x21
        mov ax,0x4C02
        int 0x21
.mok:   mov ax,cs                       ; console: flush holds the output at cs+1000h (toolbox.inc)
        add ax,0x1000
        mov [hseg],ax
        cmp byte [silent],1             ; /S: no notice, no key
        je .go
        mov dx,s_start                  ; notice and monitor warning on stderr (not redirected by >)
        mov cx,s_start_len
        mov bx,2
        mov ah,0x40
        int 0x21
        xor ah,ah                       ; wait for a key, Esc cancels
        int 0x16
        cmp al,27
        jne .go
        mov ax,0x4C00
        int 0x21
.go:    call envchk                     ; INT 10h as found, before /V hooks it (envrep reports)
        cmp byte [vreq],1               ; /V: debug log in the tool's .DBG (s_vname)
        jne .gs
        mov ax,cs
        add ax,0x4000
        cmp ax,[2]
        ja .gm
        sub ax,0x1000
        mov dx,s_vname
        call vinit
        jmp .gs
.gm:    mov dx,s_vnomem
        mov ah,9
        int 0x21
.gs:    call save_screen
        call tool_run                   ; the tool: header, group SKIP lines, the tests
        cmp byte [vflag],1              ; /V keeps PIT mode 2 for its call timing (vdone restores)
        je .pv
        pushf
        cli
        mov al,0x36                     ; PIT ch0 back to mode 3
        out 0x43,al
        xor al,al
        out 0x40,al
        out 0x40,al
        popf
.pv:    mov ax,0x0003
        int 0x10
        call tool_done                  ; the tool's own end (S3TESTS: the S3 locks back)
        cmp byte [enverr],1             ; the environment check failed: no test ran, no summary
        je .ne
        PS 13,10,'Passed: '
        movzx eax,word [npass]
        call pdec
        PS '  Failed: '
        movzx eax,word [nfail]
        call pdec
        PS '  Warnings: '
        movzx eax,word [nwarn]
        call pdec
        PS '  Info: '
        movzx eax,word [ninfo]
        call pdec
        PS '  Skipped: '                ; tests and steps not run on this card (SKIP lines)
        movzx eax,word [nskip]
        call pdec
        PS 13,10
        call catsum
        PS 'Time spent: '         ; run time (own line, so logs compare without it)
        call runtime
        PS ' s',13,10
.ne:    call restore_screen             ; before the console write, so the summary lands below the old screen
        call hout                       ; console: the lines held by flush are printed now, in text mode
        mov byte [tofile],1
        call flush                      ; writes the rest, commits the log when stdout is a file
        call vdone
        mov ah,0x0D                     ; SMARTDRV: the log and the .DBG file
        int 0x21
        mov ax,0x4C02                   ; 2: the environment check failed
        cmp byte [enverr],1
        je .x
        mov al,0
        cmp word [nfail],0
        je .x
        mov al,1
.x:     int 0x21


;; ======================================================================
;; The test framework of VALIDATE and S3TESTS (moved from validate.asm, issue #253)

; resultw: the result of a phase-1 line that can warn: AL = 1 PASS, 0 FAIL, 2 WARN (AH = the warn
; bits). PASS/FAIL go through result (a FAIL line keeps ending in "FAIL"); a WARN is counted in
; [tcat]'s category and printed like tend's WARN, with the same /V line copy as result.
resultw: cmp al,2
        jne result
        push ax
        push bx
        movzx bx,byte [tcat]
        shl bx,3                        ; catcnt: 4 words per category (PASS, FAIL, WARN, INFO)
        inc word [catcnt+bx+4]
        inc word [nwarn]
        pop bx
        pop ax
        push ax
        PS '  WARN '
        mov al,ah
        call phex2
        PS 13,10
        cmp byte [vflag],1              ; /V: copy the result line, register dump, flush
        jne .nv
        call vres
        call vregs
        call vflush
.nv:    pop ax
        ret


phex8:  push eax                        ; print EAX as 8 hex digits
        shr eax,16
        call phex4
        pop eax
        push eax
        call phex4
        pop eax
        ret


psd:    push si                         ; print the '$' string at DX to the log
        push ax
        mov si,dx
.l:     lodsb
        cmp al,'$'
        je .e
        call putc
        jmp .l
.e:     pop ax
        pop si
        ret

pkhz:   push eax                        ; print EAX kHz as MHz with 2 decimals
        push edx
        push ebx
        xor edx,edx
        mov ebx,1000
        div ebx
        push edx
        call pdec
        mov al,'.'
        call putc
        pop eax
        xor edx,edx
        mov ebx,10
        div ebx
        cmp eax,10
        jae .t
        push eax
        mov al,'0'
        call putc
        pop eax
.t:     call pdec
        PS 'MHz'
        pop ebx
        pop edx
        pop eax
        ret



; pit2: PIT channel 0 to mode 2 (rate generator, counts down by 1, count 0 = 65536), for the timing.
pit2:   pushf
        cli
        mov al,0x34
        out 0x43,al
        xor al,al
        out 0x40,al
        out 0x40,al
        popf
        ret

; pit3: PIT channel 0 back to mode 3, except with /V, which keeps mode 2 for its call timing
; (vdone restores it).
pit3:   cmp byte [vflag],1
        je .r
        pushf
        cli
        mov al,0x36
        out 0x43,al
        xor al,al
        out 0x40,al
        out 0x40,al
        popf
.r:     ret


; ======================================================================
; known starting point and clean exit
SCRSAVE equ 0x8000                      ; DOS screen copy at scrseg:8000 (state buffers use 0-7FFF)

; Remember the DOS screen (mode, cursor, font height, text pages) so it can be put back at the end.

save_screen:
        mov ah,0x0F
        int 0x10
        and al,0x7F
        mov [omode],al
        mov [opage],bh
        mov ah,3
        int 0x10
        mov [ocur],dx
        mov [oshape],cx
        push ds
        push es
        xor ax,ax
        mov ds,ax
        mov al,[0x484]
        mov ah,[0x485]
        mov si,[0x44E]
        pop es
        pop ds
        mov [orows],ax
        mov [ostart],si
        cmp byte [omode],3
        ja .x
        push ds
        push es
        mov es,[scrseg]
        mov di,SCRSAVE
        mov ax,0xB800
        mov ds,ax
        xor si,si
        mov cx,0x4000                   ; all 32 KB of text pages
        rep movsw
        pop es
        pop ds
.x:     ret

restore_screen:
        cmp byte [omode],3
        jbe .t
        mov ax,3
        int 0x10
        ret
.t:     movzx ax,byte [omode]
        int 0x10
        mov ah,[orows+1]                ; font height the prompt had
        cmp ah,8
        jne .f14
        mov ax,0x1112
        xor bl,bl
        int 0x10
        jmp .c
.f14:   cmp ah,14
        jne .c
        mov ax,0x1111
        xor bl,bl
        int 0x10
.c:     push ds
        push es
        mov ax,0xB800
        mov es,ax
        xor di,di
        mov ds,[cs:scrseg]
        mov si,SCRSAVE
        mov cx,0x4000
        rep movsw
        pop es
        pop ds
        mov al,[opage]
        mov ah,5
        int 0x10
        mov ah,1
        mov cx,[oshape]
        int 0x10
        mov ah,2
        mov bh,[opage]
        mov dx,[ocur]
        int 0x10
        ret


zero_vram:                              ; all banks to 0 through the 64K window, CF if 4F02 failed
        mov ax,0x4F02
        mov bx,0x0101
        int 0x10
        cmp ax,0x004F
        jne .f
        xor si,si
.b:     call setbank
        push es
        mov ax,0xA000
        mov es,ax
        xor di,di
        xor eax,eax
        mov cx,0x4000
        rep stosd
        pop es
        inc si
        cmp si,[banks]
        jb .b
        clc
        ret
.f:     stc
        ret


; grpname: the /G tag at DS:SI -> AX = its group bit (G_*), 0 = no such tag; SI past the tag when
; found. Letters are compared without case; a tag ends at any character that is no letter or digit
; (a comma, a space, the CR of the command line). Keeps BX, CX, DX, DI.
grpname:
        push bx
        push cx
        push di
        mov bx,grptab
.t:     mov ax,[bx]                     ; the group's bit, 0 = the end of the table
        or ax,ax
        jz .r
        mov di,[bx+2]
        push si
.c:     mov cl,[di]
        inc di
        lodsb
        or al,0x20                      ; lower case; a comma, space or CR stays no letter
        or cl,cl
        jz .e
        cmp al,cl
        je .c
.n:     pop si                          ; not this tag: the next one
        add bx,4
        jmp .t
.e:     dec si                          ; the table tag ended: so must the one given
        cmp al,'0'
        jb .ok
        cmp al,'9'
        jbe .n
        cmp al,'a'
        jb .ok
        cmp al,'z'
        jbe .n
.ok:    add sp,2                        ; drop the saved SI: SI stays past the tag
        mov ax,[bx]
.r:     pop di
        pop cx
        pop bx
        ret


; Measured vs predicted refresh within 2 % (at least 1 Hz). A factor 2 either way is WARN 01.

cmphz:  ; [hz] measured vs [phz] predicted: CF=1 fail, factor 2 -> warn
        movzx eax,word [phz]
        or eax,eax
        jz .ok
        movzx ebx,word [hz]
        call near_
        jnc .ok
        shl eax,1
        call near_
        jnc .w
        shr eax,2
        call near_
        jnc .w
        stc
        ret
.w:     WARNB 1
.ok:    clc
        ret

near_:  ; |ebx-eax| <= max(eax/50,10) -> CF=0
        push eax
        push ecx
        mov ecx,eax
        sub ecx,ebx
        jns .a
        neg ecx
.a:     push ecx
        xor edx,edx
        mov ecx,50
        div ecx
        pop ecx
        cmp eax,10
        jae .b
        mov eax,10
.b:     cmp ecx,eax
        pop ecx
        pop eax
        ja .f
        clc
        ret
.f:     stc
        ret


getinfo:                                ; [vm] -> mibuf, CF on error
        mov di,mibuf
        mov cx,128
        xor ax,ax
        rep stosw
        mov ax,0x4F01
        mov cx,[vm]
        and cx,0x3FFF
        mov di,mibuf
        int 0x10
        cmp ax,0x004F
        je .o
        stc
        ret
.o:     mov dword [vtag],'4F01'         ; /V: the mode info block
        mov si,mibuf
        mov cx,256
        call vblk
        clc
        ret

presmode:                               ; print WxHxBPP
        call sp1
        movzx eax,word [mibuf+0x12]
        call pdec
        mov al,'x'
        call putc
        movzx eax,word [mibuf+0x14]
        call pdec
        mov al,'x'
        call putc
        movzx eax,byte [mibuf+0x19]
        call pdec
        ret


; tbvesa: start the test line of a VESA mode with the mode number in its name, so the D:TEST record
; names the mode too. AX = the mode as printed, DL = 0 for 'VESA mmmm', ' ' for 'VESA mmmm linear'.

tbvesa: push si
        push cx
        mov si,s_tbv+5
        mov cx,4
.d:     rol ax,4
        push ax
        and al,0x0F
        add al,'0'
        cmp al,'9'
        jbe .s
        add al,7
.s:     mov [si],al
        inc si
        pop ax
        loop .d
        mov [si],dl
        mov si,s_tbv
        call tbegins
        pop cx
        pop si
        ret


lastoff:                                ; EBX = offset of last dword of visible area
        movzx eax,word [mibuf+0x10]
        movzx edx,word [mibuf+0x14]
        imul eax,edx
        sub eax,4
        mov ebx,eax
        ret


bankrw: ; EBX = linear offset: write/read 4 bytes through window A -> CF on error
        mov esi,ebx
        shr esi,16
        call setbank
        mov di,bx
        push es
        mov ax,0xA000
        mov es,ax
        mov eax,0xC33C5AA5
        xor eax,ebx
        mov [es:di],eax
        mov edx,[es:di]
        pop es
        cmp eax,edx
        jne .b
        clc
        ret
.b:     pushad                          ; /V: offset, written, read
        mov ecx,edx
        xchg eax,ebx
        call vmem
        popad
        stc
        ret


; 4F04 DL (1 save, 2 restore) with mask CX into [scrseg]:0. ZF=1 when it returned 004Fh.

st4f04: push es
        mov es,[scrseg]
        xor bx,bx
        mov ax,0x4F04
        int 0x10
        pop es
        cmp ax,0x004F
        ret


; ======================================================================
; register access

; Read a register: AL type (0 MISC, 1 FEAT, 2 SR, 3 CR, 4 AR, 5 GR), AH index -> AL.
; AR00-0F are read with the palette address source bit clear (the screen blanks for a moment),
; otherwise the ATC returns the index.

crtcport:                               ; -> DX = CRTC port of the current mode: 3B4h when MISC bit 0 = 0
        push ax                         ; (mono modes 07h/0Fh), 3D4h otherwise
        mov dx,0x3CC
        in al,dx
        test al,1
        mov dx,0x3D4
        jnz .c
        mov dx,0x3B4
.c:     pop ax
        ret

stat1port:                              ; -> DX = input status 1 port of the current mode (3BAh/3DAh)
        push ax
        mov dx,0x3CC
        in al,dx
        test al,1
        mov dx,0x3DA
        jnz .s
        mov dx,0x3BA
.s:     pop ax
        ret

readreg:                                ; AL type AH index -> AL
        push dx
        push bx
        mov bl,al
        cmp bl,0
        jne .1
        mov dx,0x3CC
        in al,dx
        jmp .x
.1:     cmp bl,1
        jne .2
        mov dx,0x3CA
        in al,dx
        jmp .x
.2:     cmp bl,2
        jne .3
        mov dx,0x3C4
        jmp .ix
.3:     cmp bl,3
        jne .4
        call crtcport                   ; 3B4h in the mono modes, 3D4h in colour (MISC bit 0)
        jmp .ix
.4:     cmp bl,4
        jne .5
        call stat1port
        in al,dx
        mov dx,0x3C0
        mov al,ah
        cmp al,0x10
        jb .4p                          ; AR00-0F only readable with PAS=0 (screen blanks briefly)
        or al,0x20
.4p:    out dx,al
        inc dx
        in al,dx
        mov bl,al
        call stat1port
        in al,dx
        mov dx,0x3C0
        mov al,0x20
        out dx,al
        mov al,bl
        jmp .x
.5:     mov dx,0x3CE
.ix:    mov al,ah
        out dx,al
        inc dx
        in al,dx
.x:     pop bx
        pop dx
        ret

; Register snapshot and comparison helpers (lists of type, index pairs).

snap:   ; SI list (type,idx), CX n, DI dest
.l:     mov ax,[si]
        call readreg
        mov [di],al
        add si,2
        inc di
        loop .l
        ret

; cmpsnapm: cmpsnap for the places a mask marks. In: SI list, BX actual, DI expected, CX n, DX fail
; bit, BP the mask (one byte per place, 0 = not compared). Changes AX, BX, CX, SI, DI, BP.
cmpsnapm:
.l:     cmp byte [ds:bp],0
        je .n
        mov al,[bx]
        cmp al,[di]
        je .n
        push bx
        mov bl,al
        mov bh,[di]
        mov ax,[si]
        call mm_add
        pop bx
        or [fails],dx
.n:     add si,2
        inc bx
        inc di
        inc bp
        loop .l
        ret

cmpsnap:                                ; SI list, BX actual, DI expected, CX n, DX fail bit
.l:     mov al,[bx]
        cmp al,[di]
        je .n
        push bx
        mov bl,al
        mov bh,[di]
        mov ax,[si]
        call mm_add
        pop bx
        or [fails],dx
.n:     add si,2
        inc bx
        inc di
        loop .l
        ret

extchk: ; SI list (type,idx,mask,exp) FF-terminated, DX fail bit.
.l:     mov al,[si]
        cmp al,0xFF
        je .d
        mov ah,[si+1]
        call readreg
        and al,[si+2]
        cmp al,[si+3]
        je .n
        mov bl,al
        mov bh,[si+3]
        mov ax,[si]
        call mm_add
        or [fails],dx
.n:     add si,4
        jmp .l
.d:     ret


vbeq:   cmp word [vbever],0
        jne .k
        pusha
        mov di,vbe2buf
        mov dword [di],'VBE2'
        mov ax,0x4F00
        int 0x10
        mov dx,[vbe2buf+4]
        cmp ax,0x004F
        je .s
        mov dx,0x0100                   ; no VBE: treat as 1.x
.s:     mov [vbever],dx
        popa
.k:     cmp word [vbever],0x0200        ; CF = below 2.0
        ret

; A VBE 2.0 function on a VBE 1.x BIOS: prints 'not in VBE 1.x', makes the result INFO and returns
; CF=1; CF=0 from VBE 2.0 on. Keeps every register except flags.

vbe1x:  call vbeq
        jnc .r
        PS 'not in VBE 1.x'
        mov byte [infoflag],1
        stc
        ret
.r:     clc
        ret


setbank:                                ; SI = bank
        push ax
        push bx
        push dx
        mov ax,0x4F05
        xor bx,bx
        mov dx,si
        int 0x10
        pop dx
        pop bx
        pop ax
        ret


; refresh: 30 frames timed by summing PIT channel 0 counter differences (no BIOS tick needed)
; -> AX = Hz*10, 0 = no retrace seen

measure:
        push bx
        push cx
        push dx
        pushf
        cli
        mov al,0x34                     ; ch0 mode 2, full period (same 18.2 Hz tick)
        out 0x43,al
        xor al,al
        out 0x40,al
        out 0x40,al
        popf
        call rdcnt
        mov [pprev],ax
        mov dword [pel],0
        call waitvr
        jc .z
        mov eax,[pel]
        mov [t0],eax
        push di
        mov di,vfr                      ; PIT count at every retrace start, for /V
        mov [di],eax
        mov cx,30
.l:     call waitvr
        jc .zd
        add di,4
        mov eax,[pel]
        mov [di],eax
        loop .l
        pop di
        mov word [vfrn],31
        call vframes
        call vmedian                    ; median frame period: robust against one long interrupt
        or eax,eax
        jz .z
        mov ecx,eax
        mov eax,11931820                ; Hz*10 = 1193182 * 10 / counts per frame
        xor edx,edx
        div ecx
        jmp .x
.zd:    pop di
.z:     VS 'D:FRM timeout',13,10
        xor ax,ax
.x:     pop dx
        pop cx
        pop bx
        ret

waitvr: ; wait for the start of vertical retrace, CF on timeout (~0.25 s)
        mov dword [pwt],0
        call stat1port                  ; 3BAh in the mono modes, 3DAh in colour
.a:     call pupd
        cmp dword [pwt],300000
        ja .t
        in al,dx
        test al,8
        jnz .a
.b:     call pupd
        cmp dword [pwt],300000
        ja .t
        in al,dx
        test al,8
        jz .b
        clc
        ret
.t:     stc
        ret


; ======================================================================
; test line framework

; Test line framework: tbegin prints the name and flushes the log, so a freeze leaves the name of
; the test that hung as the last line; tend prints PASS/FAIL/WARN/INFO with the bit mask and details.
; /V: the line's D:RES record starts at the category column (tvstart); what a flush writes to stdout
; before the verdict is kept for it (vkeep, toolbox.inc).

tbegin: push bp                         ; the name follows the call, zero-terminated
        mov bp,sp
        push si
        mov si,[bp+2]
        call tbegins
        mov [bp+2],si
        pop si
        pop bp
        ret

tbegins:                                ; the name at DS:SI (built at run time); SI -> past its zero
        call tvstart
        push ax
        VS 'D:TEST '                    ; /V: test name and a flushed debug log
        call vstrz
        call vnl
        call pcat
.l:     lodsb
        or al,al
        jz .e
        call putc
        jmp .l
.e:     pop ax
        call flush                      ; the test that started last is on disk
        call vflush
        ret

tbeginx:
        call tvstart
        call pcat
        VS 'D:TEST (mode X)',13,10
        call vflush
        ret

tvstart:                                ; a test starts: no bits, its line (and D:RES) start here
        mov word [fails],0
        mov word [warns],0
        mov byte [mm_n],0
        mov byte [infoflag],0
        push ax
        mov ax,[bp_]
        mov [vls],ax
        mov word [vpn],0
        pop ax
        ret

; write the buffered text to stdout and commit it, so a freeze loses nothing

; Write the log buffer to stdout and commit it (INT 21h AH=68h) when stdout is a file.

pcat:   push ax
        push si
        movzx si,byte [tcat]
        imul si,si,5
        add si,catnames
        mov ah,5
.c:     lodsb
        call putc
        dec ah
        jnz .c
        pop si
        pop ax
        ret

; AL = VGA BIOS mode -> [tcat]: 07h/0Fh MDA, 00h-06h CGA, 0Dh-10h EGA, others VGA

modecat:
        push ax
        and al,0x7F
        mov ah,C_MDA
        cmp al,0x07
        je .s
        cmp al,0x0F
        je .s
        mov ah,C_CGA
        cmp al,0x06
        jbe .s
        mov ah,C_EGA
        cmp al,0x0D
        jb .v
        cmp al,0x10
        jbe .s
.v:     mov ah,C_VGA
.s:     mov [tcat],ah
        pop ax
        ret

tdots:  push ax
.l:     cmp byte [col],43
        jae .r
        mov al,' '
        call putc
        jmp .l
.r:     pop ax
        ret

tend:   push ax
        push bx
        movzx bx,byte [tcat]
        shl bx,3                        ; catcnt: 4 words per category (PASS, FAIL, WARN, INFO)
        add bx,catcnt
        cmp word [fails],0
        jne .f
        cmp byte [infoflag],0
        jne .i
        cmp word [warns],0
        jne .w
        inc word [bx]
        inc word [npass]
        PS '  PASS',13,10
        jmp .x
.f:     inc word [bx+2]
        inc word [nfail]
        PS '  FAIL '
        mov ax,[fails]
        call phex4
        PS 13,10
        jmp .x
.w:     inc word [bx+4]
        inc word [nwarn]
        PS '  WARN '
        mov al,[warns]
        call phex2
        PS 13,10
        jmp .x
.i:     inc word [bx+6]
        inc word [ninfo]
        PS '  INFO',13,10
.x:     pop bx
        call mm_flush
        cmp byte [vflag],1              ; /V: copy the result line(s), then a register dump
        jne .nv
        call vres
        call vregs
.nv:    call flush
        pop ax
        ret

mm_add: push si
        movzx si,byte [mm_n]
        inc byte [mm_n]
        cmp si,24
        jae .x
        shl si,2
        mov [mmbuf+si],ax
        mov [mmbuf+si+2],bx
.x:     pop si
        ret

mm_flush:
        movzx cx,byte [mm_n]
        jcxz .r
        xor si,si
        xor dl,dl
.l:     cmp si,24*4
        jae .more
        or dl,dl
        jnz .s
        PS '      '
.s:     mov ax,[mmbuf+si]
        call pname
        mov al,'='
        call putc
        mov al,[mmbuf+si+2]
        call phex2
        mov al,'('
        call putc
        mov al,[mmbuf+si+3]
        call phex2
        PS ') '
        inc dl
        cmp dl,6
        jb .n
        PS 13,10
        xor dl,dl
.n:     add si,4
        loop .l
        jmp .e
.more:  PS '+more'
        mov dl,1
.e:     or dl,dl
        jz .r
        PS 13,10
.r:     ret

pname:  ; AL type, AH idx
        push ax
        cmp al,0
        jne .1
        PS 'MISC'
        jmp .x
.1:     cmp al,1
        jne .2
        PS 'FEAT'
        jmp .x
.2:     cmp al,6
        jne .3
        PS 'DS+'
        jmp .h
.3:     cmp al,7
        jne .4
        PS 'AH0F'
        jmp .x
.4:     movzx bx,al
        shl bx,1
        mov dx,[pfx+bx]
        call puts
.h:     pop ax
        push ax
        mov al,ah
        call phex2
.x:     pop ax
        ret
pfx     dw 0,0,p_sr,p_cr,p_ar,p_gr
p_sr    db 'SR$'
p_cr    db 'CR$'
p_ar    db 'AR$'
p_gr    db 'GR$'

; ---- output

tskip:  push bp
        mov bp,sp
        push si
        push ax
        mov si,[bp+2]
        VS 'D:SKIP '
        call vstrz
        call vnl
        call pcat
.l:     lodsb
        or al,al
        jz .r
        call putc
        jmp .l
.r:     call tdots
        PS '  SKIP: '
.m:     lodsb
        or al,al
        jz .e
        call putc
        jmp .m
.e:     PS 13,10
        mov [bp+2],si
        inc word [nskip]
        call flush
        pop ax
        pop si
        pop bp
        ret

ps:     push bp
        mov bp,sp
        push si
        push ax
        mov si,[bp+2]
.l:     lodsb
        or al,al
        jz .e
        call putc
        jmp .l
.e:     mov [bp+2],si
        pop ax
        pop si
        pop bp
        ret


; ---- the environment check
; envchk: the tests call the video BIOS through INT 10h and judge what it does, so no program
; resident in DOS may sit between them and the BIOS: such a handler can change what a mode set or a
; font call does. Seen in run 765_013 (8 December 2026): with MODE CON CP SELECT, DISPLAY.SYS loaded
; its code page font after every mode set (AX=1100h, 1103h), and VALIDATE's video save pointer test
; failed with bits 2 and 8 on a ROM that had passed it on the same card.
; It follows the INT 10h chain from the vector, before the tool hooks INT 10h itself (/V, S3TESTS
; /O): a handler in the video ROM (C0000h up to the size byte at C000:0002; a shadowed or cached
; ROM stays at that address) or at the INT 6Dh vector (the BIOS's own entry, where it sets one) ends
; it; a resident VGALOG (RUNTESTS loads it: 'VGALOG01' at offset 107h of the handler's segment, the
; vector it hooked at 103h, src/tools/vgalog/vgalog.asm) is passed; any other handler, or more than
; 8 VGALOGs, fails it. Called by tk_main before /V. Out: [enverr] 1 on a failure, [envvec] the
; handler that ended the walk, [envvgl] the VGALOGs passed. Keeps the segment registers.
envchk: push es
        mov ax,0xC000
        mov es,ax
        movzx eax,byte [es:2]           ; the ROM size in 512-byte blocks
        shl eax,9
        add eax,0xC0000
        mov [envtop],eax
        xor ax,ax
        mov es,ax
        mov ebx,[es:0x6D*4]
        mov eax,[es:0x10*4]
        mov cx,8
.l:     mov [envvec],eax
        mov edx,eax                     ; the handler's linear address
        shr edx,16
        shl edx,4
        movzx esi,ax
        add edx,esi
        cmp edx,0xC0000
        jb .n
        cmp edx,[envtop]
        jb .ok                          ; in the video ROM
.n:     cmp eax,ebx
        je .ok                          ; the INT 6Dh entry
        ror eax,16
        mov es,ax
        cmp dword [es:0x107],'VGAL'
        jne .bad
        cmp dword [es:0x10B],'OG01'
        jne .bad
        inc byte [envvgl]
        mov eax,[es:0x103]              ; the vector VGALOG hooked
        dec cx
        jnz .l
.bad:   mov byte [enverr],1
.ok:    pop es
        ret

; envrep: the result of envchk, after the tool's header (tool_run): 'Environment check OK', or the
; error, also on stderr; /V: D:ENV ENVCHK. Out: CF = 1 on the error (the tool runs no test, tk_main
; skips the summary and exits with 2).
envrep: VS 'D:ENV ENVCHK ok='
        mov al,[enverr]
        xor al,1
        call vhex2
        VS ' vgalog='
        mov al,[envvgl]
        call vhex2
        VS ' last='
        mov eax,[envvec]
        call vhex8
        call vnl
        cmp byte [enverr],1
        je .e
        PS 'Environment check OK',13,10
        clc
        ret
.e:     mov dx,s_enverr                 ; on the screen too, when the log goes to a file
        mov cx,s_enverr_len
        mov bx,2
        mov ah,0x40
        int 0x21
        PS 'Environment check: ERROR, INT 10h is hooked by a program resident in DOS at '
        mov ax,[envvec+2]
        call phex4
        mov al,':'
        call putc
        mov ax,[envvec]
        call phex4
        cmp byte [envvgl],0
        je .t
        PS 13,10,'(behind VGALOG, which RUNTESTS loads and the check allows)'
.t:     PS '.',13,10
        PS 'The tests call the video BIOS through INT 10h and judge what it does: a resident program',13,10
        PS 'in between can change it. DOS code page switching does (DISPLAY.SYS with MODE CON CP',13,10
        PS 'loads its own font after every mode set). MEM /C lists the resident programs: remove the',13,10
        PS 'one that hooks INT 10h from CONFIG.SYS or AUTOEXEC.BAT, restart and run the tests again.',13,10
        PS 'No test was run.',13,10
        call flush
        stc
        ret


; ---- data shared by both tools ----
s_enverr db 'ERROR: INT 10h is hooked by a program resident in DOS, no test was run: see the log.',13,10
s_enverr_len equ $-s_enverr
envtop  dd 0                            ; the end of the video ROM, linear
envvec  dd 0                            ; the INT 10h handler that ended the walk (offset, segment)
envvgl  db 0                            ; the VGALOGs passed
enverr  db 0                            ; 1: the environment check failed (no test runs, exit code 2)
s_pass  db '  PASS',13,10,'$'
s_fail  db '  FAIL',13,10,'$'
s_info  db '  INFO',13,10,'$'
s_skip  db '  SKIP: $'
s_sum3  db 13,10,'$'
s_cp    db 'PASS $'
s_cf    db '  FAIL $'
s_cw    db '  WARN $'
s_ci    db '  INFO $'

npass   dw 0
nfail   dw 0
nwarn   dw 0
ninfo   dw 0
nskip   dw 0                            ; SKIP lines (tests and steps not run on this card)
catcnt  times NCAT*4 dw 0               ; per category: PASS, FAIL, WARN, INFO
runt0   dd 0                            ; BIOS tick at the start
bp_     dw 0                            ; write pointer into obuf
lst     dw 0                            ; start of the current result line in obuf
vls     dw 0                            ; /V: start of the current line in obuf
vpn     dw 0                            ; /V: bytes of it kept at vseg:VPEND (vkeep)
hseg    dw 0                            ; console: the 64 KB segment holding the output (flush), 0 = none
hlen    dw 0                            ; console: bytes held there
col     db 0                            ; the column putc is at (tdots)
pel     dd 0
pwt     dd 0
pprev   dw 0

; the framework's state (tk_main, setup and the test lines), shared by VALIDATE and S3TESTS
s_nomem db 'Not enough memory (needs 256 KB free).',13,10,'$'
s_vnomem db '/V: not enough memory for the debug buffer, /V ignored.',13,10,'$'
s_tbv   db 'VESA 0000 linear',0         ; tbvesa's name
silent  db 0                            ; /S given
quick   db 0                            ; /Q given
vreq    db 0                            ; /V given
tofile  db 0
groups  dw 0xFFFF                       ; the test groups that run (G_*, 16 bits): all, or those /G names
gsel    dw 0                            ; the groups /G names
tcat    db C_VGA
infoflag db 0
mm_n    db 0
omode   db 0
opage   db 0
align 2
fails   dw 0
warns   dw 0
tmp     dw 0
scrseg  dw 0
segds   dw 0
ocur    dw 0
oshape  dw 0
orows   dw 0
ostart  dw 0
banks   dw 32
vbever  dw 0                            ; VBE version from 4F00 (0 = not read yet, see vbeq)
vm      dw 0                            ; the VESA mode under test
hz      dw 0                            ; measured and predicted refresh, Hz x 10
phz     dw 0
align 4
t0      dd 0
mmbuf   times 96 db 0
mibuf   times 512 db 0
vbe2buf times 768 db 0
; obuf: is NOT defined here: each tool defines it as its very last line, so the output
; buffer runs to the top of the segment and overwrites nothing.
