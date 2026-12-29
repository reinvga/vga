# Bench logs from the dirty side

The card runs the dirty side makes on the project's boards, as the cleanroom export carries them
(its `results/`). They come with the boards' own BIOSes, which the clean side never runs or measures
(AGENTS.md "Cleanroom implementation"), so they are the only figures of that kind here.

- [456-M1-STOCK/](456-M1-STOCK/): VIDSPEED 4.0 on each of the seven boards with its own BIOS, on the
  project test machine (AMD K6-2), received 15 December 2026 (cleanroom export 89e28ec, the answer
  to Q-2026-12-15-3). One folder a board: `RUN.txt` (card, memory, BIOS, PC) and the `.SPD` output.
  The memory clock each board's BIOS left is in spec A open question 4,
  [spec-a-post.md](../cleanroom/spec-a-post.md). The baseline for our ROM's speed (issue #423).
  The VI-941B's files are a later run, of 20 December 2026, with the version of its own BIOS that
  loads 51.90 MHz (cleanroom export bd4e183). The run of 15 December 2026 at 59.96 MHz, which they
  replace, is in the git history up to commit 03d395d.
- [490-WRENCH/](490-WRENCH/): WRENCH (the dirty side's GDI and DirectDraw test for Windows 98 SE,
  src/w9xbench in the export) on the Hercules Terminator 64 (CR2F 54h), received 21 December 2026
  (cleanroom export 9e824e4, with the findings.md row POST-63): `765-HERC-REIN` the clean ROM 1.0.5,
  `765-HERC-REIN-CMD` the same ROM with one graphics engine command issued in DOS before Windows,
  `765-HERC-STOCK/STOCK.txt` the board's own BIOS (what decision WR-2 lets cross). Each folder's
  `RUN.txt` names the card, the ROM and the PC.
- [wrench/STOCK-SCORES.txt](wrench/STOCK-SCORES.txt): the WRENCH scores of four boards with their own
  BIOSes (cleanroom export bd4e183, decision WR-4): VI-941B, DSP-3364P, VI-940 and STB Powergraph 64.
  Raw frames/s of the dirty side's WRENCH 0.9.0; compare only runs of the same EXE and switches.
