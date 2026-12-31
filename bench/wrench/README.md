# WRENCH logs from the test machine

The WRENCH logs ([tools.md](../../tools.md), "WRENCH") of our ROM on the boards, as WRENCH wrote
them into `wroutput\` on the test machine (on the share, `/srv/dosshare/wrench/wroutput/`), kept
for their step rates and scores. The scores and what they show are in
[performance.md](../../performance.md), "Windows: WRENCH".

The file name is WRENCH's own of that time, `<chip>_<counter>.log` (since 31 December 2026 WRENCH writes
`wresults\<code>_<rev>\<CR2D>_<CR2E>_<CR2F>\<nnn>.log`, as NEXTNAME). It named every 8811 revision 00h board
`764`, so the board is told by the ROM's CRC-32 on the `Video ROM` line, against the `CRC=` of the
RUNTESTS zip of the same ROM. The PC is the test machine (AMD K6-2 400 MHz, VIA MVP3, Windows 98 SE
4.10.2222 A, the Windows 98 S3 driver).

All of 21 December 2026, WRENCH 1.3.0, no switches (GDI and DirectDraw, 3 passes) unless named:

| Log | Board | ROM (CRC-32) | MCLK | Run | Result |
| --- | --- | --- | --- | --- | --- |
| [765_1](765_1.log) | Hercules Terminator 64 (86C765 rev 54h, 2 MB) | 1.0.8-2b536a6f (d45be589) | 50.11 MHz | desktop 800x600x16 | complete, ERRORS 0 |
| [765_2](765_2.log) | STB Powergraph 64 (86C765 rev 40h, 1 MB) | 1.0.11-8affa8ec (ddff8cdb) | 50.11 MHz | | locked at 800x600x16 ExtTextOut (#532) |
| [765_3](765_3.log) | STB | 1.0.11 | 50.11 MHz | | locked, same place (#532) |
| [765_4](765_4.log) | STB | 1.0.11 | 50.11 MHz | `/G /P1` | locked, same place (#532) |
| [765_5](765_5.log) | STB | 1.0.11 | 50.11 MHz | `/D` | complete, ERRORS 0 |
| [765_6](765_6.log) | STB | 1.0.11 | 50.11 MHz | `/G`, after `765_5` without a reboot | locked, same place (#532) |
| [765_7](765_7.log) | STB | 1.0.13-370ad95c (06971565) | 50.11 MHz | | complete, ERRORS 2 (#539) |
| [765_8](765_8.log) | STB | 1.0.13 | 50.11 MHz | CR66 = 88h set in DOS first (#501) | complete, ERRORS 0 |
| [765_9](765_9.log), [765_10](765_10.log), [765_11](765_11.log) | STB | 1.0.13 | 50.11 MHz | three copies started in the same second | not valid: each saw the others' mode changes, then the machine locked |
| [765_12](765_12.log) | STB | 1.0.13 | 50.11 MHz | CR66 = 88h set in DOS first | complete, ERRORS 0 |
| [765_13](765_13.log) | STB | 1.0.13 | 50.11 MHz | | complete, ERRORS 0 |
| [764_1](764_1.log) | ECS VI-941B (86C764-P, 2 MB) | 1.0.13-84eb2f5d (8860216b) | 51.90 MHz | | complete, ERRORS 1 (#539) |
| [764_2](764_2.log) | ExpertColor DSP-3364P (86C764-X, 2 MB) | 1.0.13-84eb2f5d (b637a1a6) | 69.80 MHz | | complete, ERRORS 0 |

31 December 2026, the STB Powergraph 64 (86C765 rev 40h, 1 MB) on 1.0.30-cac8a5f9 (596d7fb1), 50.51 MHz, no
switches (GDI and DirectDraw, 3 passes), desktop 800x600x16. The counter started again at 1 in a new
`wroutput\`, so these logs are in a folder of their own. On the share they are now
`/srv/dosshare/rein/wresults/765_40/88_11_41/001.log` to `003.log`, `765_1` to `765_3` here:

| Log | WRENCH | Windows up | Result |
| --- | --- | --- | --- |
| [2026-12-31/765_1](2026-12-31/765_1.log) | 1.3.5-3145d9d5 | 1:48 | complete, ERRORS 1 (#539) |
| [2026-12-31/765_2](2026-12-31/765_2.log) | 1.4.0-40937f88 | 3:56 | complete, ERRORS 0 |
| [2026-12-31/765_3](2026-12-31/765_3.log) | 1.4.0-4a34d3ae | 9:54 | complete, ERRORS 0 |

The memory clock is the one S3MCLK read in the RUNTESTS run of the same ROM (`765_041`, `764p_044`,
`764x_015`; the bench profiles, [bench/boards](../boards/)), and for 31 December `765_40/88_11_41/086.zip`.
