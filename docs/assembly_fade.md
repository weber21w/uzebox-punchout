# Palette-fade assembly

This records the initial assembly conversion. A later pointer-step refinement
removes two cycles for each unchanged byte at the same code size; see
[the table-word and fade update](assembly_table_word.md) for the current build.

`fade_span` in `src/playable_scenes.inc` now uses inline AVR assembly for the
palette lookup loop. It retains the original inverse RGB332 lookup, NES color
row subtraction, black fallback, thresholds and scene waits. The host build
retains the C implementation.

The assembly reuses a destination pointer and computes the two lookup
addresses directly. Its 16-bit count uses an upper-register pair and two
subtract instructions, avoiding a saved Y pair. The count is checked before
the first load, so an empty span does not read or write memory. The block
declares its pointer, count, temporary, Z pointer and memory clobbers.

The routine saves 14 flash bytes and adds no SRAM. Cycle cost depends on how
many colors change. For 768 white palette bytes, an active fade takes 20,746
clocks versus 24,585 for the preceding C routine. The early pass that leaves
those bytes unchanged takes 13,066 versus 12,297 clocks. This is a space
optimization with a small per-path timing tradeoff, not a universal speedup.
The scene's eight-field stage schedule remains unchanged.

`tools/test_fade_assembly.py` runs the complete linked function. Its independent
reference checks all 256 RGB bytes against all 256 thresholds using both the
native lookup and a synthetic lookup, plus empty and bulk spans of 1, 4, 108,
127, 255, 256, 257 and 768 bytes. All 131,216 cases check exact colors, lookup
preservation, read/write guards and the ABI. An optional prior ELF supplies
cycle comparisons. `--elf` selects a separate linked trial without replacing
the playable cartridge.

```
python tools/test_fade_assembly.py [prior-Playable.elf]
python tools/test_postbout_transitions.py
python tools/test_fade_cadence_emulator.py
python tools/test_postbout_transitions_emulator.py
```

The linked fade test is part of future playable builds. The transition test records polled palette changes as diagnostics. Exact
cadence is checked separately by `test_fade_cadence_emulator.py`: it pauses
at the AVR PC immediately after the final palette call at each level and
checks the game's VSYNC counter. Frame-boundary polls can observe a color
change late and are not exact commit measurements. Both live tests use the
private emulator API on port 19001.
Final artifact hashes and verification are recorded in
`default/playable/fade-assembly-release-validation.json`.

The published cartridge uses 60,580 flash bytes, leaving 860 free. Static SRAM
remains 3,778 bytes, with 318 bytes before stack. Both the preceding C build
and the assembly build pass exact completion-point measurements: each fade
level advances eight VSYNCs and eight transition-clock ticks. Coarse frame
polls sometimes observe a completed color one field late in either build;
those observations are retained as diagnostics, not timing assertions.

The complete transition fixture also passes original color order, music
continuity, silent profile, result handoff and scrolling without SD reads.
Checked scanlines remain 1,820 clocks without overruns. Native-reference fade
steps and round-card pixels match; packaged SD resources are byte-for-byte
unchanged. The fixtures do not establish full-fight TAS parity, and hardware
has not been tested.
