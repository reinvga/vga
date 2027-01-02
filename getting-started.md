# Getting started

The path from first look to an upgraded video card. [README.md](README.md) says what the project is.

1. (Optional) Read [features.md](features.md) to see what the ROM and the tools do.
2. (Optional) Try the ROM in 86Box ("Try it in an emulator first", below).
3. Get the ROM and the tools: download the prebuilt zips from
   [Releases](https://github.com/reinvga/vga/releases) (`rom-<version>_m<memory MHz>.zip` and
   `tools-<version>.zip`), or build them with `make` ([bios.md](bios.md), [tools.md](tools.md)).
4. Keep a copy of your card's original ROM, burn our ROM to an EEPROM and put it on your card
   ([docs/flashing.md](docs/flashing.md); "Going back to the card's own BIOS" there restores the
   original).
5. Run RUNTESTS.BAT "card name" on your DOS machine to test the rom ("Your first test run" in
   [tools.md](tools.md)).

To help without flashing anything, profile your card with PROFILER and send us the file
([CONTRIBUTING.md](CONTRIBUTING.md)).

## What you need

- One of the supported graphics card chips from [features.md](features.md)
- For the tools on a real card: a DOS machine with a 386 or later (realstically a 486 with PCI)
- For a real card: an EEPROM programmer for parallel ROM chips like the card's own, and a spare 64 KB
  (512 Kbit) EEPROM or EPROM, so the card's own chip is kept as it is
  ([docs/flashing.md](docs/flashing.md)).
- To build from source: NASM 3.02, Python 3.14 or later, `zip` for the tools archive, and network
  access to GitHub for the first build (the fonts, [bios.md](bios.md)). Those files can also be downloaded up-front and transferred.

## Get NASM 3.02

The ROM and the tools build with NASM 3.02 and no other version: the build checks it and stops with
`NASM 3.02 needed` otherwise. Most systems' packages have another version. First get the source of
this project:

```
git clone https://github.com/reinvga/vga.git
cd vga
```

**Windows and macOS:** NASM's own build of 3.02.

1. Download the zip for your system from nasm.us into the `vga` folder:
   - Windows: [`nasm-3.02-win64.zip`](https://www.nasm.us/pub/nasm/releasebuilds/3.02/win64/nasm-3.02-win64.zip)
   - macOS: [`nasm-3.02-macosx.zip`](https://www.nasm.us/pub/nasm/releasebuilds/3.02/macosx/nasm-3.02-macosx.zip)
2. Unzip it there. It unpacks to a folder `nasm-3.02` with the binary in it:

   ```
   unzip nasm-3.02-win64.zip       (Windows: nasm-3.02/nasm.exe)
   unzip nasm-3.02-macosx.zip      (macOS:   nasm-3.02/nasm)
   ```

3. Point the build to that binary with `NASM=` on every `make` command:

   ```
   make profile-rom PROFILE=MYCARD.TXT NASM=nasm-3.02/nasm.exe     (Windows)
   make profile-rom PROFILE=MYCARD.TXT NASM=nasm-3.02/nasm         (macOS)
   ```

   `nasm-3.02/nasm -v` (`nasm-3.02/nasm.exe -v` on Windows) must print `NASM version 3.02`. If macOS
   refuses to run a downloaded program, `xattr -d com.apple.quarantine nasm-3.02/nasm` allows it.

**Linux on x86-64:** use the NASM 3.02 the project builds with, a prebuilt
`nasm-3.02-linux-x86_64.tgz`. It is in the [`ci_files` release](https://github.com/reinvga/vga/releases/tag/ci_files) of this
repository, with its SHA-256 in `nasm-3.02-linux-x86_64_SHA256.txt`.

1. Download the tarball and its checksum into the `vga` folder, and check it:

   ```
   curl -LO https://github.com/reinvga/vga/releases/download/ci_files/nasm-3.02-linux-x86_64.tgz
   curl -LO https://github.com/reinvga/vga/releases/download/ci_files/nasm-3.02-linux-x86_64_SHA256.txt
   sha256sum -c nasm-3.02-linux-x86_64_SHA256.txt
   ```

   `sha256sum` must print `nasm-3.02-linux-x86_64.tgz: OK`. With the GitHub CLI,
   `gh release download ci_files -R reinvga/vga -p 'nasm-3.02-linux-x86_64*'` downloads both.

2. Leave the tarball where it is. The first `make` checks its SHA-256 again, unpacks it to
   `nasm/nasm-3.02/nasm` and uses it from then on; `make clean` keeps both. `NASM=` is then optional:
   `NASM=nasm/nasm-3.02/nasm` names the same file. To check it, `nasm/nasm-3.02/nasm -v` after the
   first build prints `NASM version 3.02`.


## Which ROM image

The release has three images for each chip: `86c764_m50`, `_m55` and `_m60` for the Trio64
(86C764) cards, `86c765_m50`, `_m55` and `_m60` for the Trio64V+ (86C765) cards. Pick the chip on
your card, then the memory clock, by the card's memory. In an emulator any one does.

| Card | Memory | Image |
| --- | --- | --- |
| Trio64V+ | EDO, 60 ns or faster, any size | `86c765_m60` (59.96 MHz). Most Trio64V+ cards have this memory |
| Trio64V+ | fast page (FPM), 70 ns or slower, or you cannot tell | `86c765_m50` (50.51 MHz) |
| Trio64 | 1 MB | `86c764_m50` |
| Trio64 | 2 or 4 MB, and you need the bandwidth, such as for video playback at 1024x768 with 64K colours | `86c764_m55` (54.89 MHz), or `86c764_m60` if the memory's data sheet allows it ("Memory clock" in [bios.md](bios.md)) |

**Find the memory type with PROFILER.** Run it on the card, with any BIOS: `mem.type=edo1` or `edo2` is EDO, `fpm` is fast
page. The sign-on of our ROM says `EDO` or `FPM` too.

**Read the speed on the memory chips.** No program can find it. It is the number at the end of the part number, in ns, often
without its last digit: `-50` or `-5` is 50 ns, `-60` or `-6` is 60 ns, `-70` or `-7` is 70 ns. A lower number is faster. If
the chips differ, go by the slowest. [docs/dram.md](docs/dram.md) lists the chips seen on many cards.

**When in doubt, take `_m50`.** It is the slowest clock we build. The price, on a 1 MB Trio64V+, may be streaks in video
playback at 1024x768, and a 1 MB card with fast page memory has to live with that.

**What we have tested on a Trio64V+:** 50 ns EDO memory, which both our cards have. We have not run a card with 60 ns EDO or
with fast page memory; for those we rely on the memory's data sheets. If you have such a Trio64V+, please tell us how it goes.
If `_m60` shows wrong pixels or locks up, go back to `_m50`.

**4 MB cards** are rare, but the ROM supports them: it tries 4 MB first, then 2 and 1, and the sign-on shows the size it
found. A Trio64 needs fast page memory for 4 MB (the sign-on says `FPM`); with EDO memory it takes 2 MB at most. A Trio64V+
takes 4 MB of either type. 4 MB adds no VESA modes, because the chip's clock limits rule out the ones that would need it. We have
only tested 4 MB in an emulator, so if you have such a card, please tell us how it goes.

Each image is two files: `_64kb.vbi` for a 64 KB ROM chip, which most cards have (and for an
emulator), and `_32kb.vbi` for a 32 KB chip ([docs/flashing.md](docs/flashing.md)).

The PROFILER tells you what memory clock your card uses. It's safe to round down, e.g. 56.3 to 55. 
See instructions in ([CONTRIBUTING.md](CONTRIBUTING.md)). 
If none of the premade rom builds fit your card, build one for it ("A ROM for your card", below).
Building the rom yourself means you can choose the best memory clock setting for your card.


### Uncommon: Trio64v+ hardware locked to Trio64v-mode
A Trio64V+ can be configured in hardware to run as a Trio64 (strapped on the board (CR6F bit 0)). Such a card needs our
Trio64 image, `86c764_m50_64kb.vbi` or `86c764_m55_64kb.vbi`. This case does not appear to be common. If your card calls itself a Trio64
at boot but the chip on the board is labeled Trio64V+ (86C765), you likely need to use our 
Trio64 image. Check this with the card's original BIOS.

## A ROM for your card

`make profile-rom` builds a ROM for one card from its PROFILER profile: the right chip, the memory
clock you choose and, if your board needs it, a fixed DRAM timing. You need the build tools ("What
you need", above) and the profile:

1. On the card, run PROFILER and keep its output: `PROFILER > MYCARD.TXT` (CONTRIBUTING.md,
   "Profile your card with PROFILER"). With our ROM on the card the profile has the memory clock
   our ROM ran (`bios=ours`); with the card's own BIOS you must give the clock yourself
   (`build.mclk=` in the file, or `MCLK=`; "Find the highest memory clock", below).
2. Copy the file to the build machine and run:

   ```
   make profile-rom PROFILE=MYCARD.TXT [MCLK=<MHz>] [OVERCLOCK=1] [HARDCODE_CR68=<bits>] [SRA7=off]
   ```

   The ROM is `build/profile/rom/mycard_64kb.vbi`, or `mycard_32kb.vbi` for a 32 KB chip. Burn it as any other image
   ([docs/flashing.md](docs/flashing.md)); the sign-on shows the memory clock and the DRAM timing.

`MCLK=` is the memory clock in MHz; leave it out to use the one in the profile. The options are also lines you can write in
the profile, `build.mclk=54.9` for example, anywhere before the last line, `end=1`. The profile has more such lines than
there are options: [bios.md](bios.md), "Every profile key", lists them all with their values.

**Which line for which problem.** Most cards need none, or only `build.mclk`. Change one thing at a time, and keep the ROM
that worked.

| What you see | Try |
| --- | --- |
| Nobody has tested this kind of card yet | `build.s3.trio64.hardcode_cr68=0000` and `build.mclk=50.51` for the first ROM |
| The `RAS` or `CAS` numbers in the sign-on change between power-ons, or memory errors come and go | `build.s3.trio64.hardcode_cr68=0000` ("Workaround for a rare hardware issue", below) |
| Streaks in video playback | on a Trio64V+ with EDO memory of 60 ns or faster, the `_m60` image or `build.mclk=59.96` ("Which ROM image", above); else a higher `build.mclk`, if your memory takes it ("Find the highest memory clock", below); on a Trio64, a lower `build.s3.trio64.fifo_m.<mode>h` |
| Single wrong pixels, or trails behind windows, with a clock above 55 MHz | `build.s3.trio64.sra7=off` ("The 2-MCLK writes", below); if that does not help, a lower `build.mclk` |
| The machine locks up under Windows | on a Trio64V+ whose sign-on says `1-cycle EDO`, a ROM of version 1.0.43 or later, which sets 2-cycle EDO (["1-cycle or 2-cycle EDO"](bios.md#1-cycle-or-2-cycle-edo)); then a lower `build.mclk`; last `build.s3.trio64.pci.burst=0`, and then check with `S3TESTS /V /S /G vesafn` that the card loses no writes to its memory ("The PCI bus" in [bios.md](bios.md)) |

**The memory clock.** A higher clock gives the display more memory bandwidth, but your memory has to take it: its data
sheet and `S3MCLK /T` on the card ("Find the highest memory clock", below) tell you how far it goes. 50.51 MHz, the clock
of the `m50` images, is the safe choice for the memory. If a Trio64V+ card shows wrong palette colours at it, build it with
`MCLK=51.01` ([bios.md](bios.md), "Memory clock").

**The 2-MCLK writes.** Our ROM lets the CPU write to video memory in 2 memory clocks instead of 3, which is faster. If your
card shows graphical glitches and its clock is above 55 MHz, turn it off with `build.s3.trio64.sra7=off`, or `SRA7=off` on
the command line, and build again. If the glitches stay, this is not the cause: turn it back on and lower the clock.

### Find the highest memory clock

S3MCLK, in the tools zip, tests the card's whole video memory at one clock after another and tells
you the highest that passed. It runs with any ROM on the card, ours or the card's own, and changes
nothing permanent: the next boot loads the ROM's clock again.

1. Boot plain DOS (no Windows, no memory manager that maps the video memory) and run:

   ```
   S3MCLK /T /A 1 > MCLKT.LOG
   ```

   `/T` steps from 50.11 MHz upward in 0.5 MHz steps (`/P` for steps of about 0.1 MHz) and tests the
   memory at each. `/A 1` tests with the 2-MCLK CPU writes our ROM sets at every clock, so the result
   holds for the ROM you will build. The screen stays blank while it runs; Esc stops it. If you are
   going to build with the CR68 workaround (below), run it on a ROM built that way, since the DRAM timing
   changes how fast the memory can go.
2. Read the end of `MCLKT.LOG`. Use the `Recommended max` line, not `Highest`: it is at least 1 %
   below the highest step that passed, as a margin. Say the run ends with:

   ```
   Highest 63.011 MHz
   Recommended max 62.300 MHz
   ```

   So 62.3 MHz is the clock to build.
3. Put that clock in your profile. Open `MYCARD.TXT` in a text editor and add two lines before
   `end=1`:

   ```
   build.mclk=62.3
   build.overclock=1
   ```

   `build.mclk` is the clock in MHz the ROM loads at every boot; leave `mclk.khz` as PROFILER wrote
   it. `build.overclock=1` is needed because 62.3 MHz is above the data book's 60 MHz; below 60 MHz
   leave it out. A clock from 55 to 57 MHz is refused (the chip needs settings there that our ROM
   does not use); take one just below 55 instead. The build goes up to 70 MHz.
4. Build the ROM again from a clean tree, with your NASM 3.02 ("Get NASM 3.02", above):

   ```
   make clean
   make profile-rom PROFILE=MYCARD.TXT NASM=nasm/nasm-3.02/nasm
   ```

   `make clean` empties `build/` but keeps the NASM tarball and `nasm/`, so the same `NASM=` works
   after it. On Windows use `NASM=nasm-3.02/nasm.exe`, on macOS `NASM=nasm-3.02/nasm` ("Get NASM
   3.02", above).

   The build prints the clock it took, the nearest the chip can make:
   `build.py: MCLK 62.28 MHz (asked 62.3), ...`. The sign-on shows it at every boot (`at 62.3MHz`,
   to one decimal).
5. Burn the ROM, boot, and run RUNTESTS.BAT ([tools.md](tools.md), "Your first test run"). If
   anything fails or the picture shows errors, go back a step or two (for example `build.mclk=61.5`)
   and build again.

### Workaround for a rare hardware issue

The chip needs to know how fast the card's memory is: the RAS precharge, the RAS low time and the CAS/OE
stretch. The S3 data book describes two ways to set this memory timing, bits 3-0 of register CR68: strapping
pins on the board, which the chip reads at power-on, or the BIOS, which writes the register. Our ROM relies
on the straps and leaves CR68 alone. That is right for most cards, but not for these few:

- **The straps float.** The pins should be tied high or low but are left unconnected, so the timing changes
  from one power-on to the next, and in some boots it is shorter than the memory needs. Of our test cards
  the ECS VI-941B does this: its CR68 timing reads Dh, 4h, 2h or 0h from boot to boot.
- **The straps are missing or wrong, and the card's own BIOS sets the timing instead.** Of the 17 Trio64
  BIOSes we know of, 4 write a fixed timing whatever the straps say. With our ROM such a card may run
  with a timing that does not suit its memory.

For both, build a ROM that writes the timing itself: `hardcode_cr68`, below. It is off unless you ask for it,
and the build prints an info line to remind you.

**Is your card one of them?** Our sign-on shows the timing at every boot, for example
`RAS 3.5+4.5 CAS +6.5ns` or `RAS 2.5+3.5 CAS +0ns`. Power the machine off and on a few times (a real power-off, not a
reset) and watch that part. **If the `RAS` or `CAS` numbers change from one power-on to the next, the straps
float: hardcode the value, as below.** You can also run PROFILER after each power-on into a new file
(CONTRIBUTING.md, "Optional: profile it after several power-ons"): the straps float if the last digit of
CR68 differs between the files. The key is `info.s3.trio64.strapped.cr68` with our ROM and
`info.s3.trio64.found.cr68` with another BIOS. In use, floating
straps look like random memory errors or picture faults that come and go between boots.

Numbers that stay the same do not prove the straps right: missing straps can read the same every time. And
with the card's own BIOS, a CR68 that stays the same may be what that BIOS wrote. So if you cannot tell, or the
card shows picture faults or memory errors with our ROM that it does not have with its own, build with `0000`. For
the first try on a card nobody has tested, `0000` is the careful choice. Keep the card's original ROM
chip, or a copy of it, so you can go back.

**The workaround.** Add one line to the card's profile, before `end=1`:

```
build.s3.trio64.hardcode_cr68=0000
```

and build the ROM again (`make profile-rom PROFILE=MYCARD.TXT`; `HARDCODE_CR68=0000` on the command
line does the same for one build). The value is four binary digits; [bios.md](bios.md), "The memory timing", says what each
one sets. That ROM writes them at every boot, before the memory is used. `0000` is the slowest timing the data book gives, and the one to use
unless the memory's data sheet shows a faster one is met at your memory clock. The sign-on then shows
`RAS 3.5+4.5 CAS +6.5ns` on every boot.

`0000` is safe on any card: the memory can only get more time than the straps give, never less. It
costs a little memory bandwidth. Only bits 3-0 are written; the other strapped bits, and CR37, stay
as the board sets them. Leave it out on a card that works and whose timing holds from boot to boot: there the
straps are the board maker's choice. With the timing hardcoded, the sign-on and PROFILER show the value you
hardcoded, not the straps.

**Example: the STB Powergraph 64** (Trio64V+, 2 MB EDO). Its straps hold, and it
stays near the default clock (`build.mclk=51.01` in its profile, [bios.md](bios.md), "Bench boards"), so the profile alone is enough:

```
make profile-rom PROFILE=bench/boards/stb.prf
```

This builds `build/profile/rom/stb_64kb.vbi` (and `stb_32kb.vbi`), the Trio64V+ image at 51.01 MHz with no CR68 write; the
sign-on shows `2MB 1-cycle EDO at 51.0MHz`. The profile asks for 1-cycle EDO with `build.s3.trio64v.hardcode_edo_cycles=1`; without that line
the ROM sets 2-cycle EDO on a Trio64V+ (["1-cycle or 2-cycle EDO"](bios.md#1-cycle-or-2-cycle-edo)).

**Example: the ECS VI-941B** (Trio64, 2 MB fast page). Its CR68 timing straps float (they read Dh,
4h, 2h or 0h from boot to boot), so its profile has `build.s3.trio64.hardcode_cr68=0000`. Its
profile also holds `build.mclk=51.90`: the 59.96 MHz of its own BIOS overclocks its 70 ns memory and gave
streaks in video playback:

```
make profile-rom PROFILE=bench/boards/vi941b.prf
```

This builds `build/profile/rom/vi941b_64kb.vbi` (and `vi941b_32kb.vbi`), the Trio64 image at 51.90 MHz that writes CR68 bits 3-0 =
0000b at every boot; the sign-on shows `at 51.9MHz, RAS 3.5+4.5 CAS +6.5ns` whatever the straps say. `MCLK=54.9`
on the same line builds it at 54.89 MHz instead.

Both profiles are in [bench/boards/](bench/boards/), the profiles of our test cards. `make bench-roms`
builds a ROM for each of them, `build/bench/rom/<board>.vbi`, each at the clock and for the ROM chip size
(`build.rom.kb`) in its profile.

## Try it in an emulator 

86Box runs the ROM with no risk to a card. A released 86Box
([86Box documentation](https://86box.readthedocs.io/)) is enough: nothing has to be built. Our ROM
takes the place of the Phoenix BIOS that 86Box has for its S3 Trio64 and S3 Trio64V+ PCI cards.

1. Set up 86Box's ROM set ([86Box/roms](https://github.com/86Box/roms)) next to the binary, as
   for any 86Box install.
2. Copy the images from the latest release of reinVGA, `rom-<version>.zip`, over the two Phoenix BIOS
   files of the ROM set, keeping their names: `86c764_m55_64kb.vbi` over `roms/video/s3/86c764x1.bin` (Trio64)
   and `86c765_m55_64kb.vbi` over `roms/video/s3/octekmirage64.VBI` (Trio64V+). Keep a copy of the two original files if you want the
   Phoenix BIOS back.
3. Make a PCI machine. Under Display, pick the "S3 Trio64V+ PCI" card (or the "S3 Trio64 PCI" card)
   and, in its settings, the BIOS "Phoenix", the default.
4. Start it. The ROM's sign-on shows for about 4 seconds: the chip and the version
   (`S3 86C765 Video BIOS. Version 0.9.19`), then the chip's revision, the memory size and
   type, the memory clock and the DRAM timing. The system BIOS then goes on in 80x25 text (mode 03h). If the Phoenix sign-on shows
   instead, the file was not replaced.

86Box models the chip, but not every detail of it: a few VALIDATE and S3TESTS results differ in
86Box from the real cards, and the cause is the model, not the ROM. The real cards decide.
