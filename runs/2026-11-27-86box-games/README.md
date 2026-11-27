# INT 10h recordings of DOS games in 86Box, 27 November 2026

What DOS games ask of the clean ROM 0.1.29 (`reinVGA-0.1.29-8362ba97`): 90 recordings of their INT
10h calls, made with VGALOG in 86Box, and what was found in them. No ROM bug was found; two
follow-ups came out of it: the empty ROM version field in VGALOG's files ([issue
#170](https://github.com/reinvga/vga/issues/170), pull request #171) and a question on window B
(Q-2026-11-27-3 in [return/dirty-side-questions.md](../../return/dirty-side-questions.md), pull
request #172).

## Setup

- 86Box: our fork (reinvga/86Box), run by the 86box-rein skill
  ([.claude/skills/86box-rein](../../.claude/skills/86box-rein/)) from a worktree of main
  5f5b137, whose ROM image equals the 0.1.29 build of main. Before each recording the
  skill's check and `verify` passed: C0000h-C7FFFh held the clean ROM and no other video ROM was in
  the ROM set.
- The machine: a scratch copy of the owner's VM `rein3_win98`: DFI K6BV3+ (VIA MVP3, Award BIOS),
  AMD K6-2 at 550 MHz, 64 MB, S3 Trio64 PCI with the clean ROM, `time_sync` off.
- The system: Windows 98 SE's MS-DOS 7.1, started with "Command prompt only" (boot menu option 5):
  HIMEM, `EMM386 NOEMS`, CuteMouse 2.1b4 (CTMOUSE), then `VGALOG /M` from `C:\TOOLS` in
  AUTOEXEC.BAT: VGALOG 1.0.2-b5b8a5a4 for the first 46 recordings, the build of pull request #171
  (1.0.2-ccdfcc86+) for the 14 Sierra games and the 30 recordings of the games added later (below).
  Each game was started from a fresh boot through the menu's `C:\MENU\GO.BAT <folder> <program>`.
  Games that ask were set up without sound and at the lowest graphics setting.
- Keys: sent through the automation socket, held 300 ms each (Alley Cat missed shorter ones).

## How the files were made

VGALOG /M keeps the last 1024 INT 10h calls in a ring in memory (4096 with /XL). Instead of
`VGALOG /D`, which needs the game to end, the ring was read from the guest's memory while the game
ran (the resident copy's variables `rtotal`, `rnext`, `rbn`, `rseg`, the counters and the chip and
ROM block, then the ring at `rseg:0000`), through the automation socket's `memr ... linear` (VGALOG
sits in an upper memory block behind EMM386's paging). Each `.bin` is written in the layout of a
`VGALOG /D` file of the memory mode, as the header of
[src/tools/vgalog/vgalog.asm](../../src/tools/vgalog/vgalog.asm) describes it: `VGALOGM2`, the
calls in total, the records in the file, the flags (0), the 32-byte chip and ROM block, 32 bytes a
call (oldest first), then the `VGALOGC1` part with the counts of the text and pixel calls
(AH=02h, 03h, 08h, 09h, 0Ah, 0Ch, 0Dh, 0Eh, 13h). The ROM version field of the block is empty in
the first 46 files (issue #170) and holds `0.1.29-8362ba97` in the 44 files made after them. Each
`.txt` is the same recording decoded, one call a line: the registers given, the registers
returned, the carry flag, the nesting depth and the BIOS tick.

The calls of the boot (the DOS prompt's clear screen and the like) are in the recordings too; the
text call counts include the boot's.

## The recordings

| File | Game, choice | Calls | Modes set | Screen |
| --- | --- | --- | --- | --- |
| `boxing` | 4D Sports Boxing, to its gym screen | 12 | 03h, 13h (AX=1012h) | right |
| `alleycat` | Alley Cat | 8 | 04h | right, in play |
| `bluesbro_ega` | Blues Brothers, option 1 (EGA) | 8 | none | the game's RUNME exits at once |
| `bluesbro_vga` | Blues Brothers, option 2 (VGA) | 8 | 0Eh, 0Dh | right |
| `bluesbro_intro` | Blues Brothers, option 3 (the intro), no Sound Blaster | 12 | 13h, 03h, 13h | right |
| `btech2` | BattleTech: The Crescent Hawk's Revenge, EGA | 3 | 02h, 0Dh | right |
| `cdman` | CD-Man | 10 | 10h, 03h (350 lines, its own font) | right |
| `ccamelot` | Conquests of Camelot (EGA) | 3 | 0Dh | right |
| `colonize` | Colonization, its intro | 1 | 13h | right |
| `comic` | Captain Comic | 35 | 0Dh | right |
| `d_dragon_cga`, `d_dragon_ega` | Double Dragon, 0 (CGA) and 2 (EGA), into play | 6 | 02h, 04h, 05h; with EGA 0Dh in play (the title is CGA for both) | right |
| `defender_cga` | Defender of the Crown, F1 (CGA) | 11 | 04h | right (palette 0, low intensity, as asked) |
| `defender_ega` | Defender of the Crown, any other key (EGA) | 13 | 0Dh | right, to the "insert reel two" stop |
| `descent` | Descent 1.0 | 4 | 13h | right |
| `descent_xl` | Descent 1.0, `VGALOG /M /XL`, intro and a minute of the demo | 4 | 13h | right |
| `dragon2` | Dragon's Lair II, into play | 5 | 01h, 03h, 0Dh | right |
| `doom`, `doom2` | Doom, Doom II (demo) | 3 | 03h, 13h | right |
| `ducktale` | DuckTales | 401 | 0Dh (page flips, AH=05h) | right |
| `duke3d` | Duke Nukem 3D | 3 | 03h, 13h | right |
| `epicpin` | Epic Pinball | 15 | 13h, 03h, 13h | right (the game makes 480 lines) |
| `fdoom_doom`, `fdoom_doom2` | FastDoom, Doom and Doom II | 2 | 03h, 13h | right |
| `goldaxe_ega`, `goldaxe_cga`, `goldaxe_vga` | Golden Axe, 1 (EGA), 2 (CGA), 4 (VGA), to the player choice | 3-4 | 0Dh; 04h; 13h | right |
| `ghostgob` | Ghosts 'n Goblins | 1 | 0Dh | right |
| `heretic` | Heretic, its title | 18 | 13h | right |
| `homealo1` | Home Alone, through HACRACK | 15 | 13h | right |
| `homealo2` | Home Alone 2 | 9 | 13h | right |
| `indy500_intro` | Indianapolis 500, its crack intro | 3 | 0Dh | right |
| `indy500` | Indianapolis 500, played by the owner for about 3.5 minutes, to the exit | 14 | 0Dh, 03h, 0Dh (AX=1012h), 03h | right |
| `indy500_xl` | Indianapolis 500 again, `VGALOG /M /XL` loaded after the boot, played by the owner to the exit | 10 | the same calls: play adds none | right |
| `jones` | Jones in the Fast Lane | 20 | 13h | the professor's face garbled: the game fails on CPUs faster than a 486 at 20 MHz (owner) |
| `keen1` to `keen5` | Commander Keen 1-5 | 15-29 | 0Dh | right |
| `kq1sci` | King's Quest (SCI, EGA) | 3 | 0Dh | right |
| `kq2`, `kq3` | King's Quest II, III (AGI) | 11, 36 | 0Dh (scrolls, AH=06h; text calls counted) | right |
| `kq4` | King's Quest IV | 3 | 0Dh | right, to its copy protection question; unanswered, the game goes back to mode 03h and quits |
| `kq4_inst` | King's Quest IV, the 1988 release | 3 | 0Dh | right |
| `kq5`, `kq6` | King's Quest V, VI | 6, 3 | 13h (AX=1017h) | right |
| `lemmings` | Lemmings, VGA | 18 | 03h, 0Dh, 90h | right |
| `lotus3` | Lotus III | 2 | 13h | the game stops at once with a divide overflow: too fast a CPU, as far as can be told |
| `micromas` | Micro Machines, to its code card question | 21 | 10h, 0Eh, 13h (AX=1000h, 1012h) | right |
| `mm2` | Micro Machines 2, its intro | 2 | 13h | right |
| `monkey1` | The Secret of Monkey Island (EGA) | 2 | 0Dh | right |
| `mario` | Mario | 38 | 13h, 03h, 13h | right |
| `mario_tt` | Mario's Time Machine | 7 | 13h | right |
| `outrun_cga`, `outrun_ega` | Out Run, 1 (CGA) and 3 (EGA/VGA), in play | 7, 6 | 04h; 0Dh (AX=1002h, 1130h) | right |
| `pc_egaroids` | Egaroids | 948 | 10h (page flips, AH=05h) | right |
| `pc_hhm`, `pc_paratrup`, `pc_sopwith`, `pc_zaxxon` | HHM, Paratrooper, Sopwith, Zaxxon | 1-3 | 04h | right |
| `pc_moon` | Moon | 0 | none: the game programs the card itself, the BIOS mode stays 03h | right |
| `pc_pakman` | Pakman | 13 | 02h, 03h, 04h | right |
| `pc_spacewar` | Spacewar | 2 | 06h | right |
| `pizzacon` | Pizza Connection | 9 | 13h | right |
| `poc` | Ports of Call | 143 | 13h (palette fades, AX=1012h) | right |
| `pq3` | Police Quest III | 6 | 13h, 03h, 13h | right |
| `princep1` | Prince of Persia, its title | 3 | 13h | right |
| `rtycoon` | Railroad Tycoon, 1) VGA | 3 | 03h, 0Dh | black: the game fails to run (EGA too) |
| `rtycoon_cga` | Railroad Tycoon, 5) CGA | 3 | 03h, 04h | right |
| `rott` | Rise of the Triad (shareware 1.0), to its menu | 4 | 03h, 13h | right |
| `samnmax` | Sam & Max Hit the Road | 3 | 13h | right, to its copy protection screen |
| `simc2000_start` | SimCity 2000, the first seconds | 52 | VBE 101h | right |
| `simc2000` | SimCity 2000, the same run later (the ring holds the last 1024 of 1432 calls) | 1432 | none in the ring | right |
| `skiordie` | Ski or Die | 5 | 0Dh | right |
| `sq1vga` | Space Quest I (VGA) | 6 | 13h, 03h, 13h | right |
| `sq2` | Space Quest II (AGI) | 8 | 0Dh | right |
| `sq3` | Space Quest III | 3 | 0Dh | right |
| `sq4`, `sq5` | Space Quest IV, V | 3 | 13h (AX=1017h) | right |
| `summer` | Summer Games II | 16 | 04h | right |
| `tentacle` | Day of the Tentacle | 6 | 13h | right |
| `themeprk` | Theme Park, through its menus into a park | 11 | 13h, 03h, 13h | right |
| `tim` | The Incredible Machine | 10 | 12h | right; the game blanks below line 399 (below) |
| `tycoon`, `tycoondx` | Transport Tycoon, Transport Tycoon Deluxe | 6 | VBE 101h | right |
| `warcraft` | Warcraft, in play | 4 | 13h | right |
| `war_cga` | The Ancient Art of War, CGA | 41 | 04h | right |
| `war_ega` | The Ancient Art of War, EGA | 17 | 0Dh | right |
| `winter` | Winter Games | 2 | 04h | right |

Games added later in the run (the 2026-11-27 copy of the owner's `more` folder), run from the same
menu and started the same way. Not recorded of them: Krondor (the first part of its archive is
missing), Wizball (its loader makes no INT 10h call and hangs; it seems to want its floppy).
Also not recorded: FastDoom with Plutonia and TNT
(skipped), Descent in a VESA mode (version 1.0 has none).

## The functions used

3741 calls logged, 3333 of them in the files. Modes 01h, 02h, 03h, 04h, 05h, 06h, 0Dh, 0Eh, 10h,
12h, 13h and 90h (10h without the clear), VBE 101h; AH=01h, 05h, 06h, 0Bh, 0Fh; AX=1000h-1003h,
1012h, 1013h, 1017h; AX=1103h, 1110h, 1130h; AH=12h with BL = 10h, 30h, 36h; AH=1Ah; VBE 4F00h,
4F01h, 4F02h, 4F05h. Counted, not logged: AH=02h, 03h, 08h, 09h, 0Eh. No call came back with the
carry flag set, and every VBE call but the window B ones answered 004Fh.

## Findings

- No ROM bug. Each picture that looked wrong was the game's doing:
  - Defender of the Crown in CGA is green and brown: the game asks for palette 0 at low intensity
    (AH=0Bh BH=01h BL=00h, then BH=00h BL=00h), and its stones use colour 1.
  - The Incredible Machine shows 640x448 or less in 86Box: the game writes CR15 = 8Fh after the
    mode set, so the vertical blank starts at line 399. The ROM's mode 12h sets CR15 = E7h
    (checked in the emulator).
  - Jones in the Fast Lane, Railroad Tycoon in VGA and EGA, Blues Brothers option 1: the games.
- Calls nobody answers, which the games pass by: AH=F4h and F5h (The Incredible Machine; the EGA
  register interface, which a driver such as EGA.SYS gives, not the BIOS), AH=E0h (Lemmings) and
  AH=12h BL=08h (Blues Brothers), not standard functions. The ROM leaves them as given.
- AH=0Bh BH=01h in mode 0Dh (Defender of the Crown, EGA) changes 0040:0066h only, as
  [src/rom/palette/cgapal.inc](../../src/rom/palette/cgapal.inc) chooses; the game sets its colours
  with AX=1002h afterwards.
- SimCity 2000 pairs every window A bank change (4F05h BX = 0000h) with the same change for window
  B (BX = 0001h), which the ROM refuses with AX = 014Fh as VBE-32 and VBE-50 ask: 16 of the first
  32 4F05h calls, 512 of the last 1024. The game draws through window A. Question Q-2026-11-27-3.
- Descent draws without the BIOS once in mode 13h: a minute of its demo with `/XL` added no call.
- Heretic looks for other makers' cards: AX=6F00h, AX=5F00h and AH=12h BL=80h, none a function of
  this ROM, which leaves them as given; Indianapolis 500's crack intro calls AH=12h with BL=00h,
  also not a function. Both go on with the standard VGA calls.
- Double Dragon draws its title in CGA mode 04h whatever card is chosen, and switches to mode 0Dh
  when play starts with EGA chosen.
- VGALOG's ROM version field is empty in the first 46 files: issue #170, fixed by pull request
  #171, whose build made the later files.
