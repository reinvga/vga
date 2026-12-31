; DACSOAK.COM - soak test of palette transfers: DAC writes and reads, by the BIOS and by port (DOS, 386+)
;
; Purpose
;   Counts palette entries that go wrong when the DAC is written or read many times, to find which
;   access pattern a card gets wrong and what cures it. VALIDATE found one DAC entry wrong once in
;   3 of 18 runs on the Hercules Terminator 64 (86C765, PCI rev 54h) and in none of 71 runs on the
;   other boards: twice a read (right when read again, runs 765_031 and 765_034), once a stored value
;   (run 765_043, 'AX=101B grey summing vs IBM': entry 17h held 14 14 14, the grey of entry 16h, in
;   two reads). AX=101Bh reads and writes entry by entry, so each entry's read follows the write of
;   the entry before; the block calls do not mix the two. This tool runs the ROM's calls and the same
;   port accesses without the BIOS, with a pause at one place or the other, and in two blocks.
;   The public sources ask for no more than this: three accesses an entry, not mixed (V+ 16.6,
;   DAC_RD_AD and DAC_WR_AD), the screen off against snow (V+ 16.6 DAC_DATA) and 240 ns between two
;   accesses of the data port (Ferraro 8.3, "PEL Data Register"). The time an access takes is printed.
;
;   It runs only with our own ROM in the card (romid.inc): what a card does under its own BIOS is
;   not measured on the clean side (AGENTS.md, "Cleanroom implementation").
;
;   The tests, in this order, each /N rounds in mode 13h. C is the IBM 256-colour palette
;   (VGATEST DAC.COL, vgaref.inc), I the same with every bit inverted. "Start" is what the DAC holds
;   before the access under test, so that an access that is lost shows:
;      1 Read a block, screen on            start C; 768 reads
;      2 Read a block, screen off           start C; 768 reads with SR01 bit 5 = 1
;      3 Write a block                      start I; REP OUTSB of C
;      4 BIOS mode set 13h                  start I; AX=0013h loads C
;      5 BIOS AX=1012h, 256 entries         start I; writes C
;      6 BIOS AX=101Bh, 256 entries         start C; leaves the greys of C (30R+59G+11B+50)/100
;      7 Entry by entry                     start C; read index, 3 reads, write index, 3 writes of the
;                                           values inverted, as AX=101Bh does it: leaves I
;      8 Entry by entry, pause after write  as 7, PAUSE after the 3 writes, before the next read index
;      9 Entry by entry, pause before read  as 7, PAUSE after the read index, before the 3 reads
;     10 Two blocks                         start C; 768 reads, then 768 writes of the values inverted
;     11 BIOS mode set 12h, then 13h       start I; read back with the screen on
;     12 BIOS 12h, 13h, then AX=101Bh      start I; the greys of C, read back with the screen on
;     13 BIOS 12h, 13h, screen off         as 11, read back with the screen off
;     14 BIOS 13h in 13h, screen on        as 4, read back with the screen on
;     15 BIOS 12h, 13h, then write a block start I; C by the mode set, then REP OUTSB of I; screen on
;     16 16 reads after 12h, 13h; 13h, 16  mode set 12h, then 13h, 16 reads of the block; 13h again, 16
;                                          reads; screen on: does a bad state last, does 13h end it
;   11 and 12 are what VALIDATE does before its checks: all three errors came right after a change from
;   12h to 13h, where test 4 sets 13h in 13h. 4, 11, 13 and 14 are the two mode changes, each with the
;   screen on and off.
;   PAUSE is 4 writes to port 80h, about 4 us on an ISA or PCI PC (src/assembly.md).
;   Where the start is C it is read back first; a start that is wrong is loaded again and counted, so
;   an error of the load is not taken for one of the test. Then entries 0-247 are read back, with the
;   screen off (on in 11, 12 and 14 to 16), and compared, the greys within 1 (248-255 are 0 in IBM's
;   table and not compared, as in VALIDATE). After a difference the block is read up to 7 times more:
;   right once, the DAC is right and the read was wrong; never right, and two reads after each other the
;   same, the DAC holds a wrong value; never right and never the same, it is not known. One more read
;   is not enough: after 12h, 13h on the Hercules 16 % of the reads go wrong (SOAK11.LOG, 29 December
;   2026).
;
; What the counts say
;   7 (and 6) wrong, 10 clean      the change from writing to reading is what the card gets wrong
;   8 clean, 7 and 9 wrong         the last write needs time before the next read index
;   9 clean, 7 and 8 wrong         the read index needs time before the first read
;   3, 4 or 5 wrong as well        a plain block write goes wrong: not a matter of AX=101Bh
;   11 or 12 wrong, 4 and 6 clean  the change of mode is what upsets the DAC, or the time after it
;   1 or 2 wrong                   reads alone go wrong; 1 but not 2: only with the screen on
;   A count of 0 is no proof: compare tests by rounds that ran and wrong rounds found.
;
; Usage
;   DACSOAK           2000 rounds of each test, about three minutes
;   DACSOAK /N n      n rounds of each test (1-60000)
;   DACSOAK /O n      only test n (1-16); the others print no line
;   DACSOAK /F n      from test n (1-16) on; the tests before it print no line
;   DACSOAK /H, /?    this help
;   Esc stops after the round in progress; the tests not run print SKIP lines.
;   Output on stdout: "> DACSOAK.LOG" keeps it. When stdout is a file each test's lines are written and
;   committed as the test ends; on the console they are printed after the screen is back in mode 03h.
;
; Output: a line per test, "VGA  <n> <test> ....  PASS", "WARN <bits>" or "FAIL <bits>", then its counts:
;   the rounds, those that left a wrong value ("stored wrong"), those with a wrong read ("read
;   wrong"), the time of the access under test a round and, where the port accesses are known, an
;   access. After a wrong value: the entries wrong in all, and how many of them held what the entry
;   before should hold. Then the first 8 differences. Test 16 prints for each half its
;   wrong reads, the rounds by their number of wrong reads, and how often the first and the last read of
;   the 16 were wrong. The bits:
;     FAIL 0001  the DAC held a wrong value in at least one round (no read of 8 was right)
;     WARN 0002  a read was wrong and right when repeated; no stored value was wrong
;     FAIL 0008  no read of 8 was right and no two were the same: what the DAC holds is not known
;     FAIL 0004  the start palette was wrong 100 times in a row: the test was given up
;   Then "Passed: n  Failed: n  Warnings: n  Info: 0  Skipped: n". Exit code 0 when nothing failed,
;   1 otherwise, 2 when the ROM in the card is not ours.
;
; Expected on the current ROM: every test PASS in the emulator (tool.dacsoak.run). On the
;   Hercules Terminator 64 with ROM 1.0.16, 29 December 2026: tests 1 to 10 PASS with 10000 rounds
;   each; test 11 wrong in 1606 of 10000, the first wrong entry read as the one before it; test 12
;   left wrong entries in about 5096 of 10000, some with their colour from before AX=101Bh.
;   Tests 13 to 16 there (2000 rounds): 13h set in 13h is no better than after 12h, the wrong reads (about
;   one in seven) do not stop with time or with another mode set, and more go wrong with the screen off.
;   The memory clock decides (issue #571, the same day): at 49.72 MHz every start of the tool found wrong
;   rounds, at 50.11 MHz (that ROM's clock) some starts and not others. Runs of 600 starts on 31 December
;   2026: 33 and 17 bad at 50.51 MHz, none at 51.01, 51.31 and 52.50 MHz. So one clean start at 50.11 MHz
;   shows nothing: start the tool many times, and at 49.72 MHz (S3MCLK /S 49.72, then a VESA mode set, which
;   loads the clock again; tools.md) as the control.
;
bits 16
org 0x100
cpu 386
%include "version.inc"

NTESTS  equ 16
NREADS  equ 16                          ; reads after a mode set in test 16
NAGAIN  equ 7                           ; reads after a wrong one
NCMP    equ 248                         ; entries compared
NLINES  equ 8                           ; differences printed a test
LINEMAX equ 140                         ; the longest line, with room to spare
MAXLOAD equ 100                         ; loads of the start palette, at most
F_STORE equ 0x0001
W_READ  equ 0x0002
F_START equ 0x0004
F_UNSURE equ 0x0008

; a test (the table tests): its name; the start palette; the palette it must leave; the routine; the
; port accesses a round (0: not known, no time an access); its flags
T_NAME  equ 0
T_START equ 2
T_WANT  equ 4
T_OP    equ 6
T_ACC   equ 8
T_FLAGS equ 10
T_SIZE  equ 12
FL_OFF  equ 1                           ; the screen off for the access (a BIOS call does it itself)
FL_CHK  equ 2                           ; the start palette is checked first
FL_READ equ 4                           ; the routine is itself the read to compare
FL_GREY equ 8                           ; compared within 1
FL_RDON equ 16                          ; read back with the screen on
FL_RPT  equ 32                          ; test 16, its own round (round16)

; a half of test 16 (halves): the wrong reads, rounds with read 1 and with read 16 wrong, the rounds by
; their number of wrong reads (0, 1-4, 5-12, 13-15, 16)
NCLASS  equ 5
H_WRONG equ 0
H_FIRST equ 4
H_LAST  equ 6
H_CLASS equ 8
H_SIZE  equ 8 + 2 * NCLASS

section .text
start:  cld
        mov si,0x81
.op:    lodsb
        cmp al,13
        je .opd
        cmp al,'/'
        jne .op
        lodsb
        cmp al,'?'
        je help
        and al,0xDF
        cmp al,'H'
        je help
        cmp al,'N'
        je .on
        cmp al,'F'
        je .of
        cmp al,'O'
        jne bad
        call getnum
        jc bad
        cmp ax,NTESTS
        ja bad
        mov [only],ax
        jmp .op
.of:    call getnum
        jc bad
        cmp ax,NTESTS
        ja bad
        mov [first],ax
        jmp .op
.on:    call getnum
        jc bad
        cmp ax,60000
        ja bad
        mov [rounds],ax
        jmp .op
.opd:   mov ax,0x4400                   ; stdout a file? then each test's lines go out as it ends
        mov bx,1
        int 0x21
        jc .nf
        test dl,0x80
        jnz .nf
        mov byte [tofile],1
.nf:    mov word [bp_],obuf
        mov si,s_title
        call putz
        call romline                    ; BL = 1: our ROM
        cmp bl,1
        je .ours
        mov si,s_notours
        call putz
        mov byte [tofile],1
        call flush
        mov ax,0x4C02
        int 0x21
.ours:  call cardline
        movzx eax,word [rounds]
        call pdec
        mov si,s_rounds
        call putz
        call crlf
        call flush
        call tables
        mov al,0x34                     ; PIT channel 0 mode 2, full period: it counts down by 1
        call pitmode
        mov ax,0x0013
        int 0x10
        mov bx,tests
        mov cx,1
.t:     push bx
        push cx
        cmp cx,[first]
        jb .tn
        cmp word [only],0
        je .do
        cmp [only],cx
        jne .tn
.do:    mov [tno],cx
        mov [tst],bx
        cmp byte [stopped],1
        je .sk
        call runtest
        jmp .tn
.sk:    call testname
        mov si,s_skip
        call putz
        call crlf
        inc word [nskip]
        call flush
.tn:    pop cx
        pop bx
        add bx,T_SIZE
        inc cx
        cmp cx,NTESTS
        jbe .t
        mov al,0x36                     ; PIT channel 0 back to mode 3
        call pitmode
        mov ax,0x0003
        int 0x10
        cmp byte [stopped],1
        jne .sum
        mov si,s_esc
        call putz
.sum:   call crlf
        mov si,s_sum1
        call putz
        movzx eax,word [npassd]
        call pdec
        mov si,s_sum2
        call putz
        movzx eax,word [nfail]
        call pdec
        mov si,s_sum3
        call putz
        movzx eax,word [nwarn]
        call pdec
        mov si,s_sum4
        call putz
        movzx eax,word [nskip]
        call pdec
        call crlf
        mov byte [tofile],1             ; the console's held lines too
        call flush
        mov bx,1                        ; commit stdout, reset the disk (SMARTDRV)
        mov ah,0x68
        int 0x21
        mov ah,0x0D
        int 0x21
        mov ax,0x4C00
        cmp word [nfail],0
        je .x
        mov al,1
.x:     int 0x21

help:   mov dx,s_help
        mov ah,9
        int 0x21
        mov ax,0x4C00
        int 0x21
bad:    mov dx,s_bad
        mov ah,9
        int 0x21
        mov ax,0x4C01
        int 0x21

; pitmode: PIT channel 0 to the mode in AL (34h or 36h), full period. Changes AL.
pitmode:
        pushf
        cli
        out 0x43,al
        xor al,al
        out 0x40,al
        out 0x40,al
        popf
        ret

; rdcnt: PIT channel 0's count -> AX.
rdcnt:  pushf
        cli
        xor al,al
        out 0x43,al
        in al,0x40
        mov ah,al
        in al,0x40
        xchg al,ah
        popf
        ret

; getnum: the decimal number after the option letter at SI (spaces or a colon first) -> AX, SI past
; it; CF when there is none or it is 0 or over 65535.
getnum: push bx
        push cx
.s:     lodsb
        cmp al,' '
        je .s
        cmp al,':'
        je .s
        xor bx,bx
        xor cx,cx                       ; digits seen
.d:     sub al,'0'
        cmp al,9
        ja .e
        movzx ax,al
        imul bx,bx,10
        jc .bad
        add bx,ax
        jc .bad
        inc cx
        lodsb
        jmp .d
.e:     dec si
        test cx,cx
        jz .bad
        test bx,bx
        jz .bad
        mov ax,bx
        clc
        jmp .x
.bad:   stc
.x:     pop cx
        pop bx
        ret

; romline: "ROM <text>, CRC-32 xxxxxxxx" for the video ROM at C000h -> BL = 1 when it is ours
; (romid.inc), else 0.
romline:
        push ds
        mov ax,0xC000
        mov ds,ax
        call romcrc
        mov [cs:rcrc],eax
        call romidtx
        pop ds
        push si
        mov si,s_rom
        call putz
        pop si
        cmp bl,1
        jne .crc                        ; not ours: its text is not printed
        push ds
        mov ax,0xC000
        mov ds,ax
.c:     test cx,cx
        jz .d
        lodsb
        call putc_far
        dec cx
        jmp .c
.d:     pop ds
.crc:   mov si,s_crc
        cmp bl,1
        jne .x
        call putz
        mov eax,[rcrc]
        call phex8
.x:     jmp crlf

; cardline: "Card 5333:8811 rev 54", the PCI IDs and revision of the first VGA class device (INT 1Ah
; AX=B103h, class 030000h; AX=B108h, AX=B109h), which tells two boards with one chip apart. Nothing
; without a PCI BIOS or such a device.
cardline:
        mov ax,0xB103
        mov ecx,0x030000
        xor si,si
        int 0x1A
        jc .x
        test ah,ah
        jnz .x
        mov si,s_card
        call putz
        xor di,di                       ; the vendor
        call .word
        mov al,':'
        call putc
        mov di,2                        ; the device
        call .word
        mov si,s_rev
        call putz
        mov ax,0xB108
        mov di,8                        ; the revision
        int 0x1A
        mov al,cl
        call phex2
        jmp crlf
.word:  mov ax,0xB109
        int 0x1A
        mov ax,cx
        jmp phex4
.x:     ret

; tables: the inverted palette (invert) and the greys (grey) from dac_col.
tables: mov si,dac_col
        mov di,invert
        mov cx,768
.i:     lodsb
        xor al,0x3F
        stosb
        dec cx
        jnz .i
        mov si,dac_col
        mov di,grey
        mov cx,256
.g:     movzx ax,byte [si]              ; (30 R + 59 G + 11 B + 50) / 100 (Ferraro 11.11.7)
        imul ax,ax,30
        movzx bx,byte [si+1]
        imul bx,bx,59
        add ax,bx
        movzx bx,byte [si+2]
        imul bx,bx,11
        add ax,bx
        add ax,50
        mov bl,100
        div bl
        stosb
        stosb
        stosb
        add si,3
        dec cx
        jnz .g
        ret

; ---------------------------------------------------------------------------------------------
; runtest: the test at [tst], number [tno]: its rounds, then its lines.
runtest:
        xor eax,eax
        mov [bits_],ax
        mov [done],ax
        mov [nstore],ax
        mov [nread],ax
        mov [nstart],ax
        mov [nunsure],ax
        mov [nlines],ax
        mov [nent],eax
        mov [nprev],eax
        mov [counts],eax
        mov di,halves
        mov cx,2 * H_SIZE / 2
        rep stosw
        mov word [lp],lines_            ; the difference lines are kept until the result line is out
.r:     mov ax,[done]
        cmp ax,[rounds]
        jae .end
        mov bx,[tst]
        test byte [bx+T_FLAGS],FL_RPT
        jz .one
        call round16
        jmp .did
.one:   call round
.did:   test word [bits_],F_START
        jnz .end
        inc word [done]
        call esckey
        jnc .r
        mov byte [stopped],1
.end:   call scron
        jmp resline

; round: load the start palette, do the access under test, read back, compare, count.
round:  mov bx,[tst]
        mov word [tries],0
.load:  call scroff
        mov bx,[tst]
        mov si,[bx+T_START]
        call wrblock
        test byte [bx+T_FLAGS],FL_CHK
        jz .go
        mov si,[bx+T_START]             ; a wrong start: load it again
        mov dl,0
        call rdblock
        call compare
        jnc .go
        call rdblock
        call compare
        jnc .go
        inc word [nstart]
        inc word [tries]
        cmp word [tries],MAXLOAD
        jb .load
        or word [bits_],F_START
        ret
.go:    test byte [bx+T_FLAGS],FL_OFF
        jnz .off
        call scron
.off:   call rdcnt
        mov [cnt0],ax
        push bx
        call [bx+T_OP]
        call rdcnt
        pop bx
        mov cx,[cnt0]
        sub cx,ax                       ; the counter runs down
        movzx ecx,cx
        add [counts],ecx
        test byte [bx+T_FLAGS],FL_RDON
        jnz .want
        call scroff
.want:  mov si,[bx+T_WANT]
        mov dl,0
        test byte [bx+T_FLAGS],FL_GREY
        jz .t
        mov dl,1
.t:     test byte [bx+T_FLAGS],FL_READ
        jnz .cmp
        call rdblock
.cmp:   call compare
        jnc .ok
        call keep                       ; the first read's difference, for its line
        mov byte [same],0
        mov cx,NAGAIN
.again: call rdprev                     ; the block again; [same] = 1 when it equals the read before
        call compare
        jnc .rd
        dec cx
        jnz .again
        cmp byte [same],1
        je .bad
        inc word [nunsure]
        or word [bits_],F_UNSURE
        call keep
        call tally
        mov al,'U'
        jmp diffline
.rd:    inc word [nread]
        or word [bits_],W_READ
        mov al,'R'
        jmp diffline
.bad:   inc word [nstore]
        or word [bits_],F_STORE
        call keep
        call tally
        mov al,'S'
        jmp diffline
.ok:    ret

; round16: test 16: mode set 12h, 13h, NREADS reads, the mode set 13h again, NREADS reads.
round16:
        call rdcnt
        mov [cnt0],ax
        call op_12
        mov di,halves
        call reads
        call op_set
        mov di,halves + H_SIZE
        jmp reads

; reads: NREADS reads of the block, compared with C, counted in the half at DI (H_*). All of them wrong
; and the last two the same: a stored value. Changes AX, BX, CX, DX, SI.
reads:  mov si,dac_col
        mov dl,0
        xor bx,bx                       ; BX = the wrong reads
        mov byte [same],0
        mov cx,NREADS
.l:     mov byte [same],0
        call rdprev
        push di
        call compare
        pop di
        jnc .n
        inc bx
        inc dword [di+H_WRONG]
        cmp cx,NREADS
        jne .nf
        inc word [di+H_FIRST]
.nf:    cmp cx,1
        jne .n
        inc word [di+H_LAST]
.n:     dec cx
        jnz .l
        xor si,si                       ; SI = the class: 0, 1-4, 5-12, 13-15, 16 wrong reads
        test bx,bx
        jz .c
        or word [bits_],W_READ
        add si,2
        cmp bx,4
        jbe .c
        add si,2
        cmp bx,12
        jbe .c
        add si,2
        cmp bx,NREADS
        jb .c
        add si,2
        cmp byte [same],1
        jne .c
        inc word [nstore]
        or word [bits_],F_STORE
.c:     add si,di
        inc word [si+H_CLASS]
        ret

; rdprev: rbuf kept in rprev, then the DAC read into rbuf; [same] = 1 when the compared entries of both
; are equal, else as it was. Keeps all registers.
rdprev: pusha
        mov si,rbuf
        mov di,rprev
        mov cx,768 / 2
        rep movsw
        call rdblock
        mov si,rbuf
        mov di,rprev
        mov cx,NCMP * 3 / 2
        repe cmpsw
        jne .x
        mov byte [same],1
.x:     popa
        ret

; compare: entries 0 to NCMP-1 of rbuf with the palette at SI, each component within DL -> CF and
; DI = the offset of the first entry that differs (3 bytes an entry). Changes AX; keeps the rest.
compare:
        push cx
        xor di,di
        mov cx,NCMP
.e:     call entdiff
        jc .x
        add di,3
        dec cx
        jnz .e
        clc
.x:     pop cx
        ret

; entdiff: the entry at offset DI of rbuf against the palette at SI, within DL -> CF when it differs.
; Changes AX.
entdiff:
        push bx
        push cx
        mov bx,di
        mov cx,3
.c:     mov al,[rbuf+bx]
        sub al,[si+bx]
        jns .p
        neg al
.p:     cmp al,dl
        ja .bad
        inc bx
        dec cx
        jnz .c
        clc
        jmp .x
.bad:   stc
.x:     pop cx
        pop bx
        ret

; keep: the entry at DI: its offset and what was read, for diffline. Changes AX.
keep:   mov [d_off],di
        mov ax,[rbuf+di]
        mov [d_got],ax
        mov al,[rbuf+di+2]
        mov [d_got+2],al
        ret

; tally: every wrong entry of rbuf against the palette at SI (within DL): [nent], and in [nprev] those
; that hold exactly what the entry before should hold. [d_n] = this round's. Changes AX, CX, DI.
tally:  xor di,di
        mov word [d_n],0
        mov cx,NCMP
.e:     call entdiff
        jnc .n
        inc word [d_n]
        inc dword [nent]
        call isprev
        jne .n
        inc dword [nprev]
.n:     add di,3
        dec cx
        jnz .e
        ret

; isprev: ZF when the 3 bytes at rbuf+DI equal the palette's (SI) entry before DI's. Changes AX.
isprev: test di,di
        jz .no
        push bx
        lea bx,[si-3]
        mov ax,[rbuf+di]
        cmp ax,[bx+di]
        jne .x
        mov al,[rbuf+di+2]
        cmp al,[bx+di+2]
.x:     pop bx
        ret
.no:    or al,1                         ; ZF = 0
        ret

; diffline: a line for the difference keep saved, the first NLINES of a test, into lines_ (AL 'S'
; stored wrong, 'U' not known, 'R' read wrong; SI = the palette wanted).
diffline:
        cmp word [nlines],NLINES
        jae .r
        inc word [nlines]
        mov [d_kind],al
        push word [bp_]
        mov ax,[lp]
        mov [bp_],ax
        push si
        mov si,s_l1
        call putz
        movzx eax,word [done]
        inc eax
        call pdec
        mov si,s_l2
        call putz
        mov ax,[d_off]
        mov bl,3
        div bl
        call phex2
        mov si,s_l3s
        cmp byte [d_kind],'S'
        je .k
        mov si,s_l3r                    ; 'R' and 'U': what a read gave
.k:     call putz
        mov si,d_got
        call rgb
        mov si,s_l4
        call putz
        pop si
        add si,[d_off]
        push si
        call rgb
        pop si
        cmp word [d_off],0
        je .kind
        mov ax,[d_got]                  ; the value of the entry before?
        cmp ax,[si-3]
        jne .kind
        mov al,[d_got+2]
        cmp al,[si-1]
        jne .kind
        mov si,s_lprev
        call putz
.kind:  cmp byte [d_kind],'R'
        je .rd
        mov si,s_l5
        call putz
        movzx eax,word [d_n]
        call pdec
        jmp .e
.rd:    mov si,s_lagain
        call putz
.e:     call crlf
        mov ax,[bp_]
        mov [lp],ax
        pop word [bp_]
.r:     ret

; rgb: the 3 bytes at SI as "rr gg bb".
rgb:    lodsb
        call phex2
        mov al,' '
        call putc
        lodsb
        call phex2
        mov al,' '
        call putc
        lodsb
        jmp phex2

; resline: the test's result line, its counts and its difference lines.
resline:
        call testname
        mov ax,[bits_]
        test ax,F_STORE | F_START | F_UNSURE
        jnz .f
        test ax,W_READ
        jnz .w
        inc word [npassd]
        mov si,s_pass
        call putz
        jmp .c
.w:     inc word [nwarn]
        mov si,s_warn
        jmp .b
.f:     inc word [nfail]
        mov si,s_fail
.b:     call putz
        mov ax,[bits_]
        call phex4
.c:     call crlf
        mov si,s_ind
        call putz
        movzx eax,word [done]
        call pdec
        mov si,s_c1
        call putz
        movzx eax,word [nstore]
        call pdec
        mov si,s_c2
        call putz
        movzx eax,word [nread]
        call pdec
        mov si,s_c3
        call putz
        cmp word [nunsure],0
        je .nu
        mov si,s_t0
        call putz
        movzx eax,word [nunsure]
        call pdec
        mov si,s_c4
        call putz
.nu:    mov bx,[tst]
        test byte [bx+T_FLAGS],FL_RPT
        jnz .hv
        call ptimes
        call crlf
        jmp .en
.hv:    call crlf
        mov si,s_h1
        mov di,halves
        call half
        mov si,s_h2
        mov di,halves + H_SIZE
        call half
.en:
        cmp dword [nent],0
        je .ns
        mov si,s_ind
        call putz
        mov eax,[nent]
        call pdec
        mov si,s_e1
        call putz
        mov eax,[nprev]
        call pdec
        mov si,s_e2
        call putz
        call crlf
.ns:    cmp word [nstart],0
        je .ln
        mov si,s_ind
        call putz
        movzx eax,word [nstart]
        call pdec
        mov si,s_s1
        call putz
        call crlf
.ln:    mov si,lines_
.l:     cmp si,[lp]
        jae .x
        lodsb
        call putc
        jmp .l
.x:     mov byte [col],0
        jmp flush

; half: the counts of the half at DI, its name at SI. Changes EAX, CX, SI.
half:   call putz
        mov eax,[di+H_WRONG]
        call pdec
        mov si,s_h3
        call putz
        movzx eax,word [done]
        shl eax,4                       ; NREADS reads a round
        call pdec
        mov si,s_h4
        call putz
        movzx eax,word [di+H_FIRST]
        call pdec
        mov si,s_h5
        call putz
        movzx eax,word [di+H_LAST]
        call pdec
        call crlf
        mov si,s_h6
        call putz
        xor bx,bx
.c:     mov al,' '
        call putc
        movzx eax,word [di+bx+H_CLASS]
        call pdec
        add bx,2
        cmp bx,2 * NCLASS
        jb .c
        jmp crlf

; ptimes: ", <n> us a round" and, where the accesses are known, ", <n> ns an access", from the PIT
; counts of all rounds (838.095 ns a count, taken as 838).
ptimes: movzx ebx,word [done]
        test ebx,ebx
        jz .x
        mov si,s_t0
        call putz
        mov eax,[counts]
        mov ecx,838
        mul ecx                         ; EDX:EAX = ns
        push eax
        push edx
        imul ecx,ebx,1000
        div ecx
        call pdec
        mov si,s_t1
        call putz
        pop edx
        pop eax
        mov di,[tst]
        movzx ecx,word [di+T_ACC]
        test ecx,ecx
        jz .x
        push eax
        mov si,s_t0
        call putz
        pop eax
        imul ecx,ebx                    ; at most 60000 x 2048: the quotient fits
        div ecx
        call pdec
        mov si,s_t2
        call putz
.x:     ret

; testname: "VGA  <n> <name> " and dots to column 52; the result follows after two spaces.
testname:
        mov si,s_cat
        call putz
        movzx eax,word [tno]
        cmp ax,10
        jae .n
        push ax
        mov al,' '
        call putc
        pop ax
.n:     call pdec
        mov al,' '
        call putc
        mov bx,[tst]
        mov si,[bx+T_NAME]
        call putz
        mov al,' '
        call putc
.d:     cmp byte [col],52
        jae .x
        mov al,'.'
        call putc
        jmp .d
.x:     ret

; ---------------------------------------------------------------------------------------------
; The accesses. The DAC: write index 3C8h, read index 3C7h, data 3C9h, red, green, blue of an entry,
; the index steps by itself (Ferraro 10.7; V+ 16.6).

; scroff, scron: the screen off or on (SR01 bit 5). Change AL, DX.
scroff: mov ah,0x20
        jmp scrset
scron:  xor ah,ah
scrset: mov dx,0x3C4
        mov al,1
        out dx,al
        inc dx
        in al,dx
        and al,0xDF
        or al,ah
        out dx,al
        ret

; wrblock: the 256 entries at SI into the DAC with REP OUTSB. Changes AL, CX, DX, SI.
wrblock:
        mov dx,0x3C8
        xor al,al
        out dx,al
        inc dx
        mov cx,768
        rep outsb
        ret

; rdblock: the 256 entries of the DAC into rbuf. Keeps all registers but AL.
rdblock:
        push cx
        push dx
        push di
        mov dx,0x3C7
        xor al,al
        out dx,al
        mov dx,0x3C9
        mov di,rbuf
        mov cx,768
.l:     in al,dx
        mov [di],al
        inc di
        dec cx
        jnz .l
        pop di
        pop dx
        pop cx
        ret

op_wr:  mov si,dac_col
        jmp wrblock

op_set: mov ax,0x0013
        int 0x10
        ret

op_12:  mov ax,0x0012
        int 0x10
        jmp op_set

op_12g: call op_12
        jmp op_101b

op_12w: call op_12
        mov si,invert
        jmp wrblock

op_1012:
        mov ax,0x1012
        xor bx,bx
        mov cx,256
        mov dx,dac_col
        int 0x10
        ret

op_101b:
        mov ax,0x101B
        xor bx,bx
        mov cx,256
        int 0x10
        ret

; ENTRIES after, before: AX=101Bh's port accesses with the values inverted: for each entry the read
; index, 3 reads, the write index, 3 writes; a pause after the writes, or between the read index and
; the first read, when that argument is 1. PAUSE: 4 writes to port 80h, AL kept.
%macro PAUSE 0
        times 4 out 0x80,al
%endmacro
%macro ENTRIES 2
        xor bl,bl                       ; BL = the entry
%%e:    mov dx,0x3C7
        mov al,bl
        out dx,al
%if %2
        PAUSE
%endif
        mov dx,0x3C9
        in al,dx
        xor al,0x3F
        mov bh,al                       ; red
        in al,dx
        xor al,0x3F
        mov ah,al                       ; green
        in al,dx
        xor al,0x3F
        mov ch,al                       ; blue
        mov dx,0x3C8
        mov al,bl
        out dx,al
        mov dx,0x3C9
        mov al,bh
        out dx,al
        mov al,ah
        out dx,al
        mov al,ch
        out dx,al
%if %1
        PAUSE
%endif
        inc bl
        jnz %%e
        ret
%endmacro
op_ent: ENTRIES 0,0
op_enta: ENTRIES 1,0
op_entb: ENTRIES 0,1

op_two: call rdblock
        mov si,rbuf
        mov cx,768
.i:     xor byte [si],0x3F
        inc si
        dec cx
        jnz .i
        mov si,rbuf
        jmp wrblock

; esckey: CF when the key waiting was Esc; a key waiting is taken, one a call (as rwait in
; stdshow.inc).
esckey: mov ah,1
        int 0x16
        jz .no
        xor ah,ah
        int 0x16
        cmp al,27
        jne .no
        stc
        ret
.no:    clc
        ret

; Output. putc appends AL at [bp_] and counts the column; flush writes the buffer to stdout and
; commits it when [tofile] (else it holds it for the end, on the console the screen is the test's).
putc:   push bx
        mov bx,[bp_]
        mov [bx],al
        inc word [bp_]
        inc byte [col]
        pop bx
        ret
putc_far:                               ; AL with DS anywhere: the buffer is in CS
        push ds
        push cs
        pop ds
        call putc
        pop ds
        ret
putz:   lodsb                           ; the 0-terminated string at SI
        test al,al
        jz .x
        call putc
        jmp putz
.x:     ret
crlf:   mov al,13
        call putc
        mov al,10
        call putc
        mov byte [col],0
        ret
phex8:  push eax
        shr eax,16
        call phex4
        pop eax
phex4:  push ax
        mov al,ah
        call phex2
        pop ax
phex2:  push ax
        shr al,4
        call .n
        pop ax
.n:     push ax
        and al,0x0F
        cmp al,10
        jb .d
        add al,7
.d:     add al,'0'
        call putc
        pop ax
        ret
pdec:   push eax                        ; EAX unsigned, decimal
        push ebx
        push edx
        push cx
        mov ebx,10
        xor cx,cx
.d:     xor edx,edx
        div ebx
        push dx
        inc cx
        test eax,eax
        jnz .d
.p:     pop ax
        add al,'0'
        call putc
        dec cx
        jnz .p
        pop cx
        pop edx
        pop ebx
        pop eax
        ret
flush:  cmp byte [tofile],1
        jne .x
        pusha
        mov cx,[bp_]
        sub cx,obuf
        jz .e
        mov dx,obuf
        mov bx,1
        mov ah,0x40
        int 0x21
        mov bx,1
        mov ah,0x68                     ; commit: the log survives a hang in the next test
        int 0x21
.e:     mov word [bp_],obuf
        popa
.x:     ret

%include "romid.inc"

section .data
tests:  dw n_1, dac_col, dac_col, rdblock,  769, FL_CHK | FL_READ
        dw n_2, dac_col, dac_col, rdblock,  769, FL_CHK | FL_READ | FL_OFF
        dw n_3, invert,  dac_col, op_wr,    769, FL_OFF
        dw n_4, invert,  dac_col, op_set,     0, 0
        dw n_5, invert,  dac_col, op_1012,  769, 0
        dw n_6, dac_col, grey,    op_101b, 2048, FL_CHK | FL_GREY
        dw n_7, dac_col, invert,  op_ent,  2048, FL_CHK | FL_OFF
        dw n_8, dac_col, invert,  op_enta,    0, FL_CHK | FL_OFF
        dw n_9, dac_col, invert,  op_entb,    0, FL_CHK | FL_OFF
        dw n_10, dac_col, invert, op_two,  1538, FL_CHK | FL_OFF
        dw n_11, invert, dac_col, op_12,    0, FL_RDON
        dw n_12, invert, grey,    op_12g,   0, FL_GREY | FL_RDON
        dw n_13, invert, dac_col, op_12,    0, 0
        dw n_14, invert, dac_col, op_set,   0, FL_RDON
        dw n_15, invert, invert,  op_12w,   0, FL_RDON
        dw n_16, invert, dac_col, op_12,    0, FL_RPT
n_1     db 'Read a block, screen on',0
n_2     db 'Read a block, screen off',0
n_3     db 'Write a block',0
n_4     db 'BIOS mode set 13h',0
n_5     db 'BIOS AX=1012h, 256 entries',0
n_6     db 'BIOS AX=101Bh, 256 entries',0
n_7     db 'Entry by entry',0
n_8     db 'Entry by entry, pause after write',0
n_9     db 'Entry by entry, pause before read',0
n_10    db 'Two blocks',0
n_11    db 'BIOS mode set 12h, then 13h',0
n_12    db 'BIOS 12h, 13h, then AX=101Bh',0
n_13    db 'BIOS 12h, 13h, screen off',0
n_14    db 'BIOS 13h in 13h, screen on',0
n_15    db 'BIOS 12h, 13h, then write a block',0
n_16    db '16 reads after 12h, 13h; 13h, 16',0

s_title db 'DACSOAK ',VERSION,' - soak test of palette transfers',13,10,0
s_rom   db 'ROM ',0
s_crc   db ', CRC-32 ',0
s_card  db 'Card ',0
s_rev   db ' rev ',0
s_notours db 'not our ROM: DACSOAK runs only with a reinVGA ROM in the card.',13,10,0
s_rounds db ' rounds a test (/N)',13,10,0
s_cat   db 'VGA  ',0
s_pass  db '  PASS',0
s_warn  db '  WARN ',0
s_fail  db '  FAIL ',0
s_skip  db '  SKIP: stopped by Esc',0
s_ind   db '     ',0
s_c1    db ' rounds, ',0
s_c2    db ' stored wrong, ',0
s_c3    db ' read wrong',0
s_c4    db ' not known (no read right, no two the same)',0
s_h1    db '     after 12h, 13h: ',0
s_h2    db '     after 13h again: ',0
s_h3    db ' of ',0
s_h4    db ' reads wrong; read 1 wrong ',0
s_h5    db ', read 16 wrong ',0
s_h6    db '       rounds with 0, 1-4, 5-12, 13-15, 16 wrong reads:',0
s_t0    db ', ',0
s_t1    db ' us a round',0
s_t2    db ' ns an access',0
s_e1    db ' entries wrong in the rounds with no right read, ',0
s_e2    db ' of them with the value of the entry before',0
s_s1    db ' times the start palette was wrong and loaded again',0
s_l1    db '     round ',0
s_l2    db ': entry ',0
s_l3s   db 'h holds ',0
s_l3r   db 'h read ',0
s_l4    db ', expected ',0
s_lprev db ', the value of the entry before',0
s_l5    db '; entries wrong: ',0
s_lagain db '; right when read again',0
s_esc   db 'Stopped by Esc.',13,10,0
s_sum1  db 'Passed: ',0
s_sum2  db '  Failed: ',0
s_sum3  db '  Warnings: ',0
s_sum4  db '  Info: 0  Skipped: ',0
s_bad   db 'DACSOAK ',VERSION,': bad option; DACSOAK /H for help',13,10,'$'
s_help  db 'DACSOAK ',VERSION,' - soak test of palette transfers',13,10
        db '  DACSOAK         2000 rounds of each test, about three minutes',13,10
        db '  DACSOAK /N n    n rounds of each test (1-60000)',13,10
        db '  DACSOAK /O n    only test n (1-16)',13,10
        db '  DACSOAK /F n    from test n on',13,10
        db '  DACSOAK /H      this help',13,10
        db 'Writes and reads the 256 DAC entries by port and by the BIOS (mode set 13h,',13,10
        db 'AX=1012h, AX=101Bh) and counts the rounds that leave a wrong value or read one.',13,10
        db 'Only with our own ROM. Esc stops. DACSOAK > DACSOAK.LOG keeps the log.',13,10
        db 'Exit 0 when nothing failed, 1 otherwise, 2 when the ROM is not ours.',13,10,'$'

rounds  dw 2000
only    dw 0
first   dw 1
same    db 0
tofile  db 0
stopped db 0
col     db 0
bp_     dw 0
npassd  dw 0
nfail   dw 0
nwarn   dw 0
nskip   dw 0
%include "vgaref.inc"

section .bss
rcrc    resd 1
nent    resd 1                          ; entries stored wrong, all rounds
nprev   resd 1                          ; of them those with the value of the entry before
counts  resd 1                          ; PIT counts of the access under test, all rounds
tst     resw 1
tno     resw 1
bits_   resw 1
done    resw 1
nstore  resw 1                          ; rounds with a wrong value stored
nread   resw 1                          ; rounds with a wrong read
nstart  resw 1
nunsure resw 1                          ; rounds with no right read and no two the same
halves  resb 2 * H_SIZE
tries   resw 1
cnt0    resw 1
nlines  resw 1
lp      resw 1
d_off   resw 1
d_n     resw 1
d_got   resb 3
d_kind  resb 1
rbuf    resb 768
rprev   resb 768
invert  resb 768
grey    resb 768
lines_  resb NLINES * LINEMAX
obuf    resb NTESTS * (NLINES + 6) * LINEMAX   ; every line of a run on the console
