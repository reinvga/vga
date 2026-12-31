# WRENCH logs of our ROM

Logs from the test machine, as WRENCH ([tools.md](../../../tools.md), "WRENCH") wrote them. The scores
and what they show are in [performance.md](../../../performance.md), "Windows: WRENCH".

## 31 December 2026 and later

The latest complete run of a board, in the folder WRENCH gives it,
`<code>_<rev>/<CR2D>_<CR2E>_<CR2F>/<nnn>.log`. Every run is on the share in
`/srv/dosshare/rein/wresults/`, under the same names. A complete run has no switches (GDI and DirectDraw,
3 passes) and ends with a `Score` line.

| Log | Board | ROM (CRC-32) | MCLK | WRENCH | GDI | DirectDraw | ERRORS |
| --- | --- | --- | --- | --- | --- | --- | --- |
| [764p_00/88_11_02/001](764p_00/88_11_02/001.log) | ECS VI-941B (2 MB) | 1.0.29-00966006 (4b9df88f) | 51.90 MHz | 1.4.1-28f62c6f | 265.73 | 210.54 | 0 |
| [764p_00/88_11_02/002](764p_00/88_11_02/002.log) | ECS VI-940 (1 MB) | 1.0.31-cac8a5f9+ (3076c28f) | 55.48 MHz | 1.4.1-28f62c6f | 211.84 | 194.68 | 0 |
| [764p_00/88_11_02/003](764p_00/88_11_02/003.log) | ECS VI-941B (2 MB) | 1.0.32-4dc47b49 (40818f0e) | 51.90 MHz | 1.4.1-0b4702af | 258.31 | 192.90 | 0 |
| [764x_00/88_11_20/001](764x_00/88_11_20/001.log) | ExpertColor DSP-3364P (2 MB), with the VI-941B's ROM | 1.0.25-f363d87c (6084a154) | 51.90 MHz, not its 69.80 | 1.4.1-28f62c6f | 272.26 | 194.23 | 0 |
| [764x_00/88_11_20/003](764x_00/88_11_20/003.log) | ExpertColor DSP-3364P (2 MB) | 1.0.31-448e4cc1 (f6576a33) | 69.80 MHz | 1.4.1-28f62c6f | 308.89 | 238.82 | 0 |
| [765_40/88_11_41/003](765_40/88_11_41/003.log) | STB Powergraph 64 (1 MB) | 1.0.30-cac8a5f9 (596d7fb1) | 50.51 MHz | 1.4.0-4a34d3ae | 295.55 | 243.74 | 0 |
| [765_54/88_11_54/005](765_54/88_11_54/005.log) | Hercules Terminator 64 (2 MB) | 1.0.29-00966006 (2e29c1ad) | 50.51 MHz | 1.4.1-28f62c6f | 323.33 | 261.55 | 1 (#539) |

The VI-940 and the VI-941B share the folder `764p_00/88_11_02`: the ROM's CRC-32 tells them apart here too.
The VI-941B's `001` is kept as the comparison with `003`: the display FIFO M of MODE-137 against the lower one of PR
#616. The memory clock of `003` is the profile's `build.mclk`; no RUNTESTS run has this image.

The VI-940's image is `vi940m2`, the test build of PR #616 (display FIFO M from the board profile): the merged
1.0.31 image of the board (7ec59c53) differs from it only in the build ID and checksum. No RUNTESTS run has this image, so
the memory clock is the profile's `build.mclk`, the clock read in the board's earlier runs (`764p_00/88_11_02/049.zip`).

The DSP-3364P's `001` ran the VI-941B's image: CRC-32 6084a154 is the ROM of RUNTESTS run `764p_00/88_11_02/046.zip`
(VI-941B, 51.90 MHz), while the DSP-3364P's own 1.0.25 is 4ee27eb0 (`764x_00/88_11_20/016.zip`, 69.80 MHz).
The folder, from CR2F = 20h, shows the board is the DSP-3364P. So `001` is no measure of that board at its
own memory clock; it is kept as the comparison of the two boards at one clock. `003` ran the board's own image;
its memory clock is the profile's `build.mclk`, read in the board's earlier runs (`764x_00/88_11_20/017.zip`).

## 21 December 2026

The logs of 21 December 2026 have WRENCH's file name of that time, `<chip>_<counter>.log`. It named every 8811 revision 00h board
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

The memory clock is the one S3MCLK or PROFILER read in a RUNTESTS run of the same ROM (`765_041`, `764p_044`,
`764x_015`, `764p_00/88_11_02/046.zip`, `764p_00/88_11_02/048.zip`, `765_40/88_11_41/086.zip`, `765_54/88_11_54/086.zip`).
