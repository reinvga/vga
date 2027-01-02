# The video BIOS

A PCI option ROM for graphics cards with the S3 Trio64 (86C764) and Trio64V+ (86C765) chips. It
brings the chip up at power-on and provides INT 10h: the standard VGA modes, VBE 1.2, VBE/PM and
VBE/DDC.

This page covers how to build the ROM, what it does and why. Elsewhere:

| To find | Read |
| --- | --- |
| Every INT 10h and VBE function, at a glance | [features.md](features.md) |
| Which image fits a card, and a ROM for one card, step by step | [getting-started.md](getting-started.md) |
| Burning the ROM to a chip | [docs/flashing.md](docs/flashing.md) |
| The source file map and what the citations (`POST-n`, `MODE-n`, `T32/64 n.n`) mean | the header of [src/rom/vga/rom.asm](src/rom/vga/rom.asm) |
| The rules for changing the source, and the lessons from card runs | [src/rom/CLAUDE.md](src/rom/CLAUDE.md) |
| The DOS test tools | [tools.md](tools.md) |
| CI and the emulator suite | [CI.md](CI.md) |

A name such as "decision MCLK-50" is a recorded project decision; `#n` is a GitHub issue, which has
the card runs and the full history. A name such as `bios.vbe.modes` is an emulator test
(`python3 src/emu/tests.py -k <name>`).

## Building

### Requirements

- NASM 3.02, no other version: `nasm/nasm-3.02/nasm` if present, else `nasm` from PATH. Override
  with `NASM=/path/to/nasm`.
- Python 3.14 or later (CI runs 3.15).
- `zip`, for the tools archive.
- Network access to GitHub for the first build: the fonts, and for `make all` the WRENCH toolchain
  (103 MB). Both are then kept in `cache/`, which `make clean` leaves alone.
- For the emulator tests: `pip install .` ([cleanroom.md](cleanroom.md)).

### How to build

| Command | Builds |
| --- | --- |
| `make` | Everything: the ROM images, the DOS tools and `build/TOOLS.ZIP` |
| `make vbios` | The ROM images alone, in `build/video/rein/` |
| `make profile-rom PROFILE=<file>` | A ROM for one card ("A ROM for one card", below) |
| `make bench-roms` | A ROM for each of our test cards ("Bench boards", below) |

The top of the [Makefile](Makefile) lists every target and option, the tests included.
`make vbios VENDOR=0x.... DEVICE=0x....` writes another card's PCI IDs into the images.
[src/rom/build.py](src/rom/build.py) builds one image and has more options (`--mclk`, `--pad`);
its header describes them.

### The images

`make vbios` builds twelve files, `86c<chip>_<clock>_<size>.vbi`, from one source:

| Part of the name | Values |
| --- | --- |
| Chip | `764`: Trio64 (86C764-P, 86C764X). `765`: Trio64V+ (86C765) |
| Memory clock | `m50`: 50.51 MHz. `m55`: 54.89 MHz. `m60`: 59.96 MHz. Which one a card takes depends on its memory ("Memory clock", below) |
| Size | `64kb`: for a 64 KB ROM chip, which most cards have. `32kb`: for a 32 KB chip |

`make check` and CI test the `_m55_64kb` images.

**What differs by chip.** Each chip has a profile, [764.inc](src/rom/s3-trio64/764.inc) and
[765.inc](src/rom/s3-trio64/765.inc), whose capabilities (`HAS_x`) choose the code at build time:

| Capability | 764 image | 765 image |
| --- | --- | --- |
| `HAS_DDC` | 4F15h answers as a board without DDC lines | 4F15h reads the monitor's EDID |
| `HAS_3C3_WAKE` | Wakes the chip through 3C3h only when it does not answer 46E8h | Always writes 3C3h = 01h too (POST-46) |
| `HAS_4MB_EDO` | Tries 4 MB on fast page memory only | Tries 4 MB on EDO memory too (POST-48) |
| `HAS_EDO1` | CR36 bits 3-2 = 00b is reserved | 00b is 1-cycle EDO (POST-47); POST sets 2-cycle EDO, or the type a profile chooses |
| `HAS_STREAMS` | No streams processor | POST writes the streams FIFO register (POST-49) |
| `HAS_FIFO_M_MCLK` | Display FIFO M set per mode | One FIFO M in every mode (MODE-153) |
| `HAS_FC_LPB` | Feature connector off | Feature connector on (POST-36e) |
| `HAS_CR66_ENH` | CR66 left alone in a mode set | A VGA mode set clears CR66 bit 0 (MODE-163) |
| `HAS_PCI_DISC` | `pci.disconnect=1` in a profile sets CR66 bit 7 alone ("A ROM for one card", below) | It sets CR66 bits 7 and 3 |

**The wrong image on a card.** Both chips have the PCI ID 5333:8811, so either image boots on either
chip. A 764 image on a Trio64V+ works but has no DDC, leaves 1-cycle EDO memory as strapped (with the lock-ups of "1-cycle or 2-cycle EDO", below), shows no type for it and
sizes a 4 MB EDO card as 2 MB. Flash the 765 image there (#450), unless the board straps the chip to
Trio64-compatible mode, which needs the 764 image
([getting-started.md](getting-started.md), "Which ROM image").

### Image

- The ROM is 32 KB. The `_64kb` file holds it twice, at 0000h and 8000h, because a board may map
  either half of its 64 KB chip (ROM-4). The `_32kb` file is the first half of the `_64kb` file.
- A system BIOS may find the second copy and call its init too. The init recognises a repeated call
  by the INT 10h vector.
- The first 320 bytes hold no text but "PCIR" and "IBM" (ROM-14): the Windows 98 SE S3 driver
  searches them for board makers' names, and changes its setup on a match (#367;
  `rom.image.driver_reads`).

### Memory clock

POST loads the memory clock (MCLK) chosen at build time, and the sign-on shows it. A faster clock
gives more display bandwidth, but the card's DRAM has to take it: two MCLKs a page mode cycle, against
the tPC of its data sheet (T32/64 7.4).

| Clock | Rule |
| --- | --- |
| Below 50 MHz | Not built (project choice) |
| 50.11 MHz | The default of `build.py` without `--speed` or `--mclk` (decision MCLK-50). The `m50` images do not use it (below) |
| 55 to 57 MHz | Refused: the data book wants SR15 bit 7 set there when linear addressing is used, as the Windows driver does (T64-MEM-4, decision MCLK-SKIP) |
| Above 60 MHz, up to 70 | An overclock beyond the data book: only with `--overclock` (`OVERCLOCK=1`; POST-22) |

**A Trio64V+ with EDO memory of 60 ns or faster takes `m60`; one with fast page, slower or unknown memory takes `m50`**
(owner, 2 January 2027). The ROM does not choose: it cannot know the speed grade. How a user finds the type and the
speed is in [getting-started.md](getting-started.md), "Which ROM image".

- **Why EDO takes `m60`:** the bandwidth. A 1 MB card in 1024x768 in 256 colours with a video overlay needs about 99 MB/s
  (calculated). With 2-cycle EDO its memory gives 101 at 50.51 MHz, 110 at 54.89 and 120 at 59.96. Video playback still
  streaked at 54.89 MHz, and not at 59.96.
- **Why fast page does not:** two MCLKs at 59.96 MHz are 33.4 ns. EDO memory of 60 ns asks for a page cycle of about 25 ns,
  fast page memory of 60 ns for up to 40.
- **`m60` has its own RAS timing on the Trio64V+.** POST clears CR68 bit 3 and sets CR58 bit 7 (POST-18, MEM-2), a departure
  from POST-18, which has POST leave both as they are on an ordinary card. A card strapped for the fastest timing, as both our
  Trio64V+ cards are, would be too fast for 60 ns memory:

  | At 59.96 MHz | RAS low | Precharge | Cycle |
  | --- | --- | --- | --- |
  | 60 ns EDO asks for (tRAS, tRP, tRC) | 60 ns | 40 ns | 104 to 110 ns |
  | As strapped, 2.5+3.5 | 3.5 MCLKs, 58.4 ns | 2.5 MCLKs, 41.7 ns | 100.1 ns |
  | `m60`, 3.0+4.0 | 4.0 MCLKs, 66.7 ns | 3.0 MCLKs, 50.0 ns | 116.7 ns |

  The precharge is 3.0 MCLKs on every card. The cycle is never shorter than strapped: a card strapped for the longer RAS
  low time gets 3.0+5.0. A profile build above
  57 MHz gets the same timing, unless the profile has `hardcode_cr68` or `short_precharge`: then that alone holds.
- **A limit:** the Windows 98 driver can set MM81EC bit 15 during video playback, which makes RAS low 3.0 MCLKs, 50.0 ns, too
  short for a single write to 60 ns memory. It is no worse than at 50.11 MHz as strapped, 49.9 ns.
- **Why 1 MB Trio64 cards take `m50`:** at 54.89 MHz the 1 MB ECS VI-940 streaked in
  video playback (#254, #284, #305).
- **Why `m50` is 50.51 MHz and not 50.11:** 50.11 MHz is exactly twice the 25.06 MHz pixel clock of
  the 640-pixel modes, and there the Hercules Terminator 64 often slips a DAC entry in a palette
  transfer. At 49.72 MHz it is worse; at 50.51 MHz it is rare, but not gone; from
  51.01 MHz on it was not seen, so the two Trio64V+ bench boards run that ("Bench boards", below). The
  cause is not proven (decision MCLK-NOT-2X, #571).
- **CPU writes in 2 MCLKs** (SRA bit 7) are on at every clock (decision SRA7-ALL). They are faster,
  and on the ECS VI-941B at 59.96 MHz they cured pixel errors under Windows (#463, #467). The DSP-3364P passed
  an hour of WRSOAK with them at 69.80 MHz.

### A ROM for one card

```
make profile-rom PROFILE=<file> [MCLK=<MHz>] [OVERCLOCK=1] [HARDCODE_CR68=<bits>] [SRA7=on|off]
```

builds `build/profile/rom/<file>_64kb.vbi` and `_32kb.vbi` from a PROFILER profile. The steps for a card's owner are in
[getting-started.md](getting-started.md), "A ROM for your card". PROFILER writes the lines about the card
([tools.md](tools.md), "PROFILER"). You add the `build.` lines, the choices for the ROM, anywhere before `end=1`:

```
format=4
bios=ours
chip=765
mclk.khz=50515
build.mclk=51.01
build.s3.trio64.hardcode_cr68=0000
end=1
```

#### Every profile key

An option on the command line wins over the same key in the profile. A key with `s3.trio64v.` in its name is for the
Trio64V+ alone; the others are for both chips unless the table says so.

| Key | Values | Without the line | Option | What it does |
| --- | --- | --- | --- | --- |
| `build.mclk` | MHz: 50 to 60 but not 55 to 57; up to 70 with `build.overclock=1` | `mclk.khz`, if `bios=ours`; else the build stops | `MCLK=` | The memory clock; the nearest one the chip can make is used ("Memory clock", above) |
| `build.overclock` | `1` | off | `OVERCLOCK=1` | Allows a clock above 60 MHz, beyond the data book, at your own risk |
| `build.rom.kb` | `32`, `64` | `64` | | The file's size in `make bench-roms`; `make profile-rom` always builds both |
| `build.s3.trio64.hardcode_cr68` | four binary digits | off: the card's straps set it, but for bit 3 on a Trio64V+ above 57 MHz ("Memory clock", above) | `HARDCODE_CR68=` | The memory timing; `0000` is the slowest and the safe value ("The memory timing", below) |
| `build.s3.trio64.sra7` | `on`, `off` | `on` | `SRA7=` | CPU writes in 2 memory clocks instead of 3 ("Memory clock", above); `off` is for a card that shows glitches |
| `build.s3.trio64.pci.burst` | `0`, `1` | `1` | | PCI read bursts ("The PCI bus", below) |
| `build.s3.trio64.pci.disconnect` | `0`, `1` | `0` | | PCI disconnects ("The PCI bus", below) |
| `build.s3.trio64.fifo_m.<mode>h` | `0` to `31` | worked out from the memory clock | | Trio64 only: the display FIFO M of one VESA mode, against streaks ("The display FIFO M", below) |
| `build.s3.trio64v.hardcode_edo_cycles` | `1`, `2` | `2` | | The memory type: 1-cycle or 2-cycle EDO ("1-cycle or 2-cycle EDO", below) |
| `build.s3.trio64v.ras.short_low` | `0`, `1` | `0` | | A RAS low time of 2.5 memory clocks ("Shorter RAS times", below) |
| `build.s3.trio64.ras.short_precharge` | `0`, `1` | `0`; on a Trio64V+ above 57 MHz the timing of `m60` ("Memory clock", above) | | Half a memory clock moved from the RAS precharge to the RAS low time ("Shorter RAS times", below) |
| `build.s3.trio64.mclk_skip` | `allow` | off | | Allows 55 to 57 MHz, for our test bench only ("Memory clock", above) |
| `build.monitor.lcd` | `0`, `1` | `1` | | Modes tuned for LCD monitors. Always on for now: `0` changes nothing, and the build says so |
| `build.vbe2_instead_of_font14` | `0`, `1` | `0` (a Trio64V2 image will have `1`) | | Reserved, for VBE 2.0 in the space of the 8x14 font: `1` changes nothing yet, and the build says so |

- **Of PROFILER's lines the build uses** `chip`, `bios`, `end` and, only with `bios=ours`, `mclk.khz` and
  `info.s3.trio64.strapped.cr68` (for the RAS times it prints, never for the ROM). A clock the card's own BIOS chose is not copied.
- **Write the whole name.** A name the build does not know is ignored with a warning (`unknown key pci.burst, ignored`).
- **A wrong value stops the build.** Only `build.overclock` and `build.s3.trio64.mclk_skip` are not checked: anything but the
  value in the table counts as off.
- **The last line counts** when a key is there twice. A line that starts with `#` is a comment.

#### The memory timing

`build.s3.trio64.hardcode_cr68` has POST write CR68 bits 3-0, the memory timing as the data book describes it (T32/64 7.3,
table 5-2): a card sets it by its straps, or its BIOS by programming. It is for a board whose straps float, are missing or
give a timing its memory does not meet (POST-18, decision CR68-BOARD; #435, #505). How to tell is in
[getting-started.md](getting-started.md), "Workaround for a rare hardware issue"; a build without the key prints an info
line that points there. The value is always written out:

| Bits | Meaning |
| --- | --- |
| 3 | RAS precharge: 0 = 3.5, 1 = 2.5 MCLKs |
| 2 | RAS low time: 0 = 4.5, 1 = 3.5 MCLKs |
| 1-0 | CAS/OE stretch and WE delay: 00 = 6.5, 01 = 5, 10 = 3.5, 11 = 0 ns |

Choose it from the DRAM's data sheet (tRP, tRAS, tRC) at the clock you build, or use `0000`.

#### The PCI bus

Two keys for a card that locks up or reads wrong on its motherboard. They are for finding a fault, not a known cure.

- **`pci.burst`:** in a read burst the card sends several pieces of data in a row for one request. `0` makes it send one at
  a time (CR3A bit 7 = 1). Reading the screen may get slower; writing to it does not use read bursts.
- **`pci.disconnect`:** `1` lets the card end a transfer it is not ready for, so that the CPU tries again later, instead of
  holding the bus (CR66 bit 7) and, on the Trio64V+, do so when its Command FIFO is full or busy (bit 3).
  **It lost writes to video memory on our STB Powergraph 64** (#646), so it is off by default.
- **Bursts off need the disconnects on** (T64-PCI-1): `pci.burst=0` turns `pci.disconnect=1` on, whatever the profile has,
  and the build prints an info line about it.
- **Where they hold:** in the 256-colour and direct colour VESA modes, which Windows 98 sets its desktop through. In every
  other mode and after POST bursts are on and disconnects off.
- **To check a running card,** see the `CHIP: memory:` line of WRENCH's log. After a change to either key,
  run `S3TESTS /V /S /G vesafn` too: its "VRAM all banks" line is the test that found the lost writes.

#### 1-cycle or 2-cycle EDO

A Trio64V+ reads and writes EDO memory in one MCLK a page cycle or in two (CR36 bits 3-2; VP-MEM-3). The board straps
which. **From ROM 1.0.43 POST sets 2-cycle EDO whatever the strap says** (owner, 1 January 2027), a departure from POST-47,
which leaves the strap (also POST-14, POST-36z and the sign-on rule POST-39; asked as Q-2027-01-01-2). `build.s3.trio64v.hardcode_edo_cycles` chooses:

| Value | CR36 bits 3-2 | The chip's limit (MEM-1) | Page cycle at 51.01 MHz | The sign-on says |
| --- | --- | --- | --- | --- |
| `1` | 00b | 50 MHz, by the feature list | 19.6 ns | `1-cycle EDO` |
| `2`, the default | 10b | 60 MHz | 39.2 ns | `EDO` |

- **Why 2-cycle:** the data book says that CPU accesses through the linear window are not supported with 1-cycle EDO, and that
  the chip uses 2-cycle EDO for them by itself (V+ 7.4; VP-MEM-1). On our cards they still lock up the machine. The same
  DOS test, PCI read bursts on and disconnects off (1 January 2027):

  | Card | 1-cycle EDO | 2-cycle EDO |
  | --- | --- | --- |
  | STB, 1 MB, 50.51 MHz | locked up at the first linear read of one pattern (dwords FFFFFFFFh and 00000000h in turn), every time; the other five patterns clean | 280 passes clean, that pattern too |
  | STB with the Hercules' two added chips, 2 MB | 610 passes clean at 51.01 MHz (600 of them perhaps at 50.51; the log does not say), that pattern too | 880 passes clean: 240 at 50.51, 240 at 51.01 and 400 at 45 MHz |
  | Hercules, 51.01 MHz | 2 lock-ups in about 183 passes with 2 MB; none in 100 with 1 MB | none in 1270 passes: 656 with 2 MB, 614 with 1 MB |
  | Hercules, 45 MHz | not run | none in 200 passes with 2 MB; then, after the card was taken out and its two added memory chips moved, 4 lock-ups in five runs (about 136 passes): one with the two chips swapped, three with both out (1 MB) |

  Under Windows 98, with PCI read bursts on, the Hercules locked up in WRENCHR by round 4 in five runs out of five with 1-cycle EDO at 50.51 and
  51.01 MHz. At 45 MHz with 1-cycle EDO one run did all 200 rounds clean. With 2-cycle EDO at 51.01 MHz one run, with the PCI disconnects on, did
  200 rounds without a lock-up, and 12 screen reads in it differed when repeated.
  So on the STB the lock-up needs the 32-bit memory of 1 MB. The Hercules locked up with 2 MB too, so 2-cycle EDO stays the default for every
  memory size.
- **The memory chips:** both cards have V53C16258H50, whose data sheet gives a page cycle of at least 19 ns. 1-cycle EDO is
  shorter than that at 54.89 MHz (18.2 ns) and at 59.96 MHz (16.7 ns); 2-cycle EDO never is.
- **It is no full cure for the Hercules, at 45 MHz.** There it locked up with 2-cycle EDO in four runs of five after the card had been taken out and
  its added chips moved, also with those chips out. In one session, 2-cycle EDO and the CPU alone: 500 passes at 45 MHz without the linear window
  clean, 500 at 51.01 MHz with it no lock-up, then at 45 MHz with it a lock-up in the first pass. So it needs reads through the linear window and the
  slower clock; why is not known. No ROM is built below 50 MHz ("Memory clock", above), and a slower clock is no cure for a lock-up.
- **Under Windows 98** the Hercules with 1 MB ran all 200 rounds of WRENCHR with this default, bursts on and disconnects off (37 minutes, 51.01 MHz, 1 January
  2027): no error, no lock-up, every repeated screen read the same. With 1-cycle EDO, 1 MB and the disconnects on it had locked up in round 4, and in round 143
  with the bursts off.
- **What it does not cure:** wrong reads on the Hercules, right when repeated, so the memory holds the right data. Its two added chips gave none in
  the STB, so they are the Hercules board's own. There are two kinds:
  - One byte, read as FFh or with some bits 1 that should be 0: with 2-cycle EDO about two in three passes with 2 MB and one a pass with 1 MB, at
    51.01 MHz. None was seen at 45 MHz. Longer RAS and CAS times (CR68) did not help.
  - One to four bytes with bits wrong both ways, some dwords with the value of the one before: 11, only through the
    linear window and only after the card had been handled, at 45 MHz with 2-cycle EDO and at 51.01 MHz with 1-cycle.
- **What it costs:** the peak memory bandwidth is halved, except for CPU accesses through the linear window. **A 1 MB card loses the most**, as its memory is
  32 bits wide: on the Hercules with 1 MB, in 800x600 at 16 bits, WRENCH's GG3 took 25.3 ms and not 16.8, and GG5 0.58 ms and not 0.39, both about 50 % longer. With 2 MB on the
  Hercules the two drawing tests we compared, WRENCH's GG3 and GG5, took about 3 % and 7 % longer than with 1-cycle EDO and PCI read bursts off; on the STB, whose memory is 32 bits wide, a memory test took 16 %
  longer. Video playback and the modes that need the
  most bandwidth are the ones to look for streaks in. The tightest case is a 1 MB card in 1024x768 in 256 colours with a
  video overlay, and it is why EDO cards take the `m60` image ("Memory clock", above).
- **What `1` is for:** the speed, on a card you are ready to see lock up. Check first that the memory's data sheet gives a
  page cycle (tPC, also called tHPC) no longer than the one the build prints. The build also says how far
  the clock is above 50 MHz, and does not refuse it (decision MCLK-RANGE).
- **A fast page card keeps its type** with either value, and so does a Trio64, which has one EDO type (T64-MEM-5). The build
  refuses the key for the 764 image.
- **The sign-on and PROFILER's `mem.type`** show the type the ROM set, not the strap.

#### Shorter RAS times

Two keys for a custom ROM (owner, 1 January 2027), for someone who can read the data sheet of the card's memory. The
release images and a profile without the keys leave both bits 0 (POST-13, POST-18, POST-49, decision MM81EC-OBS), except
that the Trio64V+ above 57 MHz sets CR58 bit 7 together with a longer precharge ("Memory clock", above).

- **`short_low`** has POST write MM81EC = 0000B000h in place of 00003000h: bit 15 = 1 makes the RAS low time 2.5 MCLKs,
  whatever CR68 bit 2 says (3.5 or 4.5; VP-MEM-6), so a single memory access takes one MCLK less, or two.
- **`short_precharge`** has POST set CR58 bit 7: the precharge is 0.5 MCLK shorter and the RAS low time 0.5 MCLK longer, the
  cycle the same (MEM-2). It is no faster alone: it is for a card where `short_low` makes RAS low a little too short.

With both keys and CR68 bits 3-2 = 11b, at 51.01 MHz (the Hercules, whose V53C16258H50 asks for tRAS 50, tRP 30 and tRC
90 ns):

| Keys | RAS low | Precharge | Cycle |
| --- | --- | --- | --- |
| none | 3.5 MCLKs, 68.6 ns | 2.5 MCLKs, 49.0 ns | 117.6 ns |
| `short_low` | 2.5 MCLKs, 49.0 ns, too short | 2.5 MCLKs, 49.0 ns | 98.0 ns |
| both | 3.0 MCLKs, 58.8 ns | 2.0 MCLKs, 39.2 ns | 98.0 ns |

- **The build prints the times in ns.** Compare RAS low with tRAS, the precharge with tRP and the two together with tRC; the
  build cannot, because it does not know your memory. It knows the times only from `hardcode_cr68` or from a profile made
  with our ROM, so build a first ROM without these keys and run PROFILER with it in the card.
- **Too short a time gives wrong pixels or a machine that locks up.** Remove the keys, or lower the memory clock.
- **Times inside the data sheet's limits are no guarantee.** Our Hercules locked up under Windows 98 with both keys, in round
  26 of WRENCHR, 1 January 2027 (ROM 1.0.39, 51.01 MHz, PCI read bursts off). Without them it locked up too, only later (rounds
  138 and 143), so they are not needed for it. Our own Hercules build has the keys off.
- **The sign-on shows the times.** A display driver may write CR58 later: WRENCH's `CHIP: RAS:` line shows them under Windows.

#### The display FIFO M

M (CR54 bits 7-3) is how many memory cycles the CPU and the graphics engine get before the display FIFO is filled again:
too high and the picture streaks under load, lower and drawing is slower. The ROM computes it for each mode from the memory
clock (MODE-137). A profile for the Trio64 can give its own, one line a mode, with every memory size:

```
build.s3.trio64.fifo_m.113h=3
build.s3.trio64.fifo_m.114h=3
```

The name ends in the VESA mode in hex with an `h`; the value is M in decimal. The other modes keep the computed M.

| Size | 256 colours | 32K colours | 64K colours | 16M colours |
| --- | --- | --- | --- | --- |
| 320x200 | | `10Dh` | `10Eh` | `10Fh` |
| 640x400 | `100h` | | | |
| 640x480 | `101h` | `110h` | `111h` | `112h` |
| 800x600 | `103h` | `113h` | `114h` | `115h` |
| 1024x768 | `105h` | `116h` | `117h` | |
| 1280x1024 | `107h` | | | |

Windows 98 sets its desktop through these modes and keeps the M. To see the present one, run WRENCH at that size and depth:
`CR54` in its `CHIP: memory:` line is hex, and M is that number divided by 8, without the fraction (`CR54 30` is 48, so M is
6). Go down by one or two at a time, and choose M again when you change `build.mclk`. The Trio64V+ has one M for all modes
(MODE-153), so its build refuses the key. This is a project choice, below MODE-137's M, for a board that streaks at the
computed one. It is not the M of the memory clock's PLL (SR11).

**Project decision (owner, 31 December 2026):** the ECS VI-940 and VI-941B profiles take their M from
12.3 MCLKs for a memory cycle, in place of the 9 of MODE-137: M = floor(F x MCLK / (12.3 x P x B)) - 1. 9 is
the data book's slowest entry cycle; 12.3 is what S3TESTS' column fill measures for a page open on both
boards, whose DRAM timing is the slow one (CR68 bits 3-0 = 0000). It may include time of the graphics
engine itself. Both boards streaked in MPEG playback under Windows 98 at MODE-137's M (ROM 1.0.30) and are
clean in all modes with these values. The other images keep MODE-137's M. The values belong to the
profile's `build.mclk`: work them out again when you change it.

### Bench boards

`make bench-roms` builds `build/bench/rom/<board>.vbi` from each test card's profile,
[bench/boards/](bench/boards/)`<board>.prf`. `build.rom.kb` in the profile is the file's size.

| Board | Chip, memory | MCLK | Why this clock |
| --- | --- | --- | --- |
| ECS VI-940 | 86C764-P, 1 MB fast page | 55.48 MHz | Its own BIOS's clock. It is in the refused range; `build.s3.trio64.mclk_skip=allow` permits it for this bench image only, never for a release |
| ECS VI-941B | 86C764-P, 2 MB fast page | 51.90 MHz | Its own BIOS's 59.96 MHz overclocks its 70 ns DRAM and gave streaks in video. Its CR68 straps float, so `hardcode_cr68=0000` |
| ExpertColor DSP-3364P | 86C764X, 2 MB fast page | 69.80 MHz | Its own BIOS's clock, an overclock; S3MCLK passed every step up to 74.84 MHz |
| STB Powergraph 64 | 86C765, 2 MB 1-cycle EDO | 51.01 MHz | As the Hercules, as a precaution: no palette error seen on it. Its profile keeps 1-cycle EDO (`build.s3.trio64v.hardcode_edo_cycles=1`) |
| Hercules Terminator 64 | 86C765, 1 MB 1-cycle EDO | 51.01 MHz | The palette fault ("Memory clock", above): 17 and 33 bad DACSOAK starts of 600 at 50.51 MHz, none of 600 at 51.01, 51.31 and 52.50 (31 December 2026, #571). Its lock-ups under WRENCH came with 1-cycle EDO; in DOS it also locked up with 2-cycle EDO, at 45 MHz ("1-cycle or 2-cycle EDO", above). PCI read bursts were off in ROM 1.0.34 to 1.0.41, which only made the lock-up rare, and are on again, as bursts off need the disconnects (#646). The shorter RAS times were on in ROM 1.0.37 to 1.0.39 and are off again, after a lock-up ("Shorter RAS times", above) |
| Gainward GW503A | 86C775, 2 MB 1-cycle EDO | 50.11 MHz | Its own BIOS's clock. Skipped: there is no Trio64V2 image yet |
| ST775C rev C | 86C775, 1 MB 1-cycle EDO | 59.96 MHz | Its own BIOS's clock. Skipped, as above |

## Fonts

The fonts come from Joseph (Yossi) Gil's EGA/VGA font collection, FNTCOL16.ZIP version 1.6. They are
not stored in the repository: [src/rom/gilfonts.py](src/rom/gilfonts.py) downloads the archive from
our `ci_files` release, checks the files against the SHA-256 hashes in the
[allowlist](fact-base/common/cleanroom/allowlist.md) and writes `build/fonts/`.
`FONTZIP=path/to/fntcol16.zip` uses a local copy.

The collection has no 9-dot fonts, so gilfonts.py builds some tables by our own rules:

| Font in the ROM | Glyphs |
| --- | --- |
| 8x8, 8x14 | Gil's, unmodified |
| 8x16 | Gil's, but 18 wide characters (such as M, T, V, W) narrowed by one column: **our modification** |
| 9x14 alternates | Gil's 8x14 glyphs widened by one column: **our modification** |
| 9x16 alternates | Gil's wide 8x16 forms, unmodified |

Gil's notice asks that modified versions not be passed off as his. Keep the modified glyphs labelled
as ours, here, in [FONTS.TXT](src/rom/FONTS.TXT) and in the source, and ship his notice
(`COPYLEFT.TXT`) whole with the ROM.

In the CGA modes 04h-06h a character cell stays 8 lines high, whatever font height a program sets with
AH=11h (B06-6, #566).

## Power-on (POST)

The chip's steps are in `chip_post`, [src/rom/s3-trio64/post/chip.inc](src/rom/s3-trio64/post/chip.inc);
the rest is in `init`, [src/rom/vga/rom.asm](src/rom/vga/rom.asm). Every init call runs all of them, a
warm boot too. In order:

| Step | What it does | Why |
| --- | --- | --- |
| Power-up pause | Waits at least 2 ms before the first access to the chip | The DRAM sheets ask for up to 500 us (POST-41) |
| Wake and unlock | Wakes the chip through 46E8h or 3C3h and unlocks the S3 registers | A board can choose either port (#58) |
| Screen off | Turns the screen off and waits 3 lines | Clocks change next ("Changing modes safely", below; #590) |
| Pixel clock PLL | Turns it off and on again, with 10 ms pauses, and puts a valid clock in SR12/SR13 | It does not start after some power-ons of the Hercules (#182), and an invalid clock can stop it (#320) |
| PCI, linear addressing | Turns PCI decoding on and linear addressing off. A build with a CR68 value writes it here | |
| Engine and MMIO | Waits for a running engine command, then turns memory-mapped I/O off | After Windows, a warm boot finds MMIO on, and a 2 MB card was sized as 1 MB (#330) |
| Memory clock | Loads the build's MCLK | |
| DRAM start | Eight CAS-before-RAS refresh cycles | Every test card's DRAM sheet accepts these (POST-41, #388) |
| Memory size | Tries 4, 2 and 1 MB. When none holds, goes on as a 1 MB card, with no message | POST-62; old bank registers are cleared first (#355) |
| Graphics engine | Resets it, then issues one fill that draws nothing | On the Trio64V+ two engine registers take effect only with a command; without it Windows' drawing failed on the Hercules (POST-63; #342, #503) |
| S3 registers | Puts them in a known state. On the Trio64V+ also the streams FIFO and the feature connector (below) | |
| BIOS data and mode 03h | Fills the BIOS data area, then sets 80x25 text, which turns the screen on | |
| Sign-on | Three lines (below), then locks the S3 registers | |
| Hold | Waits about 4 s, on the first call only | An LCD can need a second or two to show the picture |

The sign-on:

1. The chip and the ROM version.
2. The chip's revision, the memory size and type, the memory clock, and the DRAM timing in CR68. If the
   timing changes from boot to boot, the board's straps float.
3. The build: the version and the commit.

Every wait for the graphics engine ends only when it is idle and its queue is empty (9AE8h bits
10-9 = 10b). Bit 9 alone also reads idle for a command that has not started yet (POST-64, #499).

### Trio64V+ registers

The 765 image follows these rules. Most of them come from faults seen on the cards.

| Register | Rule | Why |
| --- | --- | --- |
| MM81EC, streams FIFO | POST writes 00003000h, its power-on value (0000B000h with `ras.short_low=1`, "A ROM for one card"). A mode set never writes it | Undoes what a driver left. Written in every mode set, it locked Windows 98 at the login on the STB (decision VP-FIFO-5, #372) |
| MM81EC | Never read | A dword read stopped both V+ boards |
| The other streams registers and the LPB | Never written | A power-on or a program sets them (MODE-162, #314) |
| CR6F | Never read | On both V+ boards the read changes CR38 and CR39 until the next POST (#267). So the image assumes LPB mode |
| CR54, display FIFO M | 30h in every mode | On this chip MM81EC, not M, keeps the display from running dry (MODE-153, #364) |
| CR66 bit 0 | Cleared by a VGA mode set | Left set by Windows, it gave the shut-down screen wrong colours (#500) |
| CR66 bits 7 and 3, PCI disconnects | Off. A board profile can turn them on in the 256-colour and direct colour VESA modes (`build.s3.trio64.pci.disconnect=1`, "A ROM for one card"); bit 7 then goes on first and off last | With them on, the STB Powergraph 64 lost the last writes to video memory before a bank switch (1 January 2027, #646; owner decision on MQ-20). ROM 1.0.33 and 1.0.35 to 1.0.41 had them on, as the Hercules' own BIOS has (VP-REG-2, #501); no cure for the WRENCH lock-up on the Hercules. Bit 3 without bit 7 hangs the chip (REG-2) |
| SRD bits 1-0, feature connector | On (11b) after POST, and no mode set changes it | Supports the VESA feature connector (decision SRD-LPB, #504) |

The feature connector (VAFC) is untested: no device has been on it (#387). Its limit is a 37.5 MHz
pixel clock, which 102h-105h, 107h, 109h-10Ch and 113h-117h exceed.

## Changing modes safely

A mode set, a state restore (AH=1Ch, 4F04h, AH=12h BL=35h) and POST all change clocks or engine
registers. New code that does so has to follow the same rules:

- **Screen off, then wait 3 lines** (about 97 us) before the first change. Without the wait both
  V+ boards froze now and then in a mode set (#585, #590). The emulator checks the wait
  (`bios.mode.screen_off_wait`, `bios.state.restore_screen_off`, `rom.post.screen_off`); the
  freeze shows only on a card, with MODEFUZZ.
- **The graphics engine's mode register (4AE8h) first**, before the other registers of a mode set
  (MODE-132, MODE-146; #220).
- **SR12/SR13 before MISC.** The MISC write loads them into the pixel clock PLL at once, and an invalid
  value stopped the PLL on the Hercules: no picture until the next POST (#320; `rom.post.dclk_load`).
- **An idle engine before CR40 bit 0 goes to 0** (T32/64 11.2.2). An engine still busy after 110 to
  220 ms is reset.
- **No mode set writes SR0D or SRA** (MODE-177): the monitor's power state and the CPU write speed
  stay as they were.

The ROM times its waits on PIT channel 0 and never programs it. A program may have given the channel a
shorter period, so every wait counts with `pit_since`
([src/rom/vga/hw/timer.inc](src/rom/vga/hw/timer.inc)), which can make a wait longer but never
shorter (#585).

BEL (AH=0Eh, 13h) sounds for 55 or 110 ms, with interrupts on when the caller had them on, so the BIOS
clock loses no tick. The exception is a BEL inside an AH=13h string in a graphics mode
(`bios.text.bel`).

## VESA modes

The ROM lists every VBE 1.2 mode the chip can show at a VESA DMT or IBM VGA timing within the data
book's clock limits.

| Mode | Picture | Colours | Timing | Memory | AH=00h |
| --- | --- | --- | --- | --- | --- |
| 100h | 640x400 | 256 | IBM 400 lines, 70 Hz | 1 MB | 41h |
| 101h | 640x480 | 256 | DMT 60 Hz | 1 MB | 40h, 49h |
| 102h | 800x600 | 16, planar | DMT 60 Hz | 1 MB | 6Ah |
| 103h | 800x600 | 256 | DMT 60 Hz | 1 MB | 4Bh |
| 104h | 1024x768 | 16, planar | DMT 60 Hz | 1 MB | 43h |
| 105h | 1024x768 | 256 | DMT 60 Hz | 1 MB | 44h |
| 107h | 1280x1024 | 256, clock doubled | DMT 60 Hz | 2 MB | 45h |
| 108h | 80x60 text | 16 | DMT 640x480, 60 Hz, the sync of 03h | 1 MB | 46h |
| 109h | 132x25 text, 8x16 | 16 | 132-column line, 400 of 432 lines, 73.5 Hz | 1 MB | 47h |
| 10Ah | 132x43 text, 8x8 | 16 | 132-column line, 344 of 432 lines, 73.5 Hz | 1 MB | 48h |
| 10Bh | 132x50 text, 8x8 | 16 | 132-column line, 400 of 432 lines, 73.5 Hz | 1 MB | 56h |
| 10Ch | 132x60 text, 8x8 | 16 | 132-column line, 480 lines, 60.5 Hz | 1 MB | 4Ah |
| 10Dh-10Fh | 320x200 | 32K, 64K, 16.8M | IBM 400 lines, double-scanned | 1 MB | 42h, 4Ch, 4Dh |
| 110h, 111h | 640x480 | 32K, 64K | DMT 60 Hz | 1 MB | 4Eh, 4Fh |
| 112h | 640x480 | 16.8M | DMT 60 Hz | 2 MB | 50h |
| 113h, 114h | 800x600 | 32K, 64K | DMT 60 Hz | 1 MB | 51h, 52h |
| 115h | 800x600 | 16.8M | DMT 60 Hz | 2 MB | 53h |
| 116h, 117h | 1024x768 | 32K, 64K | DMT 60 Hz | 2 MB | 54h, 55h |

A mode that needs 2 MB is listed on a 1 MB card too, marked as not supported, and 4F02h refuses it. No mode needs 4 MB.

Not listed, because the pixel clock is too high (CLK-1):

| Mode | Needs | Limit |
| --- | --- | --- |
| 106h, 1280x1024x16 | 108 MHz | 80 MHz, planar |
| 118h, 1024x768x16.8M | 65 MHz | 50 MHz at 32 bits a pixel |
| 119h-11Bh, 1280x1024 | 108 MHz | 80 MHz at 15 and 16 bits a pixel, 50 MHz at 32 |

### Mode numbers

| Number | Sets | Notes |
| --- | --- | --- |
| The AH=00h column | The same mode, through AH=00h or 4F02h | Our own numbers, but for 40h, 6Ah (VESA's), 49h and 4Bh |
| 49h, 4Bh | 101h, 103h | For Pinball Illusions' S3 driver (#280). After 49h, AH=0Fh returns 40h |
| 0201h, 0203h | 101h, 103h | For the Windows 98 S3 driver, which asks for 8201h first. 4F03h then returns 0101h or 0103h (#369) |

The mode list of 4F00h ends in FFFFh twice, because the Windows 98 SE S3 driver reads on past the
first one (#367).

### Where the registers come from

[src/rom/vesaparm.py](src/rom/vesaparm.py) derives every register value from the timings and writes
two files. Do not edit them by hand: `make check` fails when they and the generator differ.

| File | Holds |
| --- | --- |
| [vesamodes.inc](src/rom/vga/vbe/vesamodes.inc) | The mode rows, ModeInfoBlocks and parameter table entries |
| [vesaregs.inc](src/rom/s3-trio64/vbe/vesaregs.inc) | The S3 registers of each mode. The display FIFO M depends on the memory clock, so build.py writes a copy of its own for each build |

The header of vesaparm.py has the formula and the reason for each value. On the Trio64, M is
MODE-137's bound for the mode, the memory size and the clock; above it the picture streaks under
drawing traffic (#156).

### Choices to know before changing a mode

- **132-column text** has no public timing, so the line is our own (MODE-172, MODE-173). Its
  39.375 MHz pixel clock stays below 40 MHz, above which the chip needs a font fetch mode that locked up
  the DSP-3364P (#98).
- **109h, 10Ah and 10Bh have 432 lines**, not the 449 of MODE-172. A Dell 2001FP takes any 449-line
  picture for VGA text and cuts it at the right.
- **10Ah** shows its 344 lines in the middle of the 400 of 109h and 10Bh, so one monitor setting suits
  all three. The black bands above and below are intended.
- **108h** has its sync where 03h has it, 3 characters later than DMT. With DMT's the Dell showed the
  picture too far right.
- **Horizontal blank and sync** are at most 64 and 32 character clocks, since CR5D bits 3 and 5 stay 0
  (MODE-113, #90).
- **BitsPerPixel** is 15 in the 1:5:5:5 modes, and 32 in the 16.8M modes, whose pixels take four bytes.

### VBE functions in detail

- **Text and pixel output** (AH=06h-0Eh, 13h) works in every VESA mode but 104h (#74, #75, #77). In the
  256-colour and direct colour modes it works as in mode 13h: one page, and a colour is a DAC entry.
  The CPU draws, and the graphics engine scrolls. The rules are in the header of
  [src/rom/vga/gfx/vesa.inc](src/rom/vga/gfx/vesa.inc).
- **4F06h in 102h** takes a line of at most 864 pixels, so that all 600 lines fit the one 64 KB window
  the BIOS draws through. A wider request fails and changes nothing (#498).
- **4F07h** counts the display start in 4-byte units in the packed and direct colour modes, with every
  memory size (VBE-64). Seen on the cards with 1 and 2 MB, except a 2 MB Trio64V+ (#511).

### VBE/PM (4F10h)

VBE/PM 1.0 ([standards/vesa/VBEPM10.pdf](standards/vesa/VBEPM10.pdf); VBE-92, VBE-133 to VBE-136), in
[src/rom/vga/vbe/pm.inc](src/rom/vga/vbe/pm.inc) and, for the chip,
[src/rom/s3-trio64/vbe/pm.inc](src/rom/s3-trio64/vbe/pm.inc).

| BL | Call | Result |
| --- | --- | --- |
| 00h | Capabilities | Version 1.0; standby, suspend and off (BX = 0710h). Reduced On is not offered |
| 01h | Set the state in BH | 00h on, 01h standby (HSYNC stopped), 02h suspend (VSYNC stopped), 04h off (both stopped) |
| 02h | Get the state | Read back from SR0D, so a state a program wrote there itself shows too |

- Anything else fails with AX = 014Fh and changes nothing. CX and ES:DI are ignored.
- **A mode set does not turn the monitor back on** (decision PM-LASTS). The state lasts until the next
  4F10h, a 4F04h restore or POST.

Tests: `bios.vbe.pm`; on a card, VALIDATE and S3TESTS stop the syncs for a moment.

### VBE/DDC (4F15h)

Reads the monitor's EDID over DDC2B (VBE-100 to VBE-115, VBE-131; #136). Only the 765 image on a
Trio64V+ does this; none of our Trio64 boards wires the DDC lines.

| BL | Call | With a monitor | Without one, or on a Trio64 |
| --- | --- | --- | --- |
| 00h | Capabilities | BX = 0102h: DDC2, one second a block | BX = 0000h |
| 01h | Read EDID block 0 into ES:DI | AX = 004Fh, after at most three tries | AX = 014Fh |

- It is the one VBE function that enables interrupts, when the caller had them on, so the BIOS clock
  and serial input keep running (decision M7-DDC).
- The feature connector is off during the transfer and comes back as found. A program that drives the
  DDC lines (MMFF20) itself has to turn it off too: SRD bits 1-0 = 0.
- The protocol and its timing are in the header of [src/rom/vga/vbe/ddc.inc](src/rom/vga/vbe/ddc.inc);
  the chip's DDC lines are in
  [src/rom/s3-trio64/765/ddcserial.inc](src/rom/s3-trio64/765/ddcserial.inc).

Tests: `bios.vbe.ddc`, which does not judge the bus timing. On the STB, Windows 98 names the Dell
2001FP from its EDID (#310).
