# src/rom: rules for the video BIOS source

Project-wide rules, including the hard rules for the ROM, are in [../../AGENTS.md](../../AGENTS.md).
The assembly and speed rules:

@../assembly.md

## ROM source

The ROM is a clean-room work, and its source has to show that. Readability and simplicity come
before speed and size there.

- The comments prove that the ROM rests on clean-room information alone, so a reader or leak
  reviewer can check each choice. Every comment that explains why the code does something, and
  every value or register sequence, cites its clean-side source:
  - first the clean-room rule: the S3 facts of [cleanroom-facts/s3/](../../cleanroom-facts/s3/)
    (chip rules `T64-...`, `PLL-n`, `REG-n`; spec A `POST-n`, `ROM-n`; spec B `MODE-101` and up;
    spec C `VBE-n`) or the generic VGA BIOS facts of
    [bios-rules.md](../../cleanroom-facts/s3/bios-rules.md) (`Bxx-n`, `BDA-n`, `TAB-n`, `MODE-1`
    to `MODE-16`), checked to exist there;
  - then, where it helps the reader verify, the allowlisted public source the rule rests on, by
    section, table or register (`T32/64 11.1`, `PCI 2.3 6.3.1.2`, `Ferraro 11.13.7`, `RBIL`,
    `VBE12 n`, `DMT`, `VGATEST`);
  - or "project choice" with the reason, or the decision or question (`Q-yyyy-mm-dd-n`) where no
    source settles it.

  Give enough to look it up and follow the code: the ID, the section, the register and bit
  names, and in a few words what the rule requires. Don't copy paragraphs, tables or register
  descriptions from the rules or the sources. The citation legend and the provenance statement
  are at the top of [s3trio64.asm](s3trio64.asm); keep them current, and add a source to the
  legend only if [readings.md](../../cleanroom-facts/s3/cleanroom/readings.md) or the allowlist
  names it.
- Nothing comes from a vendor BIOS: no code, tables, strings, labels, routine structure or comments
  from a vendor ROM, its disassembly or its source. Neither the source nor the image names a BIOS
  vendor (rule ROM-10); the chip maker and the chip ("S3", "Trio64") may be named. A system BIOS
  seen on a real board is described by what it does, not by its maker.
- Help the reader who has not written an option ROM or a VGA BIOS before: a short note at the top
  of a file or routine on what is going on and where to read about it (a chapter or section of
  PCI 2.3, the S3 data book, Ferraro, RBIL or the IBM reference). Point to the book; do not repeat
  it beyond the minimum needed to follow the code.
- Use the names in [defs.inc](defs.inc) (ports, BIOS data area fields, the INT 10h
  caller frame `[bp+CALLER_xx]`, the `SET_CR`/`MOD_CR`/`SET_SR`/`MOD_SR` macros) instead of bare
  numbers.
- One topic per file: the main file (`s3trio64.asm`, `rom.asm` after the move to layers) holds the header, the init outline and the include list,
  and its file map lists every file; the files of a topic are in a folder (`hw/`, `post/`,
  `mode/`, `palette/`, `font/`, `text/`, `gfx/`, `info/`, `state/`, `vbe/`, `tables/`), and the
  topic folders sit inside the folder of their layer ("Layers" below). Each
  `.inc` file starts with its path, what it holds and the sources it rests on. A file that grows
  past about 400 lines and holds more than one topic is split at its topic seams. A new INT 10h
  function goes into the file of its group and into `int10_table` ([int10.inc](int10.inc)).
- The image layout is fixed and stays so (owner's decision): the code from offset 0, then the one
  block of free space (00h), then the mode data (the `modedata` section: the mode tables and the
  published tables of tables/), and the fonts last, ending at 7FFFh. New code goes in `.text`, new
  mode data in `modedata`, a new font in `fonts`; nothing goes after the fonts, and the free
  space stays one block between the code and the mode data. The sections are set at the top of
  [s3trio64.asm](s3trio64.asm), and build.py prints the free space after each build.
- Shared routines: code that two or more places repeat, or nearly repeat with a parameter, goes
  into one routine when that saves space and reads at least as well; a routine with no caller is
  removed, and one left with a single short caller is folded back into it. The hot paths
  (character output, scrolling, the per-pixel and per-line loops) call no new routine inside
  their loops: a shared routine is called once per call or per block there, not per line.
- A jump table ends with `dw 0`, so `src/emu/codemap.py` (the coverage map) sees where it ends.

## Layers: generic, family, chip

The ROM is built once per chip (build.py --chip): 86c764.vbi, 86c765.vbi, later the 86C775 and
chips of other families and vendors. One source serves them all, and every piece of code belongs
to exactly one of three layers, from the most general to the most specific:

| Layer | Holds | Where | Rests on |
| --- | --- | --- | --- |
| generic | what any VGA does, and the VBE frame: INT 10h, the BIOS data, the standard modes, fonts, text and pixel output, the VBE dispatch and information blocks, the DDC2B protocol | `vga/` | `Bxx`, `BDA`, `TAB`, `MODE-1` to `MODE-16`, `VBE-n`; IBM, Ferraro, VGADOC, RBIL, VBE, I2C |
| family | everything vendor-specific that the family's data book gives for all its chips: POST, unlock, chip ID, clocks, banking, the extended CRTC, the display FIFO, the graphics engine, memory sizing | `s3-trio64/` | the Trio64 book (T32/64) and the spec rows built on it |
| chip | what one chip, or some chips of the family, do differently: the 86C765's DDC lines through MMFF20, 3C3h wake, FIFO M in MCLKs, 1-cycle EDO, 4 MB of EDO | the chip's profile `s3-trio64/765.inc` lists each one and where it is: a profile value, a `%if HAS_x` in a family file, or a file of its own | the chip's own book (db018 for the 86C765) and the spec rows built on it |

There is no vendor layer: nothing is shared between families, not even between two families of
one vendor, so a family folder holds all of the vendor's code that family needs.

### Where code goes

- Code goes in the most general layer that covers every chip that uses it, and what the code
  relies on decides, not which images need it today: a fact only the Trio64 book gives makes it
  family code even if every image has it. A citation's ID does not tell the layer (POST-46 and
  VP-MEM-3 are 86C765 rows); the source behind it does. A generic file may cite a chip's book for
  how a VGA register behaves there (CR22, T32/64 14-32, in state/hwstate.inc).
- Generic code touches no register or port the IBM VGA lacks. On the Trio64 those are CR2D and
  up, SR08 and up, 46E8h, 4AE8h and the graphics engine's ports; CR22, CR24 and CR26 are the
  VGA's own. It reaches them through a hook. The access macros (`SET_CR`, `MOD_CR`, `SET_SR`,
  `MOD_SR`) and helpers (`cr_get`, ...) are generic: they only drive the index and data ports.
- A chip difference takes the first of these forms that fits, and the profile lists it either
  way, so a reader looking for a chip's differences starts at its profile:
  1. a value in the profile or a table row, with no `%if` in the code;
  2. a `%if HAS_x` block of at most about 6 lines, one per routine, in the family file, citing
     each branch (the 3C3h wake in `s3-trio64/post/chip.inc`);
  3. a file of its own, for anything larger: in the chip folder (`s3-trio64/765/`) when one chip
     has it, in the family folder named after its capability (`s3-trio64/ddcserial.inc`) as soon
     as a second chip of the family has it; the profiles that set the capability include it.
     The file is named after the capability in either place, so it keeps its name when it moves
     up (`s3-trio64/765/ddcserial.inc` becomes `s3-trio64/ddcserial.inc`). Code for one thing is
     never copied into two chip folders.
- An image does not ask at runtime which chip it runs on. Runtime tests are for what varies
  between the boards of one image: the setup register (CR65, 3C3h), the memory size and type,
  the revisions of one chip. A runtime chip test that stays says why next to it.
- Each `.inc` header has a `Layer:` line after its path (`Layer: generic`,
  `Layer: S3 Trio64 family`, `Layer: 86C765`), and the file map in the main file groups the
  files by layer. [defs.inc](defs.inc) splits the same way: the VGA ports, the BIOS data, the
  caller frame and the access macros stay generic; the S3 ports and register names go to
  `s3-trio64/defs.inc`.

### How an image is put together

- build.py holds one table, the only place that maps a chip code to its build: the profile file
  (`764` to `s3-trio64/764.inc`) and the values the Python generators need (the FIFO M unit for
  vesaparm.py). `--chip` picks a row; vesaparm.py gets the values as arguments and never tests a
  chip. No other code decides by chip number: no `%if` or `%ifdef` on a chip anywhere. Folder
  names, `Layer:` lines and comments do name the chip.
- build.py passes the profile to NASM (`-DPROFILE="s3-trio64/765.inc"`). The main file (generic)
  includes it first, before any other file, and never names a family folder. The profile holds:
  - the capabilities, with `%define`, so generic and family code can test them anywhere;
  - the macro `chip_code`, which includes the family's code (`s3-trio64/family.inc`) and the
    chip files; the main file expands it in `.text` after the generic code;
  - the macro `chip_data`, which includes the family's mode data (the S3 register lists of the
    modes); the main file expands it in `modedata`, before the fonts, which stay last.
- Capabilities are named `HAS_x` and are 0 or 1. The generic ones (listed in `vga/hooks.inc`)
  are tested by generic code: `HAS_DDC` says the family provides the DDC hooks, and the main file
  includes `vga/vbe/ddc.inc` when it is 1 and `vga/vbe/ddcnone.inc` (4F15h "no DDC", VBE-84) when
  it is 0. A family's own (listed in `s3-trio64/hooks.inc`: `HAS_DDC_SERIAL`, `HAS_EDO1`,
  `HAS_4MB_EDO`, `HAS_3C3_WAKE`, `HAS_FIFO_M_MCLK`) say how the family does something, and only
  its code tests them. Where a family capability needs a generic one, the family's hooks.inc
  says so with `%error` (`HAS_DDC_SERIAL` needs `HAS_DDC`). Every profile defines every
  capability of both lists, so a missing one stops the build (NASM: `%if` of an undefined name is
  an error); code tests `%if HAS_x` (`%if HAS_x == 0` for the other branch), never `%ifdef`.
- Hooks: `vga/hooks.inc` is the contract, with no code: every routine generic code calls in the
  family, with its in, out and kept registers. Every family provides every hook; the hooks of a
  generic capability (the DDC hooks of `HAS_DDC`) only where the profile sets it. A hook is a
  plain near call bound by `%include`, never a runtime table, so it costs what a call costs today;
  the hot-path rules of "Shared routines" above apply: no hook per pixel, character or line, and
  a bank hook only when the bank changes.
- A change to generic code is checked on every image, a change to family code on every image of
  the family, a change to chip code on that image; the PR and the card-run issue name the images.

### The same thing has the same name

A reader who knows one chip or family finds the same thing in another under the same name:

- Topic folders: every layer uses the same names (`hw/`, `post/`, `mode/`, `gfx/`, `state/`,
  `vbe/`, ...), and the files that share one job between layers have the same name
  (`vga/mode/clear.inc`, the CPU clear, and `s3-trio64/mode/clear.inc`, the engine clear).
- Hooks: every routine generic code calls in a family is `chip_<task>` (`chip_open`,
  `chip_bank`), with one name in every family; `chip_` marks the side that differs by family and
  chip. Nothing else starts with `chip_`.
- Routines inside a family are named for their task, without the vendor or the chip (the folder
  says it) and without `vga_` (that reads as generic): `ext_` for the extension registers
  (`ext_unlock`, `ext_list_save`), otherwise the topic (`mem_size`, `pll_set`). Routines that do
  the same task in two families have the same name, and two chips' versions of one routine have
  the same label (only one goes into an image).
- Capabilities, profiles and chip folders: one `HAS_x` name for one capability in every family;
  the profile is `<code>.inc` and the chip folder `<code>/`, by the NEXTNAME chip code (`764`,
  `765`, `775`, [tools.md](../../tools.md)).
- Registers and ports: one name for one register in every chip of a family, after the data
  book's (`S3_SUBSYS_ENABLE` keeps its prefix: it names a port, not a routine).

### Until the move is done

The source predates the layers: today every file is in a topic folder under src/rom, the main
file is [s3trio64.asm](s3trio64.asm) and build.py passes `-DCHIP_765`. The refactor-video-rom
skill ("Moving code into its layer") moves it in stages. Until a file has moved it stays where it
is, and its `Layer:` line, once it has one, says where it belongs.

## Rules from card runs

What the cards showed that the data book and the emulators do not; each comes with its issue.

- The horizontal blank ends before the line's last character clock: End Horizontal Blank (CR03
  bits 4-0, CR05 bit 7) at HT - 2 or earlier, never HT - 1. On the 764-P a blank end of HT - 1
  never matched, so blanking ran on into the next line and the left of every line stayed black;
  86Box and our emulator show the picture whole either way, so only a card run catches it. Every
  standard mode ends at HT - 2 (VGATEST). Leave CR5D bit 3 (blank + 64) at 0: on the card it
  blacked or darkened the screen. Issue #50; the dirty side made both rules from it: MODE-112
  (the blank ends at HT - 2) and MODE-113 (CR5D bits 3 and 5 stay 0) in
  [spec-b-modeset.md](../../cleanroom-facts/s3/cleanroom/spec-b-modeset.md).
- The vertical blank ends before the frame's last line: End Vertical Blank (CR16) at the low 8 bits
  of VT - 2, never VT - 1. On the DSP-3364P (86C764X) a blank end of
  VT - 1 in 103h, 105h and 114h (800x600 and 1024x768) was not met: blanking ran on into the next
  frame until the line counter's low 8 bits came round to CR16, a black band at the top of the
  screen, the same under the Windows 98 S3 driver (it sets its modes through 4F02h). `VBESHOW mode
  /O CR16=` with VT - 2 showed the whole picture. 101h and 111h (640x480) showed it whole either
  way. Issue #152; sent to the dirty side as Q-2026-11-26-1, which made MODE-115 (CR16 at VT - 2,
  decision VBLANK-2) in [spec-b-modeset.md](../../cleanroom-facts/s3/cleanroom/spec-b-modeset.md).
- The display FIFO fetch start CR3B (with CR34 bit 4 on) lies past the blank start: CR00 - 5
  (MODE-134), but at least CR02 + 4. In 10Fh, whose 50-character line puts CR00 - 5 on the blank
  start itself (CR02 = CR3B = 28h), the 764X and the 764-P showed the first FIFO's worth of each
  line again and again across the screen (128 bytes on 2 MB, 64 on 1 MB); `VBESHOW 10F /O CR3B=`
  2Ah, 2Ch, 2Fh and `/O CR34=00` showed the whole picture, 20h (before the display end) did not.
  86Box and our emulator do not model the FIFO, so only a card run catches it. Issue #165; sent to
  the dirty side as Q-2026-11-27-2.
- A board can choose 3C3h as the chip's setup register. The data book gives CR65 = 00h at
  power-on (setup register 46E8h), but the DSP-3364P (86C764X PnP) comes up with CR65 = 04h: the
  46E8h wake-up reaches nothing, every VGA port and B800h read FFh, and the picture stays black
  although the ROM runs. 3C3h = 01h wakes it. PCI does not move these ports; CR65 bit 2 is the
  only choice. `vga_enable` ([hw/regs.inc](hw/regs.inc)) writes 46E8h, tests the sequencer index and writes 3C3h
  only when the chip does not answer. The emulator models such a board with
  `Machine.setup_3c3` (rom_test `wake3c3`). Issue #58. The 86c765.vbi image (the Trio64V+) also writes 3C3h = 01h
  after the unlock, whatever the chip answered (POST-46, `post_wake` in [post/chip.inc](post/chip.inc), rom_test `vplus`).
- No text mode above 40 MHz. The data book asks for CR31 bit 6 (high speed text font fetch)
  and CR3A bit 5 above 40 MHz (T64-CLK-2). On the DSP-3364P, 132-column text at 41.5 MHz with
  CR31 bit 6 on locked up the machine soon after the mode set (at the latest at the next write to
  video memory or mode set); with it off the text was garbled (issue #98), so 109h-10Ch were held
  back (`HELD` in [vesaparm.py](vesaparm.py)). They now run at 39.375 MHz with both bits 0, as spec
  C open question 18 (Q-2026-11-24-5) answers; `vbe_modes` checks it (issue #232).
- The planar VESA modes (102h, 104h) keep the IBM mapping: CR31 = 05h (bit 2, the 16-bit VGA
  memory path, as in the standard modes, issue #186), bit 3 (the enhanced mapping) and bit 6 (high
  speed text font fetch) off, with the bank in CR6A = bank x 4. With bit
  3 on (ROM 0.1.17, after reading VGADOC S3.TXT CR31 bit 3 "Set to enable access to video memory
  above 256k") the window wrapped at 256 KB of memory whatever the bank register; CR31 = 01h
  reached every bank (VALIDATE /V D:PPV, late and early 764-P). Bit 6 does the same: with CR31 =
  41h (the ROM before 0.1.17, bit 6 from the 40 MHz rule) every bank aliased on the early 764-P and
  the 764X, and on the early 764-P the probe's 41h aliased where 01h reached every bank. The data
  book says none of this. The emulator wraps the planar window at 256 KB while bit 3 or bit 6 is
  1. Issue #99.
- A mode set writes every S3 register a display driver leaves on that breaks our modes, not only
  those the spec lists, with POST's value. Windows 98's S3 driver leaves CR45 = 01h (hardware
  cursor, #149) and CR53 = 10h (memory-mapped I/O). With CR53 bit 4 on, writes to A0000h-A7FFFh
  go to the graphics engine (T32/64 13.3.1), so mode 3's font load never reached plane 2: after
  "Restart in MS-DOS mode" every cell showed the same striped glyph, on the 764X and the 764-P,
  from 16 and 32 bits a pixel. Clearing CR53 with DEBUG before `mode co80` gave a clean prompt
  (VGAREGS on the 764X: CR53 10h before, 00h after). 86Box loads the font either way, so only a
  card run shows it; the emulator turns the A0000h window off while CR53 bit 4 or 4AE8h bit 5 is
  1 (rom_test `int10_cr53`). Issue #153.
- The display FIFO M (CR54 bits 7-3) of a VESA mode is checked with drawing traffic, not on a still
  picture. MODE-136's M = 31 and its 9 + 2M MCLK method passed `VBESHOW` on the cards but streaked
  under Windows 98 when the mouse moved, on every 764 card, worst on the 1 MB VI-940 (32-bit bus,
  64-byte FIFO, the slowest DRAM straps). M is now the bound for an entry cycle of 9 MCLKs on each
  of the M + 1 cycles (T32/64 7.4, "6-9 MCLKs") within the time the installed memory's FIFO lasts,
  so two values a mode (VM_FIFO1 for 1 MB, rom_test `vbe_fifo_m`), at the MCLK of the build
  (MODE-137): build.py writes vbe/vesaparm.inc for its `--mclk` (tests.py `mclk_build`). Test builds on the cards: at the
  bound clean, above it streaks. Issue #156; a measured M is planned in #157; Q-2026-11-26-2.
  Video playback writes harder than the desktop: in Windows Media Player at 800x600x16 the 1 MB
  VI-940 streaked at the bound's M = 3 (MPG much more than AVI) and was acceptable at 2 (issue
  #254); the 2 MB cards and the other modes were clean. 114h (16 bpp) takes M = 2 with 1 MB
  (`FIFO_M1_CARD` in [vesaparm.py](vesaparm.py)), one below MODE-137's bound: a project decision
  (owner, issue #284) that trades CPU write speed in that mode for a clean picture; 113h keeps 3.
  The 86c765.vbi image writes M in the Trio64V+'s own units, MCLKs with CR54 bit 2 as the sixth
  bit (db018 CR54, 7.5; issue #293): the same time bound, M + 9 MCLKs within the FIFO's time, at
  most 63 (vesaparm.py --chip, from build.py --chip). The Windows 98 test of #209 on the V+ boards
  ran with the Trio64 numbers there, so these larger values wait for their card run.
- POST restarts the pixel clock PLL. On the Hercules Terminator 64 (86C765) the DCLK PLL does not
  run after some power-ons, on every ROM up to 0.8.0: the picture stays black with sync, 3DAh does
  not change (VALIDATE measures 0.0 Hz in every mode), AR00-AR0F read 00h and the DAC reads 3Fh
  and takes no write, while every register a program reads equals a good boot's and video memory
  and the graphics engine (MCLK) work (run 765_007). Loading a new frequency does not start it;
  waits before the first palette writes (0.7.5) and the DAC mask before them did not help. A
  power-down and power-up of the PLL (SR14 bit 0, "for S3 test purposes only"), typed in DEBUG on
  a black boot, brought the picture back, and a test ROM with it gave the picture on 10 of 10 cold
  boots there (765_008), with the VI-940 as a control (764p_013). We found it from the data books
  (V+ SR14 and SR18, the only clock and RAMDAC controls besides RESET, V+ 5 and 9.2) and bench tests
  on the card with our own ROM only: its VALIDATE and VGAREGS logs on good and black boots, test
  ROMs that ruled causes out, then the SR14 bit typed in DEBUG. `post_dclk_pll`
  ([post/chip.inc](post/chip.inc)) does it on every chip (owner); the emulator models such a board
  with `Machine.dclk_dead` (rom_test `dclk_pll`). Issue #182.
- The mode set touches the graphics engine first (4AE8h, the 9AE8h idle wait, CR40), before MISC
  and the other registers. Under Windows 98 the full-screen DOS box switch calls AX=0083h, and on
  the Trio64V+ (the STB and the Hercules) MISC read Windows' 2Fh (its 40 MHz clock in SR12/SR13)
  and CR58 its 12h again from our 4AE8h/9AE8h step on: with the step last, mode 03h ran on
  Windows' clock and the monitor said "signal out of range" (VGALOG `/T` loaded before Windows).
  The data book has no such effect, so it is the Windows driver's doing; the 764 cards, with their
  own driver, never showed it. With the step first the full-screen box shows the text on the STB.
  A V+ only route (CR66 bit 0, the book's duplicate of 4AE8h bit 0, and no 9AE8h wait) left the
  picture black from Windows startup on. The emulator models the driver with `r['putback']`
  (tests.py `driver_putback`). Issue #220.
- Trying a register value on a card before changing the ROM: `VBESHOW mode /S /O CRxx=yy`. For
  CR00-CR07 VBESHOW lifts the CR11 bit 7 lock for the write (issue #52; before that fix the chip
  dropped the write without a sign). Confirm an override took effect with `/V`
  (`VBESHOW.DBG` dumps the registers) before reading the picture as a result.

## ROM version

The ROM version is a.b.c, `VERSION` in [build.py](build.py); the sign-on shows it with the short
SHA of the last commit that changed src/rom, padded with spaces to a fixed width.

- a and b are the owner's: never change them. An agent never sets them, not even to reset c.
- c goes up by one in every pull request that changes anything in src/rom but its Markdown files:
  run `make rom-bump` once in the branch and commit the change with the rest. CI fails a pull
  request that changes src/rom, the .md files apart, with the version of its base. A change to
  the notes alone (this file, say) keeps the version (owner's decision, PR #53).
- Two open pull requests may bump to the same c; the one merged second then conflicts on the
  `VERSION` line. Rebase it on main and run `make rom-bump` again.
