# Questions to the dirty side

Questions from the clean side that only the dirty side can answer, through the wall
([clean-room-process.md](clean-room-process.md)). An answer crosses only after the leak review,
as any other material does. Each entry says what is asked, why, and what the clean side already
knows; mark it answered with the date and where the answer is recorded.

## 1. The full vgaref.inc, with the sequencer, attribute and graphics values (open, 22 November 2026)

**Asked:** the version of VALIDATE's `vgaref.inc` that holds every register of the standard modes,
and the source file or files it was generated from, with its generator if there is one, so that the
clean side can check [src/rom/vgaparm.inc](src/rom/vgaparm.inc) against IBM's values. The owner is sure that
this file was made from data files of the VGATEST distribution.

**Why:** [src/rom/vgaparm.py](src/rom/vgaparm.py) builds the ROM's video parameter table
from the `vgaref.inc` that [src/tools/validate/vgaref.py](src/tools/validate/vgaref.py)
generates from [standards/VGATEST2.ZIP](standards/VGATEST2.ZIP) alone (MISC, CRTC and the
state block of 15 modes; the sequencer, attribute and graphics controller registers set to
00h, and no 350-line text entries) and from Ferraro Table 9.6, with written rules for the 350-
and 400-line text forms. Its SR01-04, AR00-13 and GR00-08 values and its entries 07h and
13h-16h therefore rest on Table 9.6 and those rules, not on an IBM table.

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
  SR, AR and GR for modes 00h-13h, and `vgaparm.inc` takes them from it. Its text-mode columns are
  the 200-line, 8-dot forms (CR09 = C7h, AR10 = 08h, CGA palette), not the 400- and 350-line forms
  the ROM uses, and `vgaparm.inc` differs from it in four cells: GR05 in modes 0Dh and 10h (Table
  9.6: 10h, which would select odd/even in a planar mode; `vgaparm.inc`: 00h), GR07 in mode 11h
  (05h against 00h) and AR13 in mode 07h (00h against 08h, which leaves a 9-dot character
  unshifted, T32/64 AR13). Which values in those cells are IBM's?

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
