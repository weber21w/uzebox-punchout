# Complete resident source collection (v75)

Goal ACTIVE / INCOMPLETE. Previous goal turn v74 PROGRESS; v75 PROGRESS.
The new final component images are `build/native-referee-ready-allocated-v75`.
They are fourteen exactly131072-byte images, not a production frontend or a
release cartridge. Distribution remains one padded `PUNCHOUT.UZE` with
packrom `dependency=` embedded data, no EEPROM and no runtime sidecars.
The existing distributed cartridge is unchanged.

## What changed

The old TR47 pool retained records from earlier calibration and frontend
representations. `tools/native_source_graph.py` walks EVERY resident NR52
class root, conditional entry, vector, foreground exception, and EVERY FG64
vector, plus the header's empty-source ID. This is a complete stored-table
walk, not capture-based garbage collection. It requires the legacy pose
frontend to be disabled (zero pose count and zero descriptor pointer), empty
source-tag caches (FFFF), both dirty flags clear and an invalid FG cache.

`tools/compact_native_sources.py` removes21448 unreferenced records across
all14 profiles. It compacts IDs, re-encodes all predictive operands, remaps
every active FG vector and the header zero, and updates the record counts.
Each retained22-byte source remains byte-exact, including all padding. Its
entire64-pixel normal AND tired row remains exact. Source X, fonts, matching
keys, width/classification tables, acceptance masks, priority and conditional
domains remain exact. Original ROM/audio/palettes/seed/crowd bytes remain
unchanged at this stage. Packet spans have21-byte overlap if segmented.

The stored catalog is not itself proof of complete game-state coverage.
Future legitimate states missing from that catalog still need implementation;
this collection preserves all existing catalog domains rather than deleting
records according to a sample of gameplay.

## Exact referee data now fits

The initial all-record palette plan was unsafe: codes unused by body records
are not necessarily free because the crowd shares the red lookup page.
`tools/native_referee_palette.py` validates actual upper palette profiles,
private body codes0..63, immutable font red anchors0..4, reserved codes240/241,
and the existing36-cell mutable window restored as six equal-color runs.
Normal and tired run values are checked independently; some runs are0/134.

A deterministic alignment search fits every profile after collection.
Glass Joe's eight now-free private entries are sufficient. Neither global
palette recoding nor raster timing changes are needed. An earlier optional
SciPy/HiGHS model proved62 private entries were necessary with ALL original
records and the original window, versus59 available. That result explains
the prior failure but is not used as a proof that every alternative layout
is impossible. SciPy is not needed for the selected final build path.

`tools/allocate_native_referee_sources.py` writes all22 heavy referee rows
per profile, retaining every preexisting compact ID/record and full pixels.
Each row's absolute opaque coordinates and colors match original CHR. Black
is stable0, white255, orange183 and red23, independent of Mac's tired color.
All actual crowd profiles and both body palette modes are simulated using
the real six-run shared-red restore, for every retained and new source.
Crowd profiles, raster, crowd index LUT and red font anchors0..4 are unchanged.
Assignments affect only codes unused by old rooted sources. Tired patch
entries at these formerly unused codes are removed as needed.

The22 new rows are resident data only. Their runtime selection, the346 exact
light referee font rows, and safe composition still require implementation.

## Prefer the faster plain entrance seed

This turn implemented and tested a bounded NZ75 columnar-RLE seed reader:
`src/NativeVideoSeedCompressed.{h,c}`. It retains all32 graphics registers and
all256 OAM bytes. Both compilers passed the original NV51 suite and the new
NZ75 suite: each2122 host calls/1200 actual faults,276 synthetic streams,
256 deterministic OAM fuzz streams,30 malformed images, and every SPDR
receive boundary plus late commit interruptions on AVR. The decoder handles
the full584-byte worst-case representation and adds no static SRAM.

However, source collection removes the reason to compress the seed.
`tools/restore_native_plain_seed.py` puts the original byte-exact292-byte
NV51/VH50 seed back into the final images. It requires the original
`PunchOutNativeVideoSeed.c` reader, not the new compressed reader. Sandman
spends118 extra bytes, with much faster setup:

| Executed AVR component | GCC7.3 clocks | GCC16.1 clocks |
| --- | ---: | ---: |
| Sandman NZ75 RLE seed | 94874 | 85399 |
| Sandman final plain seed | 10481 | 9941 |

These are successful seed-loading calls on both816-byte and2048-byte RAM
fixtures. They do not prove physical field469 or the complete handoff budget.
The original seed tests independently compare to the executed-ROM handoff
RAM/OAM. Final seed suites each cover all14 profiles,37 physical fragmentations,
23 malformed images,322 receive faults and570/571 late instruction faults.
Two malformed fixtures needed an adapter because they assumed the real seed
had multiple parts: the adapter constructs genuine overlapping two-part data
and genuinely short single-part data instead of mutating ignored bytes.

## Final memory and execution evidence

| Profile | Source records including referee | Free SPI bytes |
| --- | ---: | ---: |
| 0 | 1092 | 26106 |
| 1 | 1075 | 35301 |
| 2 | 1375 | 27287 |
| 3 | 1176 | 35948 |
| 4 | 1127 | 37348 |
| 5 | 832 | 41909 |
| 6 | 1289 | 27947 |
| 7 | 1320 | 27144 |
| 8 | 1435 | 23141 |
| 9 | 1563 | 21740 |
| 10 | 1327 | 33230 |
| 11 (Sandman) | 1135 | 30758 |
| 12 | 1696 | 20791 |
| 13 | 1097 | 32319 |

- `native-collected-source-graph-v75`:3416 canonical roots unchanged,
  68538 selected-row executions through the actual C physical storage and
  predictor decoder,49728 C FG-vector decodes including all rotations and
  edge origins,2205568 normal/tired source pixels checked. All stored
  domains/priority/origins preserved; arbitrary game-state coverage unproven.
- `native-collected-source-records-{avr,gcc16}-v75`: EACH17539 actual ASM
  descriptor calls through real kernel SPI, all retained and all308 new
  referee records physically reconstructed,98 invalid-ID rejections. Stack
  110/101; maximum call4007/3563 clocks. No SPI writes/static allocation.
- `native-collected-source-init-{avr,gcc16}-v75`: EACH28 owner initializations,
  746 malformed directory cases,660 real transfer faults, exact expected
  state from persisted directories, state/work/OAM/SPI guards. Stack213/203.
- `native-collected-fight-rows-host-v75`:32256 accepted/0 unresolved,
  all14 profiles/112 captured displays. Actual new FG64 IDs and images.
- `native-collected-fight-rows-{avr,gcc16}-v75`: EACH1440 accepted/0 rejected,
  exact host wire values, ASM memo/ordered key/edge,2 SPI faults+2 edge
  interruption injections,13 invalid arguments, ABI/work/OAM/SPI guards.
- `native-collected-fight-pixels-v75`: strict gate still FAILS460 of32256
  sampled rows. Every failure identity AND differing pixel value matches
  v74. Zero regressions from collection/palette changes. First sampled
  Sandman body144x2 matches. New referee sources are not selected yet.

The complete row phase has NOT sped up: Sandman144 rows still take848498 /
798327 clocks versus124440 available BEFORE foreground/cache/commands/core
and IRQ. Coordinator remains C, so the all-critical-ASM objective is incomplete.
New data/seed setup is proven component work, not a full-speed game.

## Reproduction and next implementation

Run the allocator stages in order:

```
python3 tools/allocate_native_compressed_seed.py --output build/native-compressed-seed-allocated-v75
python3 tools/compact_native_sources.py --output build/native-collected-sources-allocated-v75
python3 tools/plan_native_referee_palette.py --layouts build/native-collected-sources-allocated-v75 --attempts 256 --output build/native-referee-collected-palette-plan-v75
python3 tools/allocate_native_referee_sources.py --output build/native-referee-sources-allocated-v75
python3 tools/restore_native_plain_seed.py --output build/native-referee-ready-allocated-v75
python3 tools/verify_native_v75.py
```

Individual test tools bind exact inputs, compiler ELFs and supporting source
reports. AVR16 jobs set `AVR_BIN` to its toolchain directory. No final deployment
instructions require these intermediate files.

Next: compile346 light referee rows with r3 stable-black/r18 white (not Mac
r16/r17), add an immutable assembly selector, and safely select them alongside
the22 real SPI rows. An exploratory classification of all460 current failures
found solo-referee light rows; it is not a bound runtime proof. Verify generic
foreground overlap/priority and malformed admission rather than special-casing
these snapshots. Then rerun the strict full sampled pixel gate and implement
the bulk assembly preparation path. Full Working/Present/frontend integration,
final font/target link, SRAM+nestedIRQ stack, physical469, live HUD/crowd, and
normal/SLOW whole-bout pacing remain required before packaging a new UZE.
