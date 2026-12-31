; NEXTNAME.COM - the name of the next results archive in RESULTS, from the chip on the card (DOS, 386+)
;
; Purpose
;   RUNTESTS.BAT packs each test run into its own archive, and never overwrites an earlier one:
;     RESULTS\<code>_<rev>\<CR2D>_<CR2E>_<CR2F>\<nnn>.ZIP      RESULTS\764P_00\88_11_02\001.ZIP
;   NEXTNAME finds that name. <code> is the chip code from the card (chipfind, chip.inc), <rev> the PCI
;   revision (configuration byte 08h), then the chip's ID registers CR2D, CR2E and CR2F, all in two hex
;   digits, and <nnn> is one more than the highest number already in that folder (001 when there is
;   none). When the PCI subsystem ID (configuration register 2Ch) names a board maker, that is when its
;   vendor half is not 0, FFFFh or S3's own 5333h, there is one more folder, <vendor><ID>, and the name
;   starts with the ID, the half that tells one board of the maker from another:
;     RESULTS\775_06\89_01_06\10B41234\1234_001.ZIP
;   The Trio64 and the Trio64V+ have no such register and read 0 (T64-ID-1).
;   WRENCH.EXE names its logs the same way below wresults (sp_next_log in src/tools/wrench/bench.c): change
;   the two together.
;   It makes the folders that are not there. When no chip is found there is nothing to read and
;   the folder is RESULTS\UNKNOWN. Archives of the older forms, RESULTS\<code>_<nnn>.ZIP and
;   RESULTS\<code>\<CR2F>\<nnn>.ZIP (both until 31 December 2026), do not count.
;   It writes the name to ZIPNAME.BAT as "set ZIPNAME=RESULTS\764P_00\88_11_02\004.ZIP", which
;   RUNTESTS runs with CALL (a .COM program cannot set its caller's environment; and the batch file
;   has another name than this program, as DOS runs NEXTNAME.COM before a NEXTNAME.BAT).
;   An old ZIPNAME.BAT is deleted first, so a failed NEXTNAME leaves none behind.
;   /R is RUNTESTS' gate, as WRENCH's (issue #502): the run is only for our ROM, so with /R NEXTNAME
;   names nothing unless the video ROM at C000h is ours: AA55h at C000:0000 and the build line of
;   our sign-on, "Build reinVGA-<version>-<sha>", in the image (romidtx, romid.inc, as PROFILER's
;   rom.ours). Nothing of any other ROM is printed. Without /R the ROM is not looked at.
;
; Chip codes: chipcode in chip.inc (764X, 764P, 764, 765, 775, 785, 755, 732, 767, 3D, 3D2X, M65, 325,
; and UNKNOWN when there is no chip, where chipcode gives NONE, which PROFILER prints).
;
; Usage
;   NEXTNAME          the tool version, the chip, then the name; writes ZIPNAME.BAT
;   NEXTNAME /R       the same, only when the video ROM is ours (RUNTESTS)
;   NEXTNAME /H, /?   this help
;   Exit code 0 when ZIPNAME.BAT was written; 1 when the folder already holds 999.ZIP or cannot be
;   made, when ZIPNAME.BAT cannot be written, or on an unknown option; 2 with /R when the ROM is not
;   ours (no ZIPNAME.BAT, no folder made). Only files named exactly <three digits>.ZIP count.
;
; Emulator test: t_nextname in src/emu/tests.py: the first name (001), the next after the highest
;   (with names that do not count beside them, the older forms and another board's folder too), the code,
;   PCI revision and CR2D-CR2F of the modelled chip, the folders made, one that cannot be made refused with exit 1, a stale
;   ZIPNAME.BAT deleted, 999 refused with exit 1, ZIPNAME.BAT committed (AH=68h) and closed;
;   /R names the same with our ROM and refuses with exit 2 (no ZIPNAME.BAT) a ROM without our
;   build line or without AA55h, which NEXTNAME without /R still names.
;
bits 16
org 0x100
cpu 386
%include "version.inc"

start:  cld
        mov si,0x81
.op:    lodsb
        cmp al,13
        je run
        cmp al,' '
        je .op
        cmp al,9
        je .op
        cmp al,'/'
        je .sw
        cmp al,'-'
        jne bad
.sw:    lodsb
        or al,0x20
        cmp al,'h'
        je help
        cmp al,'?'
        je help
        cmp al,'r'
        jne bad
        mov byte [needrom],1
        jmp .op
bad:    mov si,s_use                    ; an unknown option: the help, exit 1
        call puts
        mov al,1
        jmp quit

help:   mov si,s_use
        call puts
        xor al,al
        jmp quit

run:    mov si,s_title
        call puts
        mov ah,0x41                     ; an old ZIPNAME.BAT must not name an old archive
        mov dx,s_bat
        int 0x21                        ; CF when there is none: nothing to do
        cmp byte [needrom],0
        je .any
        call romours                    ; CF=1: not our ROM
        jnc .any
        mov si,s_notours
        call puts
        mov al,2
        jmp quit
.any:   mov ah,0x1A                     ; the DTA here, away from the command tail at 80h
        mov dx,dta
        int 0x21
        call chipfind                   ; CF=1: [chip] = CHIP_NONE
        call chipcode
        cmp byte [chip],CHIP_NONE       ; UNKNOWN for chipcode's NONE
        jne .code
        mov si,s_unknown
.code:  mov [codep],si
        mov si,s_chip                   ; "chip: <name> (CR2F xxh), code <code>"
        call puts
        call chipname
        mov ah,9
        int 0x21
        cmp byte [chip],CHIP_NONE
        je .nocr
        mov di,s_cr2fh
        mov al,[chipcr2f]
        call phex
        mov si,s_cr2f
        call puts
.nocr:  mov si,s_code
        call puts
        mov si,[codep]
        call puts
        mov si,s_crlf
        call puts

        mov di,pattern                  ; RESULTS\<code>_<rev>\<CR2D>_<CR2E>_<CR2F>, each folder made when not there
        mov si,s_dir
        call cpy
        call mkd
        mov al,'\'
        stosb
        mov si,[codep]
        call cpy
        cmp byte [chip],CHIP_NONE       ; no chip: no revision and no ID, RESULTS\UNKNOWN
        je .dirs
        mov al,'_'
        stosb
        mov al,[chiprev]
        call phex
        call mkd
        mov al,'\'
        stosb
        mov al,[chipcr2d]               ; 88_11_02: eight characters, the most a DOS name has
        call phex
        mov al,'_'
        stosb
        mov al,[chipcr2e]
        call phex
        mov al,'_'
        stosb
        mov al,[chipcr2f]
        call phex
        call subsys                     ; [subid] = the PCI subsystem ID when it names a maker, else 0
        cmp dword [subid],0
        je .dirs
        call mkd
        mov al,'\'
        stosb
        mov ax,[subid]                  ; <vendor><ID>: eight characters, no room for a '_'
        call phex4
        mov ax,[subid+2]
        call phex4
.dirs:  call mkd
        mov ax,0x4300                   ; the folder must be there now: ZIP packs into it after the whole run
        mov dx,pattern
        int 0x21
        jc nodir
        test cl,0x10
        jz nodir
        mov al,'\'
        stosb
        mov [nameat],di                 ; the name part, nnn.ZIP
        cmp dword [subid],0
        je .plain
        mov ax,[subid+2]                ; the name starts with <ID>_
        call phex4
        mov al,'_'
        stosb
.plain: mov [numat],di                  ; the number, nnn.ZIP
        mov si,s_wild
        call cpy
        mov byte [di],0
        xor bp,bp                       ; the highest number found
        mov ah,0x4E
        xor cx,cx                       ; normal files
        mov dx,pattern
        int 0x21
.find:  jc .found
        call numof
        jc .next
        cmp ax,bp
        jbe .next
        mov bp,ax
.next:  mov ah,0x4F
        int 0x21
        jmp .find

.found: inc bp
        cmp bp,999
        ja full
        mov di,[numat]                  ; pattern -> the folder's nnn.ZIP
        mov ax,bp
        mov bl,100
        div bl                          ; AL = hundreds, AH = tens and units
        add al,'0'
        stosb
        mov al,ah
        aam                             ; AH = tens, AL = units
        add ax,'00'
        xchg al,ah
        stosw
        mov si,s_zip
        call cpy
        mov ax,0x0A0D
        stosw
        mov [lineend],di

        mov ah,0x3C                     ; ZIPNAME.BAT: "set ZIPNAME=RESULTS\..." CR LF
        xor cx,cx
        mov dx,s_bat
        int 0x21
        jc nowrite
        mov bx,ax
        mov ah,0x40
        mov dx,s_set
        mov cx,[lineend]
        sub cx,dx
        int 0x21
        jc .close
        cmp ax,cx
        jne .close
        mov ah,0x68                     ; commit, then close
        int 0x21
        mov ah,0x3E
        int 0x21
        jc nowrite
        mov si,s_next                   ; "next: RESULTS\...ZIP, in ZIPNAME.BAT"
        call puts
        mov si,[lineend]
        mov byte [si-2],0
        mov si,pattern
        call puts
        mov si,s_inbat
        call puts
        xor al,al
        jmp quit
.close: mov ah,0x3E                     ; a short write: close, delete, report
        int 0x21
        mov ah,0x41
        mov dx,s_bat
        int 0x21
nowrite:
        mov si,s_nowr
        call puts
        mov al,1
        jmp quit

nodir:  mov si,s_nodir
        jmp dirmsg
full:   mov di,[nameat]
        mov byte [di-1],0               ; the folder alone
        mov si,s_full
dirmsg: push si
        mov si,s_err
        call puts
        mov si,pattern
        call puts
        pop si
        call puts
        mov al,1

; quit: commit stdout, reset the disk and end with exit code AL.
quit:   push ax
        mov bx,1
        mov ah,0x68
        int 0x21
        mov ah,0x0D
        int 0x21
        pop ax
        mov ah,0x4C
        int 0x21

; romours: CF=0 when the video ROM at C000h is ours: AA55h at C000:0000 and our build line
; (romidtx); CF=1 otherwise. Changes AX, BX, CX, DX, SI, DI.
romours:
        push ds
        mov ax,0xC000
        mov ds,ax
        xor bl,bl
        cmp word [0],0xAA55
        jne .r
        call romidtx                    ; BL = 1 for our build line
.r:     pop ds
        cmp bl,1                        ; CF=1 when BL = 0
        ret

; subsys: [subid] = the PCI subsystem ID of the card (configuration register 2Ch: the vendor in CX, the ID in
; the high word) when the vendor is a board maker's; left 0 when it is 0, FFFFh or S3's own 5333h or cannot be
; read. Keeps DI. Changes EAX, BX, ECX.
subsys: push di
        mov bx,[chipbx]
        mov di,0x2C
        mov ax,0xB10A                   ; read configuration dword -> ECX
        int 0x1A
        pop di
        jc .no
        or ah,ah
        jnz .no
        or cx,cx
        jz .no
        cmp cx,0xFFFF
        je .no
        cmp cx,0x5333
        je .no
        mov [subid],ecx
.no:    ret

; mkd: makes the folder named at pattern, which ends at DI; one that is there stays as it is (the error is
; dropped: the caller checks the last folder). Keeps DI. Changes AX, DX.
mkd:    mov byte [di],0
        mov ah,0x39
        mov dx,pattern
        int 0x21
        ret

; numof: the find result in the DTA -> AX = its number and CF=0 when the name is exactly nnn.ZIP
; (three digits), after the <ID>_ the search asked for when there is one; CF=1 otherwise. The name may
; carry a path (only the part after the last backslash counts). Changes BX, CX, DX, SI.
numof:  mov si,dta+0x1E
        mov bx,si                       ; the start of the name
.s:     lodsb
        cmp al,'\'
        jne .n
        mov bx,si
.n:     or al,al
        jnz .s
        sub si,bx
        add bx,[numat]                  ; past the <ID>_
        sub bx,[nameat]
        add si,[nameat]
        sub si,[numat]
        cmp si,8                        ; "nnn.ZIP" and its 0
        jne .bad
        mov si,bx                       ; the first digit
        xor ax,ax
        mov cx,3
.d:     movzx dx,byte [si]
        sub dl,'0'
        cmp dl,9
        ja .bad
        imul ax,ax,10
        add ax,dx
        inc si
        loop .d
        cmp dword [si],'.ZIP'
        jne .bad
        clc
        ret
.bad:   stc
        ret

; puts: the ASCIZ string at SI to stdout (AH=40h, so "> file" gets it). Keeps BX, DI, BP.
puts:   push bx
        mov dx,si
.l:     lodsb
        or al,al
        jnz .l
        mov cx,si
        sub cx,dx
        dec cx
        mov bx,1
        mov ah,0x40
        int 0x21
        pop bx
        ret

; cpy: the ASCIZ string at SI -> [DI], without its 0; DI after it. Keeps CX, DX.
cpy:    lodsb
        or al,al
        jz .e
        stosb
        jmp cpy
.e:     ret

; phex4: AX -> four upper-case hex digits at [DI], DI += 4.
phex4:  push ax
        mov al,ah
        call phex
        pop ax
; phex: AL -> two upper-case hex digits at [DI], DI += 2.
phex:   push ax
        shr al,4
        call .nib
        pop ax
        and al,0x0F
.nib:   cmp al,10
        jb .d
        add al,7
.d:     add al,'0'
        stosb
        ret

%include "chip.inc"
%include "romid.inc"

s_title db 'NEXTNAME ',VERSION,13,10,0
s_chip  db 'chip: ',0
s_cr2f  db ' (CR2F '
s_cr2fh db '00h)',0
s_code  db ', code ',0
s_crlf  db 13,10,0
s_dir   db 'RESULTS',0
s_unknown db 'UNKNOWN',0
s_wild  db '???.ZIP',0
s_zip   db '.ZIP',0
s_bat   db 'ZIPNAME.BAT',0
s_next  db 'next: ',0
s_inbat db ', in ZIPNAME.BAT',13,10,0
s_nowr  db 'NEXTNAME: ZIPNAME.BAT could not be written',13,10,0
s_err   db 'NEXTNAME: ',0
s_full  db ' already holds number 999; move the archives out first',13,10,0
s_nodir db ' is not a folder and could not be made',13,10,0
s_notours db 'NEXTNAME: the video ROM at C000h is not the reinVGA ROM (no "Build reinVGA-" line);',13,10
        db 'the test run is only for it',13,10,0
s_use   db 'NEXTNAME ',VERSION,' - the name of the next results archive,',13,10
        db '  RESULTS\<code>_<rev>\<CR2D>_<CR2E>_<CR2F>\<nnn>.ZIP, as RESULTS\765_54\88_11_54\001.ZIP',13,10
        db '  (when the PCI subsystem ID names a maker: ...\<vendor><ID>\<ID>_<nnn>.ZIP)',13,10
        db '  NEXTNAME      finds the chip and the highest <nnn> in its folder (made if needed), then',13,10
        db '                writes ZIPNAME.BAT: set ZIPNAME=<folder>\<nnn+1>.ZIP (001 when none)',13,10
        db '  NEXTNAME /R   the same, only when the video ROM at C000h is ours (RUNTESTS)',13,10
        db '  NEXTNAME /H   this help',13,10
        db 'Codes: 764X (Trio64, CR2F 20h), 764P (CR2F 02h), 764, 765, 775, 785 (V2/GX),',13,10
        db '       755 (PCI 8900h), 732, 767, 3D, 3D2X, M65, 325, UNKNOWN (no chip).',13,10
        db 'Exit 0 when ZIPNAME.BAT was written, 1 otherwise (999 reached, no folder, a write error),',13,10
        db '2 with /R when the ROM is not ours.',13,10,0

needrom db 0
codep   dw 0
nameat  dw 0
numat   dw 0
subid   dd 0                            ; the PCI subsystem ID, 0 = none that names a maker
lineend dw 0
dta     times 64 db 0
s_set   db 'set ZIPNAME='
pattern times 64 db 0
