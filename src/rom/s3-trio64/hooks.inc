; s3-trio64/hooks.inc - the S3 Trio64 family's own capabilities and values: what differs between
; its chips, set by each profile (764.inc, 765.inc) and tested only by the family's code.
; Layer: S3 Trio64 family
;
; Capabilities (0 or 1; the family's code tests them with %if HAS_x, never %ifdef):
;   HAS_DDC_SERIAL   the DDC lines through the serial port MMFF20 (V+ 12.6, MMFF20; reached through
;                    V+ 15.3.1; vga/vbe/ddc.inc)
;   HAS_3C3_WAKE     3C3h = 01h after the unlock, whatever the chip answered (POST-46)
;   HAS_EDO1         CR36 bits 3-2 = 00b is 1-cycle EDO (POST-47)
;   HAS_4MB_EDO      4 MB tried with EDO memory too (POST-48)
;   HAS_STREAMS      the streams FIFO MM81EC = 00003000h (its power-on value) written once at
;                    POST, and in no mode set (POST-49, MODE-153; decision VP-FIFO-5, issue #372)
;   HAS_FIFO_M_MCLK  the display FIFO M in MCLKs, one value in every mode (MODE-153; vesaparm.py)
;   HAS_FC_LPB       SRD bits 1-0 = 11b after POST: the LPB feature connector on (V+ 12.5, SRD;
;                    POST-36e's Trio64V+ exception, decision SRD-LPB, issue #504)
;   HAS_CR66_ENH     a VGA mode set clears CR66 bit 0 (EN ENH) as well as 4AE8h bit 0 (MODE-163,
;                    VP-REG-1; s3-trio64/mode/s3regs.inc load_engine)
;   HAS_PCI_DISC     CR66 bit 3, the PCI disconnect on a full or busy Command FIFO (VP-REG-2, REG-2),
;                    which PCI_DISCONNECT 1 turns on with bit 7 (s3-trio64/hw/pcibus.inc)
; Values:
;   CHIP_CR30, CHIP_CR2E, CHIP_CR2F_MASK, CHIP_CR2F_BITS   the chip's IDs (ext_chip_match)
;   VGA_CR54         CR54 in the VGA modes (s3-trio64/mode/s3regs.inc)
; Build inputs of a board profile (build.py passes them all; 0 or 1; the PCI ones s3-trio64/hw/pcibus.inc):
;   PCI_BURST        PCI read bursts (CR3A bit 7 = 0) in the packed and direct colour modes, default 1
;   PCI_DISCONNECT   PCI disconnects (CR66 bits 7 and 3) in the same modes, default 0 (issue #646); PCI_BURST
;                    0 needs it 1 (T64-PCI-1), and build.py turns it on then. 0: no mode set writes the bits
;   RAS_SHORT_LOW    POST sets MM81EC bit 15, the DRAM's RAS low time 2.5 MCLKs (VP-MEM-6), default 0
;                    (POST-49, decision MM81EC-OBS); needs HAS_STREAMS (post_streams)
;   RAS_SHORT_PRECHARGE  POST sets CR58 bit 7, the RAS precharge 0.5 MCLK shorter and the RAS low time 0.5
;                    longer (MEM-2), default 0 (POST-13, POST-18; post_linear)
;   RAS_LONG_PRECHARGE  POST clears CR68 bit 3, a RAS precharge of 3.5 MCLKs whatever the strap says, default 0
;                    (POST-18; post_linear). build.py sets it with RAS_SHORT_PRECHARGE in a Trio64V+ image above 57 MHz
;   EDO_CYCLES       1 or 2: POST sets 1-cycle or 2-cycle EDO on a Trio64V+, CR36 bits 3-2 = 00b or 10b
;                    (VP-MEM-3; post_linear). Default 2 with HAS_EDO1 (owner, 1 January 2027: a departure from
;                    POST-47), else 0, the strapped type

CAPABILITY HAS_DDC_SERIAL
CAPABILITY HAS_3C3_WAKE
CAPABILITY HAS_EDO1
CAPABILITY HAS_4MB_EDO
CAPABILITY HAS_STREAMS
CAPABILITY HAS_FIFO_M_MCLK
CAPABILITY HAS_FC_LPB
CAPABILITY HAS_CR66_ENH
CAPABILITY HAS_PCI_DISC
VALUE CHIP_CR30
VALUE CHIP_CR2E
VALUE CHIP_CR2F_MASK
VALUE CHIP_CR2F_BITS
VALUE VGA_CR54
%ifndef PCI_BURST
%define PCI_BURST        1
%endif
%ifndef PCI_DISCONNECT
%define PCI_DISCONNECT   0
%endif
%if PCI_BURST == 0 && PCI_DISCONNECT == 0
%error "PCI_BURST 0 needs PCI_DISCONNECT 1 (T64-PCI-1)"
%endif
%ifndef RAS_SHORT_LOW
%define RAS_SHORT_LOW    0
%endif
%ifndef RAS_SHORT_PRECHARGE
%define RAS_SHORT_PRECHARGE 0
%endif
%ifndef RAS_LONG_PRECHARGE
%define RAS_LONG_PRECHARGE 0
%endif
%if RAS_SHORT_LOW && HAS_STREAMS == 0
%error "RAS_SHORT_LOW 1 needs HAS_STREAMS 1 (MM81EC, VP-MEM-6)"
%endif
%ifndef EDO_CYCLES
%if HAS_EDO1
%define EDO_CYCLES       2
%else
%define EDO_CYCLES       0
%endif
%endif
%if EDO_CYCLES && HAS_EDO1 == 0
%error "EDO_CYCLES needs HAS_EDO1 1 (CR36 bits 3-2 = 00b, VP-MEM-3)"
%endif
