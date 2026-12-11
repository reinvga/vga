"""dmt113.py - the VESA DMT timings of the ROM's VESA modes, typed in from the standard: the fixture
that tests.py rom.image.dmt_timings checks the ROM's generator (src/rom/vesaparm.py, DMT_*) and the tests' own
table (tests.py VBE12_MODES, _T480 to _T1024) against (issue #331).

Source: VESA Display Monitor Timing Standard, Version 1.0, Rev. 13 (standards/vesa/VESA-DMT-1.13.pdf;
public copy https://glenwing.github.io/docs/VESA-DMT-1.13.pdf), the "Detailed Timing Parameters" of
each entry, on the page given. Every value is the one printed there, the ones that follow from the
others included (the blank and sync starts, the blank times, the frequencies), so that rom.image.dmt_timings
can check the typing: a value typed wrong breaks a sum.

DMT counts the borders apart from the porches. In 640x480 at 60 Hz each border is 8 pixels or lines
(the IBM VGA's overscan); the other three have none. vesaparm.py has no border field: its front
porch is the right (bottom) border and the front porch, its back porch the back porch and the left
(top) border, as the CRTC blanks the borders with the porches.
"""
from typing import NamedTuple


class Axis(NamedTuple):
    """One direction of a DMT entry, in pixels (horizontal) or lines (vertical): the total, the
    addressable part, the right (bottom) border, the front porch, the sync, the back porch, the left
    (top) border; the sync polarity; and the blank start, blank time and sync start as printed."""
    total: int
    addr: int
    border_end: int
    front: int
    sync: int
    back: int
    border_start: int
    pol: str
    blank_start: int
    blank_time: int
    sync_start: int


class Dmt(NamedTuple):
    """A DMT entry: its page in DMT 1.13, the pixel clock (MHz), the horizontal (kHz) and vertical
    (Hz) frequencies as printed, and the two axes."""
    page: int
    clock: float
    hfreq: float
    vfreq: float
    h: Axis
    v: Axis


# (X, Y, refresh in Hz): the entry. All four are non-interlaced, 8-pixel characters.
DMT = {
    (640, 480, 60): Dmt(21, 25.175, 31.469, 59.940,
                        Axis(800, 640, 8, 8, 96, 40, 8, '-', 648, 144, 656),
                        Axis(525, 480, 8, 2, 2, 25, 8, '-', 488, 29, 490)),
    (800, 600, 60): Dmt(26, 40.000, 37.879, 60.317,
                        Axis(1056, 800, 0, 40, 128, 88, 0, '+', 800, 256, 840),
                        Axis(628, 600, 0, 1, 4, 23, 0, '+', 600, 28, 601)),
    (1024, 768, 60): Dmt(33, 65.000, 48.363, 60.004,
                         Axis(1344, 1024, 0, 24, 136, 160, 0, '-', 1024, 320, 1048),
                         Axis(806, 768, 0, 3, 6, 29, 0, '-', 768, 38, 771)),
    (1280, 1024, 60): Dmt(53, 108.000, 63.981, 60.020,
                          Axis(1688, 1280, 0, 48, 112, 248, 0, '+', 1280, 408, 1328),
                          Axis(1066, 1024, 0, 1, 3, 38, 0, '+', 1024, 42, 1025)),
}
