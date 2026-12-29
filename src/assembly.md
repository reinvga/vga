# Assembly conventions and fast code

For the code in [rom](rom/) and [tools](tools/). Imported by [rom/CLAUDE.md](rom/CLAUDE.md) and
[tools/CLAUDE.md](tools/CLAUDE.md).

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
(P55C), Pentium Pro, Pentium II/III and Pentium 4. Readability still comes before speed (see
"ROM source" in [rom/CLAUDE.md](rom/CLAUDE.md)): the speed rules apply to hot paths only
(character output, scrolling, clears, pixel and block writes, the register writes of a mode set,
timed test loops). Elsewhere write the plainest code. Where a speed choice makes code less obvious, say why in its comment and cite the source:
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
  the tools; in the ROM, where the free space is shared by all future code, align only a loop
  measured to be hot.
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

## Performance tradeoffs
When tradeoffs have to be made:
- Prefer VGA and vbe over cga, mda, and EGA. 
- Prefer graphics modes over text modes.

