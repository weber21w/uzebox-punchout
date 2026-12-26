# Versioned field preparation and foreground groups (v80)

The assembly field preparer now computes conservative foreground candidate
groups once per immutable display. Each of eighteen body bands has eight bits,
one per OAM group. Group0 contains sprites3..7; subsequent groups contain
eight sprites each, through63. A bit is set if any sprite has X9..239 and its
active vertical interval intersects any scanline in that band. This covers
all61 foreground sprites. It deliberately does not use the mapper's first-eight
evaluation rule for foreground ownership.

`NativeFieldForeground.s` skips only groups with no candidate. It still
checks every remaining sprite's exact Y and X, resolves height/tile/flip/bank
and row phase, and emits the same ordered five-byte entries and match/viewport
header as the original SoloMac foreground adapter. Empty keys retain their
explicit two-byte header. Priority, clipping, source IDs, actor programs,
font pixels, palette and game timing code are unchanged.

`generate_native_field_batch.py --check` verifies the mapper variant against
the previous mapper and the row variant against the previous actor producer.
The original first-eight mapper traversal and background finalization remain
unchanged. Only after all240 latch bits are final, group masks replace dead
override bytes370..387. Final high bits398..427, top/bottom368..369 and cache
header428..431 keep their locations. The same 448-byte arena still contains
the reader at432..447. There is no new static SRAM or SPI allocation.

The new header is `0xC0 | height`; old mapper caches use `0x80 | height`.
Both query versions reject the other's cache. Begin remains mandatory for
every OAM/shadow/image, even with repeated pointers/epoch, and resets glyph
memo. Entry validation checks the new version, geometry, OAM pointer, epoch
and admission before foreground writes. Source.scroll is the resolved
sprite-zero viewport. Raw foreground output is private preparation scratch;
the outer producer still checks final admission before committing its public
row. This does not supply real frontend IRQ exclusion/publication.

Each compiler (AVR GCC 7.3 and GCC 16.1) passes:

- 2,651 mapper fields: 143 captured, 1,024 deterministic fuzzy, 960 structured
  first-eight fields, 512 all-Y/height/band/group-edge fields and twelve full61
  sprite fields. All 636,240 pattern-address latch comparisons, 47,718 band-mask
  comparisons and 15,479 independent foreground-key comparisons pass. Includes
  all61 output length307, both heights, tile halves, flips, X boundaries and
  first3 exclusion. Nineteen invalid foreground/cache cases preserve output.
  Previous21 mapper invalid cases, four interruptions, epoch wrap, three
  same-pointer/epoch refreshes and cross-version cache checks also pass.
- All425 selected original-ROM captured displays, including all319 captured
  referee displays: 101,575 original-PPU latch comparisons, 61,200 actual body
  queries and 61,200 actual foreground-key rows. Keys match the independent
  all61-sprite oracle with resolved full viewports. Raw queries/foreground
  perform no SPI reads; OAM, SPI image, cache and ABI guards pass.
- 2,022 exact joined row plans, including six clipped referee fixtures, the
  existing SPI/edge/referee/clip/mapper interruption tests, thirteen original
  invalid inputs and six invalid-cache cases. All accepted semantic row bytes
  match the original reference.
- 1,603 executed C-versus-assembly row fuzz cases: 1,182 accepted and421
  rejected, 1,320 warm calls and122 overlap/boundary cases. Accepted status and
  bytes match; every failed output is checked against its own pre-call bytes.
  An output aliasing private cache may begin with different version/mask bytes
  in the two formats. Comparing those failed buffers to each other would test
  the private representation rather than unchanged-output behavior. This
  adjustment does not skip cases or remove the per-target atomicity check.
- 929 captured-success instruction boundaries: 566 coordinator,181 decoder,
  182 foreground. Epoch and close at each produce1,858 rejected preparations
  with unchanged output. Five output/program-scratch overlap placements pass.
  This is not an exhaustive original-ROM state or nested-IRQ proof.
- Real SPI Begin faults at all117 receives of the selected worst-payload
  captured setup:236 epoch/close/wrap interruptions. Plus134 interruptions at
  the67 group-building PCs visited by that setup. All failed caches remain
  invalid and their queries reject. This does not claim all possible group
  branches were interrupted; independent interval/group tests cover their
  ordinary functional outcomes.

| Sandman normal or tired, clocks | GCC 7.3 | GCC 16.1 |
|---|---:|---:|
| v79 Begin plus rows | 437,517 | 432,601 |
| v80 Begin, including group masks | 40,341 | 40,341 |
| v80 144-row preparation | 354,433 | 349,517 |
| v80 Begin plus rows | **394,774** | **389,858** |

Including the additional3,721 setup clocks, this phase improves9.77% /9.88%.
Foreground work falls from86,962 to43,078 clocks; the old C empty-header
adapter is also removed from this path. SPI payload remains962 bytes. These
totals still exceed the optimistic124,440-clock budget before foreground/source
cache preparation, commands, game core and IRQ work. They are not full-field,
full-speed or whole-bout results.

Selected row tests still peak at140 /139 stack bytes; broader row fuzz at
214 /231. Standalone field preparation peaks at20 bytes with the synthetic
background callback, and44 /43 with real SPI/shadow. Worst captured Begin is
55,836 /53,545 clocks. Captured foreground calls max987 clocks; standalone
full61 cases max3,510. Linked component text is42,718 /43,806 bytes, extent
60,942. This excludes the reused original drawing font and complete frontend/
core/ISR and does not prove the final target's flash/SRAM/IRQ fit.

The normal-field profile still assigns120,918 clocks to row coordination,
32,952 /28,364 to C Find and25,457 /24,188 to C Row. Further batching and the
remaining C adapters need work. The background helper, glyph classifier,
physical predictor and other critical C paths remain; all-critical-assembly
is incomplete.

All fourteen data images remain exactly131,072 bytes, minimum20,791 free and
Sandman30,758 free. The prior v76 actual body-pixel proof and v79 decoder proof
remain unchanged. This turn adds exact mapper/foreground keys and selected
joined-plan checks, not122,400 newly executed cached-producer pixel draws or
new executed-ROM Mac movement coverage.

The goal remains active. Still required: complete native Working/Present/
frontend, compact-ID Get/Push/FG staging/fullISR, final combined font/target
link, SRAM/nestedIRQ/admission, physical field469, live HUD/crowd, all Mac
movement against executed ROM with deterministic fuzz, complete game states/
content and normal/SLOW whole-bout pacing. No external blocker is present.

No new production UZE was generated. `PO_NATIVE_VIDEO=0` remains selected.
`dist/128k/PUNCHOUT.UZE` remains SHA256
`d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea`.
No EEPROM or runtime sidecars were added. The final deliverable remains one
padded UZE with packrom `dependency=` embedded assets.

`python3 tools/verify_native_v80.py` binds both compilers' six final reports,
generated source, previous proofs, this document and the unchanged release.
Selected functional gates pass; full timing, integration and shipping do not.
