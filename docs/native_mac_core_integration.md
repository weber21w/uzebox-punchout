# Packed Mac mechanics in the actual gameplay core (v86)

The assembly input and sequence implementations now execute inside the actual
`PO_Frame` gameplay loop. `NativePackedMacSequenceABI.s` exports the original
`PO_MacSequence_Frame` name without a trampoline. Together with the existing
`NativeMacPackedInputABI.s`, it replaces the corresponding packed C objects.
The original core, MacMotion wrappers, queue clearing, pose calls, compatibility
mirrors, opponent/contact/reward scheduling, clock and crowd code remain intact.
The standalone v84/v85 MacFrame adapter is not substituted for those wrappers.

This is logic integration with `PO_NATIVE_VIDEO=0`, not a new cartridge release.
The native frontend, actual raster output, field-469 boundary and whole-bout
pacing are not proven by these tests.

## Builds and execution

`tools/build_native_mac_core_avr.py` builds separate packed C-reference and
assembly-candidate ELFs with production-relevant optimization and signed-char
flags. The established packed layout retains 816 physical bytes. The generated
core struct is 1172 bytes, including compatibility fields and pointers. Existing
C tables remain in flash; sparse script reads use the real allocated SPI images
and kernel SPI code. No new SPI allocation, asset data, EEPROM or runtime SD
file is introduced.

`tools/test_native_mac_core_avr.py` executes both ELFs instruction by instruction,
including SPI, without function-call hooks. It calls `PO_SetInput` and `PO_Frame`
through a small test entry. The established one-time replay initializer uses a
cached ROM handoff state and controlled scenario values; it is not a literal
full-RAM transplant. No later state repair, invincibility, or externally scripted
contact/renderer acknowledgements are injected. The core's existing atlas-mode
internal queue acknowledgements remain enabled.

Each update compares all 816 C/assembly RAM bytes and 21 scalar compatibility
fields. Original-ROM comparisons cover 38 field groups, five prior-queue display
fields, and seven gameplay projections. They preserve the established
opponent-request bit and effective-heart normalizations. Struct tails containing
different static flash pointers are not compared wholesale. The ROM reference
executes its NMI with the established sprite-zero busy-wait omission; this is
functional verification, not cycle-accurate NES/Uzebox raster timing.

## Final results

Both GCC 7.3 and GCC 16.1 passed the following independent input suites:

| Suite | Cases | Updates per case | Matching updates per compiler |
| --- | ---: | ---: | ---: |
| Recovery, Joe/Kaiser, fresh/exhausted/one-heart | 6 | 512 | 3072 |
| All 14 opponents, defense | 14 | 160 | 2240 |
| All 14 opponents, staggered directions | 14 | 256 | 3584 |
| Total | 34 | | 8896 |

The direction suite varies component arrival by -4 through +4 updates, diagonal
hold length, release/repress and direction reversal. Across each compiler's
suite, the four diagonal masks 5/6/9/10 occur 345/373/376/441 times. These are ROM
behavior comparisons, not an invented grace period or a claim that every
diagonal requests a separate move in every Mac state.

For the actual in-bout one-heart exhaustion cases:

| Opponent | Exhausted update | Recovery update | Normal neutral display-field update |
| --- | ---: | ---: | ---: |
| Glass Joe | 13 | 90 | 98 |
| Von Kaiser | 13 | 278 | 298 |

The recovery input stream opens with a punch, then alternates held left/right
with releases and ends with 64 neutral samples. Recovery contact is 4, with
pending hearts 15, in both one-heart cases. The separate controlled exhausted
fixtures recover at 151/168 and reach normal neutral at 195/262. These controlled
start fixtures do not establish every possible real exhaustion profile.

| Measurement | GCC 7.3 C | GCC 7.3 ASM | GCC 16.1 C | GCC 16.1 ASM |
| --- | ---: | ---: | ---: | ---: |
| Logic ELF flash, including initialized data | 43624 | 43034 | 43786 | 43288 |
| Frame clocks over all 8896 updates | 70208499 | 67458530 | 69453431 | 66916788 |
| Maximum observed full-core call stack | 123 | 123 | 132 | 132 |

Thus the actual logic-loop frame-clock reductions are 3.92% and 3.65%; flash
savings are 590 and 498 bytes. Initialization and table-reset clocks are reported
separately in each validation file. The assembly sequence is 1604/1606 bytes
after linker relaxation, and the input aliases share the assembly entry
addresses. Both input poll and sequence calls survive link garbage collection
through actual core callers, without explicit linker roots for those functions.
Each ELF has two initialized-data bytes and 35 BSS bytes. These numbers exclude
the complete frontend, renderer/font, audio/IRQ integration and concurrent stack
requirements; they are not full-target fit or real-time gameplay proof.

`tools/verify_native_v86.py` checks the previous checkpoint bindings, all four
builds, six runtime reports, alias/call/section evidence, deterministic saved
entries and inputs, exact recovery events, cross-compiler case equality and
unchanged release. It binds cached entrance files and reference dependencies.
It does not rerun the physical entrance or generate new graphics frames.

## Remaining release work

Much of the remaining game logic, pose handling and table reader is C. The
assembly input and complete sequence engine are integrated into this tested
core configuration, but the goal of all performance-critical code in assembly
remains incomplete.

The v82 renderer Begin plus 144-row preparation measurement remains
371418/373287 clocks, above the optimistic 124440-clock budget before additional
work. The actual native frontend/Working/Present path, compact-ID foreground
consumer, ISR/SPI admission and final combined flash/SRAM/font/stack fit still
need implementation and verification. Complete game-state coverage, original
graphics output, physical field-469 handoff and normal/SLOW whole bouts remain
open.

The allocated data images remain 14 times 131072 bytes; minimum free space is
20791 bytes and Sandman's free space is 30758 bytes. `dist/128k/PUNCHOUT.UZE`
is unchanged, SHA-256
`d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea`.
The eventual deployment must be one padded `.uze`, embedding assets through
packrom `dependency=`, without runtime sidecars. Goal ACTIVE / INCOMPLETE.
