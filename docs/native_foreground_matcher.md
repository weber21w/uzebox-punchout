# Assembly foreground matcher and next format candidate (v64)

The goal remains incomplete. No native frontend is selected, no production
assets are modified, and no new UZE is shipped. The existing release remains
`dist/128k/PUNCHOUT.UZE`, SHA256
`d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea`.

## Implemented assembly matcher

`NativeForegroundVectorFind.s` implements the public
`PO_NativeForegroundVector_Find` entry point. Full key validation, rotate/XOR
hashing, bounded bucket traversal, chunked exact comparison, and lookup
coordination are in assembly. Hash equality never substitutes for key equality.
It checks the same anchor, clipping, canonical phase, bank, attribute, count,
size, dictionary bounds, sticky-error and group-budget rules as the C reference.

`NativeForegroundVectorFindSupport.c` retains checked physical IO and the
atomic final-decode/commit boundary in C. The public assembly decoder remains
`NativeForegroundVectorDecode.s`. Compile the original vector C file with
ONLY its Find definition renamed to `PO_NativeForegroundVector_FindReference`;
keep the assembly Find public. Compile the decoder C file with ONLY Decode
renamed to DecodeReference, as before. The two new test wrappers demonstrate
this selection without editing the original v63 tests or production builder.

The matcher saves 18 registers and has a 20-byte stack frame for 16-byte
comparison chunks and the vector pointer. It releases that frame and all
saved registers before tail-calling FinishChecked. It adds no static SRAM and
writes no SPI data. The existing state is 22 bytes and each output is 3 bytes.
Full target flash/SRAM/stack/IRQ admission remains unproved.

Both compiler tests pass the unchanged 4,615 decoder differentials and 13,008
host vector queries (104,064 scalar equivalences), plus 168 real SPI matcher
comparisons across all 14 profiles. Total clocks for those 168 queries are
1,495,955 assembly vs 1,533,054 C with GCC7, and 1,576,469 vs 1,604,664 with
GCC16. Those figures include checked IO and decode, not just matching.

A separate AVR differential suite passes 1,116 cases per compiler. It covers
malformed keys/states/nulls, unknown keys, sticky/interrupted state, a maximum
249-byte key, and a bounded cyclic collision chain. It interrupts each of
436 payload-byte reads across four fixtures, increments the epoch, and
reclaims the key scratch. Both implementations return the same state/results
and preserve output on these faults. This is logical epoch injection, not
an actual preempting video ISR/shared-SPI arbitration proof. Component maximum
stacks are 130/128 bytes and all completed SPI reads have at least17 clocks.

## Actual interval preparation

The existing v63 interval staging test now links the assembly matcher. All
22 sampled fields across14 profiles produce exactly the same 432-byte private
row table as the scalar C per-line reference. OAM, workspace/frame guards,
other SPI data and the active raster storage remain unchanged. All six corrupt
staging layouts still reject before writes.

| Initial field | GCC7 v63 -> v64 clocks | GCC16 v63 -> v64 clocks |
|---|---:|---:|
| Joe | 213729 -> 203054 | 213673 -> 208424 |
| Sandman | 244458 -> 230805 | 243914 -> 237649 |
| Macho | 244827 -> 231539 | 244107 -> 238059 |

Across all22 fields, GCC7 improves4.02..5.94%, GCC16 improves1.50..3.35%.
Every field STILL exceeds the optimistic124440-clock outside-ISR budget,
before glyph/actor composition, cache fill, commands, gameplay and outer IRQ.
Observed component stack is128/125 bytes. The deadline experiment still rejects
with an invalid/unready token after198 private bytes, at129836/124734 clocks.
It is not proof of whole-bout speed, field469 timing or final composited pixels.

## Rejected raster schedule

`probe_native_masked_budget.py` exposes the existing generator's node graph
without modifying its source. With full22 conditional masking, all44 original
erases, existing KO output, source/command/font contract and1523 pixel-body
clocks, it needs197 atomic two-clock operations. The fixed video work leaves
179 two-clock slots. Moving the four SPI headers into the mixer and replacing
them by a four-clock body setup leaves181 slots: still16 short.

This is a necessary-slot failure for that candidate and those invariants.
It rules out simply rearranging its instructions. It is not a proof that every
possible masked raster or rendering architecture is impossible. No raster,
mixer, source mask table, font, graphics data, clock or release was changed.
Exploratory solver files under build are not dependencies of this bound test.

## Predecoded candidate for the next implementation

`native_foreground_predecoded.py` compiles FG64 candidate indexes retaining
the exact keys/hash chains, with fixed25-byte vectors: validmask and eight
{full16-bit record ID,signed8-bit origin} entries. Origins>126 can never place
a nonzero source at commandX16..143 for any legal anchor9..239, because the
original formula is anchor+8+origin. They can be omitted. Zero ID retains X88.
A vector with no placeable fine row may have mask0; it must return no selection
without treating that as malformed. Fine phase rotation still belongs in the
runtime resolver. This format is not accepted by the existing FG62 initializer.

The probe checks every canonical fine and every anchor9..239 for all1605
current keys: 2,966,040 selections exactly match the old format. These are
plan/placement equivalences, not new original-ROM gameplay fuzz or full frame
renders. Current graphics, record IDs and asset images are untouched.

Sandman's vector data grows by680 bytes, leaving3990 aggregate SPI bytes after
a hypothetical index swap. All14 have nonnegative aggregate headroom; a second
3456-byte expanded cache would leave at least534 bytes. Neither actual bank/
fragment allocation nor the second cache, its ownership protocol, the runtime
FG64 decoder or CPU savings has been implemented/proved. The candidates are
standalone intermediate index blobs and must never be deployed as runtime
sidecars. Final distribution still requires one padded dependency-embedded UZE.

Next: allocate/link a real FG64 candidate and assembly fixed-vector reader,
measure complete preparation, and integrate the full native frontend with a
fresh target flash/SRAM/stack link. The last historical full diagnostic remains
v46's69406/61440 bytes and does not measure the current proposed frontend.
Final font PCs, source-cache failure safety, final fight pixels, independent
unseen ROM fuzz, physical field469 handoff and whole-bout pacing remain gates.

Reproduce using the six v64 test/probe tools and `python3 tools/verify_native_v64.py`.
