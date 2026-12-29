; stdshow.inc - the body of the standard mode viewers CGASHOW, EGASHOW and VGASHOW (386+, NASM)
;
; Purpose
;   A visual test of the standard modes 00h-13h of the Trio64-family VBIOS, which VBESHOW never
;   sets: it sets each mode with INT 10h AH=00h, after AH=12h BL=30h with the tool's scan line
;   choice, fills the screen with a test pattern and measures the timing the monitor receives
;   (refresh and line frequency from the PIT and the CRTC, as VBESHOW does). The three tools split
;   the modes by the adapter that brought them, and set the text modes as that adapter showed them:
;     CGASHOW  00h-06h, the text modes at 200 scan lines (8x8 cells, double-scanned)
;     EGASHOW  00h-03h and 07h at 350 scan lines (8x14 and 9x14 cells), 0Dh-10h
;     VGASHOW  00h-03h and 07h at 400 scan lines (9x16 cells, the VGA default), 11h-13h
;   A graphics mode is the same at every scan line choice (MODE-13), so each is in one tool only.
;
; The tool's source (src/tools/<tool>/<tool>.asm) sets bits, cpu, org, includes version.inc and
; vdebug.mac, defines these and then includes this file:
;   TOOL     its name as a string, 'CGASHOW' (the messages, <TOOL>.DBG, the help)
;   TITLE    what it shows, a string for the help and the /I title
;   NMODES   the number of modes as a string, for the help
;   SCANSEL  AL of AH=12h BL=30h before every mode set: 0 200, 1 350, 2 400 lines
;   MODES    a macro with the mode table entries (layout at mtab), MTN their number
;
; Usage and the test pattern: the header of each tool. The CRTC and status ports come from MISC
; (3CCh) bit 0, so the mono modes (07h, 0Fh) are measured at 3B4h/3BAh, where 3D4h/3DAh are not
; decoded. At the end (and before the /I list) mode3 writes back 0040:0088h and 0040:0089h as the
; tool found them, since AH=12h BL=30h AL=00h/01h also sets the switch nibble (B12.30-1), then sets
; mode 03h.
;
; Cleanroom rule (AGENTS.md): these tools stay cleanroom permissible. They observe (measure, fill,
; print) and every expectation comes from a public source (IBM mode timings); nothing in them may
; be taken from a reference or patched ROM - a mode list, a register value, a timing or a tolerance.
; Such a change needs an owner decision first and drops the `cleanroom` tag of their emulator tests.

; Command line parser: a hex mode number and the switches /A, /R, /I, /V, /S, /H, /?, /HELP
; and /B.
; Anything else prints "bad argument" and the usage text.
start:  cld
        push ds
        push word 0x0040
        pop ds
        mov ax,[0x0088]                 ; the switches and the VGA flags (scan lines), for mode3
        pop ds
        mov [bda88],ax
        mov si,0x81
        xor bx,bx
        xor cx,cx                       ; digits seen
.p:     lodsb
        cmp al,13
        je .d
        cmp al,' '
        je .sep
        cmp al,9
        je .sep
        cmp al,'/'
        je .sw
        cmp al,'-'
        je .sw
        cmp al,'0'                      ; 0x prefix
        jne .h
        cmp byte [si],'x'
        je .x
        cmp byte [si],'X'
        jne .h
.x:     inc si
        jmp .p
.h:     mov ah,al
        or ah,0x20
        cmp ah,'h'                      ; trailing h
        jne .h1
        or cx,cx
        jz .bad
        jmp .p
.h1:    sub al,'0'
        cmp al,9
        jbe .dig
        mov al,ah
        sub al,'a'
        cmp al,5
        ja .bad
        add al,10
.dig:   shl bx,4
        or bl,al
        inc cx
        cmp cx,4
        ja .bad
        jmp .p
.sep:   jmp .p
.sw:    lodsb
        or al,0x20
        mov ah,al
.swe:   mov al,[si]                     ; skip the rest of the switch word (/help)
        cmp al,' '
        je .swd
        cmp al,13
        je .swd
        cmp al,'/'
        je .swd
        cmp al,'-'
        je .swd
        inc si
        jmp .swe
.swd:   mov al,ah
        cmp al,'a'
        jne .sw2
        mov byte [allm],1
        jmp .p
.sw2:   cmp al,'r'                      ; /R robot: /A without keys
        jne .sw2i
        mov byte [allm],1
        mov byte [robot],1
        jmp .p
.sw2i:  cmp al,'i'                      ; /I interactive menu
        jne .sw3
        mov byte [allm],2
        jmp .p
.sw3:   cmp al,'v'
        jne .sw4s
        mov byte [vreq],1
        jmp .p
.sw4s:  cmp al,'s'
        jne .sw4b
        mov byte [silent],1
        jmp .p
.sw4b:
        cmp al,'b'                      ; /B: the charts with blinking off
        jne .sw5
        mov byte [noblink],1
        jmp .p
.sw5:   cmp al,'?'
        je .help
        cmp al,'h'
        je .help
.bad:   mov dx,s_bad
        call dputs
        mov dx,s_use
        call dputs
        mov ax,0x4C01
        jmp vexit
.help:  mov dx,s_use
        call dputs
        mov ax,0x4C00
        jmp vexit
.d:     cmp byte [vreq],1               ; /V: debug log in <TOOL>.DBG
        jne .d1
        push bx
        push cx
        mov ax,cs
        add ax,0x2000
        cmp ax,[2]
        ja .vm
        sub ax,0x1000
        mov dx,s_vname
        call vinit
        jmp .vd
.vm:    mov dx,s_vnomem
        call dputs
.vd:    pop cx
        pop bx
.d1:    cmp byte [allm],2
        je menu
        cmp byte [allm],1
        je runall
        jcxz list
        mov [mode],bx
        jmp show

; No mode given: print the usage and every standard mode with its resolution and colour depth.
list:   mov dx,s_use
        call dputs
        mov dx,s_list
        call dputs
        mov si,mtab
        mov cx,MTN
.l:     mov ah,0
        mov al,[si]
        mov [mode],ax
        call loadent
        call fmt1
        mov dx,tbuf
        call dputz
        mov dx,s_crlf
        call dputs
        mov si,[entp]                   ; fmt1 clobbered SI
        add si,11
        loop .l
        mov ax,0x4C00
        jmp vexit

; One mode: show it, wait for a key (unless /S), then mode 03h and the result line.
show:   call showone
        jnc .ok
        mov dx,[emsg]
        jmp efail
.ok:    cmp byte [silent],1
        je .p
        xor ah,ah
        int 0x16
.p:     call mode3
        mov dx,s_ver
        call dputs
        call fmt1
        mov dx,tbuf
        call dputz
        mov dx,s_sep
        call dputs
        call fmt2
        mov dx,tbuf
        call dputz
        mov dx,s_crlf
        call dputs
        mov ax,0x4C00
        jmp vexit

sfail:  mov [emsg],dx
        stc
        ret

; ---------------------------------------------------------------- mode table
; 11 bytes per entry: db mode, db kind (0 text, 1 packed 8bpp, 2 planar, 3 CGA), dw xres, dw yres,
; db colours, dw bytes-per-line, dw text segment. The tool gives the entries (MODES, its own
; source) and their number MTN; every mode is set at the tool's scan line choice SCANSEL.
mtab:   MODES

; loadent: SI = mtab entry -> [entp],[kind],[xres],[yres],[ncol],[bpline],[tseg]; keeps SI
loadent: mov [entp],si
        mov al,[si+1]
        mov [kind],al
        mov ax,[si+2]
        mov [xres],ax
        mov ax,[si+4]
        mov [yres],ax
        mov al,[si+6]
        mov [ncol],al
        mov ax,[si+7]
        mov [bpline],ax
        mov ax,[si+9]
        mov [tseg],ax
        ret

; showone: set [mode] with AH=00h, pick the CRTC/status ports from MISC bit 0, draw the pattern,
; measure. CF + [emsg] on failure.
showone: mov si,mtab
        mov cx,MTN
        mov al,[mode]
.f:     cmp [si],al
        je .found
        add si,11
        loop .f
        mov dx,s_badmode
        jmp sfail
.found: call loadent
        VS 'D:TEST mode '
        push ax
        mov ax,[mode]
        call vhex4
        pop ax
        call vnl
        call vflush
        mov ax,0x1200+SCANSEL           ; AH=12h BL=30h: the scan lines of the next text mode
        mov bl,0x30                     ; (0 200, 1 350, 2 400; a graphics mode keeps its own)
        int 0x10
        mov ah,0                        ; AH=00h: set mode, clear memory
        mov al,[mode]
        int 0x10
        mov dx,0x3CC                    ; MISC: bit 0 selects the CRTC port pair
        in al,dx
        test al,1                       ; colour: 3D4h/3DAh; mono: 3B4h/3BAh, where 3D4h is not decoded
        mov ax,0x3D4
        mov cx,0x3DA
        jnz .col
        mov ax,0x3B4
        mov cx,0x3BA
.col:   mov [crtcp],ax
        mov [statusp],cx
        cmp byte [kind],0
        jne .g
        cmp byte [mode],2               ; 00h, 01h: 40 columns, no room for a chart
        jb .chk
        call chart
        jmp .m
.chk:
        call textfill
        jmp .m
.g:     call gfxfill
%if SCANSEL = 1
        cmp byte [mode],0x0F
        jne .m
        call monlabel
%endif
.m:     call measure
        call infobox                    ; the mode info on the screen (needs [hz],[khz],[vtot])
        call vframes                    ; /V: raw timing, registers of the mode as shown
        call vregs
        call vflush
        call beep
        clc
        ret

; ---------------------------------------------------------------- pattern drawing
%include "rownums.inc"

; textfill: checker of 0xDB/space on the text segment, in the frame (tframe), cursor hidden. Uses the BDA
; columns/rows.
textfill: push ds
        push es
        mov ax,0x0100                   ; hide the cursor
        mov cx,0x2000
        int 0x10
        mov ax,[tseg]
        mov es,ax
        mov ax,0x0040
        mov ds,ax
        movzx cx,word [0x004A]          ; columns
        movzx bx,byte [0x0084]
        inc bx                          ; rows
        pop ds
        xor di,di
        xor dx,dx                       ; row
.trow:  push cx
        xor si,si                       ; column
.tcol:  mov ax,si
        add ax,dx
        shr ax,3
        test al,1
        mov al,0x20
        je .sp
        mov al,0xDB
.sp:    mov ah,0x07
        stosw
        inc si
        cmp si,cx
        jb .tcol
        pop cx
        inc dx
        cmp dx,bx
        jb .trow
        call tframe
        mov es,[tseg]                   ; no number on row 12: the info box, 36 of the 40 columns, would
        xor eax,eax                     ; cover half of it
        mov [es:(12*40+1)*2],eax
        mov [es:(12*40+37)*2],eax
        pop es
        ret

; tframe: the edge of the text screen: a white full block (DBh, 0Fh) on every edge cell, and the row
; numbers inside its ends (rownums.inc). Uses the BDA columns/rows. Clobbers AX, BX, CX, DX, SI, DI.
tframe: push ds
        push es
        mov es,[tseg]
        push word 0x0040
        pop ds
        mov cx,[0x004A]                 ; columns
        movzx bx,byte [0x0084]
        pop ax                          ; ES again, below DS on the stack
        pop ds
        push ax
        mov si,cx
        add si,si                       ; bytes a row
        cld
        xor di,di
        call .line                      ; the first row
        mov ax,bx
        mul si
        mov di,ax
        call .line                      ; the last row
        inc bx                          ; rows
        push bx
        xor di,di
        mov ax,0x0FDB
.side:  mov [es:di],ax
        add di,si
        mov [es:di-2],ax
        dec bx
        jnz .side
        pop bx
        call rownums
        pop es
        ret
.line:  push cx
        mov ax,0x0FDB
        rep stosw
        pop cx
        ret

; chart: modes 02h, 03h (colour) and 07h (monochrome), the attribute chart on the text segment (the header).
; 02h and 03h are 640 dots wide (8-dot characters) at 200 and 350 lines: no ninth dot rows there.
; Rows 11-13 stay free for the info box. The cursor stays on, in the shape the mode set gave it.
; Clobbers AX, BX, CX, DX, SI, DI; keeps ES.
MRUN    equ 20                          ; characters in each run of the ninth dot rows
chart:  push es
        cld
        cmp byte [noblink],1            ; /B: attribute bit 7 = background intensity
        jne .bl
        mov ax,0x1003
        xor bx,bx
        int 0x10
.bl:    mov es,[tseg]
        xor di,di
        mov ax,0x0720
        mov cx,80*25
        rep stosw
        call tframe
        mov si,btexts                   ; the fixed text of every chart
        call .txts
        cmp word [xres],720             ; the ninth dot: only with 9-dot characters
        jne .h8
        mov si,ntexts
        call .txts
.h8:
        mov si,s_bon                    ; what bit 7 does now
        cmp byte [noblink],1
        jne .h
        mov si,s_boff
.h:     mov dx,0x022A
        mov bl,0x07
        call wtextm
        cmp byte [mode],0x07
        je .mono
        mov si,ctexts
        call .txts
        mov byte [mattr],0              ; 00h-7Fh, then 80h-FFh
        mov dx,0x0305
        call .grid
        mov dx,0x032A
        call .grid
        jmp .ad
.mono:  mov si,mtexts
        call .txts
        mov si,mattrs                   ; the attributes: value, name
        mov dh,3                        ; the row
.a:     lodsb
        cmp al,0xFF
        je .ad
        mov [mattr],al
        mov dl,5
        call .num                       ; "07h"
        mov dl,9
        mov bl,0x07
        call wtextm                     ; the name; SI = the next entry
        push si
        mov dl,27
        call .smp
        or byte [mattr],0x80
        mov dl,42
        mov al,[mattr]
        call .num
        mov dl,47
        call .smp
        pop si
        inc dh
        jmp .a
.ad:    cmp word [xres],720
        jne .rd
        mov si,mruns                    ; the ninth dot: runs of one character
.r:     lodsw                           ; the character, 0 at the end
        or al,al
        jz .rd
        mov ah,0x07
        mov bx,ax
        lodsw                           ; its offset in the text segment
        mov di,ax
        mov ax,bx
        mov cx,MRUN
        rep stosw
        jmp .r
.rd:    mov ah,2                        ; the cursor between its brackets
        xor bx,bx
        mov dx,MCUR
        int 0x10
        pop es
        ret
; The fixed texts at SI: column, row, text, 0; FFh ends the list.
.txts:  lodsw
        cmp al,0xFF
        je .tr
        mov dx,ax
        mov bl,0x07
        call wtextm
        jmp .txts
.tr:    ret
; 8 rows of 16 attributes from [mattr] on, at row DH, column DL; ES = the text segment. Each cell is
; the attribute's two hex digits in that attribute. [mattr] ends 128 higher.
.grid:  mov cx,8
.gr:    push cx
        movzx ax,dh
        imul ax,ax,80
        movzx cx,dl
        add ax,cx
        shl ax,1
        mov di,ax
        mov cx,16
.gc:    mov ah,[mattr]
        mov al,ah
        shr al,4
        call .dig
        mov al,ah
        and al,15
        call .dig
        inc byte [mattr]
        loop .gc
        inc dh
        pop cx
        loop .gr
        ret
.dig:   add al,'0'
        cmp al,'9'
        jbe .dg
        add al,7
.dg:    stosw
        ret
; AL as "xxh" at row DH, column DL, normal video. Keeps DX, SI.
.num:   push si
        push es
        push ds
        pop es
        mov di,tbuf
        call bhex2
        mov al,'h'
        stosb
        xor al,al
        stosb
        pop es
        mov si,tbuf
        mov bl,0x07
        call wtextm
        pop si
        ret
; "[" sample "]" at row DH, column DL: the brackets normal, the sample in [mattr]. Keeps DH.
.smp:   mov si,s_br1
        mov bl,0x07
        call wtextm
        inc dl
        mov si,s_smp
        mov bl,[mattr]
        call wtextm
        add dl,SMPLEN
        mov si,s_br2
        mov bl,0x07
        jmp wtextm

%if SCANSEL = 1
; monlabel: mode 0Fh, the labels of its four bars (gfxfill): one line of 80 cells near the top.
monlabel: push es
        push ds
        pop es
        mov di,tbuf
        mov si,s_mbar
        call cpy
        xor al,al
        stosb
        pop es
        mov word [ty],8
        jmp drawline
%endif

; gseg: AX = the segment of a graphics mode's frame: B800h in the CGA modes 04h-06h (GR06 maps
; B8000h-BFFFFh there), A000h otherwise. Up to tools 1.0.2 every mode was drawn at A000h, so the
; CGA modes stayed black (issue #167).
gseg:   mov ax,0xA000
        cmp byte [kind],3
        jne .r
        mov ax,0xB800
.r:     ret

; gfxfill: 16 vertical bars in the frame (gseg), four in mode 0Fh (its pixel values 0, 1, 4 and 5). Planar modes: one plane at a time through the map mask
; (SR02), each byte FFh where the bar colour has that plane's bit, so one byte = 8 pixels of the bar
; colour; the map mask is 0Fh again afterwards, as the mode set left it. Up to tools 1.0.2 the bar
; number went to all four planes at once (8 pixels showing its bits in colours 0 and 15), and the
; map mask was "restored" by writing GR06 = 01h (issue #164). Packed 13h: one byte per pixel. CGA
; modes: 80 bytes a line, the even lines from B8000h and the odd ones from BA000h (MODE-2); up to
; tools 1.0.4 the 16 KB were filled linearly with a 64-byte line, so each line started 16 bytes
; further into the pattern and the bars came out as stepped stripes (issue #246). One line of
; the pattern is built in [pat], then copied per row.
gfxfill: push ds
        push es
        mov ax,cs
        mov ds,ax
        mov di,pat
        mov cx,[bpline]
        xor bx,bx                       ; column
.pl:    mov ax,bx
        movzx eax,ax
        movzx ecx,byte [ncol]
%if SCANSEL = 1
        cmp byte [mode],0x0F            ; 0Fh: two planes, four pixel values
        jne .nc
        mov cl,4
.nc:
%endif
        mul ecx                         ; col * colours
        mov cx,[bpline]
        div cx                          ; AX = bar 0..ncol-1
        cmp byte [kind],3
        jne .np
        cmp byte [ncol],2               ; 640x200x2: one bit per pixel
        jne .c4
        test al,1
        jz .z
        mov al,0xFF
        jmp .st
.z:     xor al,al
        jmp .st
.c4:    mov ah,0x55                     ; 320x200x4: four 2-bit pixels per byte
        mul ah
        jmp .st
.np:    ; packed or planar: the byte is the colour index
%if SCANSEL = 1
        cmp byte [mode],0x0F            ; 0Fh: the pixel values of planes 0 and 2
        jne .st
        push bx
        mov bx,mvals
        xlatb
        pop bx
%endif
.st:    stosb
        inc bx
        cmp bx,[bpline]
        jb .pl
        call gseg
        mov es,ax
        xor di,di
        cmp byte [kind],2
        je .planar
        mov cx,[yres]
        cmp byte [kind],3
        jne .fr
        shr cx,1                        ; CGA: the even lines at 0000h ...
        call .rows
        mov di,0x2000                   ; ... then the odd lines at 2000h
        mov cx,[yres]
        shr cx,1
.fr:    call .rows
        jmp .done
.planar:
        mov dx,0x3C4
        mov al,2
        out dx,al                       ; SR02, the map mask
        inc dx
        mov bl,1                        ; the plane's bit
.pp:    mov si,pat                      ; ppat: FFh where the bar colour has the plane's bit
        mov di,ppat
        mov cx,[bpline]
.pb2:   lodsb
        test al,bl
        mov al,0
        jz .pz
        mov al,0xFF
.pz:    mov [di],al
        inc di
        loop .pb2
        mov al,bl
        out dx,al                       ; this plane only
        xor di,di
        mov cx,[yres]
.pr:    push cx
        mov cx,[bpline]
        mov si,ppat
        rep movsb
        pop cx
        loop .pr
        shl bl,1
        cmp bl,0x10
        jb .pp
        mov al,0x0F
        out dx,al                       ; all planes, as the mode set left them
.done:  pop es
        pop ds
        ret
; .rows: CX lines of [pat] ([bpline] bytes each) from ES:DI on. Clobbers CX, SI; DI past the end.
.rows:  push cx
        mov cx,[bpline]
        mov si,pat
        rep movsb
        pop cx
        loop .rows
        ret

; ---------------------------------------------------------------- the info box on screen
; infobox: the three info lines (fmt1, fmt2, fmt3 into tbuf) centred on the screen, as VBESHOW's
; info box. oline draws one line: text modes into the text segment [tseg] (a black box of spaces
; with attribute 00h, the text with 0Fh) at the centred character row and column from the BDA;
; graphics kinds through drawline at the centred pixel row. /V: each line as a D:INF record.
infobox: mov byte [ln],0
        call fmt1
        call oline
        mov byte [ln],1
        call fmt2
        call oline
        mov byte [ln],2
        call fmt3
        call oline
        ret

oline:  VS 'D:INF '
        push si
        mov si,tbuf
        call vstrz
        pop si
        call vnl
        cmp byte [kind],0
        jne .gfx
        push ds
        push es
        mov ax,0x0040
        mov ds,ax
        movzx eax,byte [0x0084]         ; rows
        inc eax
        sub eax,3
        shr eax,1                       ; character row of info line 0
        movzx ecx,word [0x004A]         ; columns (also the row stride in cells)
        pop ds                          ; DS = the data segment again, for [ncols], [ln], [tseg]
        mov [ncols],cx
        movzx ebx,byte [ln]
        add eax,ebx                     ; character row of the line
        mov bx,[tseg]
        mov es,bx                       ; the text segment of the mode
        mov si,tbuf                     ; length of the line
        xor bx,bx
.ln:    cmp byte [si+bx],0
        je .le
        inc bx
        jmp .ln
.le:    mov cx,[ncols]                  ; column = (columns - (len+2)) / 2, clamped at 0
        lea dx,[bx+2]
        sub cx,dx
        jnc .c1
        xor cx,cx
        jmp .c2
.c1:    shr cx,1
.c2:    movzx ax,al
        movzx dx,word [ncols]
        imul ax,dx
        add ax,cx
        shl ax,1
        mov di,ax                       ; ES:DI = the first cell of the box
        mov cx,bx
        add cx,2
        mov al,' '
        xor ah,ah                       ; the black box: len+2 spaces, attribute 00h
.bx:    stosw
        loop .bx
        mov ax,bx
        inc ax
        shl ax,1
        sub di,ax                       ; the text starts one cell into the box
        mov si,tbuf
        mov ah,0x0F
.tx:    lodsb
        or al,al
        jz .dn
        stosw
        jmp .tx
.dn:    pop es
        ret
.gfx:   mov ax,[yres]
        shr ax,1
        sub ax,24
        movzx bx,byte [ln]
        shl bx,4
        add ax,bx                       ; pixel row of the line
        mov [ty],ax
        call drawline
        ret

; drawline: tbuf centred at pixel row [ty]: a black box behind it and the glyphs of the ROM 8x16
; font (AX=1130h BH=6) in white, pixel by pixel (putpix). Graphics kinds only.
drawline:
        push es
        push bp
        mov ax,0x1130
        mov bh,6
        int 0x10
        mov [font],bp
        mov [font+2],es
        pop bp
        pop es
        mov si,tbuf
        xor cx,cx
.n:     lodsb
        or al,al
        jz .c
        inc cx
        jmp .n
.c:     add cx,2
        shl cx,3                        ; box width in pixels
        cmp cx,[xres]
        jbe .w
        mov cx,[xres]                   ; a line wider than the screen: clip the box
.w:     mov ax,[xres]
        sub ax,cx
        jnc .p
        xor ax,ax
.p:     shr ax,1
        mov [tx],ax
        mov [tw],cx
        xor di,di
.by:    xor si,si
.bx:    mov cx,[tx]
        add cx,si
        mov bp,[ty]
        add bp,di
        xor al,al
        push si
        push di
        call putpix
        pop di
        pop si
        inc si
        cmp si,[tw]
        jb .bx
        inc di
        cmp di,16
        jb .by
        add word [tx],8
        mov word [tch],tbuf
.g:     mov si,[tch]
        lodsb
        or al,al
        jz .done
        mov [tch],si
        movzx bx,al
        shl bx,4
        xor di,di                       ; glyph row
.gr:    push ds
        lds si,[font]
        mov dl,[si+bx]
        pop ds
        mov [grow],dl
        xor si,si                       ; glyph column
.gc:    shl byte [grow],1
        jnc .gn
        mov cx,[tx]
        add cx,si
        cmp cx,[xres]
        jae .gn                         ; past the right edge (a clipped line)
        mov bp,[ty]
        add bp,di
        mov al,15
        push si
        push di
        push bx
        call putpix
        pop bx
        pop di
        pop si
.gn:    inc si
        cmp si,8
        jb .gc
        inc bx
        inc di
        cmp di,16
        jb .gr
        add word [tx],8
        jmp .g
.done:  ret

; putpix: AL colour index at CX=x, BP=y, in the frame at gseg (the standard modes map their whole
; frame there; no bank switch). kind 1 packed: one byte per pixel. kind 2 planar: write mode 2
; with the bit mask of the one pixel and all planes mapped, after a read that loads the latches;
; GR05 = 00h and GR08 = FFh again afterwards (up to tools 1.0.2 the routine skipped the read and
; wrote FFh into GR05, which put the display in the 256-colour shift mode, issue #164). kind 3 CGA: read-modify-write of the
; interleaved byte (80 bytes per line, odd lines at +2000h). Keeps CX, BP.
putpix: push es
        push cx
        push bp
        push eax
        push ebx
        push edx
        mov [pcol],al
        call gseg
        mov es,ax
        cmp byte [kind],1
        jne .pl
        movzx eax,bp
        movzx ebx,word [bpline]
        imul eax,ebx
        movzx ebx,cx
        add eax,ebx
        mov di,ax
        mov al,[pcol]
        stosb
        jmp .done
.pl:    cmp byte [kind],2
        jne .cga
        movzx eax,bp
        movzx ebx,word [bpline]
        imul eax,ebx
        mov ebx,ecx
        shr ebx,3
        add eax,ebx
        mov di,ax                       ; y*bpline + x/8
        mov dx,0x3C4
        mov al,2
        out dx,al
        inc dx
        in al,dx
        mov [pmask],al                  ; save the map mask
        mov al,0x0F
        out dx,al                       ; all planes
        mov dx,0x3CE
        mov al,5
        out dx,al
        inc dx
        mov al,2
        out dx,al                       ; write mode 2
        dec dx
        mov al,8
        out dx,al
        inc dx
        mov bx,cx
        and bx,7
        mov cl,bl
        mov al,0x80
        shr al,cl
        out dx,al                       ; bit mask: the one pixel
        mov al,[es:di]                  ; load the latches: the other 7 pixels keep their colours
        mov al,[pcol]
        mov [es:di],al
        dec dx
        mov ax,0x0005
        out dx,ax                       ; write mode 0 back
        mov ax,0xFF08
        out dx,ax                       ; bit mask FFh back
        mov dx,0x3C4
        mov al,2
        out dx,al
        inc dx
        mov al,[pmask]
        out dx,al                       ; map mask back
        jmp .done
.cga:   movzx eax,bp
        mov ebx,eax
        and ebx,1
        shl ebx,13                      ; odd lines at +2000h
        shr eax,1
        imul eax,eax,80
        add eax,ebx                     ; + (y/2)*80
        movzx ebx,cx
        cmp byte [ncol],2
        jne .c4
        shr ebx,3                       ; 06h: one bit per pixel
        add eax,ebx
        mov di,ax
        mov al,[es:di]
        mov bx,cx
        and bx,7
        mov cl,bl
        mov ah,0x80
        shr ah,cl                       ; the pixel bit
        test byte [pcol],1
        jz .z6
        or al,ah
        jmp .w6
.z6:    not ah
        and al,ah
.w6:    mov [es:di],al
        jmp .done
.c4:    shr ebx,2                       ; 04h/05h: four 2-bit pixels per byte (up to tools 1.0.4 two,
        add eax,ebx                     ;   so the info box landed off its place, issue #246)
        mov di,ax
        mov bx,cx
        and bx,3
        shl bx,1
        mov cl,6
        sub cl,bl                       ; CL = the pixel's shift: 6 (leftmost), 4, 2 or 0
        mov bl,[pcol]
        and bl,3
        shl bl,cl                       ; colour << shift
        push bx
        mov bh,3
        shl bh,cl
        not bh                          ; the 2-bit field mask
        mov al,[es:di]
        and al,bh
        pop bx
        or al,bl
        mov [es:di],al
.done:  pop edx
        pop ebx
        pop eax
        pop bp
        pop cx
        pop es
        ret

; ---------------------------------------------------------------- /A and /R
; Every mode of mtab in turn. A beep for each mode once its pattern is up; any key for the next
; mode (Esc stops), or about 0.5 s each with /R. The summary lists each mode with the measured
; Hz/kHz and lines.
runall: mov word [rptr],rbuf
        mov si,mtab
        mov word [mnum],0
        mov byte [lastkey],0
.l:     mov ax,si
        sub ax,mtab
        cmp ax,MTN*11
        jae .done                       ; all MTN entries shown
        mov ah,0
        mov al,[si]
        mov [mode],ax
        inc word [mnum]
        call showone
        jc .skip
        cmp byte [robot],1
        je .r
        cmp byte [silent],1
        je .k1
        xor ah,ah
        int 0x16
        mov [lastkey],al
        jmp .k1
.r:     call rwait
        mov [lastkey],al
.k1:    call fmt1
        mov di,[rptr]
        mov si,tbuf
        call rcpy
        mov si,s_sep2
        call rcpyz
        mov [rptr],di
        call fmt2
        mov di,[rptr]
        mov si,tbuf
        call rcpy
        mov si,s_crlf0
        call rcpyz
        mov [rptr],di
        cmp byte [lastkey],27
        je .stop
        mov si,[entp]
        add si,11
        jmp .l
.skip:  mov di,[rptr]
        mov si,s_m
        call rcpyz
        mov al,[mode]
        call bhex2
        mov al,'h'
        stosb
        mov si,s_colon0
        call rcpyz
        mov si,[emsg]
        call rcpyd
        mov si,s_skip
        call rcpyz
        mov [rptr],di
        mov si,[entp]
        add si,11
        jmp .l
.stop:  mov di,[rptr]
        mov si,s_stopped
        call rcpyz
        mov [rptr],di
.done:  call mode3
        mov di,[rptr]
        mov byte [di],0
        mov dx,s_res
        cmp byte [robot],1
        jne .rh
        mov dx,s_resr
.rh:    call dputs
        mov dx,rbuf
        call dputz
        mov ax,0x4C00
        jmp vexit

; ---------------------------------------------------------------- interactive menu (/I)
LROWS   equ 19                          ; list rows on screen
LTOP    equ 3

; /I: interactive menu over the modes in mtab; the tool can show all of them, so the
; list is mtab itself and [sel] is the entry index. Up/Down/PgUp/PgDn/Home/End move, Enter shows
; the selected mode (any key returns to the list, /S no key), Esc quits.
menu:   mov word [ecnt],MTN
        mov word [sel],0
        mov word [top],0
        mov byte [stat],0
.draw:  call mode3
        mov ah,1                        ; hide the cursor
        mov cx,0x2000
        int 0x10
        call mdraw
.key:   xor ah,ah
        int 0x16
        cmp al,27
        je .quit
        cmp al,13
        je .show
        mov al,ah
        mov bx,[sel]
        cmp al,0x48                     ; up
        jne .k2
        or bx,bx
        jz .key
        dec bx
        jmp .mv
.k2:    cmp al,0x50                     ; down
        jne .k3
        inc bx
        cmp bx,[ecnt]
        jae .key
        jmp .mv
.k3:    cmp al,0x49                     ; page up
        jne .k4
        sub bx,LROWS
        jns .mv
        xor bx,bx
        jmp .mv
.k4:    cmp al,0x51                     ; page down
        jne .k5
        add bx,LROWS
        cmp bx,[ecnt]
        jb .mv
        mov bx,[ecnt]
        dec bx
        jmp .mv
.k5:    cmp al,0x47                     ; home
        jne .k6
        xor bx,bx
        jmp .mv
.k6:    cmp al,0x4F                     ; end
        jne .key
        mov bx,[ecnt]
        dec bx
.mv:    mov [sel],bx
        call mdraw
        jmp .key
.show:  mov ax,[sel]                    ; the mtab entry of the selection
        mov cl,11
        mul cl
        add ax,mtab
        mov si,ax
        mov ah,0
        mov al,[si]
        mov [mode],ax
        call showone
        jc .err
        cmp byte [silent],1             ; /S: no key wait after the mode
        je .sd
        xor ah,ah
        int 0x16
.sd:    call fmt1                       ; status line: last result
        mov di,stat
        mov si,s_last
        call rcpyz
        mov si,tbuf
        call rcpy
        mov si,s_sep2
        call rcpyz
        push di
        call fmt2
        pop di
        mov si,tbuf
        call rcpy
        mov byte [di],0
        jmp .draw
.err:   mov di,stat
        mov si,s_m
        call rcpyz
        mov al,[mode]
        call bhex2
        mov al,'h'
        stosb
        mov si,s_colon0
        call rcpyz
        mov si,[emsg]
        call rcpyd
        mov byte [di],0
        jmp .draw
.quit:  call mode3
        mov ax,0x4C00
        jmp vexit

mdraw:  ; whole menu screen
        push es
        mov ax,0xB800
        mov es,ax
        xor di,di
        mov ax,0x0720
        mov cx,80*25
        rep stosw
        mov ax,ds
        mov es,ax                       ; the row buffer tbuf is in the data segment
        mov si,s_mt1
        mov dx,0x0002
        mov bl,0x0F
        call wtext
        mov si,s_mt2
        mov dx,0x0102
        mov bl,0x07
        call wtext
        ; keep the selection visible
        mov ax,[sel]
        cmp ax,[top]
        jae .t1
        mov [top],ax
.t1:    mov bx,[top]
        add bx,LROWS
        cmp ax,bx
        jb .t2
        sub ax,LROWS-1
        mov [top],ax
.t2:    xor cx,cx                       ; screen row index
.r:     mov bx,[top]
        add bx,cx
        cmp bx,[ecnt]
        jae .rd
        push cx
        mov di,tbuf                     ; "  12h   640x480x16 graphics"
        mov al,' '
        stosb
        stosb
        mov ax,bx
        mov cl,11
        mul cl
        add ax,mtab
        mov si,ax
        mov ah,0
        mov al,[si]                     ; mode
        call bhex2
        mov al,'h'
        stosb
        mov al,' '
        stosb
        stosb
        stosb
        mov ax,[si+2]                   ; xres
        movzx eax,ax
        call bdec
        mov al,'x'
        stosb
        mov ax,[si+4]                   ; yres
        movzx eax,ax
        call bdec
        mov al,'x'
        stosb
        movzx eax,byte [si+6]           ; colours
        call bdec
        push si
        cmp byte [si+1],0
        jne .mg
        mov si,s_text
        jmp .mt
.mg:    mov si,s_gfx
.mt:    call cpy
        pop si
.pad:   cmp di,tbuf+28
        jae .pe
        mov al,' '
        stosb
        jmp .pad
.pe:    xor al,al
        stosb
        pop cx
        push cx
        mov dh,cl
        add dh,LTOP
        mov dl,2
        mov bl,0x07
        mov ax,[top]
        add ax,cx
        cmp ax,[sel]
        jne .nh
        mov bl,0x70
.nh:    mov si,tbuf
        call wtext
        pop cx
        inc cx
        cmp cx,LROWS
        jb .r
.rd:    ; position indicator and status line
        mov di,tbuf
        mov si,s_m
        call cpy
        mov ax,[sel]
        mov cl,11
        mul cl
        add ax,mtab
        mov si,ax
        mov al,[si]                     ; the selected mode, in hex
        call bhex2
        mov al,'h'
        stosb
        mov si,s_ent
        call cpy
        movzx eax,word [sel]
        inc eax
        call bdec
        mov si,s_of
        call cpy
        movzx eax,word [ecnt]
        call bdec
        mov si,s_close
        call cpy
        xor al,al
        stosb
        mov si,tbuf
        mov dx,(LTOP+LROWS+1)*256+2
        mov bl,0x07
        call wtext
        mov si,stat
        mov dx,0x1802
        mov bl,0x0A
        call wtext
        pop es
        ret

; wtext, wtextm: SI zero-terminated text, DH row, DL column, BL attribute, into an 80-column text
; screen: at B800h, or (wtextm) in the text segment of the mode shown. SI ends after the zero.
; Clobbers AX, CX, DI.
wtextm: push es
        mov es,[tseg]
        jmp wtext.go
wtext:  push es
        mov ax,0xB800
        mov es,ax
.go:
        movzx ax,dh
        imul ax,ax,80
        movzx cx,dl
        add ax,cx
        shl ax,1
        mov di,ax
        mov ah,bl
.l:     lodsb
        or al,al
        jz .e
        stosw
        jmp .l
.e:     pop es
        ret

rcpy:   lodsb                           ; copy zero-terminated SI to DI (without the zero)
        or al,al
        jz .r
        stosb
        jmp rcpy
.r:     ret
rcpyz:  jmp rcpy                        ; zero-terminated, like rcpy
rcpyd:  lodsb                           ; copy '$'-terminated SI to DI (the emsg strings)
        cmp al,'$'
        je .r
        stosb
        jmp rcpyd
.r:     ret

rwait:  push es
        push bx
        xor ax,ax
        mov es,ax
        mov bx,[es:0x46C]
.w:     mov ah,1                        ; a key waiting?
        int 0x16
        jz .n
        xor ah,ah
        int 0x16
        cmp al,27
        je .x
.n:     mov ax,[es:0x46C]
        sub ax,bx
        cmp ax,9
        jb .w
        xor al,al
.x:     pop bx
        pop es
        ret

beep:   ; 1 kHz on the PC speaker for about 0.15 s (PIT channel 2)
        cmp byte [robot],1              ; /R: no beep
        jne .b
        ret
.b:     push es
        mov al,0xB6
        out 0x43,al
        mov ax,1193
        out 0x42,al
        mov al,ah
        out 0x42,al
        in al,0x61
        or al,3
        out 0x61,al
        xor ax,ax
        mov es,ax
        mov bx,[es:0x46C]
        add bx,3
.w:     cmp bx,[es:0x46C]
        jne .w
        in al,0x61
        and al,0xFC
        out 0x61,al
        pop es
        ret

; mode3: back to the switches and scan lines the tool found (0040:0088h, 0040:0089h), then mode 03h.
; AH=12h BL=30h sets the switch nibble for 200 and 350 lines and has no call that puts it back
; (B12.30-1), so the two bytes saved at the start are written back before the mode set.
mode3:  push es
        push word 0x0040
        pop es
        mov ax,[bda88]
        mov [es:0x0088],ax
        pop es
        mov ax,3
        int 0x10
        ret

efail:  push dx
        call mode3
        mov dx,s_mode
        call dputs
        mov al,[mode]
        call dhex2
        mov dx,s_colon
        call dputs
        pop dx
        call dputs
        mov dx,s_crlf
        call dputs
        mov ax,0x4C01
        jmp vexit

; ---------------------------------------------------------------- text formatting into tbuf
fmt1:   ; "Mode 07h  720x400x2 text"
        push es
        mov ax,ds
        mov es,ax                       ; stosb below writes tbuf in the data segment
        mov di,tbuf
        mov si,s_m
        call cpy
        mov al,[mode]
        call bhex2
        mov al,'h'
        stosb
        mov al,' '
        stosb
        stosb
        movzx eax,word [xres]
        call bdec
        mov al,'x'
        stosb
        movzx eax,word [yres]
        call bdec
        mov al,'x'
        stosb
        movzx eax,byte [ncol]
        call bdec
        cmp byte [kind],0
        jne .g
        mov si,s_text
        call cpy
        jmp .z
.g:     mov si,s_gfx
        call cpy
.z:     xor al,al
        stosb
        pop es
        ret
fmt2:   ; "70.1 Hz  31.5 kHz  449 lines total"
        push es
        mov ax,ds
        mov es,ax
        mov di,tbuf
        movzx eax,word [hz]
        call bdec10
        mov si,s_hz
        call cpy
        movzx eax,word [khz]
        call bdec10
        mov si,s_khz
        call cpy
        movzx eax,word [vtot]
        call bdec
        mov si,s_lines
        call cpy
        xor al,al
        stosb
        pop es
        ret
fmt3:   ; the key line of the info box: "Press any key" (one mode), "Any key: back to the list"
        ; (/I) or "Any key = next mode, Esc = stop" (/A and /R)
        push es
        mov ax,ds
        mov es,ax
        mov di,tbuf
        cmp byte [allm],1
        je .a
        cmp byte [allm],2
        jne .s
        mov si,s_back
        jmp .c
.a:     mov si,s_next
        jmp .c
.s:     mov si,s_key
.c:     call cpy
        xor al,al
        stosb
        pop es
        ret
cpy:    lodsb
        or al,al
        jz .r
        stosb
        jmp cpy
.r:     ret
bhex2:  push ax
        shr al,4
        call .n
        pop ax
        and al,15
.n:     add al,'0'
        cmp al,'9'
        jbe .o
        add al,7
.o:     stosb
        ret
bdec:   push ebx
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
        stosb
        loop .p
        pop edx
        pop ecx
        pop ebx
        ret
bdec10: xor edx,edx
        mov ebx,10
        div ebx
        push dx
        call bdec
        mov al,'.'
        stosb
        pop ax
        add al,'0'
        stosb
        ret

; ---------------------------------------------------------------- refresh measurement (PIT ch0)
rdcnt:  xor al,al
        out 0x43,al
        in al,0x40
        mov ah,al
        in al,0x40
        xchg al,ah
        ret
pupd:   push ax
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
waitvr: mov dword [pwt],0
        mov dx,[statusp]                ; 3DAh colour, 3BAh mono (MISC bit 0)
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

; Refresh: PIT channel 0 in mode 2, 30 frames between rising edges of the status port's bit 3,
; Hz x 10 = 1193182 * 10 / median counts per frame. Line frequency: Hz times the CRTC vertical
; total (CR06, CR07 bits 0/5, S3 CR5E bit 0, plus 2), read at the port MISC bit 0 selected.
measure:
        mov word [vfrn],0
        mov word [hz],0
        mov word [khz],0
        pushf
        cli
        mov al,0x34                     ; ch0 mode 2, same 18.2 Hz rate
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
        mov word [vfrn],1
        mov cx,30
.l:     call waitvr
        jc .zd
        add di,4
        mov eax,[pel]
        mov [di],eax
        inc word [vfrn]
        loop .l
        pop di
        call vmedian                    ; median frame period: robust against one long interrupt
        or eax,eax
        jz .z
        mov ecx,eax
        mov eax,11931820                ; Hz*10 = 1193182 * 10 / counts per frame
        xor edx,edx
        div ecx
        mov [hz],ax
.z:     cmp byte [vflag],1              ; /V keeps mode 2 for its call timing (vdone restores)
        je .z3
        pushf
        cli
        mov al,0x36                     ; ch0 back to mode 3
        out 0x43,al
        xor al,al
        out 0x40,al
        out 0x40,al
        popf
.z3:    ; vertical total from the CRTC at [crtcp] (incl. S3 CR5E bit 0) -> line frequency
        mov dx,[crtcp]
        mov al,0x38                     ; CR38, CR39 as found, back after CR5E (issue #225)
        out dx,al
        inc dx
        in al,dx
        mov ah,al
        mov al,0x38
        push ax
        dec dx
        mov al,0x39
        out dx,al
        inc dx
        in al,dx
        mov ah,al
        mov al,0x39
        push ax
        dec dx
        mov ax,0x4838
        out dx,ax
        mov ax,0xA539
        out dx,ax
        mov al,6
        out dx,al
        inc dx
        in al,dx
        movzx bx,al
        dec dx
        mov al,7
        out dx,al
        inc dx
        in al,dx
        dec dx
        test al,1
        jz .v1
        add bx,0x100
.v1:    test al,0x20
        jz .v2
        add bx,0x200
.v2:    mov al,0x5E
        out dx,al
        inc dx
        in al,dx
        dec dx
        mov cl,al
        pop ax                          ; CR39, then CR38 back as found
        out dx,ax
        pop ax
        out dx,ax
        test cl,1
        jz .v3
        add bx,0x400
.v3:    add bx,2
        mov [vtot],bx
        movzx eax,word [hz]             ; kHz*10 = Hz*10 * lines / 1000
        movzx ebx,bx
        imul eax,ebx
        xor edx,edx
        mov ebx,1000
        div ebx
        mov [khz],ax
        ret
.zd:    pop di                          ; timeout inside the frame loop
        jmp .z

; ---------------------------------------------------------------- /V helpers and exit
vexit:  push ax                         ; AX = exit code (AH=4Ch on entry)
        mov bx,1
        mov ah,0x68                     ; commit a redirected log
        int 0x21
        call vdone                      ; close the /V log
        mov ah,0x0D                     ; SMARTDRV: the log and <TOOL>.DBG
        int 0x21
        pop ax
        int 0x21

; /V debug log (shared with VBESHOW, VALIDATE and S3TESTS)
%include "vdebug.inc"

; ---------------------------------------------------------------- DOS output
dputs:  mov ah,9
        int 0x21
        ret
dputz:  push si
        mov si,dx
.l:     lodsb
        or al,al
        jz .e
        mov dl,al
        mov ah,2
        int 0x21
        jmp .l
.e:     pop si
        ret
dhex2:  push ax
        shr al,4
        call .n
        pop ax
        and al,15
.n:     add al,'0'
        cmp al,'9'
        jbe .o
        add al,7
.o:     mov dl,al
        push ax
        mov ah,2
        int 0x21
        pop ax
        ret

; ---------------------------------------------------------------- data
s_use   db TOOL,' ',VERSION,' - standard video mode viewer: ',TITLE,13,10
        db '  ',TOOL,'               list the ',NMODES,' modes with resolution and colour depth',13,10
        db '  ',TOOL,' mode [/S]     show one mode; mode in hex: 0D, 0x0D or 0Dh; any key returns',13,10
        db '  ',TOOL,' /A [/S]       every mode in turn: beep when shown,',13,10
        db '                        any key = next mode, Esc = stop, summary at the end',13,10
        db '  ',TOOL,' /R [/S]       robot: as /A, each mode about 0.5 s, no keys (Esc stops); for',13,10
        db '                        logs of every mode switch, e.g. ',TOOL,' /R /V > ',TOOL,'.LOG',13,10
        db '  ',TOOL,' /I [/S]       interactive: arrows select a mode, Enter shows it,',13,10
        db '                        any key returns to the list, Esc quits',13,10
        db '  /V                    debug log: ROM version, BIOS calls, registers and timing in ',TOOL,'.DBG',13,10
        db '  /S                    silent: no key waits',13,10
        db '  /B                    the attribute charts with blinking off (bright backgrounds)',13,10
        db '  /H, /?, /HELP         this help',13,10
        db 'Each mode shows a test pattern (checker in text modes, 16 bars in graphics modes)',13,10
%if SCANSEL = 0
        db '(02h, 03h: attribute and cursor chart)',13,10
%else
        db '(02h, 03h, 07h: attribute and cursor chart, ninth dot in the 720 pixel modes)',13,10
%endif
%if SCANSEL = 1
        db '(0Fh: its four pixel values as bars)',13,10
%endif
        db 'with an info box centred on the screen (mode, resolution, measured refresh, line',13,10
        db 'frequency, total lines, and the key that follows), then the result line on return:',13,10
        db 'mode, resolution, measured refresh, line frequency and total lines; any key returns.',13,10
        db 'All standard modes are at most 31.5 kHz and 70 Hz, safe for every VGA monitor.',13,10
        db 'CGASHOW: 00h-06h, text at 200 lines; EGASHOW: 00h-03h, 07h at 350 lines and 0Dh-10h;',13,10
        db 'VGASHOW: 00h-03h, 07h at 400 lines and 11h-13h.',13,10,'$'
s_vname db TOOL,'.DBG',0
s_vnomem db TOOL,' ',VERSION,': not enough memory for the /V debug buffer, /V ignored.',13,10,'$'
s_bad   db TOOL,' ',VERSION,': bad argument.',13,10,13,10,'$'
s_badmode db 'not one of the modes ',TOOL,' shows (',TOOL,' with no argument lists them)$'
s_list  db 13,10,'Mode  Resolution',13,10,'$'
s_crlf  db 13,10,'$'
s_mode  db TOOL,' ',VERSION,': mode $'
s_colon db ': $'
s_ver   db TOOL,' ',VERSION,': $'
s_m     db 'Mode ',0
s_text  db ' text',0
s_gfx   db ' graphics',0
s_hz    db ' Hz  ',0
s_khz   db ' kHz  ',0
s_lines db ' lines total',0
s_key   db 'Press any key',0
s_back  db 'Any key: back to the list',0
s_next  db 'Any key = next mode, Esc = stop',0
s_sep   db ', $'
s_sep2  db ', ',0
s_crlf0 db 13,10,0
s_colon0 db ': ',0
s_skip  db ', skipped',13,10,0
s_stopped db 'Stopped with Esc.',13,10,0
s_res   db TOOL,' ',VERSION,' /A results:',13,10,'$'
s_resr  db TOOL,' ',VERSION,' /R results:',13,10,'$'
s_mt1   db TOOL,' ',VERSION,' - ',TITLE,0
s_mt2   db 'Up/Down/PgUp/PgDn/Home/End select, Enter show, Esc quit',0
s_last  db 'Last: ',0
s_ent   db ' (',0
s_of    db ' of ',0
s_close db ')',0

; the charts: column, row, text, 0; FFh ends the list
mtexts  db 5,1,'Monochrome attributes, mode 07h',0
        db 5,2,'Attribute',0
        db 27,2,'Bit 7 = 0',0
        db 0xFF,0xFF
ctexts  db 5,1,'Colour attributes, each as its hex value',0
        db 5,2,'Bit 7 = 0',0
        db 0xFF,0xFF
ntexts  db 5,15,'C4h, CDh and DBh join (C0h-DFh: the ninth dot repeats the eighth):',0
        db 5,18,'5Fh does not (the ninth dot is background):',0
        db 0xFF,0xFF
btexts  db 5,21,'The cursor, in the shape the BIOS set, blinks here: [ ]',0
        db 0xFF,0xFF
MCUR    equ 21*256+58                   ; row and column of the cell between the last two brackets
s_bon   db 'Bit 7 = 1: blinking',0
s_boff  db 'Bit 7 = 1: bright background (/B)',0
; the attributes, bit 7 = 0: value, name; FFh ends the list
mattrs  db 0x07,'normal',0
        db 0x0F,'bright',0
        db 0x01,'underlined',0
        db 0x09,'bright underlined',0
        db 0x70,'reverse',0
        db 0x00,'invisible',0
        db 0x08,'DAC entry 10h',0
        db 0xFF
s_br1   db '[',0
s_smp   db 'Sample gjpqy'
SMPLEN  equ $-s_smp
        db 0
s_br2   db ']',0
; the ninth dot rows: character, offset in the text segment; 0 ends the list
mruns   dw 0xC4,(16*80+5)*2, 0xCD,(16*80+29)*2, 0xDB,(16*80+53)*2, 0x5F,(19*80+5)*2, 0
noblink db 0
mattr   db 0                            ; chart: the attribute of the row or cell
%if SCANSEL = 1
; mode 0Fh: the pixel values of the bars, and their labels, each centred in 20 cells (drawline starts
; at cell 1)
mvals   db 0,1,4,5
s_mbar  db '     0 black             1 normal           4 blinking           5 bright     ',0
%endif

silent  db 0
allm    db 0
robot   db 0
vreq    db 0
bda88   dw 0                            ; 0040:0088h-0089h at the start (mode3)
lastkey db 0
mode    dw 0
emsg    dw 0
entp    dw 0
mnum    dw 0
rptr    dw 0
kind    db 0
ncol    db 0
crtcp   dw 0
statusp dw 0
xres    dw 0
yres    dw 0
bpline     dw 0
tseg    dw 0
hz      dw 0
khz     dw 0
vtot    dw 0
pprev   dw 0
ln      db 0                            ; info box: the line being drawn (0-2)
ncols   dw 0                            ; oline text mode: the BDA columns
pcol    db 0                            ; putpix: the colour
pmask   db 0                            ; putpix: the saved sequencer map mask
grow    db 0                            ; drawline: the glyph row being plotted
tx      dw 0
ty      dw 0
tw      dw 0
tch     dw 0
align 4
font    dd 0
pel     dd 0
pwt     dd 0
t0      dd 0
tbuf    times 96 db 0
pat     times 320 db 0
ppat    times 80 db 0                   ; gfxfill: one plane's bytes of a planar line
section .bss
rbuf    resb 4096
stat    resb 100
ecnt    resw 1
sel     resw 1
top     resw 1
