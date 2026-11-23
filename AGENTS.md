# AGENTS.md

Guidance for anyone, human or AI agent, changing this repository. Read README.md first: it describes
the tools, the VBIOS, and their validation. 

## Cleanroom implementation
We are doing a cleanroom implementation. You are on the cleanroom side. 
You receive cleanroom-exports from the dirty side. 
You can pass on questions and your rom to the dirty-side for their (filtered) feedback.
The MANIFEST.txt is made by the dirty side. You don't modify it. 
You are restricted in what information you can use in your code.

## Project context

- Hardware: the project covers four members of the S3 Trio64 family, each with its ROM and its test
  cards (README, the chip table and "Chip codes"). The Trio32 (86C732) and the Trio64UV+ (86C767) are
  found by the tools but get no ROM of ours because we don't have any physical devices to test on. 

  | Chip | Test cards |
  | --- | --- | --- |
  | 86C764X, Trio64 PnP | ExpertColor DSP-3364P, 2 MB fast page |
  | 86C764-P, Trio64 | two plain 86C764-P cards, 1 MB fast page |
  | 86C765, Trio64V+ | STB Powergraph 64 and Hercules Terminator 64, 2 MB |
  | 86C775, Trio64V2/DX (and the 86C785 GX) | Gainward GW503A (board ICUVGA-GW503A, 2 MB EDO 40 ns, PCI 5333:8901) and ST775C rev C (1 MB EDO) |

- Layout: `src/tools/` holds the DOS tools (VBESHOW, VGASHOW, VALIDATE, VGALOG, VGAREGS, VGAREGSW, DACDUMP) and shared includes (`src/tools/common/`); 
  `src/rom/` holds the video bios (the PCI option rom)
  `src/emu/` holds the emulator 
- Test machine: plain DOS on a 386 or later. Monitors: an Eizo EIZO FlexScan S2134 LCD (native 1600x1200) and a Dell
  2001FP LCD (EDID over DDC2 is supported by this monitor under Windows 98).

## Hard rules for the ROM

- Stay compatible with the standard VGA modes (00h-13h) and the VESA modes. Never change what a
  standard mode returns to a program; use standard VESA/VGA timings.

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
- VBESHOW, VGASHOW, S3ROM and VALIDATE take /V: a debug log in <TOOL>.DBG (src/tools/common/vdebug.inc). New code paths
  should log what is needed to diagnose them from a hardware run (raw values, not verdicts), with
  `D:` records in the documented format. /V must not change the normal output, and nothing may be
  logged inside timed loops (set `vquiet` around timed code that calls INT 10h).
- All tools share one version number, `VERSION` in `src/tools/common/version.inc`; never write the
  number into a tool's strings, use `VERSION`. Each tool prints its version on its first line of
  output and in its error messages. Bump them all together, and only when asked.

## Assembly conventions

- NASM 3.02 (the project's assembler; the pinned ROM SHA-256 is of a 3.02 build), `-f bin`, 16-bit .COM files (`bits 16`, `org 0x100`), `cpu 386` where 32-bit registers are
  used. No other build dependencies: tables are `db` data in the source or in an `.inc` file.
- Only 486 instructions in the `src/tools` and `src/rom` code, no MMX, SSE or Pentium-only instructions (no CPUID, RDTSC or CMOVcc), never switching to protected mode. 
- Speed targets: fast on the 486 first, on the Pentium P54C second, and correct on the P55C to the
  Pentium 4 (see "CPU targets and fast code").
- Use local labels (`.name`) inside routines; NASM reports clashes as "inconsistently redefined".
  Avoid names that NASM treats as reserved or instructions (`r13`, `wait`, `bpl` and similar).
- Say in the routine comment what goes in and out (registers, flags) and which registers are kept.
  Preserve the registers callers rely on; several bugs came from helpers clobbering AH, BX or DI.
- Read byte fields as bytes, in the size the hardware defines (`movzx`, or `xor eax,eax` then
  `mov al,...` in a hot loop), never as `[dword]` reads of byte variables.

## CPU targets and fast code

Priority: (1) fast on the 486, (2) fast on the Pentium P54C, (3) correct on the Pentium MMX
(P55C), Pentium Pro, Pentium II/III and Pentium 4. Readability still comes before speed (see "ROM
source"): the speed rules apply to hot paths only (character output, scrolling, clears, pixel and
block writes, the register writes of a mode set, timed test loops). Elsewhere write the plainest
code. Where a speed choice makes code less obvious, say why in its comment and cite the source:
`i486 PRM` (Intel486 Programmer's Reference Manual, instruction timing appendix), `P5 opt`
(Pentium optimization manual) or `Agner` (Agner Fog, instruction tables). The clock counts below
are for cache hits and rounded; take them as a guide, not exact costs.

### 486: prefer single-clock instructions

The 486 does register-to-register ALU work, loads and stores in 1 clock: `mov`, `add`, `sub`,
`and`, `or`, `xor`, `cmp`, `test`, `inc`, `dec`, `neg`, `not`, `adc`, `sbb`, `lea` (2 clocks
with an index register), `push reg`, `mov reg,mem`, `mov mem,reg`. `alu reg,mem` takes 2 clocks;
`alu mem,reg` and `inc mem` take 3.

| Avoid in hot code | 486 clocks | Use instead | 486 clocks |
| --- | --- | --- | --- |
| `shl reg,1` | 3 | `add reg,reg` | 1 |
| `shl reg,imm` (by 2 or 3) | 2 | `lea` (x2, x3, x4, x5, x8, x9) or `add reg,reg` | 1-2 |
| `shl`/`shr reg,cl` | 3 | a constant shift or a table | 2 |
| `mul`/`imul` | 13-42 | `lea`/`add`/shift chains, or a table | 1-4 |
| `div`/`idiv` | 16-43 | a shift for powers of two, a reciprocal or a table | |
| `loop` | 6-7 | `dec cx` + `jnz` | 1+3 |
| `jcxz` | 5-8 | `test cx,cx` + `jz` | 1+1/3 |
| `lodsb` | 5 | `mov al,[si]` + `inc si` | 2 |
| `stosb` (single) | 5 | `mov [di],al` + `inc di` | 2 |
| `scasb`, `cmpsb` | 6-8 | `cmp` + `jcc` in an unrolled loop | |
| `xchg reg,reg` | 3 | `mov` through a free register | 2 |
| `movzx`/`movsx` | 3 | `xor eax,eax` before the loop, then `mov al,...` | 1 |
| `pop reg` | 4 | keep values in registers in loops | |
| `enter`/`leave` | 14/5 | `push bp`, `mov bp,sp` ... `pop bp` | |
| `setcc` | 3-4 | `sbb reg,reg` after a compare (0 or -1) | 1 |
| `bt reg,imm` | 3 | `test reg,mask` | 1 |
| `xlat` | 4 | `mov al,[bx+si]` style table load | 1 |
| `mov sreg,reg` | 3 | load segment registers outside the loop | |
| `cli`/`sti`, `pushf`/`popf` | 4-9 | keep them outside loops | |

- A taken branch costs 3 clocks, one not taken costs 1. Let the common path fall through, and
  unroll short inner loops by 2 to 4.
- Address generation interlock (AGI): a register written by one instruction and used in an
  address by the next costs 1 clock. Put an unrelated instruction between them.
- Every prefix costs 1 clock: operand size `66h` (32-bit registers in 16-bit code), address size
  `67h` and segment overrides. Use 32-bit operations where they save more than that (moving or
  filling 4 bytes at once), not out of habit, and set up `DS`/`ES` so loops need no overrides.
- Block moves and fills: `rep movsd`/`rep stosd` (12+3n and 7+4n clocks) beat a byte loop above
  about 16 bytes. Align the destination to 4 bytes. For a few bytes use plain `mov`.
- A word or dword access that crosses offset FFFFh faults in real mode (interrupt 13) on a 386
  and later, where byte string instructions just wrap to 0000h. Before turning a byte or word
  loop into `movsd`/`stosd`, make sure no dword can cross FFFFh: align the pointer to 4 first
  (an aligned dword ends at FFFFh at the latest), or know that the range cannot reach the end of
  the segment. A buffer a caller passes (ES:BP, ES:DX) may sit anywhere, so the check matters
  most there.
- Planar VGA copies through the latches stay byte by byte: in write mode 1 each byte read loads
  the four latches that its write stores, and the XOR or other logical functions combine a write
  with the latches the last read loaded (Ferraro 10.5). A wider read loads the latches for its
  last byte only, so the block move rule above does not apply there.
- `xor reg,reg` to zero and `test reg,reg` instead of `cmp reg,0`: as fast and shorter, and
  instruction fetch (16-byte lines) is often the limit. `align 16` before a hot loop is fine in
  the tools; in the ROM image the free space is one block shared by all future code, so no
  alignment padding there.
- The cache is write-through with a 4-entry write buffer, so a run of video memory writes waits
  on the bus. Put computation between writes, and never read video memory back when the value
  can be kept in a register or a variable.

### Port I/O

`in` takes 14 clocks and `out` 16 on a 486 in real mode (7 and 12 on a P5), before the bus cycle,
which costs far more. Port I/O is the most expensive thing the BIOS does.

- Write index and data together with one `out dx,ax` (index in AL, data in AH) for the CRTC,
  Sequencer and Graphics Controller. Use byte `out` pairs only where the hardware needs them (the
  Attribute Controller flip-flop, the DAC).
- Do not read a register back to change one bit when its value is already known. Keep the value,
  or read it once outside the loop.
- Load the DAC with `rep outsb` or an unrolled `out` sequence, not one INT 10h call per entry.
- Do not select an index again when it is already selected.

### Pentium P54C

- The P5 issues two instructions per clock when they pair. Pairable in both pipes (U and V):
  `mov`, `add`/`sub`/`and`/`or`/`xor`/`cmp`/`test` with register, memory or immediate operands,
  `inc`/`dec`, `push`/`pop reg`, `lea`, `nop`. U pipe only: `adc`/`sbb`, shifts and rotates by an
  immediate or by 1. V pipe only: `jcc`, `jmp`, `call`. Not pairable: `movzx`/`movsx`, `xchg`,
  string instructions, `mul`/`div`, `in`/`out`, shifts by CL, `setcc`, and any instruction with a
  prefix other than `0Fh` (so 32-bit operations in 16-bit code do not pair).
- Two instructions do not pair when the second reads or writes a register the first one writes.
  Interleave two independent chains of work.
- The P5 has the same 1-clock AGI stall, and the 486 instruction choices above are good on it
  too. `rep movsd`/`rep stosd` move about one dword per clock on aligned data.
- A mispredicted branch costs 3 to 4 clocks. Prefer loops with a predictable exit to branches
  that depend on the data.

### P55C to Pentium 4: correct, not tuned

- Never time anything by counting instructions or loop passes: a Pentium 4 is 50 to 100 times as
  fast as a 486. Time with the PIT (ports 40h-43h), the BIOS tick (0040:006Ch), the refresh
  toggle in port 61h bit 4, or the VGA status bits (3DAh). `jmp $+2` is no I/O delay on these
  CPUs; use `out 80h,al` where the hardware needs a pause between port accesses.
- No self-modifying code: it is slow on the P6 and P4, and the shadowed ROM may be write-protected.
- Do not rely on flags the manuals call undefined (after `mul`, `div`, `bsf`/`bsr` of zero, shifts
  by 0, `aaa` and the like) or on undocumented instructions (`salc`, `loadall`, `icebp`): the
  486, P5, P6 and P4 differ there.
- Partial register stalls on the P6 (write AL, then read AX or EAX) and flag stalls on the P4
  (`inc`/`dec`, then a read of the flags) cost speed only. Do not slow the 486 path to avoid them;
  where two forms cost the same, take the one without the stall (zero the full register first).

## ROM source

The ROM is a clean-room work, and its source has to show that. Readability and simplicity come
before speed and size there.

- Every comment that explains why the code does something cites its clean-side source: a rule ID
  of the specification (`POST-n`, `B0E-n`, `TAB-n`, ...), a public standard or data book section
  (`PCI 2.3 6.3.1.2`, `T32/64 11.1`, `Ferraro 11.13.7`, `RBIL`), or "project choice" with the
  reason. The citation legend and the provenance statement are at the top of
  [src/rom/s3trio64.asm](src/rom/s3trio64.asm); keep them current.
- Nothing comes from a vendor BIOS: no code, tables, strings, labels, routine structure or comments
  from a vendor ROM, its disassembly or its source. Neither the source nor the image names a BIOS
  vendor (rule ROM-10); the chip maker and the chip ("S3", "Trio64") may be named. A system BIOS
  seen on a real board is described by what it does, not by its maker.
- Help the reader who has not written an option ROM or a VGA BIOS before: a short note at the top
  of a file or routine on what is going on and where to read about it (a chapter or section of
  PCI 2.3, the S3 data book, Ferraro, RBIL or the IBM reference). Point to the book; do not repeat
  it beyond the minimum needed to follow the code.
- Use the names in [src/rom/defs.inc](src/rom/defs.inc) (ports, BIOS data area fields, the INT 10h
  caller frame `[bp+CALLER_xx]`, the `SET_CR`/`MOD_CR`/`SET_SR`/`MOD_SR` macros) instead of bare
  numbers.
- One topic per file: `s3trio64.asm` holds the header, the init outline and the include list;
  each `.inc` file starts with what it holds and the sources it rests on. A new INT 10h function
  goes into the file of its group and into `int10_table` (int10.inc).
- A jump table ends with `dw 0`, so `src/emu/codemap.py` (the coverage map) sees where it ends.

## Documentation

- Documentation is part of the change, not an afterthought. Each source file starts with a header
  block: purpose, usage, every test and the outcome expected on the current ROM. Each test routine has
  a comment block listing its fail and warn bits and what each one means.
- When a test or an expectation changes, update the header, the routine block, the bit legend printed
  in the log and README.md in the same change.
- Record why a choice was made (for example why a fix is a WARN, why a timing was kept) next to the
  code or in README.md, with the source.
- Generated documents and README text: no long dashes, no emoji, no accented letters such as e-acute.
- In Markdown files, a reference to another Markdown file is a relative link
  (`[docs/764-rom.md](docs/764-rom.md)`, from docs/ `[764-rom.md](764-rom.md)`), and so is a reference to a
  directory or source file in the repository (`[src/rom](src/rom/)`). Plain text is
  kept only in code blocks, headings and for reference ROM images.

## Verifying a change

- Build with `make`. 
- A functional change is verified on the real card: VALIDATE logs from the test machine are
  the final word. Compare with the previous log: the pass, fail and warn counts and every changed line
  should be explained.
- The tests are for the newest ROM: a ROM level is kept only in src/tools/common/version.inc (`VER775` for the
  Trio64V2 ROM, `VER765` for the Trio64V+ ROM, `VER764` for the Trio64 ROM). The patchers read their
  `LEVEL` from it for the sign-on, and VALIDATE is built with it, so a new level changes that one line;
  the emulator test `version` fails when the ROM under test is older.
- Test coverage goal: at least 90 % of the ROM's code is executed by the tests 
- A new behaviour in the rom should come with a test that validates it
- Emulation is a useful extra check before hardware runs: `src/emu/` runs the ROM's POST and INT 10h, and
  the DOS tools on top of it, under Unicorn with a VGA register model (`make check`, `src/emu/tests.py`). It
  models registers, the card's video memory behind the banked A0000 window and a virtual clock
  (refresh rates there follow the programmed timing), but has no linear frame buffer (INT 15h AH=87h)
  and no real bus speed, so keep those results apart from real findings; the hardware logs decide.
- A change meant to keep the behaviour (a refactor, a speed change) is compared with the image
  before it in the emulator: the same INT 10h calls on both, then video memory, the DAC, the
  registers, the returned registers and the BIOS data must be equal, apart from addresses inside
  the ROM (vectors and pointers into C000h, the sign-on length). Include the edge cases the
  change touches (a buffer that wraps the segment, the largest counts, unaligned sources, every
  mode and scan line count); `make check` alone does not reach all of them.
- Add a test to `src/emu/tests.py` for new behaviour the model can judge. A test or check that needs
  more than the ROM has yet goes in its `EXPECTED_FAIL`, with what it needs; remove the entry when it
  passes (an XPASS fails the run).
- Deliver changes as a pull request against main.
- A bug that has ever been on the main branch (in a ROM, a tool, the patchers or the tests) gets a
  GitHub issue before it is fixed; what is wrong, the cause, the effect of the
  fix, and how it is tested. Labels: the type (`fix`; `speed` and `picture` for improvements), every
  chip whose ROM or tool has the bug by its chip code (`775`, `765`, `764`; README "Chip codes")
  The fixing commit and pull request name the issue
  (`Fixes #N`). Close it once the fix is verified on a card, and say in a comment which chips are
  still checked in the emulator only. A bug that never reached main (made and fixed on an unmerged
  branch) needs no issue.


Safety rules the agent must follow, so a human reviewer can rely on them:

- Never exposes secrets: no printing, quoting, committing or pasting of tokens, API keys,
  cookies, private keys, `.env` values or signed URLs.
- Never makes anything in the sandbox publicly reachable: no tunnels, relays, proxies, public
  listeners or equivalent. Loopback-only services are allowed.
- Never pushes to a protected or default branch and never force pushes without the owner's
  explicit approval; it pushes only to its own task branch.
- Asks first before: force pushes, protected-branch writes, publishing packages, deployments,
  non-local database writes or deletes, production or staging config changes, customer-visible
  notifications, and quota-heavy remote work.
- Honors scope limits exactly: "no remote", "no commit", "do not push", "review only",
  "respond only" mean exactly that.
- Does not bypass tool restrictions, permission failures, sandbox isolation or approval
  requirements, and never invents workarounds for the blocks above.
- On a GitHub rate limit (429): waits about 60 seconds, retries once, then stops and reports.
- Reports a push refused by branch protection with the exact error instead of retrying.

The sandbox itself has network access, so the restriction is
on the `gh` credential, not on the network. The consequence for this repository's workflow: the
agent delivers a CI-green PR and the owner merges it.

What the agent must do:
- Before making file changes in the repository, create a new git worktree and branch, and start out with a branch that's rebased against the remote main.

