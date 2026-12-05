---
name: refactor-video-rom
description: Use when asked to refactor, clean up, reorganize or shrink the video ROM source (src/rom). Sets the aim (short, easy-to-change code), keeps the documentation, and gives the trade-off between free ROM space, speed and legibility, with rules for when repeated code becomes a shared routine and how many calls a path may take.
---

# Refactoring the video ROM

The rules in [AGENTS.md](../../../AGENTS.md), [src/rom/CLAUDE.md](../../../src/rom/CLAUDE.md) and
[src/assembly.md](../../../src/assembly.md) apply as always: citations, one topic per file, the
image layout, shared routines, the hot paths, the speed rules, and the emulator comparison with
the image before. This skill adds the owner's aims for a refactor and how to weigh them.

## Aim

1. **Easy to change.** A reader sees which part does what, how it follows the project's rules,
   and where to change it. Aim for short code: fewer lines that say the same thing, not dense lines.
2. **Reorganize when needed, not only tidy.** Every refactor reconsiders how the code is grouped
   into folders, files and routines, and regroups it where that better reaches the three aims of
   the trade-off below: more free space, the speed of the hot paths, and legibility.
   As modes and features grow, the old boundaries may no longer fit the topics. Moving a routine
   to the file of its topic, merging or splitting files, or splitting a function into steps, is
   part of the job.
3. **Keep every bit of documentation.** No comment, citation, reader note or source pointer is
   lost. Comments move with their code; a comment on two merged copies goes into the shared
   routine, with both callers' reasons if they differ. Rewrite a comment only when the code it
   describes changed.

## The trade-off: free space, speed, legibility

The owner wants free space back, balanced against speed and legibility. In order of weight:

- **Legibility everywhere but the hot paths.** A shared routine that names one task ("set the
  CRTC from a table", "wait for vertical retrace") reads better than the same eight lines twice.
  Reuse is the normal way to both save space and improve legibility.
- **Speed on the hot paths** (src/assembly.md lists them). They may stay more complicated than
  the rest of the code, as now. Space is saved there only where it costs no speed.
- **Space** is what we look for, actively: search for repeated and nearly repeated code, not
  only what turns up while reading.

### When repeated code becomes a shared routine

A near CALL is 3 bytes, the RET 1, and register setup for parameters adds more. On a 486 the
CALL/RET pair costs about 8 clocks (i486 PRM: CALL near 3, RET near 5), and a reader has to
jump away and back. Merging k copies of B bytes saves about (k - 1) x B - 3k - 1 bytes, less
the parameter setup; the ROM's code averages 2 to 2.5 bytes an instruction. So the size a copy
needs depends on how many copies there are:

- **Always allowed:** the register access helpers (`cr_get`, `cr_set`, `cr_mod`, `sr_set`,
  `gr_set`, `crtc_port`, `attr_get` and their kind), the ROM's basic tools; and extra entry
  points into one body (`cr_get` sets the port and jumps into `reg_get`).
- **Shared routines from repeated code:** with 2 copies, about 15 instructions (about 35 bytes)
  or more per copy; with 3 or more copies, about 8 instructions (about 18 bytes) or more.
- **Small helpers** below those sizes only when all three hold: the helper names one idea the
  reader would otherwise work out at each place (`caller_page`, `cursor_of_page`), it has 4 or
  more callers, and no caller calls it inside a hot loop. Otherwise short repeated code stays
  inline, or becomes a macro if the repetition itself hurts reading (a macro saves no space).
- **Existing small helpers** stay as they are unless the refactor touches their code anyway; no
  mass inlining.
- **Near-copies:** two pieces that differ in a constant, a port or a table pointer become one
  routine with the difference in a register. If merging needs a flag that switches between two
  different behaviours inside the routine, keep them apart: that reads worse.
- **One task per routine,** named after what it does, with the in/out/kept registers in its
  comment (src/assembly.md). If it cannot be named without "and", it is two routines or none.

### How many calls a path may take

- **Depth:** an INT 10h function calls shared helpers at most three levels deep (function ->
  helper -> helper -> helper). Two kinds of routine do not count as a level: the hardware layer,
  everything in `hw/` (the register access helpers, the graphics engine, the timer), and the
  mode lookup (`current_mode_row`, `mode_row`). Extra entry points into one body count as one
  level with it. A routine moves into `hw/` only when its topic is the hardware itself (an engine
  operation such as a BitBLT), never just to leave the count.
- **The exempt layer keeps its own limits,** because readers skip it: inside `hw/`, a routine
  calls at most two levels deep, and every `hw/` routine says in its comment what goes in, what
  comes out and which registers it keeps, so its name and comment are enough to use it.
- **Look up the mode once per call:** an INT 10h function that needs the mode row looks it up
  once and passes it on (DI) to its helpers, where that costs no more than a register, rather
  than letting each helper call `current_mode_row` again.
- **The real depth is measured, not counted:** the exemptions shorten the count, not the
  calls, and the ROM runs on the caller's stack. The emulator test `int10_stack` (src/emu)
  holds the deepest stack each INT 10h and VBE function uses under its limit; a refactor that
  moves code keeps it passing, and a new level that needs a higher limit is a decision for the
  owner. A reader should follow a function
  without a stack of jumps. A deeper chain is flattened at its cheapest level: first a helper
  with one caller, folded into it.
- **Hot paths:** a shared routine is called once per call or per block, never per character,
  pixel, line or register inside a loop. A helper that would be called per line is inlined into
  the loop, or the loop goes into the helper.
- **Mode set:** its port writes cost 16+ clocks each plus the bus cycle, so a call per register
  group (the CRTC, the sequencer, the S3 extensions) costs nothing that matters; a call per
  single register write in a loop does.
- **Cold code** (POST, the information functions, error paths, AH=1Bh/1Ch, VBE 4F00h/4F01h):
  calls are free; reuse as much as reads well.

### Choices to avoid

- Saving bytes with tricks that need a comment to be understood (reusing flags across a call,
  jumping into the middle of another routine, shared tails by fall-through between functions),
  outside the hot paths.
- A new routine with one short caller: it saves no space and adds a jump (a long step of a
  function, such as a POST step, may stand alone for structure).
- Splitting a hot loop over routines to save space.

## Doing it

- Record the free space build.py prints before starting; build after each step and keep a
  step only if it saves space or reads better (ideally both).
- Do the work by topic, one commit each, so each step can be compared in the emulator on its own
  (AGENTS.md, "Verifying a change").
- In the PR body: free space before and after, the coverage numbers of the coverage run, and the
  shared routines added or removed with their callers.
- Add what the refactor taught about the rules to src/rom/CLAUDE.md or this skill, in the same PR.
- A refactor needs a card run afterwards: the emulator models neither timing nor the display
  FIFO, and moved code changes the hot paths' alignment. As the last step, once the PR is open,
  open a GitHub issue for the card run (REST API), labelled with the chip codes of the ROM
  (`764`, `765`). It names the PR and the ROM version, asks for RUNTESTS on every 764 and 765
  test card (AGENTS.md, "Project context"), and says what to compare: VALIDATE and S3TESTS
  counts and lines against each card's previous run on the share (`<chip>_<counter>.zip`), all
  of which should be equal apart from the version and the sign-on. Link the issue in the PR
  body; it is closed when every card's run is explained.
