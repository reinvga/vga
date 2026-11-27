# What DOS games ask of the ROM: INT 10h in 86Box, 27 November 2026

The INT 10h calls of about 80 DOS games (90 recordings), logged with VGALOG on the clean ROM 0.1.29
(`reinVGA-0.1.29-8362ba97`) in 86Box, and what was found in them: which functions real programs
use, and whether any of them met a ROM fault. None did. Two follow-ups came out of it: the empty
ROM version field in VGALOG's files ([issue #170](https://github.com/reinvga/vga/issues/170),
pull request #171) and a question on VBE window B (Q-2026-11-27-3 in
[return/dirty-side-questions.md](../return/dirty-side-questions.md), pull request #172). The
recordings themselves are kept outside the repository, by the owner.

## Setup

- 86Box: our fork (reinvga/86Box), run by the 86box-rein skill
  ([.claude/skills/86box-rein](../.claude/skills/86box-rein/)) from a worktree of main 5f5b137,
  whose ROM image equals the 0.1.29 build of main. Before each recording the skill's check and
  `verify` passed: C0000h-C7FFFh held the clean ROM and no other video ROM was in the ROM set.
- The machine: a scratch copy of the owner's VM `rein3_win98`: DFI K6BV3+ (VIA MVP3, Award BIOS),
  AMD K6-2 at 550 MHz, 64 MB, S3 Trio64 PCI with the clean ROM, `time_sync` off.
- The system: Windows 98 SE's MS-DOS 7.1, started with "Command prompt only": HIMEM,
  `EMM386 NOEMS`, CuteMouse 2.1b4, then `VGALOG /M` in AUTOEXEC.BAT (VGALOG 1.0.2-b5b8a5a4, and
  for the last 44 recordings the build of pull request #171). Each game was started from a fresh
  boot through the menu of the VM. Where a game offers graphics cards, each of CGA, EGA and VGA it
  offers was recorded.
- Input: keys sent through the automation socket, held 300 ms each; Theme Park was steered with
  the mouse, Indianapolis 500 played by the owner.

## Method

VGALOG /M keeps the last 1024 INT 10h calls (4096 with /XL) in a ring in memory, and counts the
text and pixel calls (AH=02h, 03h, 08h, 09h, 0Ah, 0Ch, 0Dh, 0Eh, 13h) without keeping them. The
ring was read from the guest's memory while the game ran, through the automation socket, and
written in the layout of a `VGALOG /D` file (the header of
[src/tools/vgalog/vgalog.asm](../src/tools/vgalog/vgalog.asm)). The calls of the boot are in the
recordings too.

## The games

| Game, choice | Calls | Modes set | Screen |
| --- | --- | --- | --- |
| 4D Sports Boxing, to its gym screen | 12 | 03h, 13h (AX=1012h) | right |
| Alley Cat | 8 | 04h | right, in play |
| The Ancient Art of War, CGA | 41 | 04h | right |
| The Ancient Art of War, EGA | 17 | 0Dh | right |
| BattleTech: The Crescent Hawk's Revenge, EGA | 3 | 02h, 0Dh | right |
| Blues Brothers, option 1 (EGA) | 8 | none | the game's RUNME exits at once |
| Blues Brothers, option 2 (VGA) | 8 | 0Eh, 0Dh | right |
| Blues Brothers, option 3 (the intro), no Sound Blaster | 12 | 13h, 03h, 13h | right |
| Captain Comic | 35 | 0Dh | right |
| CD-Man | 10 | 10h, 03h (350 lines, its own font) | right |
| Colonization, its intro | 1 | 13h | right |
| Commander Keen 1-5 | 15-29 | 0Dh | right |
| Conquests of Camelot (EGA) | 3 | 0Dh | right |
| Day of the Tentacle | 6 | 13h | right |
| Defender of the Crown, any other key (EGA) | 13 | 0Dh | right, to the "insert reel two" stop |
| Defender of the Crown, F1 (CGA) | 11 | 04h | right (palette 0, low intensity, as asked) |
| Descent 1.0 | 4 | 13h | right |
| Descent 1.0, `VGALOG /M /XL`, intro and a minute of the demo | 4 | 13h | right |
| Doom, Doom II (demo) | 3 | 03h, 13h | right |
| Double Dragon, 0 (CGA) and 2 (EGA), into play | 6 | 02h, 04h, 05h; with EGA 0Dh in play (the title is CGA for both) | right |
| Dragon's Lair II, into play | 5 | 01h, 03h, 0Dh | right |
| DuckTales | 401 | 0Dh (page flips, AH=05h) | right |
| Duke Nukem 3D | 3 | 03h, 13h | right |
| Egaroids | 948 | 10h (page flips, AH=05h) | right |
| Epic Pinball | 15 | 13h, 03h, 13h | right (the game makes 480 lines) |
| FastDoom, Doom and Doom II | 2 | 03h, 13h | right |
| Ghosts 'n Goblins | 1 | 0Dh | right |
| Golden Axe, 1 (EGA), 2 (CGA), 4 (VGA), to the player choice | 3-4 | 0Dh; 04h; 13h | right |
| Heretic, its title | 18 | 13h | right |
| HHM, Paratrooper, Sopwith, Zaxxon | 1-3 | 04h | right |
| Home Alone 2 | 9 | 13h | right |
| Home Alone, through HACRACK | 15 | 13h | right |
| The Incredible Machine | 10 | 12h | right; the game blanks below line 399 (below) |
| Indianapolis 500 again, `VGALOG /M /XL` loaded after the boot, played by the owner to the exit | 10 | the same calls: play adds none | right |
| Indianapolis 500, its crack intro | 3 | 0Dh | right |
| Indianapolis 500, played by the owner for about 3.5 minutes, to the exit | 14 | 0Dh, 03h, 0Dh (AX=1012h), 03h | right |
| Jones in the Fast Lane | 20 | 13h | the professor's face garbled: the game fails on CPUs faster than a 486 at 20 MHz (owner) |
| King's Quest (SCI, EGA) | 3 | 0Dh | right |
| King's Quest II, III (AGI) | 11, 36 | 0Dh (scrolls, AH=06h; text calls counted) | right |
| King's Quest IV | 3 | 0Dh | right, to its copy protection question; unanswered, the game goes back to mode 03h and quits |
| King's Quest IV, the 1988 release | 3 | 0Dh | right |
| King's Quest V, VI | 6, 3 | 13h (AX=1017h) | right |
| Lemmings, VGA | 18 | 03h, 0Dh, 90h | right |
| Lotus III | 2 | 13h | the game stops at once with a divide overflow: too fast a CPU, as far as can be told |
| Mario | 38 | 13h, 03h, 13h | right |
| Mario's Time Machine | 7 | 13h | right |
| Micro Machines 2, its intro | 2 | 13h | right |
| Micro Machines, to its code card question | 21 | 10h, 0Eh, 13h (AX=1000h, 1012h) | right |
| Moon | 0 | none: the game programs the card itself, the BIOS mode stays 03h | right |
| Out Run, 1 (CGA) and 3 (EGA/VGA), in play | 7, 6 | 04h; 0Dh (AX=1002h, 1130h) | right |
| Pakman | 13 | 02h, 03h, 04h | right |
| Pizza Connection | 9 | 13h | right |
| Police Quest III | 6 | 13h, 03h, 13h | right |
| Ports of Call | 143 | 13h (palette fades, AX=1012h) | right |
| Prince of Persia, its title | 3 | 13h | right |
| Railroad Tycoon, 1) VGA | 3 | 03h, 0Dh | black: the game fails to run (EGA too) |
| Railroad Tycoon, 5) CGA | 3 | 03h, 04h | right |
| Rise of the Triad (shareware 1.0), to its menu | 4 | 03h, 13h | right |
| Sam & Max Hit the Road | 3 | 13h | right, to its copy protection screen |
| The Secret of Monkey Island (EGA) | 2 | 0Dh | right |
| SimCity 2000, the first seconds | 52 | VBE 101h | right |
| SimCity 2000, the same run later (the ring holds the last 1024 of 1432 calls) | 1432 | none in the ring | right |
| Ski or Die | 5 | 0Dh | right |
| Space Quest I (VGA) | 6 | 13h, 03h, 13h | right |
| Space Quest II (AGI) | 8 | 0Dh | right |
| Space Quest III | 3 | 0Dh | right |
| Space Quest IV, V | 3 | 13h (AX=1017h) | right |
| Spacewar | 2 | 06h | right |
| Summer Games II | 16 | 04h | right |
| Theme Park, through its menus into a park | 11 | 13h, 03h, 13h | right |
| Transport Tycoon, Transport Tycoon Deluxe | 6 | VBE 101h | right |
| Warcraft, in play | 4 | 13h | right |
| Winter Games | 2 | 04h | right |

Not recorded: Krondor (the first part of its archive is missing), Wizball (its loader makes no
INT 10h call and hangs; it seems to want its floppy), FastDoom with Plutonia and TNT (skipped),
Descent in a VESA mode (version 1.0 has none).

## The functions used

3741 calls logged, 3333 of them kept (the ring holds the last 1024, or 4096 with /XL). Modes 01h,
02h, 03h, 04h, 05h, 06h, 0Dh, 0Eh, 10h, 12h, 13h and 90h (10h without the clear), VBE 101h; AH=01h,
05h, 06h, 0Bh, 0Fh; AX=1000h-1003h, 1012h, 1013h, 1017h; AX=1103h, 1110h, 1130h; AH=12h with BL =
10h, 30h, 36h; AH=1Ah; VBE 4F00h, 4F01h, 4F02h, 4F05h. Counted, not logged: AH=02h, 03h, 08h, 09h,
0Eh. No call came back with the carry flag set, and every VBE call but the window B ones answered
004Fh.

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
  [src/rom/palette/cgapal.inc](../src/rom/palette/cgapal.inc) chooses; the game sets its colours
  with AX=1002h afterwards.
- SimCity 2000 pairs every window A bank change (4F05h BX = 0000h) with the same change for window
  B (BX = 0001h), which the ROM refuses with AX = 014Fh as VBE-32 and VBE-50 ask: 16 of the first
  32 4F05h calls, 512 of the last 1024. The game draws through window A. Question Q-2026-11-27-3 in
  [return/dirty-side-questions.md](../return/dirty-side-questions.md).
- Descent draws without the BIOS once in mode 13h: a minute of its demo with `/XL` added no call.
- Heretic looks for other makers' cards: AX=6F00h, AX=5F00h and AH=12h BL=80h, none a function of
  this ROM, which leaves them as given; Indianapolis 500's crack intro calls AH=12h with BL=00h,
  also not a function. Both go on with the standard VGA calls.
- Double Dragon draws its title in CGA mode 04h whatever card is chosen, and switches to mode 0Dh
  when play starts with EGA chosen.
- VGALOG left the ROM version field of its files empty with our ROM, which has no "Vers" text in
  its first 256 bytes: issue #170, fixed by pull request #171, whose build made the last 44
  recordings.
