# To do

- `echo ^G` on the card shows "^G" and no glyph for 07h (milestone 2 run, 22 November 2026).
  Expected: DOS buffered input (INT 21h AH=0Ah) echoes a control key as caret and letter, and the
  BEL that ECHO writes reaches INT 10h AH=0Eh, which beeps and draws nothing (B0E-9). Capture it
  with VGALOG on the card to see what DOS asks of the BIOS. In `/M` mode VGALOG only counts AH=0Eh,
  so it cannot show AL = 07h; the capture needs the text calls logged with their registers.
