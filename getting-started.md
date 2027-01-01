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
your card, then the memory clock: _m50 (50.51 MHz) for a card with 1 MB, _m55 (54.89 MHz) for a 2 MB
card that needs the bandwidth, such as for video playback at 1024x768 with 64K colours, _m60 (59.96
MHz) only for a card whose memory takes it (its data sheet; "Memory clock" in [bios.md](bios.md)).
In an emulator any one does.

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

These are the command line options. Most are also keys you can write in the profile, where there are more
("Every profile key", below):

| Option | Meaning |
| --- | --- |
| `PROFILE=` | the PROFILER profile (required) |
| `MCLK=` | the memory clock in MHz, 50 to 60 but not 55 to 57; the nearest clock the chip can make is taken (`MCLK=54.9` gives 54.89 MHz, `MCLK=60` 59.96 MHz). Without it, the profile's `build.mclk=`, else the clock in the profile |
| `OVERCLOCK=1` | allow a clock above 60 MHz, up to 70: beyond the data book, at your own risk (the same as `build.overclock=1` in the file) |
| `NASM=` | the NASM 3.02 binary, if it is not `nasm/nasm-3.02/nasm` in the checkout ([bios.md](bios.md), "Requirements") |
| `HARDCODE_CR68=<bits>` | the memory timing, for a card whose straps for it float or are missing ("Workaround for a rare hardware issue", below): POST writes CR68 bits 3-0, the DRAM timing, as the four binary digits given; `0000` is the slowest timing. Off by default; `build.s3.trio64.hardcode_cr68=<bits>` in the profile does the same |
| `SRA7=off` | turns off the 2-MCLK CPU writes (SRA bit 7), a performance boost the ROM turns on at every memory clock. Turn it off if you see graphical glitches and the memory clock is above 55 MHz ("The 2-MCLK writes", below). `build.s3.trio64.sra7=off` in the profile does the same |

**The memory clock.** A higher clock gives the display more memory bandwidth (fewer streaks in video
playback at high resolutions), but your memory has to take it: its data sheet and `S3MCLK /T` on
the card ([tools.md](tools.md), "S3MCLK") tell you how far it goes. 50.51 MHz, the clock of the `m50` images, is the safe choice
for the memory. If a Trio64V+ card shows wrong palette colours at it, as the Hercules Terminator 64 rarely
does, build it with `MCLK=51.01` ([bios.md](bios.md), "Memory clock").

**The 2-MCLK writes.** The ROM sets SRA bit 7 at every boot: the CPU writes to video memory in 2
memory clocks instead of 3, a performance boost (16- and 32-bit writes about a third faster in the
standard VGA modes). The data book promises it below 57 MHz; the project's rules ask for it above that too, and our
test cards ran clean with it (on the ECS VI-941B at 59.96 MHz it cured pixel errors under Windows, and
the DSP-3364P passed an hour of WRSOAK at 69.80 MHz). If your card shows graphical glitches, such
as single pixels of a wrong colour or trails left behind windows, and its memory clock is above 55 MHz,
turn it off: add a line to the profile before `end=1`,

```
build.s3.trio64.sra7=off
```

and build again (`SRA7=off` on the command line does the same for one build). If the glitches stay,
the bit is not the cause: turn it back on and lower the memory clock instead.

### Every profile key

A profile is a plain text file with one `key=value` on each line. PROFILER writes the lines about your card. You add the
`build.` lines, which say how you want your ROM, with any text editor, anywhere before the last line, `end=1`. For
example:

```
profiler=1.4.1
format=4
bios=ours
card_name=My card
dram=V53C16258H50
chip=765
s3.trio64.strapped.cr68=FF
mem.kb=2048
mem.type=edo1
mclk.khz=50515
rom.ours=1
build.mclk=51.01
build.s3.trio64.hardcode_cr68=0000
end=1
```

Most cards need no `build.` line at all when the profile was made with our ROM, and only `build.mclk` when it was made with
the card's own BIOS. Add others only for a reason:

| What you see | Try |
| --- | --- |
| The `RAS` or `CAS` numbers in the sign-on change between power-ons, or memory errors come and go | `build.s3.trio64.hardcode_cr68=0000` ("Workaround for a rare hardware issue", below) |
| A first ROM for a card nobody has tested | `build.s3.trio64.hardcode_cr68=0000` and `build.mclk=50.51` |
| Streaks in video playback | a higher `build.mclk`, if your memory takes it; on a Trio64, a lower `build.s3.trio64.fifo_m.<mode>h` ("Streaks in one mode", below) |
| Single wrong pixels, or trails behind windows, with a clock above 55 MHz | `build.s3.trio64.sra7=off`; if that does not help, a lower `build.mclk` |
| The machine locks up under Windows | a lower `build.mclk`; then `build.s3.trio64.pci.burst=0` ("PCI bus settings", below) |

**The keys you can add.** "Command line" is the `make profile-rom` option for the same setting; it wins over the profile.

| Key | Values | Without the line | Cards | What it does |
| --- | --- | --- | --- | --- |
| `build.mclk` | MHz, 50 to 60, but not 55 to 57; up to 70 with `build.overclock=1` | `mclk.khz`, if `bios=ours`; else the build stops and asks for it | all | The memory clock. The nearest clock the chip can make is used. Command line: `MCLK=` |
| `build.overclock` | `1` | off | all | Allows a clock above 60 MHz, beyond the data book, at your own risk. Command line: `OVERCLOCK=1` |
| `build.rom.kb` | `32`, `64` | `64` | all | The size of the ROM file. Only for `make bench-roms`: `make profile-rom` always builds both sizes |
| `build.s3.trio64.hardcode_cr68` | four binary digits, such as `0000` | off: the card's straps set it | all | The memory timing, as the data book describes it in CR68. `0000` is the slowest and the safe value ("Workaround for a rare hardware issue", below). Command line: `HARDCODE_CR68=` |
| `build.s3.trio64.sra7` | `on`, `off` | `on` | all | The CPU writes to video memory in 2 memory clocks instead of 3 ("The 2-MCLK writes", above). Command line: `SRA7=` |
| `build.s3.trio64.pci.burst` | `0`, `1` | `1`, on | all | PCI read bursts ("PCI bus settings", below). `0` turns `pci.disconnect` on |
| `build.s3.trio64.pci.disconnect` | `0`, `1` | `1` on the Trio64V+, `0` on the Trio64 | all | PCI disconnects ("PCI bus settings", below) |
| `build.s3.trio64.fifo_m.<mode>h` | `0` to `31` | worked out from the memory clock | Trio64 | How long the CPU and the graphics engine may use the memory before the picture gets it, in one VESA mode ("Streaks in one mode", below) |
| `build.s3.trio64v.ras.short_low` | `0`, `1` | `0`, off | Trio64V+ | Shorter RAS low time ("Shorter memory timing", below) |
| `build.s3.trio64.ras.short_precharge` | `0`, `1` | `0`, off | all | Shorter RAS precharge, longer RAS low time ("Shorter memory timing", below) |
| `build.s3.trio64.mclk_skip` | `allow` | off | all | Allows a clock from 55 to 57 MHz. For our own test bench: the chip needs settings there that our ROM does not use. Take a clock just below 55 instead |
| `build.monitor.lcd` | `0`, `1` | `1`, on | all | Modes tuned for LCD monitors. `0` changes nothing yet ("LCD monitors", below) |
| `build.vbe2_instead_of_font14` | `0`, `1` | `0` | all | Reserved: changes nothing yet |

"All" means the Trio64 and the Trio64V+. A name with `s3.trio64.` is for both of them unless the table says otherwise;
`s3.trio64v.` is for the Trio64V+ only.

**The lines PROFILER writes.** Leave them as they are. The build reads only these:

| Key | What the build does with it |
| --- | --- |
| `format` | tells it which names an older profile uses. Older profiles still build |
| `chip` | picks the Trio64 or the Trio64V+ ROM |
| `bios` | `ours`: made with our ROM in the card. Only then are the next two used |
| `mclk.khz` | the memory clock, when there is no `build.mclk`. A clock the card's own BIOS chose is never copied |
| `s3.trio64.strapped.cr68` | the memory timing your card is wired for. Only for the times the build prints when you use a `ras.` key; it never changes the ROM |
| `end` | must be `1`: it shows that the file is complete |

The others are for people: the card's name, its memory chips and size, and every line that starts with `info.`.
[tools.md](tools.md), "PROFILER", explains each.

**Good to know**

- **Write the whole name.** The build ignores a name it does not know and prints a warning such as
  `unknown key build.pci.burst, ignored`. Read what the build prints.
- **A wrong value stops the build** with a message that names the line. Two keys are not checked like that:
  `build.overclock` works only as `1` and `build.s3.trio64.mclk_skip` only as `allow`; anything else counts as off.
- **If a key is there twice, the last line counts.** Only a `fifo_m` line for the same mode, written once as `10Fh` and once as
  `10fh`, stops the build.
- **A line that starts with `#` is a comment.** Put it in front of a line to turn that line off.
- **Change one thing at a time,** and keep the ROM that worked.

**Please send us your profile,** also when our ROM works well on your card. Fill in the card's name and the part number
on its memory chips, and tell us which `build.` lines you needed: that helps the next owner of the same card. How to
send it is in [CONTRIBUTING.md](CONTRIBUTING.md), "Send it to us".

### Streaks in one mode

This is for the Trio64 only. The picture and the drawing share the card's memory. Before the picture gets its turn, the
CPU and the graphics engine may use the memory for a while, and the number M says how long. Too high, and the picture
streaks when much is drawn; lower, and drawing is slower. The ROM works out M for each mode from the memory clock. If one
mode still streaks, for example in video playback, give that mode a lower number:

```
build.s3.trio64.fifo_m.114h=3
```

`114h` is the VESA mode, always with the `h`, and `3` is M, from 0 to 31. Write one line for each mode:

| Size | 256 colours | 32K colours | 64K colours | 16M colours |
| --- | --- | --- | --- | --- |
| 320x200 | | `10Dh` | `10Eh` | `10Fh` |
| 640x400 | `100h` | | | |
| 640x480 | `101h` | `110h` | `111h` | `112h` |
| 800x600 | `103h` | `113h` | `114h` | `115h` |
| 1024x768 | `105h` | `116h` | `117h` | |
| 1280x1024 | `107h` | | | |

Windows 98 uses these modes too, so the number also holds for the desktop. To see the M you have now, run WRENCH at that
size and colour depth and find `CR54` in its `CHIP: memory:` line: it is a hex number, and M is that number divided by
8, without the fraction (`CR54 30` is 48, so M is 6). Go down by one or two at a time. M fits one memory clock: choose it again when you change
`build.mclk`. On a Trio64V+ the build refuses the key, because that chip has one M for all modes.

### PCI bus settings

Two profile lines change how the card behaves on the PCI bus. Leave them out unless you have a reason: the
defaults are right for a card that works. Try them if the machine locks up, or single pixels read back wrong,
under Windows, and a lower memory clock helps but you do not want to give up the speed.

| Profile line | Without the line | What it does |
| --- | --- | --- |
| `build.s3.trio64.pci.burst=0` | `1`, bursts on | In a read burst the card sends several pieces of data in a row for one request. `0` makes it send one at a time. Reading the screen may get slower; writing to it does not use read bursts |
| `build.s3.trio64.pci.disconnect=0` or `1` | `1`, on, on the Trio64V+; `0`, off, on the Trio64 | `1` lets the card end a transfer it is not ready for, so that the CPU tries again later. With `0` the card holds the PCI bus until it is ready |

To turn read bursts off, add this line to the profile before `end=1`:

```
build.s3.trio64.pci.burst=0
```

and build the ROM again (`make profile-rom PROFILE=MYCARD.TXT`). There is no command line option for these two.

- **Bursts off turn disconnects on.** The chip requires it, so `pci.burst=0` gives you `pci.disconnect=1` too,
  even if the profile says `0`. The build prints an info line when it does this.
- **You can have disconnects alone:** `pci.disconnect=1` without the other line leaves bursts on. That is the
  default on the Trio64V+.
- **Use the whole name.** A line with only `pci.burst=0` is ignored, and the build prints a warning with the unknown
  key. When a setting is not the
  default, the build prints a line such as `PCI read bursts off, PCI disconnects on`; look for it.
- **They work on the Trio64 and the Trio64V+,** in the 256-colour, 15/16-bit and 24/32-bit VESA modes, which
  Windows uses. Text, the standard VGA modes and the 16-colour modes always run with the defaults.
- **To check a running card,** start WRENCH or WRENCHR under Windows 98: the `CHIP: memory:` line of the log
  says whether bursts and disconnects are on.

These are for finding a fault, not a known cure. The Hercules Terminator 64 test board has bursts off in its
profile while we look into a lock-up under Windows. Disconnects alone did not stop it. The registers behind the
lines are in [bios.md](bios.md), "A ROM for one card".

### Shorter memory timing

Two profile lines change the timing of the card's memory. They are off by default, and only worth trying if you can
read the data sheet of your card's memory chips:

| Profile line | Without the line | What it does |
| --- | --- | --- |
| `build.s3.trio64v.ras.short_low=1` | `0`, off | The memory's RAS low time is 2.5 memory clocks, not the 3.5 or 4.5 the card is wired for. Single accesses get faster. Trio64V+ only |
| `build.s3.trio64.ras.short_precharge=1` | `0`, off | Moves half a memory clock from the RAS precharge to the RAS low time. No faster alone: it is for a card where `short_low` alone makes RAS low a little too short |

Add one or both before `end=1` and build the ROM. The build prints the times you get, for example at 60 MHz:

```
build.py: RAS low 3.0 MCLKs = 50.0 ns, precharge 2.0 MCLKs = 33.4 ns, together 83.4 ns, ...
```

- **Use a profile made with our ROM:** build a first ROM without the line, run PROFILER with it in the card, and add the
  line to that profile. From a profile made with the card's own BIOS the build cannot tell you the times.
- **Compare them with the data sheet:** RAS low must be at least tRAS, precharge at least tRP, and the two together at
  least tRC. The build cannot check this for you, because it does not know your memory chips.
- **Too short a time gives wrong pixels or a machine that locks up.** Remove the lines, or lower the memory clock.
- **`short_low` is for the Trio64V+ only:** the build refuses it for a Trio64.

### LCD monitors

`build.monitor.lcd=1` in the profile tunes the modes for LCD monitors. It is the default, and always on for now: you can
write `build.monitor.lcd=0`, but it changes nothing yet, and the build prints an info line that says so.

### Reserved: VBE 2.0 instead of the 8x14 font

`build.vbe2_instead_of_font14=0` or `1` is reserved and not in use yet: it changes nothing in the ROM. It is meant for
putting VBE 2.0 in the ROM in the space of the 8x14 font. The default is `0` for the Trio64 and the Trio64V+, and `1` for the
Trio64V2, which has no ROM here yet.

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
CR68 differs between the files. The key is `s3.trio64.strapped.cr68` with our ROM and
`info.s3.trio64.found.cr68` with another BIOS; older profiles have `s3.trio64.cr68` or `cr68`. In use, floating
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
line does the same for one build). The value is CR68 bits 3-0, written out as four binary digits:
bit 3 the RAS precharge (0 = 3.5, 1 = 2.5 memory clocks), bit 2 the RAS low time (0 = 4.5, 1 = 3.5),
bits 1-0 the CAS/OE stretch (00 = 6.5, 01 = 5, 10 = 3.5, 11 = 0 ns). That ROM writes them at every
boot, before the memory is used. `0000` is the slowest timing the data book gives, and the one to use
unless the memory's data sheet shows a faster one is met at your memory clock. The sign-on then shows
`RAS 3.5+4.5 CAS +6.5ns` on every boot.

`0000` is safe on any card: the memory can only get more time than the straps give, never less. It
costs a little memory bandwidth. Only bits 3-0 are written; the other strapped bits, and CR37, stay
as the board sets them. Leave it out on a card that works and whose timing holds from boot to boot: there the
straps are the board maker's choice. With the timing hardcoded, the sign-on and PROFILER show the value you
hardcoded, not the straps.

**Example: the STB Powergraph 64** (Trio64V+, 1 MB 1-cycle EDO). Its straps hold, and with 1 MB it
stays near the default clock (`build.mclk=51.01` in its profile, [bios.md](bios.md), "Bench boards"), so the profile alone is enough:

```
make profile-rom PROFILE=bench/boards/stb.prf
```

This builds `build/profile/rom/stb_64kb.vbi` (and `stb_32kb.vbi`), the Trio64V+ image at 51.01 MHz with no CR68 write; the
sign-on shows `1MB 1-cycle EDO at 51.0MHz`.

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
