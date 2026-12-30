# src/tools: rules for the DOS test tools

Project-wide rules are in [../../AGENTS.md](../../AGENTS.md). The assembly and speed rules:

@../assembly.md

## Test tools

- Test the VBIOS, not the hardware. Use the datasheet to judge what the BIOS programmed (clock limits,
  colour modes, memory mapping rules), not to characterise the chip.
- Every test prints one result line: PASS, FAIL with a bit mask, WARN with a bit mask, or INFO. A test
  or step left out because of the chip, its ROM, the memory size or an option prints a SKIP line
  instead ("<category> <name> ...  SKIP: <reason>"), which is not a result and not counted by
  category; the summary line counts the SKIP lines. Never leave something out silently.
  Known stock behaviour that is acceptable is a WARN, never a FAIL. A FAIL must mean the BIOS is wrong.
- Expected values come from an independent reference: IBM tables (VGATEST2), the VBE 2.0
  specification, VESA DMT, the datasheet, or a formula (EGA/CGA palettes, grey summing, 4F06
  maximum). Do not take expected values from the ROM under test unless the source is cross-checked,
  as the VGA parameter table is against VGATEST.
- A program that writes a file flushes it before it exits, on every exit path (normal end, error,
  Esc, a failed option): write what is still buffered, commit it (INT 21h AH=68h) and close the handle
  (AH=3Eh) before INT 21h AH=4Ch, or in a Win32 program (VGAREGSW) call FlushFileBuffers and
  CloseHandle. A log, debug file (/V) or snapshot that is cut short is worse than none, and the
  emulator tests read the files a tool leaves.
- Exit code 0 when nothing failed, 1 otherwise.
- VBESHOW, VGASHOW, EGASHOW, CGASHOW, VALIDATE and S3TESTS take /V: a debug log in <TOOL>.DBG (src/tools/common/vdebug.inc). New code paths
  should log what is needed to diagnose them from a hardware run (raw values, not verdicts), with
  `D:` records in the documented format. /V must not change the normal output, and nothing may be
  logged inside timed loops (set `vquiet` around timed code that calls INT 10h).
- All tools share one version number, `VERSION` in `src/tools/common/version.inc`; never write the
  number into a tool's strings, use `VERSION`. Each tool prints its version on its first line of
  output and in its error messages. Bump them all together, and only when asked.
- A tool that itself writes a clock (MISC, SR10-SR15), the display FIFO (CR54, CR60) or the engine's
  mode (CR40 bit 0, 4AE8h) calls `scr_off` ([common/scroff.inc](common/scroff.inc)) first: the screen
  off and 3 lines (MODE-138, V2-REG-6; for a clock a project choice, issue #585), then `scr_on`.
  Issue #590.
