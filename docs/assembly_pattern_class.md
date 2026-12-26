# Opponent frame classification in assembly

`ClassFromFrameCode` in `src/PunchOutPatternVM.c` maps the interpreter's frame
code to its existing attack, tell, recover, open or unknown class. The AVR
implementation now uses seven rows of packed nibbles and an assembly lookup.
The host build retains the original C branches.

Five rows represent body banks 1 through 5. Two more preserve the generic
matchup behavior, including the Joe fallback for bank zero and unrecognized
banks. Codes outside $95..$9F return unknown except for the Joe fallback,
which retains its original open-class default.

The lookup uses 42 flash bytes; its linked function uses 62 bytes instead of
190. The combined saving is **86 flash bytes**, with no added static SRAM or
temporary stack storage. Total flash is 60,490 bytes, leaving 950 free.
Static SRAM is 3,778 bytes, leaving 318 before stack.

This is a space optimization. The lookup takes 16–34 cycles depending on the
path. Valid codes in banks 1–5 take 31 cycles, whereas the preceding C routine
varies by bank and code; bank 5 previously took 13–17 cycles. Some C paths are
faster. No whole-frame speedup is claimed, and no animation delays, RNG calls,
input handling or class values change.

The tiny lookup stays in flash for explicit LPM access. Its text section keeps
it outside the build's SPI table relocation pass and after the drawing code.
This placement preserves all 1,133 Mac-row addresses and the existing resident
animation descriptors. Placing it before the drawing code changed compression
enough to overflow Sandman's intro layout by 42 bytes; that placement was
rejected. The final relocated fight tables and bundled resources remain
byte-identical to the preceding build.

`tools/test_pattern_class_assembly.py` executes the actual linked instructions
and compares their results with independent rules. It tests all 65,536
bank/code pairs with zero and nonzero matchups, then every matchup value on
valid codes and range boundaries for representative banks. All 161,792 cases
check values, ABI preservation, r1 and absence of data-memory accesses. An
optional preceding ELF runs the old C classifier for every same case.

```
python tools/test_pattern_class_assembly.py [prior-Playable.elf]
python tools/test_pattern_class_assembly.py --elf path/to/Playable.elf
```

The linked classifier test is part of future playable builds. Refresh the
relocated core sources with `tools/build_playable_tables.py` before a code-only
build when changing core C sources; the normal full build already does this.
Release verification is recorded in
`default/playable/pattern-class-assembly-release-validation.json`.

The final cartridge passes short input/animation sequences across all 14
match selections without errors or fight-time SD reads. All checked scanlines
remain 1,820 cycles, and the sampled stack gap is 163 bytes. Pixel-exact HUD
and completion-point fade checks are also included in the release evidence.
These checks do not establish full-fight TAS parity or hardware validation.
