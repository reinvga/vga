; VGAREGS.COM - register snapshot of a Trio64-family card (Trio32, Trio64, Trio64V+, Trio64V2) for comparing states (DOS)
;
; Purpose
;   Appends the registers a BIOS or a display driver programs to VGAREGS.TXT, in the same text format
;   as VGAREGSW.EXE writes from the Windows 9x desktop, so two states can be compared: after POST and
;   after a mode set, before and after a program, or what a driver left behind. Among them the memory
;   clock (SR10/SR11), the clocks, FIFO and memory arbitration (CR54, CR60, CR90-CR93), linear
;   addressing (CR58-CR5A, CR6D), CR87 and SR15. Runs on any VGA; it changes nothing and leaves every
;   index and lock as it was. It only reads and prints: it compares nothing and expects nothing.
;   On a card without a Trio64-family chip (chipfind finds none) it reads the standard VGA registers
;   only, SR00-SR04, CR00-CR18 and GR00-GR08, and writes no lock register: SR08, CR38 and CR39 may mean
;   something else on another chip (#269).
;
; Usage
;   VGAREGS [label]        append one snapshot with the label (up to 60 characters) to VGAREGS.TXT
;   VGAREGS /S [label]     the same, and on a Trio64V+ the Streams Processor registers MM8180-MM81FC
;                          too (below; issue #314). Before it opens the MMIO window it prints
;                          "reading MM8180-MM81FC" on the screen, and while it reads it shows the
;                          register in the top right corner, so a hang there shows where it stopped
;   VGAREGS /SB [label]    as /S, by byte reads instead of 16-bit reads
;   VGAREGS /SV [label]    as /S, the reads in VESA mode 101h (4F02h 8101h, the enhanced functions on),
;                          then mode 03h (the screen is cleared)
;   VGAREGS /SVB [label]   /SV by byte reads
;   VGAREGS /SM [label]    as /SV, through the new MMIO (BAR0 + 01000000h + offset) by INT 15h AH=87h
;                          copies (a memory manager such as EMM386 does them in V86 mode)
;   VGAREGS /H, /?, /HELP  parameter list
;   The snapshot is committed (INT 21h AH=68h) and the disk reset (AH=0Dh) before VGAREGS exits.
;   Useful places: plain DOS after boot; after "Restart in MS-DOS mode" or exiting Windows (what the
;   Windows display driver left); in a full-screen and a windowed DOS box (Windows may show virtual
;   values there when its driver traps the VGA ports of DOS boxes). Exit code 0 = written, 1 = error.
;
; What is read
;   MISC (3CCh), FEAT (3CAh), PEL mask (3C6h), BIOS video mode (0040:0049), VBE mode (4F03h), BIOS tick
;   SR00-SR1F   with SR08 = 06h for the extended ones, SR08 restored (no Trio64-family card: SR00-SR04)
;   CR00-CRFF   (no Trio64-family card: CR00-CR18) with CR38 = 48h and CR39 = A5h, both restored; CR45, CR4A and CR4B are not read (a read
;               moves the hardware cursor colour stack) and show as "--", as do CRC5, CRCA and CRCB (the
;               same registers on the Trio32/Trio64, which decode CRTC index bits 6-0 only, #74).
;               On a Trio64V+ CR6F and CREF are not read either ("--"): on the STB Powergraph 64 a
;               CR6F read sets CR38 = CR39 = 10h until the next POST, which no restore undoes, and
;               VGAREGS must leave the card as found (issue #267)
;   GR00-GR08
;   PCI configuration 00h-3Fh of the card (the S3 device chipfind finds, src/tools/common/chip.inc),
;   read through the PCI BIOS (INT 1Ah B10Ah)
;   MM8180-MM81FC, the Streams Processor registers, with /S (or /SB) on a Trio64V+ only: the 22 the
;               data book lists (V+ table A-6); the 10 offsets between them print "--------" and are
;               not read. Through the Trio64-type MMIO window, CR53 bits 5-3 = 010b, which puts them at
;               A8000h + offset (Trio64V+ data book 15.3.1, CR53, section 21; the window DDCREAD uses
;               for MMFF20). CR53 is put back at once, with the interrupts off in between. Each
;               register is two 16-bit reads, the low word first (15.3.1: 16-bit reads in this window,
;               32-bit accesses only as writes), or with /SB four byte reads. Builds that read all 32
;               dwords whole, then by 16-bit reads, hung the STB Powergraph 64 (6 December 2026); the
;               register being read shows in the top right corner of a colour text screen. Issue #314:
;               what POST, a mode set or a driver leaves there. Only in plain DOS: in a Windows DOS box
;               A0000h is virtual. Where the window does not reach the chip the registers read
;               FFFFFFFFh. In Trio64-compatible mode (CR6F bit 0 = 1, not read here, #267) the chip has
;               no Streams Processor and the values mean nothing
;   The attribute controller is not read: reading AR00-0F needs the palette address source bit
;   cleared, which blanks the screen, and it touches the 3C0h flip-flop a driver may be using.
;   The 3C4h, 3CEh and 3D4h index registers are put back.
;
; Format of one snapshot (hex, upper case; lines end in CR LF, an empty line ends the snapshot)
;   VGAREGS <version> [<label>] DOS
;   MISC=mm FEAT=ff PEL=pp MODE=bb VBE=vvvv TICK=tttttttt
;                                                      MODE: 0040:0049; VBE: BX of 4F03h, "----" when
;                                                      4F03h does not return 004Fh; TICK: 0040:006C
;   (VGAREGSW: "VGAREGSW <version> [<label>] Win32", then "MISC=mm FEAT=ff PEL=pp TICK=tttttttt"
;   with the Windows tick count in ms, no MODE and no VBE)
;   SR00: 16 bytes, SR10: 16 bytes                     SR08 as found; "--" for registers not read
;   CR00: 16 bytes ... CRF0: 16 bytes                  CR38 and CR39 as found; "--" for registers not read
;   GR00: GR00 to GR08, 9 bytes
;   PCI00: 16 dwords, configuration 00h-3Ch            " n/a" when no Trio64-family card is found
;   MMSRC: the path and the reads (window or new MMIO)  /S on a Trio64V+ only, then
;   MM8180: 8 dwords, MM81A0, MM81C0, MM81E0 likewise  (VGAREGSW never writes them)
bits 16
org 0x100
cpu 386
%include "version.inc"

start:  cld
        mov si,0x81                     ; command line: /H or a label
.sk:    lodsb
        cmp al,' '
        je .sk
        cmp al,9
        je .sk
        dec si
        cmp al,'/'
        jne .lab
        mov al,[si+1]
        or al,0x20
        cmp al,'h'
        je help
        cmp al,'?'
        je help
        cmp al,'s'
        jne .lab
        mov byte [sflag],1              ; /S: the Streams Processor registers too (#314)
        add si,2
.so:    mov al,[si]                     ; then V and B in any order: /SV, /SB, /SVB
        or al,0x20
        cmp al,'v'
        jne .sm
        mov byte [svesa],1              ; V: in VESA mode 101h (enhanced functions on)
        inc si
        jmp .so
.sm:    cmp al,'m'
        jne .sb
        mov byte [smmio],1              ; M: through the new MMIO, in VESA mode 101h
        mov byte [svesa],1
        inc si
        jmp .so
.sb:    cmp al,'b'
        jne .sk
        mov byte [sbyte],1              ; B: by byte reads
        inc si
        jmp .so
.lab:   mov di,label                    ; copy the label up to CR, 60 characters
        mov cx,60
.lc:    lodsb
        cmp al,13
        je .ld
        stosb
        loop .lc
.ld:    mov byte [di],0
        cmp byte [sflag],0              ; /S: say so before the snapshot, with the registers as found
        je .sn
        mov dx,s_rdmm
        mov ah,9
        int 0x21
.sn:    mov di,obuf
        call snapshot
        ; append to VGAREGS.TXT
        mov ax,0x3D01                   ; open for writing
        mov dx,fname
        int 0x21
        jnc .op
        mov ah,0x3C                     ; or create it
        xor cx,cx
        mov dx,fname
        int 0x21
        jc ferr
.op:    mov bx,ax
        mov ax,0x4202                   ; to the end
        xor cx,cx
        xor dx,dx
        int 0x21
        mov cx,di
        sub cx,obuf
        mov dx,obuf
        mov ah,0x40
        int 0x21
        jc ferr
        mov ah,0x68                     ; commit VGAREGS.TXT
        int 0x21
        mov ah,0x3E
        int 0x21
        mov ah,0x0D                     ; SMARTDRV
        int 0x21
        mov dx,s_ok
        mov ah,9
        int 0x21
        mov ax,0x4C00
        int 0x21
ferr:   mov dx,s_ferr
        mov ah,9
        int 0x21
        mov ax,0x4C01
        int 0x21
help:   mov dx,s_use
        mov ah,9
        int 0x21
        mov ax,0x4C00
        int 0x21

; Snapshot into DS:DI (advanced). Keeps the indexes and the S3 lock registers as found. Without a
; Trio64-family card ([chip] = CHIP_NONE) it reads SR00-SR04, CR00-CR18 and GR00-GR08 only and writes
; no lock register (#269).
snapshot:
        mov si,s_head
        call str
        mov si,label
        call str
        mov si,s_dos
        call str
        mov si,s_misc                   ; MISC FEAT PEL MODE VBE TICK
        call str
        mov dx,0x3CC
        in al,dx
        mov [misc],al
        ; CRTC port from MISC bit 0; the indexes are saved before the INT 10h AX=4F03h below, which
        ; may move them (a BIOS may leave the CRTC index changed)
        mov word [crtc],0x3B4
        test byte [misc],1
        jz .c
        mov word [crtc],0x3D4
.c:     mov dx,0x3C4
        in al,dx
        mov [sri],al
        mov dx,0x3CE
        in al,dx
        mov [gri],al
        mov dx,[crtc]
        in al,dx
        mov [cri],al
        mov al,[misc]
        call hex2
        mov si,s_feat
        call str
        mov dx,0x3CA
        in al,dx
        call hex2
        mov si,s_pel
        call str
        mov dx,0x3C6
        in al,dx
        call hex2
        mov si,s_mode
        call str
        push es
        xor ax,ax
        mov es,ax
        mov al,[es:0x449]
        mov ebx,[es:0x46C]
        pop es
        call hex2
        mov si,s_vbe
        call str
        push bx
        push di
        mov ax,0x4F03
        int 0x10
        mov dx,bx
        pop di
        pop bx
        cmp ax,0x004F
        jne .nv
        mov ax,dx
        call hex4
        jmp .tk
.nv:    mov si,s_dash4
        call str
.tk:    mov si,s_tick
        call str
        mov eax,ebx
        call hex8
        call crlf
        call chipfind                   ; [chip]: CR6F is skipped on the Trio64V+ (#267); PCI below
        cmp byte [chip],CHIP_NONE       ; another card: no S3 lock is touched, standard registers only
        je .sr0
        ; save the locks
        mov al,0x38
        call rdcr
        mov [cr38],ah
        mov al,0x39
        call rdcr
        mov [cr39],ah
        mov dx,0x3C4
        mov al,0x08
        out dx,al
        inc dx
        in al,dx
        mov [sr08],al
        mov al,0x06                     ; unlock
        out dx,al
        mov dx,[crtc]
        mov ax,0x4838
        out dx,ax
        mov ax,0xA539
        out dx,ax
        ; SR00-SR1F
.sr0:   xor bl,bl
.sr:    test bl,15
        jnz .sr1
        mov si,s_sr
        call str
        mov al,bl
        call hex2
        mov al,':'
        stosb
.sr1:   mov al,' '
        stosb
        cmp bl,0x04                     ; SR00-SR04: every VGA
        jbe .srd
        cmp byte [chip],CHIP_NONE
        je .srs
.srd:   mov dx,0x3C4
        mov al,bl
        out dx,al
        inc dx
        in al,dx
        cmp bl,0x08
        jne .sr2
        mov al,[sr08]                   ; SR08 as found, not our unlock value
.sr2:   call hex2
        jmp .sr4
.srs:   mov ax,'--'
        stosw
.sr4:   inc bl
        test bl,15
        jnz .sr3
        call crlf
.sr3:   cmp bl,0x20
        jb .sr
        ; CR00-CRFF
        xor bl,bl
.cr:    test bl,15
        jnz .cr1
        mov si,s_cr
        call str
        mov al,bl
        call hex2
        mov al,':'
        stosb
.cr1:   mov al,' '
        stosb
        cmp bl,0x18                     ; CR00-CR18: every VGA
        jbe .crd
        cmp byte [chip],CHIP_NONE
        je .skp
        mov al,bl                       ; CR80-CRFF are CR00-CR7F on the Trio32/Trio64 (#74)
        and al,0x7F
        cmp al,0x45
        je .skp
        cmp al,0x4A
        je .skp
        cmp al,0x4B
        je .skp
        cmp al,0x6F                     ; CR6F on a Trio64V+: a read sets CR38/CR39 = 10h until POST (#267)
        jne .crd
        cmp byte [chip],CHIP_T64VP
        je .skp
.crd:   mov al,bl
        call rdcr
        mov al,ah
        cmp bl,0x38
        jne .cr2
        mov al,[cr38]
.cr2:   cmp bl,0x39
        jne .cr3
        mov al,[cr39]
.cr3:   call hex2
        jmp .cr4
.skp:   mov ax,'--'
        stosw
.cr4:   inc bl
        test bl,15
        jnz .cr5
        call crlf
.cr5:   or bl,bl
        jnz .cr
        ; GR00-GR08
        mov si,s_gr
        call str
        xor bl,bl
.gr:    mov al,' '
        stosb
        mov dx,0x3CE
        mov al,bl
        out dx,al
        inc dx
        in al,dx
        call hex2
        inc bl
        cmp bl,9
        jb .gr
        call crlf
        call streams                    ; Trio64V+: MM8180-MM81FC into mmbuf, still unlocked (#314)
        ; restore locks (only unlocked on a Trio64-family card) and indexes
        cmp byte [chip],CHIP_NONE
        je .ri
        mov dx,[crtc]
        mov al,0x39
        mov ah,[cr39]
        out dx,ax
        mov al,0x38
        mov ah,[cr38]
        out dx,ax
        mov dx,0x3C4
        mov al,0x08
        mov ah,[sr08]
        out dx,ax
.ri:    mov dx,[crtc]
        mov al,[cri]
        out dx,al
        mov dx,0x3C4
        mov al,[sri]
        out dx,al
        mov dx,0x3CE
        mov al,[gri]
        out dx,al
        ; PCI configuration of the card (5333:8901, 8811 or 8814, src/tools/common/chip.inc)
        mov si,s_pci
        call str
        cmp byte [chip],CHIP_NONE       ; chipfind ran at the start of the snapshot
        je .np
        mov bx,[chipbx]
        xor si,si
.pc:    mov al,' '
        stosb
        push di
        mov di,si
        mov ax,0xB10A
        int 0x1A
        pop di
        mov eax,ecx
        call hex8
        add si,4
        cmp si,0x40
        jb .pc
        jmp .pe
.np:    mov si,s_na
        call str
.pe:    call crlf
        cmp byte [mmok],0               ; MM8180-MM81FC, read by streams
        je .ne
        mov si,s_mmsrc                  ; MMSRC: the path and the reads that gave them
        call str
        cmp byte [smmio],0
        je .ow
        mov si,s_new
        call str
        mov eax,[mmbase]
        add eax,0x8180
        call hex8
        mov si,s_i15
        call str
        cmp byte [mmerr],0
        je .sd
        mov si,s_i15e
        call str
        mov al,[mmerr]
        call hex2
        jmp .sd
.ow:    mov si,s_old
        call str
        mov si,s_w16
        cmp byte [sbyte],0
        je .ow2
        mov si,s_w8
.ow2:   call str
.sd:    cmp byte [svesa],0
        je .se
        mov si,s_m101
        call str
.se:    call crlf
        mov si,mmbuf
        mov bl,0x80
.ml:    push si
        mov si,s_mm
        call str
        pop si
        mov al,bl
        call hex2
        mov al,':'
        stosb
        mov cx,8
.md:    mov al,' '
        stosb
        push si
        sub si,mmbuf
        shr si,2
        cmp byte [mmhave+si],0          ; not a register of the data book: not read
        pop si
        je .mn
        mov eax,[si]
        call hex8
        jmp .mx
.mn:    push si
        mov si,s_mmno
        call str
        pop si
.mx:    add si,4
        loop .md
        call crlf
        add bl,0x20                     ; 80h, A0h, C0h, E0h, then 00h ends
        jnz .ml
.ne:    call crlf
        ret

; streams - with /S on a Trio64V+, the Streams Processor registers of the data book (mmtab: 22 of the
; 32 dwords from MM8180 to MM81FC, V+ table A-6) into mmbuf, [mmhave] = 1 for each, [mmok] = 1.
; Through the Trio64-type MMIO window: CR53 bits 5-3 = 010b puts them at A000:8180h-81FFh (V+
; 15.3.1, CR53). Each register as two 16-bit reads (15.3.1: 16-bit reads there; 32-bit accesses only
; as writes), or with /SB as four byte reads (the access DDCREAD makes to MMFF20 on both V+ boards).
; The window is opened for one register at a time, with the interrupts off, and closed (CR53 as
; found) before anything else is touched. First a control read of MMFF20 (DDCREAD's register).
; Before each step a marker shows in the top right corner of a colour text screen, written to
; video memory while the window is closed: 1 before the CR53 read, F the MMFF20 control read, then
; MMxxxx the register; the six cells are put back after the reads. So a hang shows the step it
; stopped at. Builds that read all 32 dwords at once hung the STB Powergraph 64 (6 December 2026).
; /SV: the reads in VESA mode 101h, set by 4F02h 8101h (the enhanced functions on, 4AE8h bit 0 =
; 1; the video memory kept), then mode 03h by AH=00h; no markers there. The mode set writes no
; MM81xx register. Called by snapshot while the S3 registers are unlocked (CR39 = A5h opens CR53),
; before it puts the locks and the CRTC index back. Keeps DI.
streams:
        cmp byte [sflag],0
        je .x
        cmp byte [chip],CHIP_T64VP
        jne .x
        push di
        pushf                           ; the caller's IF, for mmclose
        pop ax
        and ax,0x0200
        mov [ifl],ax
        cmp byte [svesa],0
        je .nv
        mov ax,0x4F02                   ; /SV: VESA mode 101h, memory kept
        mov bx,0x8101
        int 0x10
        call unlockx                    ; a mode set leaves the locks as found; open them again
.nv:    mov word [pgoff],0xFFFF         ; the progress cells: colour text modes 02h and 03h only
        push es
        xor ax,ax
        mov es,ax
        mov al,[es:0x449]
        mov cx,[es:0x44E]               ; the page's start in B800h
        pop es
        cmp byte [svesa],0
        jne .np
        cmp al,2
        jb .np
        cmp al,3
        ja .np
        test byte [misc],1
        jz .np
        add cx,2*74                     ; row 0, columns 74-79
        mov [pgoff],cx
        mov ax,0xB800
        mov fs,ax
        mov si,cx
        mov di,pgsave
        mov cx,6
.sv:    mov ax,[fs:si]
        mov [di],ax
        add si,2
        add di,2
        loop .sv
.np:    cmp byte [smmio],0
        je .old
        call mmnew                      ; /SM: the new MMIO
        jmp .rd
.old:   mov ax,0xA000
        mov gs,ax
        mov al,'1'                      ; step 1: before the CR53 read
        call step
        mov al,0x53
        call rdcr
        mov [cr53],ah
        mov al,'F'                      ; control: MMFF20, as DDCREAD reads it
        call step
        call mmopen
        mov al,[gs:0xFF20]
        call mmclose
        mov si,mmtab
.r:     lodsw
        or ax,ax
        jz .rd
        mov bx,ax
        call progress                   ; the window is closed here
        mov di,bx                       ; DI = its dword in mmbuf
        sub di,0x8180-mmbuf
        call mmopen
        cmp byte [sbyte],0
        jne .b
        mov ax,[gs:bx]                  ; 16-bit reads (V+ 15.3.1)
        mov [di],ax
        mov ax,[gs:bx+2]
        mov [di+2],ax
        jmp .h
.b:     mov al,[gs:bx]                  ; /SB: byte reads
        mov [di],al
        mov al,[gs:bx+1]
        mov [di+1],al
        mov al,[gs:bx+2]
        mov [di+2],al
        mov al,[gs:bx+3]
        mov [di+3],al
.h:     call mmclose
        sub bx,0x8180
        shr bx,2
        mov byte [mmhave+bx],1
        jmp .r
.rd:    mov di,[pgoff]                  ; the progress cells back
        cmp di,0xFFFF
        je .nr
        mov si,pgsave
        mov cx,6
.rs:    mov ax,[si]
        mov [fs:di],ax
        add si,2
        add di,2
        loop .rs
.nr:    mov byte [mmok],1
        cmp byte [svesa],0
        je .ne
        mov ax,0x0003                   ; /SV: back to text
        int 0x10
        call unlockx
.ne:    pop di
.x:     ret

; mmnew - /SM: the registers of mmtab through the new MMIO, at BAR0 + 01000000h + offset (V+ 15.3.2,
; table 15-2: the Streams Processor registers at 01008180h-010081FFh), the MMIO the display driver
; uses. Each register is copied as two words by INT 15h AH=87h (xfer), which a memory manager such
; as EMM386 carries out for a program in V86 mode. For the copies CR53 bits 4-3 = 01b (new MMIO)
; and CR58 bit 4 = 1 (linear addressing), the chip's PCI power-on state (POST-50 (a), (b)); then
; both as found. The Trio64-type window gave different values with 16-bit and byte reads of the
; same state on the STB (6 December 2026), so this path is the check. [mmbase] = BAR0 + 01000000h;
; [mmerr] = AH of a failed copy (the registers after it are not read), 0 when every copy worked.
; Keeps DI.
mmnew:  push di
        mov bx,[chipbx]                 ; BAR0, PCI configuration 10h
        mov di,0x10
        mov ax,0xB10A
        int 0x1A
        and ecx,0xFFFFFFF0
        add ecx,0x01000000
        mov [mmbase],ecx
        mov al,0x53
        call rdcr
        mov [cr53],ah
        mov al,0x58
        call rdcr
        mov [cr58],ah
        mov dx,[crtc]
        mov ah,[cr53]
        and ah,0xE7                     ; bits 4-3 = 01b: the new MMIO
        or ah,0x08
        mov al,0x53
        out dx,ax
        mov ah,[cr58]
        or ah,0x10                      ; linear addressing on
        mov al,0x58
        out dx,ax
        mov si,mmtab
.r:     lodsw
        or ax,ax
        jz .d
        mov bx,ax
        xor edx,edx                     ; destination: its dword in mmbuf, physical
        mov dx,ds
        shl edx,4
        movzx ecx,bx
        sub ecx,0x8180
        add ecx,mmbuf
        add edx,ecx
        movzx eax,bx                    ; source: BAR0 + 01000000h + offset
        add eax,[mmbase]
        mov cx,2
        push si
        push bx
        call xfer
        pop bx
        pop si
        jc .e
        sub bx,0x8180
        shr bx,2
        mov byte [mmhave+bx],1
        jmp .r
.e:     or ah,ah                        ; the status; FFh when the call gave none
        jnz .es
        mov ah,0xFF
.es:    mov [mmerr],ah
.d:     mov dx,[crtc]
        mov ah,[cr58]
        mov al,0x58
        out dx,ax
        mov ah,[cr53]
        mov al,0x53
        out dx,ax
        pop di
        ret

; xfer - INT 15h AH=87h block move of CX words from physical EAX to physical EDX (as VALIDATE's).
; The source and destination descriptors take bases bits 23-0 at +2 and bits 31-24 at +7. Out:
; CF, AH the status. Clobbers AX, CX, DX, DI, the high words of EAX and EDX.
xfer:   push si
        push es
        push ds
        pop es
        mov di,gdt
        push cx
        push eax
        mov cx,24
        xor ax,ax
        rep stosw
        pop eax
        pop cx
        mov word [gdt+0x10],0xFFFF
        mov [gdt+0x12],ax
        ror eax,16
        mov [gdt+0x14],al
        mov byte [gdt+0x15],0x93
        mov [gdt+0x17],ah
        mov word [gdt+0x18],0xFFFF
        mov [gdt+0x1A],dx
        ror edx,16
        mov [gdt+0x1C],dl
        mov byte [gdt+0x1D],0x93
        mov [gdt+0x1F],dh
        mov si,gdt
        mov ah,0x87
        int 0x15
        pop es
        pop si
        ret

; mmopen - interrupts off, CR53 bits 5-3 = 010b: the Trio64-type MMIO window at A8000h-AFFFFh.
; mmclose - CR53 as found ([cr53]), then the caller's IF ([ifl]). Both keep all registers.
mmopen: cli
        push ax
        push dx
        mov ah,[cr53]
        and ah,0xC7
        or ah,0x10
        mov al,0x53
        mov dx,[crtc]
        out dx,ax
        pop dx
        pop ax
        ret
mmclose:
        push ax
        push dx
        mov ah,[cr53]
        mov al,0x53
        mov dx,[crtc]
        out dx,ax
        pop dx
        pop ax
        test word [ifl],0x0200
        jz .x
        sti
.x:     ret

; unlockx - CR38 = 48h, CR39 = A5h, SR08 = 06h again after a mode set of /SV (snapshot puts the
; values it found back at its end). Keeps all registers but the flags.
unlockx:
        push ax
        push dx
        mov dx,[crtc]
        mov ax,0x4838
        out dx,ax
        mov ax,0xA539
        out dx,ax
        mov dx,0x3C4
        mov ax,0x0608
        out dx,ax
        pop dx
        pop ax
        ret

; step - the character in AL alone in the progress cells, white on red (the steps before the
; reads: a hang shows the last step reached). Keeps all registers.
step:   cmp word [pgoff],0xFFFF
        je .x
        push ax
        push cx
        push di
        mov di,[pgoff]
        mov ah,0x4F
        mov [fs:di],ax
        mov ax,0x4F20
        mov cx,5
.c:     add di,2
        mov [fs:di],ax
        loop .c
        pop di
        pop cx
        pop ax
.x:     ret

; progress - "MMxxxx" for the offset in BX, white on red, in the six cells at FS:[pgoff] (none
; when [pgoff] = FFFFh). Keeps all registers.
progress:
        cmp word [pgoff],0xFFFF
        je .x
        push ax
        push bx
        push cx
        push di
        mov di,[pgoff]
        mov ax,0x4F4D                   ; 'M', white on red
        mov [fs:di],ax
        mov [fs:di+2],ax
        add di,4
        mov cx,4
.d:     rol bx,4
        mov al,bl
        and al,15
        add al,'0'
        cmp al,'9'
        jbe .o
        add al,7
.o:     mov ah,0x4F
        mov [fs:di],ax
        add di,2
        loop .d
        pop di
        pop cx
        pop bx
        pop ax
.x:     ret

rdcr:   mov dx,[crtc]                   ; CR index AL -> AH (index register left at AL)
        out dx,al
        inc dx
        in al,dx
        mov ah,al
        ret

str:    lodsb                           ; copy the 0-terminated string at SI to DI
        or al,al
        jz .e
        stosb
        jmp str
.e:     ret
crlf:   mov ax,0x0A0D
        stosw
        ret
hex8:   push eax
        shr eax,16
        call hex4
        pop eax
hex4:   push ax
        mov al,ah
        call hex2
        pop ax
hex2:   push ax
        shr al,4
        call .n
        pop ax
        push ax
        and al,15
        call .n
        pop ax
        ret
.n:     add al,'0'
        cmp al,'9'
        jbe .o
        add al,7
.o:     stosb
        ret

fname   db 'VGAREGS.TXT',0
s_head  db 'VGAREGS ',VERSION,' [',0
s_dos   db '] DOS',13,10,0
s_misc  db 'MISC=',0
s_feat  db ' FEAT=',0
s_pel   db ' PEL=',0
s_mode  db ' MODE=',0
s_vbe   db ' VBE=',0
s_tick  db ' TICK=',0
s_dash4 db '----',0
s_sr    db 'SR',0
s_cr    db 'CR',0
s_gr    db 'GR00:',0
%include "chip.inc"
s_pci   db 'PCI00:',0
s_na    db ' n/a',0
s_mm    db 'MM81',0
s_mmno  db '--------',0
s_mmsrc db 'MMSRC: ',0
s_new   db 'new MMIO ',0
s_i15   db ' by INT 15h AH=87h',0
s_i15e  db ', error ',0
s_old   db 'Trio64-type window A8180, ',0
s_w16   db '16-bit reads',0
s_w8    db 'byte reads',0
s_m101  db ', in mode 101h',0
; the Streams Processor registers of the data book (V+ table A-6), 0 ends
mmtab   dw 0x8180,0x8184,0x8190,0x8194,0x8198,0x81A0
        dw 0x81C0,0x81C4,0x81C8,0x81CC,0x81D0,0x81D4,0x81D8,0x81DC
        dw 0x81E0,0x81E4,0x81E8,0x81EC,0x81F0,0x81F4,0x81F8,0x81FC,0
s_rdmm  db 'VGAREGS ',VERSION,': reading MM8180-MM81FC',13,10,'$'
s_ok    db 'VGAREGS ',VERSION,': snapshot appended to VGAREGS.TXT',13,10,'$'
s_ferr  db 'VGAREGS ',VERSION,': cannot write VGAREGS.TXT',13,10,'$'
s_use   db 'VGAREGS ',VERSION,' - Trio64-family register snapshot, appended to VGAREGS.TXT',13,10
        db '  VGAREGS [label]      one snapshot with an optional label (up to 60 characters)',13,10
        db '  VGAREGS /S [label]   the same, with the Trio64V+ Streams Processor registers',13,10
        db '  VGAREGS /SB [label]  as /S, by byte reads',13,10
        db '  VGAREGS /SV [label]  as /S, read in VESA mode 101h, then mode 03h',13,10
        db '  VGAREGS /SVB [label] /SV by byte reads',13,10
        db '  VGAREGS /SM [label]  as /SV, through the new MMIO (INT 15h AH=87h)',13,10
        db '  VGAREGS /H, /?, /HELP  this help',13,10
        db 'For the Windows 9x desktop use VGAREGSW.EXE (same format).',13,10,'$'
misc    db 0
sri     db 0
gri     db 0
cri     db 0
cr38    db 0
cr39    db 0
sr08    db 0
crtc    dw 0x3D4
cr53    db 0
sflag   db 0
sbyte   db 0
svesa   db 0
smmio   db 0
mmerr   db 0
cr58    db 0
mmbase  dd 0
gdt     times 48 db 0
ifl     dw 0
pgoff   dw 0xFFFF
pgsave  times 6 dw 0
mmhave  times 32 db 0
mmok    db 0
mmbuf   times 32 dd 0
label   times 62 db 0
obuf:
