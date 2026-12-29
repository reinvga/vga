; VGAREGSW.EXE - register snapshot of a Trio64-family card from the Windows 9x desktop (Win32 console)
;
; Purpose
;   The same snapshot as VGAREGS.COM (format in vgaregs.asm, "Format of one snapshot"; the first line
;   ends in "Win32"), taken while the Windows 9x display driver runs the card, so its settings can be
;   compared with what the BIOS set: memory clock (SR10/SR11), pixel clock, FIFO and memory arbitration (CR54, CR60, CR90-CR93), linear
;   addressing (CR58-CR5A), CR66, CR67, CR87, SR15 and the rest. With /W it watches the registers and
;   logs every change with a time stamp, to catch what the driver does when a DOS box goes full screen,
;   a video plays through the overlay or the display settings change.
;
; Usage (Windows 95/98/ME console; Windows NT does not allow the port access)
;   VGAREGSW [label]         append one snapshot with the label to VGAREGS.TXT
;                            (FlushFileBuffers before the handle is closed)
;   VGAREGSW /W n [label]    snapshot, then watch for n seconds (1-3600, every 100 ms), appending one
;                            line per changed register: "+<ms> CRxx old->new"; then a closing snapshot
;   VGAREGSW /E [label]      the snapshot with two more lines, ENGINE and BEE8RD: the graphics engine's
;                            state (issue #342; "engine" below); /E and /W go together, in any order
;   VGAREGSW /H, /?          parameter list
;   Exit code 0 = written, 1 = error.
;
; What is read and what is left alone
;   MISC, FEAT, PEL mask; SR00-SR1F, on the Aurora64V+ up to SR6F without SR49 (SR08 = 06h while reading, restored); CR00-CRFF (CR38 = 48h and
;   CR39 = A5h while reading, restored); GR00-GR08; PCI configuration 00h-3Fh of 5333:8901, 8900, 8811, 8813,
;   8814, 8812, 5631 or 8905-890F (8900, 8813 and 8905-890F from The PCI ID Repository, pci-ids.ucw.cz) through
;   ports CF8h/CFCh (CF8h restored). CR45, CR4A and CR4B are not read (a read moves the hardware cursor
;   colour stack), nor CRC5, CRCA and CRCB (the same registers on the Trio32/Trio64, which decode CRTC
;   index bits 6-0 only, #74), nor, on a Trio64V+, CR6F and CREF (on the STB Powergraph 64 a CR6F read sets
;   CR38 = CR39 = 10h until the next POST, which no restore undoes, issue #267), and the attribute
;   controller is not touched. Without one of those PCI devices (found before the first read) only the
;   standard VGA registers are read, SR00-SR04, CR00-CR18 and GR00-GR08, the rest show as "--", and no
;   lock register is written: SR08, CR38 and CR39 may mean something else on another chip (#269). The
;   Trio3D (8904h) and Trio3D/2X (8A13h) count as found, as in chipfind (src/tools/common/chip.inc).
;   The 3C4h, 3CEh and 3D4h
;   index registers are put back. The display driver uses the same index ports, so after each data
;   read the index is read back, and the read is made again (at most 8 times) while the driver has
;   moved it (rdreg, issue #344). Watch mode ignores CR46-CR4F (hardware cursor position and pattern
;   address, they follow the mouse), their mirrors CRC6-CRCF, and SR17 (the clock synthesizer test
;   counter, which runs).
;   /E (engine): only on a Trio64-family card whose engine registers are open (CR40 bit 0 = 1, as the
;   display driver leaves them); with CR40 bit 0 = 0 the line says "closed" and no engine port is
;   touched. SR09 bit 7 (MMIO only, 80h under the Windows 98 driver on the Trio64V+) is cleared for the
;   port reads and put back. GP_STAT (9AE8h) and SUBSYS_STAT (42E8h) are read as found. Once GP_STAT
;   shows the engine idle with its FIFO empty (bit 9 = 0, bit 10 = 1; at most 1000 reads), READ_SEL
;   (BEE8h index Fh) = 0 is written and BEE8h read eleven times: BEE8h index 0 (MIN_AXIS_PCNT), 1-4
;   (the scissors T, L, B, R), A (PIX_CNTL), E (MULT_MISC), then 9AE8h, 42E8h, 46E8h and BEE8h index D
;   (MULT_MISC2) (T32/64 and V+ RD_REG_DT, READ_SEL). On the Hercules Terminator 64 the read-back
;   9AE8h is the last command written, not GP_STAT, and each BEE8h register has its index in bits
;   15-12 (tools.md). The READ_SEL write is the only write to the engine; a busy engine is not read
;   back.
;   Windows 9x lets a Win32 program use the I/O ports unless a virtual device traps them; a display
;   driver that traps the VGA ports for DOS boxes does not trap them for the desktop, so the desktop
;   values are real.
;
; Build: nasm -f bin -o VGAREGSW.EXE vgaregsw.asm (the PE header is written out below; no linker).
bits 32
%include "version.inc"
%include "vplus.mac"

BASE    equ 0x400000
TEXTVA  equ 0x401000
BUFSZ   equ 0x10000                     ; output buffer
STATESZ equ 0x200                       ; one register state: 32 SR + 256 CR + 9 GR + MISC + SR20-6F (Aurora64V+)

; ---------------------------------------------------------------- headers
        section hdr start=0 vstart=BASE
mz:     db 'MZ'
        times 0x3A db 0
        dd pe - BASE                    ; e_lfanew
        times 0x40 - ($ - mz) db 0
pe:     db 'PE',0,0
        dw 0x014C                       ; i386
        dw 1                            ; one section
        dd 0, 0, 0
        dw opt_end - opt                ; size of the optional header
        dw 0x010F                       ; relocations stripped, executable, 32-bit
opt:    dw 0x010B                       ; PE32
        db 2, 50                        ; linker version
        dd text_raw                     ; size of code
        dd text_raw                     ; size of initialised data
        dd 0                            ; size of uninitialised data
        dd entry - BASE                 ; entry point
        dd TEXTVA - BASE                ; base of code
        dd TEXTVA - BASE                ; base of data
        dd BASE                         ; image base
        dd 0x1000                       ; section alignment
        dd 0x200                        ; file alignment
        dw 4, 0                         ; OS version 4.0
        dw 0, 0                         ; image version
        dw 4, 0                         ; subsystem version 4.0 (Windows 95)
        dd 0
        dd pe_size                   ; size of image
        dd 0x200                        ; size of headers
        dd 0                            ; checksum
        dw 3                            ; console subsystem
        dw 0
        dd 0x100000, 0x1000, 0x100000, 0x1000   ; stack reserve/commit, heap reserve/commit
        dd 0
        dd 16                           ; data directories
        dd 0, 0                         ; export
        dd imp - BASE, imp_end - imp    ; import
        times 2*14 dd 0
opt_end:
        db '.text',0,0,0
        dd text_vsize                   ; virtual size
        dd TEXTVA - BASE                ; RVA
        dd text_raw                     ; size of raw data
        dd 0x200                        ; file offset
        dd 0, 0
        dw 0, 0
        dd 0xE0000060                   ; code, initialised data, execute, read, write
        times 0x200 - ($ - mz) db 0

; ---------------------------------------------------------------- code and data
        section text start=0x200 vstart=TEXTVA
tstart:
entry:  cld
        call [GetCommandLineA]
        mov esi,eax
        cmp byte [esi],'"'              ; skip the program name
        jne .bare
        inc esi
.q:     lodsb
        or al,al
        jz .args
        cmp al,'"'
        jne .q
        jmp .args
.bare:  lodsb
        or al,al
        jz .args0
        cmp al,' '
        jne .bare
        jmp .args
.args0: dec esi
.args:  call skipsp                     ; options in any order, then the label
        cmp byte [esi],'/'
        jne .label
        mov al,[esi+1]
        or al,0x20
        cmp al,'h'
        je help
        cmp al,'?'
        je help
        cmp al,'e'
        jne .w
        mov byte [eng],1                ; /E
        add esi,2
        jmp .args
.w:     cmp al,'w'
        jne help
        add esi,2                       ; /W n
        call skipsp
        xor ecx,ecx
.num:   movzx eax,byte [esi]
        sub al,'0'
        cmp al,9
        ja .nd
        imul ecx,ecx,10
        add ecx,eax
        inc esi
        jmp .num
.nd:    or ecx,ecx
        jz help
        cmp ecx,3600
        ja help
        mov [watch_s],ecx
        jmp .args
.label: mov edi,label                   ; up to 60 characters
        mov ecx,60
.lc:    lodsb
        or al,al
        jz .ld
        cmp al,13
        je .ld
        cmp al,10
        je .ld
        stosb
        loop .lc
.ld:    mov byte [edi],0
        call [GetTickCount]
        mov [t0],eax
        call pcifind                    ; the card decides what readstate touches (#269)
        ; first snapshot
        mov edi,obuf
        mov esi,s_snap
        call str
        call snapshot
        call fwrite
        jc ferr
        cmp dword [watch_s],0
        je done
        ; watch: state A = what the snapshot read
        mov edi,obuf
        mov esi,s_watch
        call str
        mov eax,[watch_s]
        call dec32
        mov esi,s_watch2
        call str
        call fwrite
        jc ferr
        mov eax,[watch_s]
        imul eax,eax,1000
        mov [t_end],eax
.wl:    push dword 100
        call [Sleep]
        call [GetTickCount]
        sub eax,[t0]
        mov [t_now],eax
        mov esi,stateA                  ; current into B, compare with A
        mov edi,stateB
        call readstate
        mov edi,obuf
        call diff
        cmp edi,obuf
        je .nc
        call fwrite
        jc ferr
.nc:    mov esi,stateB                  ; B becomes the reference
        mov edi,stateA
        mov ecx,STATESZ/4
        rep movsd
        mov eax,[t_now]
        cmp eax,[t_end]
        jb .wl
        mov edi,obuf                    ; closing snapshot
        mov esi,s_end
        call str
        call snapshot
        call fwrite
        jc ferr
done:   mov edi,obuf
        mov esi,s_ok
        call str
        call conout
        push dword 0
        call [ExitProcess]
ferr:   mov edi,obuf
        mov esi,s_ferr
        call str
        call conout
        push dword 1
        call [ExitProcess]
help:   mov edi,obuf
        mov esi,s_use
        call str
        call conout
        push dword 0
        call [ExitProcess]

skipsp: cmp byte [esi],' '
        je .s
        cmp byte [esi],9
        jne .r
.s:     inc esi
        jmp skipsp
.r:     ret

; Append obuf..EDI to VGAREGS.TXT. CF on error. Keeps nothing.
fwrite: mov eax,edi
        sub eax,obuf
        mov [wlen],eax
        push dword 0                    ; template
        push dword 0x80                 ; FILE_ATTRIBUTE_NORMAL
        push dword 4                    ; OPEN_ALWAYS
        push dword 0                    ; security
        push dword 1                    ; FILE_SHARE_READ
        push dword 0x40000000           ; GENERIC_WRITE
        push dword fname
        call [CreateFileA]
        cmp eax,-1
        je .e
        mov [hfile],eax
        push dword 2                    ; FILE_END
        push dword 0
        push dword 0
        push eax
        call [SetFilePointer]
        push dword 0
        push dword written
        push dword [wlen]
        push dword obuf
        push dword [hfile]
        call [WriteFile]
        push eax
        push dword [hfile]
        call [FlushFileBuffers]
        push dword [hfile]
        call [CloseHandle]
        pop eax
        or eax,eax
        jz .e
        clc
        ret
.e:     stc
        ret

; Write obuf..EDI to the console.
conout: mov eax,edi
        sub eax,obuf
        mov [wlen],eax
        push dword -11                  ; STD_OUTPUT_HANDLE
        call [GetStdHandle]
        push dword 0
        push dword written
        push dword [wlen]
        push dword obuf
        push eax
        call [WriteFile]
        ret

; ---------------- register access (keeps the indexes and locks as found) ----------------
; Read all registers into the state at EDI: SR00-1F, CR00-FF, GR00-08, MISC, and on the Aurora64V+
; (CR2D/CR2E = 88h 12h, [isav] = 1) SR20-6F -> +298, SR49 as 0. Keeps ESI.
readstate:
        push esi
        push edi
        mov dx,0x3CC
        in al,dx
        mov [edi+297],al                ; MISC
        mov word [crtc],0x3B4
        test al,1
        jz .c
        mov word [crtc],0x3D4
.c:     mov dx,0x3C4                    ; save indexes and locks
        in al,dx
        mov [sri],al
        mov dx,0x3CE
        in al,dx
        mov [gri],al
        mov dx,[crtc]
        in al,dx
        mov [cri],al
        mov ecx,0x05                    ; no Trio64-family card: SR00-04 and CR00-18, no lock (#269)
        mov esi,0x19
        cmp dword [pcia],0
        je .sr0
        mov ecx,32                      ; SR00-1F, CR00-FF
        mov esi,256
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
        mov al,0x06
        out dx,al
        mov dx,[crtc]
        mov ax,0x4838
        out dx,ax
        mov ax,0xA539
        out dx,ax
.sr0:   xor ebx,ebx                     ; SR00-1F (ECX of them) -> +0
.sr:    mov dx,0x3C4
        mov al,bl
        call rdreg
        mov [edi+ebx],ah
        inc ebx
        cmp ebx,ecx
        jb .sr
        cmp dword [pcia],0
        je .cr0
        mov al,[sr08]
        mov [edi+8],al
        mov al,0x2D
        call rdcr
        cmp ah,0x88
        jne .cr0
        mov al,0x2E
        call rdcr
        cmp ah,0x12
        jne .cr0
        mov byte [isav],1
        mov ebx,0x20                    ; SR20-6F -> +298
.sa:    xor al,al
        cmp bl,0x49                     ; the icon colour stack: a read moves it
        je .sb
        mov dx,0x3C4
        mov al,bl
        out dx,al
        inc dx
        in al,dx
.sb:    mov [edi+298-0x20+ebx],al
        inc ebx
        cmp ebx,0x70
        jb .sa
.cr0:   xor ebx,ebx                     ; CR00-FF (ESI of them) -> +32
.cr:    xor ah,ah
        mov al,bl                       ; CR80-CRFF are CR00-CR7F on the Trio32/Trio64 (#74)
        and al,0x7F
        cmp al,0x45
        je .cs
        cmp al,0x4A
        je .cs
        cmp al,0x4B
        je .cs
        cmp al,0x6F                     ; CR6F (CR2D-2F are read by now): not on a Trio64V+ (#267)
        jne .crd
        push eax
        push edx
        mov al,[edi+32+0x2D]
        mov ah,[edi+32+0x2E]
        mov dl,[edi+32+0x2F]
        IS_VPLUS
        setz [vp6f]
        pop edx
        pop eax
        jz .cs
.crd:   mov al,bl
        call rdcr
.cs:    mov [edi+32+ebx],ah
        inc ebx
        cmp ebx,esi
        jb .cr
        cmp dword [pcia],0
        je .gr0
        mov al,[cr38]
        mov [edi+32+0x38],al
        mov al,[cr39]
        mov [edi+32+0x39],al
.gr0:   xor ebx,ebx                     ; GR00-08 -> +288
.gr:    mov dx,0x3CE
        mov al,bl
        call rdreg
        mov [edi+288+ebx],ah
        inc ebx
        cmp ebx,9
        jb .gr
        cmp dword [pcia],0              ; restore locks (only unlocked on a Trio64-family card)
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
.ri:    mov dx,[crtc]                   ; and indexes
        mov al,[cri]
        out dx,al
        mov dx,0x3C4
        mov al,[sri]
        out dx,al
        mov dx,0x3CE
        mov al,[gri]
        out dx,al
        pop edi
        pop esi
        ret

rdcr:   mov dx,[crtc]                   ; CR index AL -> AH

; Register AL behind the index port DX (3C4h, 3CEh, 3D4h) -> AH; DX kept, the index left at AL.
; The display driver uses the same index ports on the Windows desktop: if it moves the index between
; the index write and the data read, the value is another register's. So the index is read back after
; the data; while it no longer holds AL the read is made again, at most 8 times (issue #344). The
; Trio32/Trio64 decode CRTC index bits 6-0 only (#74), so AL with bit 7 cleared counts as unchanged.
rdreg:  push ecx
        mov ch,al
        mov cl,8
.try:   mov al,ch
        out dx,al
        inc dx
        in al,dx
        dec dx
        mov ah,al
        in al,dx                        ; the index back
        cmp al,ch
        je .ok
        or al,0x80                      ; bit 7 dropped (Trio32/Trio64 CRTC, #74)
        cmp al,ch
        je .ok
        dec cl
        jnz .try
.ok:    mov al,ch
        pop ecx
        ret

; Full snapshot text at EDI (advanced): header, MISC FEAT PEL TICK, SR, CR, GR, PCI. Reads into stateA.
snapshot:
        mov esi,s_head
        call str
        mov esi,label
        call str
        mov esi,s_win
        call str
        push edi
        mov edi,stateA
        call readstate
        pop edi
        mov esi,s_misc
        call str
        mov al,[stateA+297]
        call hex2
        mov esi,s_feat
        call str
        mov dx,0x3CA
        in al,dx
        call hex2
        mov esi,s_pel
        call str
        mov dx,0x3C6
        in al,dx
        call hex2
        mov esi,s_tick
        call str
        call [GetTickCount]
        call hex8
        call crlf
        xor ebx,ebx                     ; SR rows
.sr:    test bl,15
        jnz .s1
        mov esi,s_sr
        call str
        mov al,bl
        call hex2
        mov al,':'
        stosb
.s1:    mov al,' '
        stosb
        cmp ebx,0x04                    ; SR05-1F: "--" when not read (#269)
        jbe .sv
        cmp dword [pcia],0
        jne .sv
        mov ax,'--'
        stosw
        jmp .sn
.sv:    mov al,[stateA+ebx]
        call hex2
.sn:    inc ebx
        test bl,15
        jnz .s2
        call crlf
.s2:    cmp ebx,32
        jb .sr
        cmp byte [isav],1               ; SR20-6F of the Aurora64V+
        jne .s6
.s3:    test bl,15
        jnz .s4
        mov esi,s_sr
        call str
        mov al,bl
        call hex2
        mov al,':'
        stosb
.s4:    mov al,' '
        stosb
        mov ax,'--'
        cmp bl,0x49
        je .s5
        mov al,[stateA+298-0x20+ebx]
        call hex2
        jmp .s7
.s5:    stosw
.s7:    inc ebx
        test bl,15
        jnz .s3
        call crlf
        cmp ebx,0x70
        jb .s3
.s6:    xor ebx,ebx                     ; CR rows
.cr:    test bl,15
        jnz .c1
        mov esi,s_cr
        call str
        mov al,bl
        call hex2
        mov al,':'
        stosb
.c1:    mov al,' '
        stosb
        cmp ebx,0x18                    ; CR19-FF: "--" when not read (#269)
        jbe .cv
        cmp dword [pcia],0
        je .cd
        mov al,bl                       ; CRC5, CRCA, CRCB as CR45, CR4A, CR4B (#74)
        and al,0x7F
        cmp al,0x45
        je .cd
        cmp al,0x4A
        je .cd
        cmp al,0x4B
        je .cd
        cmp al,0x6F                     ; CR6F, CREF: "--" when not read (Trio64V+, #267)
        jne .cv
        cmp byte [vp6f],0
        jne .cd
.cv:    mov al,[stateA+32+ebx]
        call hex2
        jmp .c2
.cd:    mov ax,'--'
        stosw
.c2:    inc ebx
        test bl,15
        jnz .c3
        call crlf
.c3:    cmp ebx,256
        jb .cr
        mov esi,s_gr                    ; GR
        call str
        xor ebx,ebx
.gr:    mov al,' '
        stosb
        mov al,[stateA+288+ebx]
        call hex2
        inc ebx
        cmp ebx,9
        jb .gr
        call crlf
        mov esi,s_pci                   ; PCI configuration of the card pcifind found
        call str
        mov ecx,[pcia]
        test ecx,ecx
        jz .na
        mov dx,0xCF8
        in eax,dx
        mov [cf8],eax
        xor ebx,ebx
.pr:    mov al,' '
        stosb
        mov eax,ecx
        or eax,ebx
        mov dx,0xCF8
        out dx,eax
        mov dx,0xCFC
        in eax,dx
        call hex8
        add ebx,4
        cmp ebx,0x40
        jb .pr
        mov eax,[cf8]
        mov dx,0xCF8
        out dx,eax
        jmp .pe
.na:    mov esi,s_na
        call str
.pe:    call crlf
        cmp byte [eng],0
        je .ne
        call engine
.ne:    call crlf
        ret

; /E: the graphics engine's state as "ENGINE:" and "BEE8RD:" lines at EDI (advanced), issue #342.
; Only on a Trio64-family card with CR40 bit 0 = 1 (the engine registers open, as a display driver
; leaves them); nothing is opened. SR09 bit 7 (MMIO only, set by the Windows 98 driver) is cleared
; for the port reads and put back, so programmed I/O reaches the registers while the driver keeps
; its MMIO (V+ SR9). GP_STAT (9AE8h) and SUBSYS_STAT (42E8h) are read as found. Once the engine is
; idle with its FIFO empty (9AE8h bit 9 = 0, bit 10 = 1, at most 1000 reads), READ_SEL (BEE8h index
; Fh) = 0 and eleven reads of BEE8h give BEE8h index 0-4, A, E, then 9AE8h, 42E8h, 46E8h and BEE8h
; index D (V+ and T32/64 RD_REG_DT and READ_SEL); a busy engine is not read. The READ_SEL write is
; the one write to the engine. SR08, CR38, CR39 and the indexes are put back.
engine: mov esi,s_eng
        call str
        cmp dword [pcia],0
        jne .card
        mov esi,s_na
        call str
        jmp crlf
.card:  push edi
        mov dx,0x3C4                    ; save indexes and locks, unlock
        in al,dx
        mov [sri],al
        mov dx,[crtc]
        in al,dx
        mov [cri],al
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
        mov al,0x06
        out dx,al
        mov dx,[crtc]
        mov ax,0x4838
        out dx,ax
        mov ax,0xA539
        out dx,ax
        mov byte [engst],0              ; 0 = closed
        mov al,0x40
        call rdcr
        test ah,1
        jz .rest
        mov dx,0x3C4                    ; SR09 bit 7 off for the port reads
        mov al,0x09
        out dx,al
        inc dx
        in al,dx
        mov [sr09],al
        and al,0x7F
        out dx,al
        mov dx,0x9AE8
        in ax,dx
        mov [gpst],ax
        mov dx,0x42E8
        in ax,dx
        mov [sust],ax
        mov byte [engst],1              ; 1 = busy
        mov dx,0x9AE8
        mov ecx,1000
.idle:  in ax,dx
        mov [gpst2],ax
        and ax,0x0600
        cmp ax,0x0400
        je .rd
        loop .idle
        jmp .sr9
.rd:    mov byte [engst],2              ; 2 = read
        mov dx,0xBEE8
        mov ax,0xF000                   ; READ_SEL = 0
        out dx,ax
        mov edi,rdv
        mov ecx,11
.rl:    in ax,dx
        stosw
        loop .rl
.sr9:   mov dx,0x3C4
        mov al,0x09
        mov ah,[sr09]
        out dx,ax
.rest:  mov dx,[crtc]                   ; locks and indexes back
        mov al,0x39
        mov ah,[cr39]
        out dx,ax
        mov al,0x38
        mov ah,[cr38]
        out dx,ax
        mov al,[cri]
        out dx,al
        mov dx,0x3C4
        mov al,0x08
        mov ah,[sr08]
        out dx,ax
        mov al,[sri]
        out dx,al
        pop edi
        cmp byte [engst],0
        jne .open
        mov esi,s_closed
        call str
        jmp crlf
.open:  mov esi,s_gpst
        call str
        mov ax,[gpst]
        call hex4
        mov esi,s_sust
        call str
        mov ax,[sust]
        call hex4
        mov esi,s_sr09
        call str
        mov al,[sr09]
        call hex2
        call crlf
        mov esi,s_rd
        call str
        cmp byte [engst],2
        je .vals
        mov esi,s_busy
        call str
        mov ax,[gpst2]
        call hex4
        mov esi,s_busy2
        call str
        jmp crlf
.vals:  mov esi,s_rdn
        xor ebx,ebx
.vl:    call str
        mov ax,[rdv+ebx*2]
        call hex4
        inc ebx
        cmp ebx,11
        jb .vl
        jmp crlf

; The card: PCI 5333h, the Trio64 family (the header), mechanism 1, bus 0 -> [pcia] = its configuration
; address (80000000h + device << 11), 0 when none is found. CF8h restored.
pcifind:
        mov dword [pcia],0
        mov dx,0xCF8
        in eax,dx
        mov [cf8],eax
        mov ecx,0x80000000              ; bus 0, device 0..31, function 0
.fd:    mov eax,ecx
        mov dx,0xCF8
        out dx,eax
        mov dx,0xCFC
        in eax,dx
        cmp eax,0x89015333              ; Trio64V2/DX/GX
        je .fo
        cmp eax,0x89005333              ; Trio64V2/DX, 86C755 (The PCI ID Repository)
        je .fo
        cmp eax,0x88115333              ; Trio32, Trio64, Trio64V+
        je .fo
        cmp eax,0x88135333              ; Trio32/64 vers 3 (The PCI ID Repository)
        je .fo
        cmp eax,0x88145333              ; Trio64UV+
        je .fo
        cmp eax,0x89045333              ; Trio3D (PCI ID, as chipfind)
        je .fo
        cmp eax,0x8A135333              ; Trio3D/2X (PCI ID, as chipfind)
        je .fo
        cmp eax,0x88125333              ; Aurora64V+
        je .fo
        cmp eax,0x56315333              ; ViRGE
        je .fo
        mov edx,eax                     ; 8905h-890Fh: Trio64V+ family (The PCI ID Repository)
        sub edx,0x89055333
        test dx,dx                      ; vendor 5333h
        jnz .nx
        cmp edx,0x890F0000-0x89050000
        jbe .fo
.nx:    add ecx,0x800
        cmp ecx,0x80010000
        jb .fd
        jmp .e
.fo:    mov [pcia],ecx
.e:     mov eax,[cf8]
        mov dx,0xCF8
        out dx,eax
        ret

; Changes from stateA to stateB as "+<ms> NAME old->new" lines at EDI (advanced).
diff:   xor ebx,ebx
.l:     mov al,[stateA+ebx]
        cmp al,[stateB+ebx]
        je .n
        cmp ebx,0x17                    ; SR17, the clock synthesizer test counter, runs
        je .n
        cmp ebx,32+0x45                 ; cursor position, pattern address and colour stack
        jb .y
        cmp ebx,32+0x4F
        jbe .n
        cmp ebx,32+0xC5                 ; and their mirrors CRC5-CRCF on the Trio32/Trio64 (#74)
        jb .y
        cmp ebx,32+0xCF
        jbe .n
.y:     mov al,'+'
        stosb
        mov eax,[t_now]
        call dec32
        mov al,' '
        stosb
        cmp ebx,32
        jb .sr
        cmp ebx,288
        jb .cr
        cmp ebx,297
        je .mi
        ja .sx
        mov ax,'GR'
        stosw
        mov eax,ebx
        sub eax,288
        jmp .nm
.sx:    mov ax,'SR'                     ; SR20-6F of the Aurora64V+
        stosw
        mov eax,ebx
        sub eax,298-0x20
        jmp .nm
.mi:    mov esi,s_misc0
        call str
        jmp .v
.sr:    mov ax,'SR'
        stosw
        mov eax,ebx
        jmp .nm
.cr:    mov ax,'CR'
        stosw
        mov eax,ebx
        sub eax,32
.nm:    call hex2
.v:     mov al,' '
        stosb
        mov al,[stateA+ebx]
        call hex2
        mov ax,'->'
        stosw
        mov al,[stateB+ebx]
        call hex2
        call crlf
.n:     inc ebx
        cmp ebx,298+0x50
        jb .l
        ret

; ---------------- text helpers ----------------
str:    lodsb                           ; 0-terminated ESI -> EDI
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
hex4:   push eax
        mov al,ah
        call hex2
        pop eax
hex2:   push eax
        shr al,4
        call .n
        pop eax
        push eax
        and al,15
        call .n
        pop eax
        ret
.n:     add al,'0'
        cmp al,'9'
        jbe .o
        add al,7
.o:     stosb
        ret
dec32:  push ebx                        ; EAX unsigned decimal
        push ecx
        push edx
        mov ebx,10
        xor ecx,ecx
.d:     xor edx,edx
        div ebx
        push edx
        inc ecx
        or eax,eax
        jnz .d
.p:     pop eax
        add al,'0'
        stosb
        loop .p
        pop edx
        pop ecx
        pop ebx
        ret

; ---------------- data ----------------
fname   db 'VGAREGS.TXT',0
s_head  db 'VGAREGSW ',VERSION,' [',0
s_win   db '] Win32',13,10,0
s_misc  db 'MISC=',0
s_misc0 db 'MISC',0
s_feat  db ' FEAT=',0
s_pel   db ' PEL=',0
s_tick  db ' TICK=',0
s_sr    db 'SR',0
s_cr    db 'CR',0
s_gr    db 'GR00:',0
s_pci   db 'PCI00:',0
s_na    db ' n/a',0
s_snap  db 0
s_watch db 'WATCH ',0
s_watch2 db ' s, changes as +<ms> REG old->new (CR46-4F, CRC6-CF not compared):',13,10,0
s_end   db 'END OF WATCH',13,10,0
s_eng   db 'ENGINE:',0
s_closed db ' closed (CR40 bit 0 = 0), not read',0
s_gpst  db ' GP_STAT=',0
s_sust  db ' SUBSYS_STAT=',0
s_sr09  db ' SR09=',0
s_rd    db 'BEE8RD:',0
s_busy  db ' not read, the engine busy (GP_STAT=',0
s_busy2 db ' after 1000 reads)',0
s_rdn   db ' 0=',0,' 1=',0,' 2=',0,' 3=',0,' 4=',0,' A=',0,' E=',0,' 9AE8=',0,' 42E8=',0,' 46E8=',0,' D=',0
s_ok    db 'VGAREGSW ',VERSION,': written to VGAREGS.TXT',13,10,0
s_ferr  db 'VGAREGSW ',VERSION,': cannot write VGAREGS.TXT',13,10,0
s_use   db 'VGAREGSW ',VERSION,' - Trio64-family register snapshot from the Windows 9x desktop, appended to VGAREGS.TXT',13,10
        db '  VGAREGSW [label]       one snapshot with an optional label',13,10
        db '  VGAREGSW /W n [label]  snapshot, then log every register change for n seconds (every 100 ms)',13,10
        db '  VGAREGSW /E [label]    with the graphics engine state (GP_STAT, BEE8h read-back); with /W too',13,10
        db '  VGAREGSW /H, /?        this help',13,10,0
        align 4
watch_s dd 0
t0      dd 0
t_now   dd 0
t_end   dd 0
wlen    dd 0
written dd 0
hfile   dd 0
cf8     dd 0
pcia    dd 0                            ; the card's PCI configuration address, 0 = none (pcifind)
crtc    dw 0x3D4
sri     db 0
gri     db 0
cri     db 0
cr38    db 0
cr39    db 0
isav    db 0                            ; 1 = Aurora64V+
sr08    db 0
eng     db 0                            ; 1 = /E
engst   db 0                            ; /E: 0 = engine closed, 1 = busy, 2 = read
sr09    db 0
        align 2
gpst    dw 0                            ; /E: GP_STAT and SUBSYS_STAT as found
sust    dw 0
gpst2   dw 0                            ; GP_STAT at the last idle check
rdv     times 11 dw 0                   ; the BEE8h reads
vp6f    db 0                            ; 1 = a Trio64V+: CR6F and CREF not read (#267)
label   times 64 db 0

; imports from KERNEL32.DLL
        align 4
imp:    dd ilt - BASE, 0, 0, dllname - BASE, iat - BASE
        dd 0, 0, 0, 0, 0
imp_end:
%macro IMPORTS 0-*
ilt:
%rep %0
        dd hn_%1 - BASE
%rotate 1
%endrep
        dd 0
iat:
%rep %0
%1:     dd hn_%1 - BASE
%rotate 1
%endrep
        dd 0
%rep %0
hn_%1:  dw 0
        db %str(%1),0
        align 2
%rotate 1
%endrep
%endmacro
        IMPORTS ExitProcess, GetStdHandle, WriteFile, FlushFileBuffers, CreateFileA, SetFilePointer, CloseHandle, GetCommandLineA, Sleep, GetTickCount
dllname db 'KERNEL32.DLL',0
        align 16
text_end:
text_size  equ text_end - tstart
text_raw   equ (text_size + 0x1FF) & ~0x1FF
obuf       equ TEXTVA + text_raw            ; uninitialised: output buffer and two register states
stateA     equ obuf + BUFSZ
stateB     equ stateA + STATESZ
text_vsize equ text_raw + BUFSZ + 2*STATESZ
pe_size equ 0x1000 + ((text_vsize + 0xFFF) & ~0xFFF)
        times text_raw - text_size db 0
