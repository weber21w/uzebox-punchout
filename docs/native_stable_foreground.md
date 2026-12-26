# Stable foreground colors in the 128 KiB images

Checkpoint v72 is progress toward the active full-game goal, not a release.
Production still selects the older frontend. No new cartridge is shipped.

The allocator audits every foreground vector ID across all fourteen images.
116 source records could turn opponent black into Mac's tired gray because
their encoded triplet used a palette channel changed by the tired patch.
They are now re-encoded with existing stable RGB codes at exactly the same
padding. This retains every source origin, mask, and acceptance domain.
Every old ID and its decoded 22 bytes remain available. Only foreground ID
references, packet placement and their format/count directories change.
ROM, audio, NR52 row metadata and RGB palette bytes remain unchanged.

All fourteen images remain 131072 bytes. Sandman has 458 bytes free and
Super Machoman has 1387. Packed records use at most three physical regions,
with 21 logical bytes duplicated at each boundary so each literal remains
directly readable. The existing five-segment direct reader handles these.

The previous paired-cache Init and foreground-stage setup incorrectly
required a single packed region. The new setup variants validate the existing
one-to-five-region format, its exact overlap, bank limits, disjoint physical
ranges, and separation from mutable buffers. The source cache, source IDs,
paired ownership ABI, foreground cache and critical assembly Get/Push remain
unchanged. These setup/coordinator variants still contain C.

Final tests use both GCC 7.3 and GCC 16.1 with the real AVR instructions and
kernel SPI model:

- Each compiler passes 28 match/owner Init cases, 1052 malformed directories,
  168 invalid arguments and 888 actual transfer interruptions. Destination
  state is atomic on failure; record state, work and SPI bytes stay unchanged.
- Each passes 3584 assembly/C Get differentials and 168 transfer faults with
  identical pixels, memory results and SPI traces.
- Paired source/video tests pass five actual hybrid ISR fields and partial
  private-write recovery under both front owners. The synthetic upper/crowd
  fixtures do not constitute a live whole-game field.
- Consecutive foreground staging passes 1792 captured original-ROM fields
  per compiler (14 profiles, two input streams, 64 fields), comparing all
  432 bytes to the independently resolved FG62 table with allocator ID
  remapping. It checks exact dirty-row writes, unchanged image/OAM bytes,
  IRQ scratch overwrite, epoch wrap, and 140 small-workspace fallbacks.
- The host joins the actual new FG64 resolver with the live row producer on
  32256 input/color rows from 112 captured displays; all resolve. Each AVR
  compiler then passes 1008 selected/swept row calls, ABI/write-set checks,
  two transfer faults and thirteen invalid-input cases.

The original targeted physical pixel test improves from 23 failures to ten:
all thirteen tired-palette discrepancies are gone. Its 1884 rows remain an
incomplete graphics check. The new expanded test executes the calibrated
fonts for all 32256 sampled input/color rows. It exposes 1696 failures:
1120 at the fixed left background edge in rows 80..84, and 576 currently
unclassified referee rows in the final fight. These failures are retained.
They are not discarded as irrelevant or treated as a complete matching frame.

The expanded failures change the next action: correct the older referee
font's physical placement and implement the missing background edge, then
repeat the full pixel comparison. The foreground itself is no longer allowed
to change color when Mac tires.

The component pipeline still exceeds the preparation budget. Whole-target
flash placement, all-critical-assembly conversion, main/nested-IRQ stack fit,
physical SPI admission, production Working/Present integration, field-469
handoff and normal/SLOW whole-bout pacing remain unproved. Runtime rollout
and a new padded single-file release must wait for those requirements.

Verification: `python3 tools/verify_native_v72.py` binds this evidence and
retains `all_component_tests_passed=false`, `goal_complete=false` and
`ship_eligible=false`. Packaging remains one padded `PUNCHOUT.UZE` using
packrom `dependency=` for the embedded payload, with no runtime SD sidecars.
