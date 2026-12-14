# Fixing the DRAM timing straps of the ECS VI-941B

The ECS VI-941B (86C764-P, 2 MB fast page) leaves the four strapping pins of its DRAM timing,
PD16-PD19, floating. The Trio64 latches them into CR68 bits 3-0 at reset, so the timing changes from
boot to boot: 0h in most runs, but also 2h, 4h and Dh (AGENTS.md, board table; Q-2026-11-26-2 and
Q-2026-12-14-3 in [return/dirty-side-questions.md](return/dirty-side-questions.md)). Some of
those values run the DRAM faster than its data sheet allows. Four pull-down resistors fix CR68 bits
3-0 at 0h, the only setting within the DRAM's spec. This is a board change, made at your own risk.
It doesn't make the card faster; it makes every boot use the same timing, within spec.

## Why 0h

The board's DRAM is Toshiba TC514256AJ-70 ([datasheets/dram/TC514256AP.PDF](datasheets/dram/TC514256AP.PDF):
tRP 50 ns, tRAS 70 ns, tRC 130 ns, tPC 40 ns). At the ROM's memory clock of 50.11 MHz one MCLK is
19.96 ns. CR68 (Trio32/Trio64 data book, table 5-2 and the CR68 description):

| CR68 bits 3-0 | RAS precharge (bit 3) | RAS low (bit 2) | RAS cycle | Against the data sheet |
| --- | --- | --- | --- | --- |
| 0h | 3.5 MCLKs, 69.8 ns | 4.5 MCLKs, 89.8 ns | 159.7 ns | within it |
| 2h | 3.5 MCLKs, 69.8 ns | 4.5 MCLKs, 89.8 ns | 159.7 ns | within it, less CAS/OE stretch |
| 4h | 3.5 MCLKs, 69.8 ns | 3.5 MCLKs, 69.8 ns | 139.7 ns | RAS low 0.2 ns short |
| Dh | 2.5 MCLKs, 49.9 ns | 3.5 MCLKs, 69.8 ns | 119.8 ns | tRP, tRAS and tRC short |

Bits 1-0 = 00 is the longest CAS/OE stretch, the safe choice when the page mode cycle, 2 MCLKs
(39.9 ns, data book section 7.4), is already at the DRAM's tPC of 40 ns.

## The board

- Eight SMD resistors marked "473" (47 kΩ) sit on the side of the chip with pins 53-104: four go to
  +5 V (pull-ups) and two to ground (pull-downs); where the other two go is not yet measured. Which
  strap pin each one holds is not yet mapped.
- The resistors marked "33R" (33 Ω) in the two rows below the chip are series resistors in the
  memory lines. Leave them alone.
- The resistor marked "103" (10 kΩ) by the PCI edge connector (R21) is not a strap.

### A floating strap is undefined on the Trio64

The Trio64 data book (section 5.1) has the PD[23:0] pins "pulled either high or low through 47 KΩ
resistors" and gives no internal pull-up or pull-down, so a strap without a resistor reads whatever
leakage and charge leave on the line at reset. The logs agree: floating bits read 0 in some boots
and 1 in others (CR68 bits 3-0 0h, 2h, 4h and Dh on this board). The Trio64V+ is different: its
PD[28:0] "are pulled high internally" (V+ data book, section 5), so there a floating strap reads 1.
The Trio64 book also says a board need not strap PD7-PD5 (the memory size), since the BIOS writes
CR36 bits 7-5 itself, as this ROM does (POST-15).

### The count: fewer pull-ups than 1s

The straps read the same 1s in every run: CR36 bits 7, 3, 2 and 1 (2 MB, fast page, PCI), CR37
bits 1 and 3 (test mode off, internal clocks) and CR68 bit 7 (bus decode), seven bits. With four
pull-ups found (six at most, if the two "473"s not yet measured are pull-ups too), at least one of
the seven has none: it floats and has come up 1 so far. The two pull-downs hold two of the 0s. To find which, measure each "473", power off: one end to +5 V or
ground, the other to a Trio64 pin, counted from the supply pins (VSS 60, 71, 87, 99; VDD 62, 81,
96; PD0-PD15 are on pins 88-105, PD16-PD23 on 53-69). Pins 91 and 95 (PD9, PD11) first: those two
can kill the card (next section). A PD0-PD23 pin with no resistor floats.

### Which straps need a resistor

A strap that read the same in every logged run is not proven to have a resistor: a floating pin
can settle the same way every time. So decide by the map of the "473"s, not by the logs, and give
every strap that matters but has no resistor one of its own:

| Strap | Pin | Bit | Must read | Why it matters | If it has no resistor |
| --- | --- | --- | --- | --- | --- |
| PD0 | 104 | CR36 bit 0 | 0 | bus select, 10b = PCI; 11b is reserved | 47 kΩ to ground |
| PD1 | 102 | CR36 bit 1 | 1 | bus select | 47 kΩ to +5 V |
| PD2, PD3 | 100, 97 | CR36 bits 3-2 | 11b | fast page; 10b would be EDO | 47 kΩ to +5 V each |
| PD9 | 91 | CR37 bit 1 | 1 | 0 is test mode: all outputs tri-stated, a dead card | 47 kΩ to +5 V |
| PD11 | 95 | CR37 bit 3 | 1 | 0 takes the clocks from external pins: no DCLK, no MCLK | 47 kΩ to +5 V |
| PD16-PD19 | 69, 67, 65, 63 | CR68 bits 3-0 | 0000b | the DRAM timing ("Why 0h") | 47 kΩ to ground each |
| PD23 | 53 | CR68 bit 7 | 1 | bus decode and memory data bus size | 47 kΩ to +5 V |

An extra resistor on a strap that already has one in the same direction does no harm (two 47 kΩ in
parallel are 23.5 kΩ), so when in doubt about PD9 and PD11, the two that can kill the card, fitting
them is safe. The rest need nothing on a PCI board with this ROM: CR36 bits 7-5 (PD5-PD7, the memory
size: POST sizes the memory and writes them itself, POST-15), and the VL-Bus and monitor ID bits
(CR36 bit 4, CR37 bits 0, 2, 4 and 7-5, CR68 bits 6-4).

CR37 does not float as a whole: across the logged runs it read 0Ah, 0Bh and FBh, bits 1 and 3 always
1 and bit 2 always 0. Only bits 0, 4 and 7-5 changed, all VL-Bus or monitor ID.

Without the map, a safe set is PD16-PD19 to ground and PD9 and PD11 to +5 V (six resistors), and a
readback of the rest after the change ("Checking it"). With the map, fit one resistor to each strap
of the table that has none.

## The pins

Trio64 PCI, 208-pin package, 52 pins a side (data book, Table 3-3, numerical pin listing). Pins
53-104 are one side, pin 53 next to the corner after pin 52:

| Pin | Signal | Pin | Signal |
| --- | --- | --- | --- |
| 59 | PD20 | 65 | **PD18**, CR68 bit 2 |
| 60 | VSS (ground) | 66 | PD29 |
| 61 | PD27 | 67 | **PD17**, CR68 bit 1 |
| 62 | VDD (+5 V) | 68 | PD30 |
| 63 | **PD19**, CR68 bit 3 | 69 | **PD16**, CR68 bit 0 |
| 64 | PD28 | 70 | PD31 |
| | | 71 | VSS (ground) |

The pins are 0.5 mm apart, so find them by the supply pins, power off, meter on resistance:

1. Pin 62 reads 0 Ω to +5 V and connects to two decoupling capacitors and to the far end of every
   "473" pull-up.
2. Pin 60, two pins to one side of it, reads 0 Ω to ground: that side is toward the lower numbers.
3. On the other side of pin 62, the 1st, 3rd, 5th and 7th pins are 63, 65, 67 and 69. The 9th, pin
   71, reads 0 Ω to ground again: if it does, the count is right.
4. Pins 63, 65, 67 and 69 read neither 0 Ω to +5 V nor to ground and do not connect to the "473"
   rail. Each goes to a DRAM I/O pin, perhaps through a "33R".

## The change

- One 47 kΩ resistor (the data book's value, section 5.1; 10 kΩ also works) from each of PD16,
  PD17, PD18 and PD19 to ground: four in all, and the others "Which straps need a resistor" calls
  for. The steps below are for PD16-PD19; the others go the same way, at their own pins.
- PD16-PD19 to ground, never to the "473" rail: that is +5 V and would strap the out-of-spec 1s.
- The data book says these pull-downs do not affect the pins' normal use as the pixel data bus;
  they only set the level the chip samples at reset.

### On the back of the board (recommended)

Each of the pins has a via to the back of the board, where there are no parts, so the work stays
away from the 0.5 mm pins:

1. Map the vias, power off, meter on resistance: the via of each of pins 63, 65, 67 and 69, and a
   ground via, best the via of pin 60 or 71 (VSS, 0 Ω to ground), the nearest ground there is. Mark
   them, for example with a fine marker next to each.
2. If the vias are under solder mask, scrape it off lightly (a fibreglass pen or a blade tip), just
   enough to tin the via.
3. Solder one resistor to each PD via. A 0805 or 0603 part can bridge straight to a ground via that
   is close; otherwise a short thin wire (wire-wrap or enamelled) runs from the resistor to the
   ground via, and the four can share one ground wire.
4. Keep the iron on a via briefly: it goes straight to the chip pin, and long heat can lift the via.
   Keep the parts low so the card still fits next to its neighbour.
5. Before power on: each PD via reads about 47 kΩ to ground, and none reads 0 Ω to a neighbour, to
   ground or to +5 V (a solder bridge).

Never use the vias of the "473" resistors: they are the +5 V side.

### On the front

Without the vias, solder each resistor to the trace or a "33R" pad of each line, nearest the chip,
and to a ground point (a decoupling capacitor's ground end or a ground via). Check each joint with
the meter before power on.

## Checking it

Run RUNTESTS after a few cold boots and read the straps back in `vgaregs.txt`, in every run:

- CR68 (the CR60 line, the 9th value): bits 3-0 = 0h and bit 7 = 1, so `80`, or `F0` and the like
  while bits 6-4 (monitor ID) still float.
- CR36 (the CR30 line, the 7th value): bits 3-0 = Eh (fast page, PCI), so `8E`, or `9E` while bit 4
  (VL-Bus only) still floats.
- CR37 (the CR30 line, the 8th value): bits 3-1 = 101b (clock select 1, bit 2 0, test mode off).

From ROM 0.9.26 the sign-on shows the timing on every boot too: line 2 ends with
`RAS 3.5+4.5 CAS +6.5ns` for 0h. VALIDATE and S3TESTS must show no new FAIL or WARN, with the
video memory test clean on all 2048 KB.
