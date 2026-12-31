# Ideas

Maybe to implement. 


1. A DOS TSR that gives the full CGA behaviour where a program writes the CGA hardware directly
   (the CGA Compatibility Tester and CT.EXE 7.70 do, in their "direct write" screens). A VGA has
   no CGA mode control (3D8h) or colour select (3D9h) register, and CGA values written into the
   CRTC give another picture (an 8-line character height on the 400-line display fills only the
   top half). On a 386 or later under a memory manager that traps port accesses (JEMM386 with a
   JLOAD module, or QEMM's port trapping, as SBEMU uses them for the Sound Blaster), the TSR
   would translate the writes:
   - 3D9h: background, border, foreground and palette into the attribute registers, as the ROM's
     AH=0Bh does ([src/rom/vga/palette/cgapal.inc](src/rom/vga/palette/cgapal.inc));
   - 3D8h: blink into AR10 bit 3, video enable, and the 40/80-column and text/graphics switches
     as mode sets;
   - 3D4h/3D5h: the CGA timing values scaled to the VGA (character height and vertical registers
     doubled for 400 lines, the cursor shape).

   It cannot help with effects timed to a scan line (raster bars, per-frame row tricks: each
   trapped access costs many microseconds), CGA snow, composite artifact colours, or programs
   that run in real mode without the memory manager. MS EMM386, which the test VM loads, has as
   far as we know no port trapping for DOS programs. It would be a tool in
   [src/tools](src/tools/), apart from the ROM.

2. One ROM for PCI and VL-Bus. The present PCI option ROM could find out at POST which bus the card is
   on and act on it, so a VL-Bus (VLB) card needs no image of its own. Not implemented, and not tried
   on a VL-Bus card. What VL-Bus and ISA support need in all is in issue #623.

   **The check.** CR36 bits 1-0, "System Bus Select", hold the strapping pins PD1-PD0 as they were at
   reset: 01b is VL-Bus, 10b is PCI, 00b and 11b are reserved. The bits are read only, and the Trio64
   and the Trio64V+ have the same ones (T32/64 table 5-2 and CR36; V+ CR36; POST-7).
   - CR36 can be read only after the wake-up and the unlock. `chip_post`
     ([src/rom/s3-trio64/post/chip.inc](src/rom/s3-trio64/post/chip.inc)) already does both in
     `post_wake`, before `post_pci`, so the check fits between the two.
   - Only 01b should count as VL-Bus. Anything else, a chip that does not answer (FFh) included, stays
     on the PCI path, so today's cards see no change.
   - Some of our boards have floating strapping pins, but every CR36 value recorded in
     [AGENTS.md](AGENTS.md) (8Eh, 9Eh, CEh, DEh, D2h, 92h) has 10b in these bits.

   **What POST would do on VL-Bus.**
   - Skip `post_pci`. AX holds the card's PCI address only when a PCI system BIOS calls the ROM; on
     VL-Bus it means nothing, and on a board with both buses it could by chance address another S3 card.
     The path for "not our device" exists already: `post_pci` returns CF = 1 and `post_linear` leaves
     CR5A as found.
   - Keep the VL-Bus timing the board needs: CR40 bit 4 (decode wait state) and CR58 bit 3 (address
     latch delay). POST keeps the first and clears the second today, as POST-13 asks, so this needs a rule.

   **What should work as it is.** The header (55h AAh, the length, the entry at offset 3, the checksum) is
   that of any option ROM, and a system BIOS without PCI has no reason to look at the PCI data structure.
   The image is 32 KB, the usual VL-Bus ROM range C0000h-C7FFFh (T32/64 10.1.4), and never writes to
   itself, so it can run without a shadow copy, only slower: each byte is then read over ISA.

   **What is open.**
   - The linear frame buffer (VBE 2.0). There is no PCI base address register, so the ROM would have to
     choose a base and write CR59/CR5A. With a 64-bit memory bus (2 MB or more) the Trio64 decodes only
     address lines up to SA26 and the board's own logic decodes the rest (SAUP, T32/64 6.2), so the
     addresses that work differ by board (S3 recommends decoding below 512 MB). V2E-23 says the BIOS assigns no base; a VL-Bus rule has to
     come from the dirty side.
   - The tools find the chip through the PCI BIOS
     ([src/tools/common/chip.inc](src/tools/common/chip.inc)) and need another way on VL-Bus: the chip
     ID registers CR2D-CR30, read after an unlock.

   **Test without a card.** The emulator can hold CR36 at a value (`Machine.cr36`,
   [src/emu/vgaemu.py](src/emu/vgaemu.py)): with 01b there, POST must make no PCI configuration access
   and still reach mode 03h.
