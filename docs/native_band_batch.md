# Exact band-batched mapper preparation (v96)

NativeFieldBands.s replaces only the assembly FieldBatch Begin/LineHigh
implementation selected by the v95 component. generate_native_band_batch.py
derives it from unchanged NativeFieldAdmissionBase.inc. Field traversal,
actor selection, glyphs, foreground keys, input and game updates are unchanged.

The first-eight sprite evaluation counts remain exact and saturate at eight.
Ordinary tiles use a clipped contiguous increment loop; FD/FF trigger sprites
retain the original ordered half/flip logic. Missing-slot FE fetches pack eight
count-less-than-eight predicates using CPI carry and ROR, then update the same
override/value bitmaps. Invisible/offscreen-X helpers still participate.

BackgroundHigh depends on band and coarse scroll. Begin now partitions each
byte of unoverridden bits into top/bottom masks and applies a shared result.
The mix line at OAM.Y+2 retains top coarse; bottom coarse starts at OAM.Y+3.
The boundary uses the original nonwrapping semantics, clamped to240 for the
240-line domain. At most one band contains both viewports. Identical coarse
values reuse the same lookup. Background call order/count, source addresses,
first-eight ownership and final high bits are preserved. Publish and all
post-lookup epoch/open/error checks remain. No extra call frame is introduced.

No new static/caller SRAM, SPI allocation, persistent cache or cross-field
reuse is added. The two448-byte arenas, context31 and job21 are unchanged.
Begin still refreshes glyph/admission/event validity and group masks. Public
LineHigh and row APIs retain their original validation and failure semantics.

## Verification

Both GCC7.3 and GCC16.1 execute 2,651 mapper fields, including143 captured
original-ROM displays,1,024 seeded synthetic fields,960 first-eight cases,
all256 sprite-zero Y values at both heights, and full61 foreground cases.
Every one of636,240 latch outputs is compared to the independent original
pattern-address reference; exact saturated counts and background call counts
are also checked. This includes8/16 heights, flips, FD/FF halves, ignored X,
scroll fine/coarse splits, and nonwrapping Y253..255 boundaries.

The same runs check30,190 actual LineHigh queries,47,718 foreground group
masks,15,479 ordered foreground keys,19 bad foreground cases,21 invalid mapper
cases, four injected CPU epoch/close failures, version rejection and same
pointer/epoch reinitialization. The shim component peaks at20 stack bytes.

Actual kernel SPI fault tests use the captured display with117 background
receive boundaries. Epoch and close are injected at each receive, plus two
epoch-wrap endpoints:236 failures per compiler. All cache preparations reject,
leave validity clear and preserve OAM/SPI/ABI/stack guards. Component stack
peaks44/43 bytes on these real provider paths.

Full native preparation repeats all14 match configurations, normal/tired
colors, selected referee screens, all25 batch capacities, packed SRAM,
transfer/CPU/callback failures and public-row geometry/alias fuzz against v95.
The aggregate verifier checks exact command/semantic hashes, field metadata,
SPI traffic and immutable font/map/bridge regions against v95 and independent
references. These are component proofs, not new original-ROM movement or
raster-pixel/bout proofs.

## Performance and remaining work

Sandman capacity90 preparation clocks:

| Compiler | v95 cold | v96 cold | v95 warm | v96 warm |
| --- | ---: | ---: | ---: | ---: |
| GCC7.3 |1,161,114|1,139,348|512,581|490,815|
| GCC16.1 |1,124,935|1,103,178|512,461|490,704|

Warm preparation improves about4.25%, saving21,766/21,757 clocks. All selected
roster and referee preparations improve; the latter save21,114/21,109 clocks.
No SPI byte traffic is removed by this change. Sandman still requires13,994
cold/4,266 warm transfers, with serial floors223,904/68,256 clocks.

Actual warm preparation is still roughly3.94 times the optimistic124,440-clock
window. Cold traffic alone exceeds it. Rendering CPU/cache traffic reduction,
physical scheduling/admission and complete integration remain necessary.

The component adds84/86 flash bytes: text28,844/28,962, loaded64,116/63,764,
extent65,308/64,908,data2+BSS35. All calibrated native font/map/bridge bytes and
addresses are unchanged. The64KiB component excludes the complete game/core,
original font, frontend/audio/fullISR, deployment/boot and concurrent stack.
It does not establish final application fit. Performance-critical C remains.

All14 resident images remain131,072 bytes; minimum free20,791, Sandman30,758.
Production PO_NATIVE_VIDEO=0 and the release UZE are unchanged. Physical469,
live HUD/crowd, original rendered output, every movement/game state and
normal/SLOW whole bouts remain to be verified in a complete fitting target.
Goal ACTIVE / INCOMPLETE. Final distribution remains one padded PUNCHOUT.UZE
with packrom dependency= assets, no EEPROM and no runtime SD sidecars.
