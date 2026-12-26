# Assembly memo field setup and renderer fit audit (v105)

The preceding goal turn completed cleanup and verified retained files. This
turn makes progress: the complete Begin transaction is implemented in assembly,
verified against C, and connected in a new renderer component. Initial fixed
section builds failed; a checked placement now links on both compilers and
the full selected roster/referee cold/cached/evicted matrix has run. The full
goal is active and incomplete; this is finite component evidence.
Production remains PO_NATIVE_VIDEO=0, with no new release or speed guarantee.

NativeRowMemoBegin.s exports the exact portable Begin ABI. It validates config,
reads and checks the prior header, invalidates persistent ready before mutation,
compares old/new OAM and shadow with the assembly dirty helpers, checks the old
key checksum, and writes the new inputs/checksum. The original IO sequence,
32-byte state, 448-byte work, error precedence and reentry behavior are kept.
The helper uses 17 local stack bytes and saved registers, no static SRAM/SPI
allocation. The full test's maximum stack remains 103/93, dominated elsewhere;
there is no claim of a complete-application stack reduction.

Both GCC7 and GCC16 real-kernel-SPI tests pass all 14 allocated images cold/warm,
11 transfer faults, complete payload digest, ABI/SP/r1 and input/bounds guards.
Actual CPU costs exclude harness intercall padding:

| Compiler | v104 cold | v105 cold | v104 warm | v105 warm | v105 warm Begin |
|---|---:|---:|---:|---:|---:|
| GCC7 | 173204 | 171055 | 159506 | 156004 | 39842 |
| GCC16 | 165811 | 163409 | 155427 | 151292 | 39512 |

Warm Begin alone saves 3502/4135 clocks (about 8.1%/9.5%); the complete memo
component saves about 2.2%/2.7%. Transfers remain unchanged. Even this component
still exceeds 124440 clocks before integration with command generation.

Another 1131 direct C/ASM comparisons per compiler cover 512 deterministic
arbitrary snapshots, all 467 old input-key bytes corrupted individually, 16
header metadata corruptions, 43 config boundaries, previous-error/ready values,
32-bit and bank boundaries, admission, null arguments, 60 physical payload
interruptions across every read/write transfer, and 11 provider-return failures.
All 71 interruptions/provider failures also test fresh reconstruction on reentry.
Return, complete state, scratch, read trace, write trace, complete SPI image and
provider count are identical. Seed 0x46910501; result digest:
ff2e44eeda192df596f1d98e1c3039eaf9e2110220aa4a243d8e5faa9958549e.
The four final runtime jobs all completed with observed terminal status zero.
Two earlier build attempts exposed an adapter quoting mistake and one AVR
short-branch relocation; those were corrected before the final tests.

The new generate_native_row_memo_runner.py derives a private memo Visit and
runner from the existing exact row/event pipeline. The private Visit adds the
memo pointer and current latch to a 63-byte frame. It attempts a cached recipe
after checked viewport/latch calculation, stores naturally produced misses, and
still calls the original foreground-input and checked command-output callbacks
for every row. A hit invalidates the previous actor-class reuse marker so the
next produced row cannot consume stale classes. Commit follows command Finish
and precedes exposing the final field descriptor. The job appends a memo pointer;
it checks disjoint spans, reader/image match and the direct-record namespace.
Init remains mandatory on image/font/reader lifetime changes.

The initial actual target compiler/linker rejected both normal candidate builds:
allocated flash was 67204/67018 bytes, 1668/1482 above 64KiB, and code overlapped
the fixed font/bridge ranges. Shared C prologues reduced totals to 65400/65164,
but the fixed code placement still overlapped graphics. The negative fit audit
retains the actual maps and compiler failures; no overlap check was bypassed.

build_native_row_memo_packed.py uses shared C prologues and splits only the new
memo assembly into separately placeable code sections. Cross-section control
edges use absolute jumps/calls before linker relaxation; no fallthrough crosses
a gap. Address arithmetic is shared in a private helper. IO failures set the
same error and discard only their private helper return before unwinding the
original Begin frame. This compact variant needs its own C/ASM/fault checks,
in addition to the original unsplit Begin proof.

A bounded placement search uses the actual link-map sizes and rechecks linker
relaxation changes. Both final links pass real target overlap and range checks:
65350/65118 allocated flash bytes, with no changed graphics bytes or addresses.
All eight calibrated graphics sections match the verified v102 ELF exactly.
This fits the renderer component, which still excludes the complete game core,
frontend, original font/boot/audio/ISR and concurrent stack. It does not prove
complete application fit. Packed build reports and packing.json retain the
actual placement, iterations and source bindings. No overlapping probe is run.

Sandman match11/color0 now executes the new complete runner on real kernel SPI.
All 144 semantic rows match the captured-ROM host oracle and complete commands,
source pixels/tags, and other SPI outside the new memo equal independent C.
Cold naturally produces/stores 144 rows; warm loads 144 cached recipes with no
Store. A third field clears BOTH source tag arrays and poisons BOTH pixel arenas
while preserving the semantic memo. It still matches C after decoding/pinning
fresh sources; it cannot reuse stale physical source pointers. Row records are
also compared with the independent semantic rows and checked for per-Y CRC.
ABI/SP/r1, immutable inputs, owned bounds and natural row order are checked.
The captured rows were generated by earlier executed-ROM runs; this test does
not execute the original ROM again or claim complete physical raster proof.

Sandman cold preparation costs 1274284/1223514 clocks, warm 415657/408525, and
cached recipes with evicted sources 939022/896572. The warm saving against v102
430077/428311 is 14420/19786 clocks (about 3.35%/4.62%), but cold is slower by
195667/182722 clocks. This is not a general speed win. The cache setup/load and
per-row command/source work still far exceed the optimistic 124440 window.
Both final roster reports pass 84 preparations / 12096 rows: all 14 matches,
both color settings, cold, cached, and deliberately evicted source caches. Four
selected referee inputs (match13, snapshots146/151, both colors) add another
12 preparations / 1728 rows per compiler. Both suites include 14 pipeline
transfer-failure checks. Maximum stack is 244/240 for the roster and 279/294
for referee, six bytes above the preceding component in these cases. The new
32-byte caller-owned memo and two-byte job extension are additional live state;
there is no complete target SRAM/stack-fit claim.

The split/compact assembly also passes its own real-SPI 14-image/11-fault
protocol plus 1131 direct Begin cases / 71 recoveries and 4096 direct Load cases
per compiler. Both direct digests equal the unsplit implementation. Every final
runtime handle was observed terminal with exit zero; see
build/native-row-memo-terminal-v105.json.

The performance audit pairs all 64 comparable cold/warm preparations per
compiler with v102, requiring identical semantic digest, full command digest and
field descriptor. All 28 roster warm cases improve: 6935..14420 clocks on GCC7
and 15789..19793 on GCC16. All four selected referee warm cases improve by
18256..829407 / 23607..922188 clocks. Every cold case regresses: roster by
194127..197685 / 178157..184282 clocks, referee by188329..298473 /
175687..233048. This is evidence for the exact selected fields, not whole-bout
pacing or a general whole-game speed guarantee.

The audit initially compared unresolved object bytes with linked font bytes;
that test was corrected to compare whole verified input objects, including
relocations. The recorded initial target rejection was unchanged.

Next work must extend runtime/fault coverage, exercise real changing-field
transitions, and reduce setup, per-row cache transport and command/source costs.
The full renderer must also pass packed buffers, callbacks/CPU expiry and every
supported capacity before broader claims. Batching/identical-field command reuse and faster remaining
hot C are still needed. Final application flash/SRAM/concurrent stack, physical
IRQ/SPI admission, original pixels and field-469 live HUD/crowd, all Mac/game
states, and normal/SLOW whole-bout pacing remain unproved. No complete-game,
full-speed or new-shipping-build claim follows from these component tests.
