# Questions to the dirty side

Questions from the clean side that only the dirty side can answer, through the wall
([clean-room-process.md](clean-room-process.md)). An answer crosses only after the leak review,
as any other material does. Each entry says what is asked, why, and what the clean side already
knows; mark it answered with the date and where the answer is recorded.

## 1. The full vgaref.inc, with the sequencer, attribute and graphics values (open, 22 November 2026)

**Asked:** the version of VALIDATE's `vgaref.inc` that holds every register of the standard modes,
and the source file or files it was generated from, with its generator if there is one, so that the
clean side can generate [src/rom/vgaparm.inc](src/rom/vgaparm.inc) again. The owner is sure that
this file was made from data files of the VGATEST distribution.

**Why:** [src/rom/vgaparm.py](src/rom/vgaparm.py) wrote the ROM's video parameter table from that
`vgaref.inc`. The `vgaref.inc` in the clean repositories now is the one
[src/tools/validate/vgaref.py](src/tools/validate/vgaref.py) generates from
[standards/VGATEST2.ZIP](standards/VGATEST2.ZIP) alone: 15 modes, the sequencer, attribute and
graphics controller registers set to 00h, and no 350-line text entries. `vgaparm.py` therefore
stops (KeyError on the 350-line entry of mode 03h), and `vgaparm.inc` can no longer be generated;
its values for SR01-04, AR00-13, GR00-08 and parameter table entries 07h and 13h-16h have no source
in the clean repositories.

**What the clean side has found:**

- An older `vgaref.inc` exists in local copies of earlier exports (19 modes, the 350-line text
  variants flagged by memtype bit 7, every register filled). Its header says the sequencer,
  attribute and graphics values come from IBM's parameter table as the IBM BIOS Interface Technical
  Reference (April 1987) and Ferraro Table 11.2 publish it, cross-checked against VGATEST, and that
  its generator was not kept. The clean side has not used it: the cleanroom export replaced it, and
  whether it is cleared is not recorded.
- The allowlisted `VGATEST2.ZIP` (SHA-256 148bba53...9278f17, from the SimTel CD) contains CRTC,
  GENERAL, DSTATE and DAC tables (.COL and .MON) and no others. `VGATEST.EXE` names six tables:
  GENERAL, DAC, SEQUENCE, CRTC, ATTRIB and DSTATE, each as .COL and .MON, so SEQUENCE.COL/.MON
  and ATTRIB.COL/.MON exist for the program but are not in this distribution. No graphics
  controller table is named.
- SEQUENCE.COL/.MON and ATTRIB.COL/.MON are taken to be lost (owner decision, 22 November 2026):
  no distribution in hand has them. The allowlist's other copy, The Programmer's Corner
  `VGATEST.ZIP` (pcorner.com/list/GRAPHUTI/VGATEST.ZIP), answered 503 on 22 November 2026. So
  the question is not where to find those tables, but what the older `vgaref.inc` was made from and
  whether it, or its sources, can cross.
- Ferraro Table 9.6 ("Control Register Initial Values: VGA", in the allowlisted full text) gives
  SR, AR and GR for modes 00h-13h. It matches `vgaparm.inc` for modes 04h-06h, 0Eh, 0Fh, 12h and
  13h. Its text-mode columns are the 200-line, 8-dot forms (CR09 = C7h, AR10 = 08h, CGA palette),
  not the 400- and 350-line forms the ROM uses, and it differs from `vgaparm.inc` in GR05 (10h in
  modes 0Dh and 10h, which would select odd/even in a planar mode) and GR07 (modes 0Dh, 10h, 11h).
  Which values in those cells are IBM's?

## 2. What the Award 4.51PG POST of the EPoX MVP3GM-2 calls for its logo (open, 22 November 2026)

**Asked:** a recording of the INT 10h calls (and, if the recorder can, the port writes to
3C4h/3C5h, 3CEh/3CFh and the video memory writes) that the system BIOS POST of the owner's EPoX
MVP3GM-2 makes from the video BIOS init to the end of its POST screen, with a reference video BIOS
on the same card, as the milestone 2-4 caller recordings were made. Inputs and order only, as the
milestone contracts give them.

**Why:** with the clean ROM (PR #10, AH=11h) the EPoX's Award 4.51PG POST (BIOS dated 02/02/2000,
"For Apollo MVP3 AGP/PCIset") shows no logo: the two cells at the top left where its icon belongs
are blank, and nothing shows at the top right. The same ROM shows the icon and the Energy Star logo
under the Award 4.51PG of the DFI K6BV3+ in 86Box, which loads the logo glyphs with AH=11h. An
earlier diagnostic run on the EPoX saw SR02 = 0Fh left after the logo was drawn. The clean side
cannot tell which calls or direct register writes the EPoX build relies on.
