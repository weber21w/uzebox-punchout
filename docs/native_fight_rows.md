# Joined live fight-row preparation (v70)

The goal remains active and incomplete. This checkpoint joins the previously
separate live mapper, glyph, priority-key and predictor components. It exposes
missing composition coverage and measures the actual cost of that joined
path. It does not supply Working/Present, a selected production renderer, a
new cartridge or a full-speed claim.

## Live input path

`NativeMapperBackground.c` derives the high background latch from the fixed
original nametable trigger cells and the existing 211-byte live tile shadow.
The original fight uses nametable1, zero vertical scroll and 34 background
fetches per line. Every such window includes a fixed FD/FE trigger, so its
outgoing high latch can be found by walking backwards to its last trigger.
There is no inherited-latch, pose or frame-number approximation. The
sprite-zero intermediate line uses old coarse scroll and new fine scroll.

The fixed rule is checked against 13,363,872 non-shadow tile cells across all
7,806 distinct original-ROM PPU snapshots in the preserved 14,336-field
corpus. This proves the captured fight-input scope, not every possible
unseen game mode or an arbitrary nametable. The public helper contract is
limited to those original fight nametables.

Select `NativeMapperSprites.s` instead of `PunchOutNativeMapper.c` on AVR.
It performs the exact first-eight sprite transfers, including invisible
helpers, vertical flipping, both sprite heights, low-table fine-row triggers
and empty high-table FE fetches. It is a leaf with no saved registers, stack
locals or static SRAM. `NativeMapperSpritesReference.c` is test-only.

`NativeFightRows_Build` takes displayed OAM, committed sprite geometry/banks,
top/bottom viewports, normal/tired selection and this row's exact source-only
foreground ID/X. It computes the actual line latch, classifies Mac/referee,
builds the original priority-bearing foreground key, resolves NR52 and
converts the predictor into the paired builder's semantic row ABI. Neither
expected pixels nor capture/frame/pose selectors enter this API.

It uses 348 bytes of caller work: glyph scratch0..33, priority key34..340 and
row key341..347. The existing 16-byte metadata cache must be separate; tests
place it at400..415 in the same448-byte preparation workspace. No new static
SRAM or SPI allocation is introduced by the producer. The hash workspace
cannot be live at the same time. Semantic rows must still be staged/consumed
before cache Begin; the inactive-command-buffer integration remains undone.
The displayed OAM, tile shadow, reader/image and work must stay stable under
exclusive SPI admission. Failed, unknown or interrupted rows do not commit
the output. SPI admission checks cannot prevent a concurrent ISR bus theft.

The joined coordinator, glyph selection and predictor reader still contain
C. Converting all performance-critical work remains part of the full goal.

## Verification and real coverage gap

Both AVR compilers pass16,376 assembly/C/pattern-address mapper comparisons:
185 distinct real OAM inputs,1,024 deterministic synthetic OAM cases, all240
Y positions with first-eight invisible helpers under both heights, all four
incoming latch states and eight invalid inputs. ABI, OAM guards and physical
stack are checked. Total ASM clocks12,789,316 versus C19,209,752 (GCC7.3) /
19,313,392 (GCC16.1); worst ASM1,086 versus C1,562/1,572. SPI is not included
in these leaf-helper measurements.

The host coverage audit selects112 displayed inputs across all14 profiles,
using the actual FC67/DP66 131,072-byte images with minimum485 bytes free.
For both color settings it compares30,620 successful semantic rows against
independently reconstructed PPU glyph keys, full foreground keys, original
FG62 source tables and predictor operands.32,256 line/outgoing-latch checks
match full original pattern-fetch traces.

Another1,636 rows are correctly rejected by both the joined producer and the
independent metadata lookup. Every rejected key matches. They span32 solo
Mac classes and all have behind-background foreground sprites. In1,482
cases dropping the foreground would select a scroll-following SPI SOURCE
REPLACEMENT, which can erase opponent pixels;154 still have no plan. Dropping
the foreground or relaxing a guard is not a valid fix. Coverage-audit mode
passes the exact accepted-byte/atomic-rejection checks while explicitly
reporting `all_sampled_rows_resolved=false`. A strict full-coverage invocation
without `--audit-coverage` exits unsuccessfully with this data.

Both AVR instruction/SPI tests repeat720 sampled input/color cases, then
independently attempt all144 rows of the first sampled Sandman pressure field
under each color setting. These complete input sweeps are ATTEMPTS, not
complete rendered fields:20 rows in each remain unresolved. They use the real
production sparse table reader, allocated metadata and kernel SPI, plus the
new assembly sprite mapper. Every accepted byte and rejected result matches
the host oracle. Actual SPI images and OAM remain unchanged; work/output/ABI
guards pass. Two transfer faults (epoch/close) and13 invalid inputs reject
without committing output.

The uncached joined path is far over the124,440-clock optimistic allowance.
The AVR reports preserve each call's clocks and actual payload-read count,
plus separate normal/tired144-row attempt totals and16-clock-per-byte SPI
hardware lower bounds. Those counts exclude foreground-table preparation,
source/command preparation, the game core and the rest of the frontend. They
do not prove whole-field pacing. Repeated glyph/vector/foreground resolution
must be shared across rows; assembly substitution alone is not demonstrated
to close this gap.

The independent144-row attempts cost2,260,863/2,260,903 clocks on GCC7.3
(normal/tired), and2,354,434/2,354,494 on GCC16.1. Each reads14,576 SPI payload
bytes. Even the payload's233,216-clock hardware lower bound alone exceeds
the allowance, before SPI command/address bytes or CPU work. These are
uncached correctness-first attempts with20 rejected rows, not valid published
fight fields. They give a concrete reason to retain classifications/vectors
across fine rows before converting the remaining coordinator to assembly.

Observed component stack maxima230/208 bytes and component-test text12,472 /
13,698 bytes exclude drawing fonts/full frontend and are not final target
flash or nested main/IRQ SRAM limits. Font PCs remain calibration operands.

## Exact drawing data for closing the gap

`audit_native_fight_row_gaps.py` retains the rejected cases and derives
1,576 exact fine-row drawing templates for all197 palette-three Mac glyph
classes directly from the original CHR. Every isolated template fits a
77-clock slot (maximum unpadded66); all eight fines of rejected classes use
at most24 opaque stores. After existing calibrated original/extension shapes
are counted,292 distinct new shapes remain across all197 classes,112 for all
fines of the32 rejected classes.

The source-bound `pure-Mac-templates.json` contains geometry and variable
Mac color operands, not frame recipes. It is input for compiling and checking
a generic solo-Mac overlay path over the exact foreground source. That font
has NOT been assembled, allocated or integrated, nor has full foreground
priority composition been proved for it. Its shared font and lookup sizes
must be measured against the current target, then original composed pixels
and unseen ROM input coverage must be checked. These facts do not authorize
using an unsafe empty-foreground default.

Aggregate: `python3 tools/verify_native_v70.py`. Reproduce the joined host
audit with `python3 tools/test_native_fight_rows.py --audit-coverage --output
build/native-fight-rows-host-v70`; AVR and mapper tests have corresponding
`test_native_fight_rows_avr.py` and `test_native_mapper_asm.py` entry points.
No release changed. The full requirements remain original executed-ROM Mac
mechanics, complete native graphics, field469 handoff, normal/SLOW whole-bout
pacing, a current fitting target with all critical code in assembly, no
EEPROM, and ONE padded dependency-embedded PUNCHOUT.UZE without runtime
sidecars.
