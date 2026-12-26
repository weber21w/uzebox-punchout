# Immutable per-display mapper preparation (v77)

This is a component optimization, not a new playable release. The complete
128 KiB native frontend, physical field-469 handoff, live HUD/crowd, complete
original-ROM movement/state coverage and normal/SLOW whole-bout pacing remain
unverified. Production still selects `PO_NATIVE_VIDEO=0`. The goal is active.

`NativeMapperBatch.s` prepares the original mapper latch once per immutable
display. It visits OAM in original order, counts the first eight evaluated
sprites on each scanline, applies the FD/FF pattern-address transfers and the
dummy-FE transfer on underfilled lines, and caches the final latch bits. Height
8 never changes the latch through sprite fetches. Sprite X and opacity do not
change evaluation. Non-overridden lines use the unchanged C background helper,
cached by background band and coarse viewport (at most 31 calls).

The existing 448-byte caller workspace contains scratch at 0..239, glyph memo
at 348..367, mapper at 368..431, and metadata reader at 432..447. There is no new
static SRAM or SPI allocation. Begin is mandatory for every new OAM/shadow/image
even if pointers and epoch repeat. It resets both glyph memo validity bytes.
Cache queries check pointer, geometry, both viewports, epoch and admission.
Invalid setup arguments preserve work; interrupted setup never publishes a
valid cache. The original atomic row producer still checks final admission.
The workspace cannot simultaneously hold the later source-cache hash.

`generate_native_mapper_rows.py --check` verifies that the generated producers
retain the original edge/row validation and commit, with the mapper query and
reader offset changed. Referee, clip, source IDs, palettes, fonts, graphics,
movement and game timing are unchanged.

Each compiler (AVR GCC 7.3 and GCC 16.1) passes:

- 2,127 fields: 143 distinct captured fields, 1,024 seeded fuzzy fields and 960
  structured first-eight-sprite fields. All 510,480 scanline comparisons match
  the independent pattern-address mapper oracle; 22,190 actual ASM queries
  match. Includes 21 invalid cases, four epoch/close interruptions, epoch wrap
  and three same-pointer/same-epoch cache reinitializations.
- 425 real captured displays: 101,575 comparisons to the original PPU fetch
  trace and 61,200 actual body queries, including all 319 captured referee
  displays. Uses actual AVR, kernel SPI and the real shadow. Queries perform
  no SPI reads or SRAM writes except stack operations. Max setup is
  52,198 / 49,994 clocks; setup stack 44 / 43 bytes; max query 82 clocks.
- Every receive boundary of the 117-byte worst-payload captured setup: 236
  actual SPI epoch/close/wrap interruptions. All failed caches are invalid;
  ABI, OAM, workspace, SPI image and physical stack guards pass.
- 2,022 exact joined row plans with real SPI, six clipped capture fixtures,
  existing SPI/edge/referee/clip interruption tests, two mapper-query
  interruptions, 13 original invalid inputs and six invalid-cache cases.
  Failure leaves public row output unchanged. Stack remains 213 / 196 bytes.

The previous v76 actual drawing proof covers 122,400 body rows and all 65
right-clip limits. The new mapper matches the original PPU trace on those
425 selected displays and the new joined producer matches 2,022 row plans.
This does not claim 122,400 newly executed cached-producer draws or complete
game-state coverage.

| Sandman normal or tired field | GCC 7.3 clocks | GCC 16.1 clocks |
|---|---:|---:|
| Previous v76 row phase | 852,740 | 799,625 |
| New mapper Begin | 36,620 | 36,620 |
| New 144-row phase | 479,321 | 433,715 |
| New Begin plus rows | **515,941** | **470,335** |

Including new setup, this saves 39.50% / 41.18% against the previous row-only
cost. Both new totals still exceed the optimistic 124,440-clock preparation
budget before foreground/source-cache preparation, commands, game core and
interrupts. They do not prove whole-field or whole-bout speed. Both colors have
962 SPI payload bytes for this phase. SPI address-helper transactions drop
from 967 to 95. Linked component text is 43,622 / 43,472 bytes and binary extent
60,942; this excludes the reused original font and full frontend/core/ISR and
is not a final target-fit result.

The exact normal-field instruction profile attributes 299,870 / 247,085 clocks
to the C row coordinator and inline helpers, and 86,962 to the existing ASM
foreground-key scanner. Those are the next measured targets. The background
helper and coordinator are still C; all-critical-ASM is not complete.

All fourteen component images remain exactly 131,072 bytes, with minimum
20,791 bytes free and Sandman 30,758 free. This does not establish that every
legitimate game state is represented. No new production UZE was generated.
The distributed `dist/128k/PUNCHOUT.UZE` remains SHA256
`d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea`.
The final deliverable must be one padded UZE using packrom `dependency=` for
the embedded payload, with no EEPROM or runtime SD sidecars.

`python3 tools/verify_native_v77.py` binds the previous checkpoint, all eight
new final reports, generated sources, this document and the unchanged release.
Functional component gates pass; timing, full-target integration, complete
movement fidelity and shipping gates remain false.
