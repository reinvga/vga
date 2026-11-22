# Questions to the dirty side

Questions from the clean side that only the dirty side can answer, through the wall. The return
export carries this file as `questions/QUESTIONS.md`, in the format its specification requires
(RX-19 to RX-21 in [return-export.md](../cleanroom-facts/s3/cleanroom/return-export.md)): one
section per question, headed `## Q-<date>-<n>`, with the fields Milestone, Rules, Question,
Observed, Tried and Wanted. A question asks for behaviour a program can see, never for how a vendor
BIOS does something inside, and carries no clean ROM source, pseudo-code or design notes. An answer
comes back only through the cleanroom export, as rule text after the leak review; when it has, the
question is taken out of this file and the answer recorded in the clean side's notes.

## Q-2026-11-22-1

**Milestone:** later

**Rules:** B00-7, MODE-12

**Question:** Right after INT 10h AH=00h sets each standard mode 00h-13h, including modes 00h-03h
and 07h at 350 lines (0040:0089h bit 7 = 0 and bit 4 = 0 before the call), what must a program
read in SR01-04, AR00-14h and GR00-08h? VGATEST names its SEQUENCE and ATTRIB tables, but the
allowlisted VGATEST2.ZIP does not hold them and has no graphics controller table, and the 19-mode
`vgaref.inc` of earlier exports, which has these registers and the 350-line text entries, is not
in the current export. If that file, or the public source its values rest on, is cleared to cross,
saying so answers this question.

**Observed:** For every mode but the four cells of Q-2026-11-22-2 the clean ROM sets SR, AR and GR
to Ferraro Table 9.6's values. At 400 lines, modes 00h-03h get 9-dot characters (SR01 bit 0 = 0,
AR10 = 0Ch), the EGA palette values in AR00-0Fh and AR13 = 08h. At 350 lines, modes 00h-03h get
Table 9.6's 200-line text values for SR, AR10-13 and GR, the EGA palette values in AR00-0Fh, CR09 =
4Dh and CR0A/0B = 0Bh/0Ch. Mode 07h gets AR13 = 08h at 350 and 400 lines.

**Tried:** Ferraro Table 9.6 (pages 303-305, checked against the page images, 22 November 2026):
the 200-line, 8-dot text columns only; Ferraro 11.2 Table 11.2: the display modes, no register
values; the IBM BIOS Interface Technical Reference (April 1987) and VGADOC VGABIOS.TXT: the
parameter table's layout, no values; VGATEST2.ZIP (the allowlisted SimTel distribution): CRTC,
GENERAL, DSTATE and DAC tables only; The Programmer's Corner VGATEST.ZIP: answered 503 on
22 November 2026.

**Wanted:** a rule: the SR01-04, AR00-14h and GR00-08h values of each standard mode at 200, 350
and 400 lines, or the name of a cleared source that gives them.

## Q-2026-11-22-2

**Milestone:** later

**Rules:** B00-7

**Question:** Right after INT 10h AH=00h sets mode 0Dh or 10h, what must a program read in GR05?
After mode 11h, in GR07? After mode 07h, in AR13?

**Observed:** The clean ROM leaves GR05 = 00h after modes 0Dh and 10h, GR07 = 00h after mode 11h,
and AR13 = 08h after mode 07h. Ferraro Table 9.6 prints GR05 = 10h (odd/even) for 0Dh and 10h,
GR07 = 05h for 11h, and AR13 = 00h in every mode.

**Tried:** Ferraro Table 9.6, checked against the printed pages, 22 November 2026: rows as printed,
modes 00h-07h, 0Dh-13h: GR05 10 10 10 10 30 30 00 10 10 00 00 10 00 00 40; GR07 00 00 00 00 00 00
00 00 00 0F 05 00 05 0F 0F; AR13 00h in every mode. VGATEST2.ZIP: no graphics controller or
attribute table. The IBM BIOS Interface Technical Reference and VGADOC: no values.

**Wanted:** a value for each of the four cells (GR05 in 0Dh and 10h, GR07 in 11h, AR13 in 07h).

## Q-2026-11-22-3

**Milestone:** later

**Rules:** none

**Question:** Which INT 10h calls (AX, BX, CX, DX and ES:BP in), port writes to 3C4h/3C5h and
3CEh/3CFh and video memory writes does the system BIOS POST of the EPoX MVP3GM-2 (Award 4.51PG,
BIOS dated 02/02/2000, "For Apollo MVP3 AGP/PCIset") make between the video BIOS init and the end
of its POST screen, and in what order? What must each call return, and what must the video memory
and registers hold, for its logo to show: the icon in the two cells at the top left and the Energy
Star logo at the top right?

**Observed:** On the EPoX with the clean ROM the two cells at the top left where the icon belongs
are blank, and nothing shows at the top right. A diagnostic run on the EPoX read SR02 = 0Fh after
the logo was drawn. Under the Award 4.51PG of the DFI K6BV3+ in 86Box, which loads the logo glyphs
with INT 10h AH=11h, the same ROM shows the icon and the Energy Star logo.

**Tried:** RBIL INT 10h AH=11h; Ferraro 11.12; the milestone 1 contract (milestone-calls.md), which
has no logo and no AH=11h.

**Wanted:** a call contract in the form of the milestone contracts (milestone-calls.md): the calls
with their inputs and order, and what a program must see after each.
