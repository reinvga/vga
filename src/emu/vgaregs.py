"""Generic VGA register operations used by the port model in vgaemu.py.

The register dictionary is shared with the chip model. These helpers do not
know about S3 extended registers, bank mapping, the pixel clock or I/O timing.
The caller supplies the effective CRTC index and any chip-specific palette
write inhibition.

Sources: the standard VGA registers as the S3 data book describes them (T32/64, the
Trio32/Trio64 data book, section 14: 14.1 general, 14.2 sequencer, 14.3 CRTC, 14.4 graphics
controller, 14.5 attribute controller, 14.7 RAMDAC), with Ferraro chapter 10 and VGADOC
VGAREGS.TXT for the same registers. Each routine names its own. What the model fixes where
the hardware's value varies or is undefined is marked "model choice".
"""
from __future__ import annotations

from typing import Any


def port_selected(port: int, misc: int) -> bool:
    """MISC bit 0 selects the colour (3Dxh) or mono (3Bxh) CRTC and status ports
    (T32/64 14.1 MISC bit 0, IOA SEL; Ferraro 10.2.1)."""
    if port in (0x3B4, 0x3B5, 0x3BA):
        return not bool(misc & 1)
    if port in (0x3D4, 0x3D5, 0x3DA):
        return bool(misc & 1)
    return True


def crtc_write_protected(crtc: dict[int, int], index: int, value: int) -> bool:
    """Handle CR11 bit 7 protection of CR00-07 except CR07 bit 4
    (T32/64 14.3 CR11 bit 7, LOCK R0-7; Ferraro 10.4.18).

    True means the caller must not perform the normal data write.
    """
    if index > 7 or not crtc.get(0x11, 0) & 0x80:
        return False
    if index == 7:
        crtc[7] = (crtc.get(7, 0) & ~0x10) | (value & 0x10)
    return True


def seq_read(seq: dict[int, int], index: int) -> int:
    """SR04 bit 0 is reserved and reads zero (T32/64 14.2 SR4, "Reserved = 0")."""
    value = seq.get(index, 0)
    return value & 0xFE if index == 4 else value


def read_register(r: dict[str, Any], port: int) -> int | None:
    """Read the simple standard VGA ports; None leaves the port to the caller.

    Index and data ports: T32/64 14.2 to 14.5; 3CCh and 3CAh, the read addresses of MISC and
    the feature control register: 14.1. 3C0h reads the attribute index and 3C1h its data, and
    neither read moves the flip-flop (14.5).
    """
    if port == 0x3CF: return r['gc'].get(r['gi'], 0)
    if port == 0x3C1: return r['atc'].get(r['ai'] & 0x1F, 0)
    if port == 0x3C0: return r['ai']
    if port == 0x3CC: return r['misc']
    if port == 0x3CA: return r['feat']
    if port == 0x3C2: return 0x10  # STATUS_0 bit 4, SENSE (T32/64 14.1): constant, model choice
    if port == 0x3C6: return r.get('pel', 0xFF)  # DAC mask (T32/64 14.7); undefined at power-on, FFh is a model choice
    # DAC status: 0 after a write index, 3 after a read index (T32/64 14.7 DAC_STS; VGADOC VGAREGS.TXT 3C7h;
    # Ferraro 10.7.4 has the two the other way round, and the data book outranks it)
    if port == 0x3C7: return r.get('dac_st', 0)
    if port == 0x3C8: return r['dac_w']         # the write index reads back (T32/64 14.7 DAC_WR_AD; Ferraro 10.7.1)
    if port == 0x3C4: return r['si']
    if port in (0x3D4, 0x3B4): return r['ci']
    if port == 0x3CE: return r['gi']
    return None


def write_register(r: dict[str, Any], port: int, value: int, palette_blocked: bool = False) -> None:
    """Write simple VGA ports; the caller handles chip-specific data writes.

    3C0h takes the index and the data in turn, and every write toggles the flip-flop (T32/64
    14.5; Ferraro 10.6.1). A write to 3C8h or 3C7h starts a write or a read sequence at the red
    component (T32/64 14.7 DAC_WR_AD, DAC_RD_AD; Ferraro 10.7.1, 10.7.2). 3BAh/3DAh is the
    write address of the feature control register (T32/64 14.1 FCR_WT).

    palette_blocked only inhibits the AR00-0F data write, not the flip-flop: what the card
    showed with DCLK stopped (card run 765_007, see the caller in vgaemu.py).
    """
    if port == 0x3C4: r['si'] = value
    elif port in (0x3D4, 0x3B4): r['ci'] = value
    elif port == 0x3CE: r['gi'] = value
    elif port == 0x3C0:
        if r['aff'] == 0: r['ai'] = value
        elif not (r['ai'] & 0x1F < 0x10 and palette_blocked):
            r['atc'][r['ai'] & 0x1F] = value
        r['aff'] ^= 1
    elif port == 0x3C6: r['pel'] = value
    elif port in (0x3DA, 0x3BA): r['feat'] = value
    elif port == 0x3C8:
        r['dac_w'] = value
        r['dac_st'] = 0
        r['dac_c'] = 0
    elif port == 0x3C7:
        r['dac_r'] = value
        r['dac_st'] = 3
        r['dac_rc'] = 0


def advance_dac(r: dict[str, Any], read: bool) -> None:
    """Advance one RGB component, wrapping the eight-bit index after blue: red, green, blue, then
    the index goes up by one (T32/64 14.7 DAC_RD_AD and DAC_WR_AD; Ferraro 10.7.1 to 10.7.3)."""
    index, component = ('dac_r', 'dac_rc') if read else ('dac_w', 'dac_c')
    r[component] += 1
    if r[component] == 3:
        r[component] = 0
        r[index] = (r[index] + 1) & 255
