# Fused mapper and foreground events, v124

This is a verified producer component optimization, not a shippable game.
The previous goal work made progress; this checkpoint makes progress. The
goal remains active and incomplete. The existing padded release is unchanged.

The mapper already scans port sprites 3..63 to determine foreground groups.
The new assembly computes the exact foreground event bitmap during that scan,
removing the second 61-sprite pass. It retains X9..239 clipping, top=OAM.Y+1,
top/top+8 events, the additional top+16 event for height16, Y80..223 clipping,
the mandatory Y80 event, and all original first-eight MMC2 latch behavior.
Events do not use a first-eight limit. First-eight latches and foreground
priority remain separate operations with their original semantics.

The event bitmap occupies formerly unused work120..137; work138..239 stays
untouched. A paired private consumer validates the new mapper cache version,
height, OAM pointer, epoch and open window, then copies the 18 event bytes to
work0..17 before foreground key construction overwrites work120. Cache tag
changes from height|0xC0 to height|0xE0; all selected consumers change with it.
The bitmap is rebuilt on every preparation. No new SPI, static SRAM or caller
allocation is required. Full preparation now runs mapper Begin before the
foreground fill. Foreground valid is cleared before Begin so failure cannot
leave a valid foreground result. Existing final epoch/owner/window admission
and ready-last publication remain mandatory. Full-path SPI read order changes;
byte counts and command results match the prior producer in covered cases.

Both AVR GCC7.3 and GCC16 builds pass:

- 1,883 fields with exact event bitmaps, 451,920 line-latch comparisons,
  33,894 group-mask comparisons and 11,639 priority-aware foreground keys.
  Coverage includes captured fields, 256 seeded fuzz fields, both sprite
  heights, all OAM.Y values, visibility/group boundaries and all61 sprites.
- 1,894 event-copy calls, including 11 invalid inputs; 19 foreground invalid
  cases; four logical background interruption cases; physical stack and
  caller ABI/guard checks. Mapper component stack peaks at20 bytes.
- 20 actual original/new mapper-builder and consumer combinations, checking
  old/new version rejection for line queries, foreground keys and event copy.
  Both compilers produce the same version-test digest.
- Actual kernel-SPI full producer with original-C semantic foreground/row
  oracles: five G7 base fields and 20 G16 base fields over profiles0/11/13,
  tired0, G7 buffer0/erase0, G16 both buffers/both erase modes. All42/168
  canonical preparations and nine/36 prior sparse recoveries retain exact
  command hashes, dirty modes/masks, SPI byte counts, old front and source
  bytes. All prior admission/fault checks remain in the runs.
- Nine new actual-instruction fault cases per compiler on captured Sandman:
  a computed event store, after the mapper ready tag has landed, and the first
  event-copy store, each with epoch/close/owner changes. Every injection site
  is asserted reached, failed publication preserves old front/metadata/caller
  field, and every fresh-epoch recovery executes an exact full cold command
  stream. These mutate ISR-visible state; a physically preempting video ISR
  does not execute in this test.

Measured component changes versus v123:

| Metric | GCC7.3 | GCC16 |
| --- | ---: | ---: |
| Flash bytes | 62,534 -> 62,608 | 61,976 -> 62,032 |
| Static SRAM | 58 | 58 |
| Full producer maximum stack | 409 | 452 |
| Savings per changed preparation | 1,679..4,564 cycles | 1,679..4,576 cycles |
| Savings per measured Sandman32 update | 3,080 cycles | 3,080 cycles |
| Sandman32 preparation range | 168,421..182,878 | 167,886..182,359 |

Identical-input hits are unchanged. The best measured Sandman32 update is
still43,447 cycles over the optimistic124,439-cycle component window. Cold
and referee preparations are substantially more expensive. These measurements
do not prove a complete preparation deadline or whole-bout pacing.

The component retains v119 calibrated PC maps and v113 images for old/new
semantic comparisons. Its eight calibrated graphics sections remain exact,
but it still lacks the complete relocated legacy shader dependencies needed
for full raster proof. The separate v122 packed-graphics component is not
integrated. Do not mix its relocated maps/images with this producer. Current
component flash exceeds the real61,440-byte application limit, and its highest
load ends remain in boot-reserved addresses. Complete graphics/game/renderer/
audio/kernel fit is unproven. Production `PO_NATIVE_VIDEO` remains0. No new
original-ROM mechanics execution, physical field469 handoff, complete raster,
perfect Mac mechanics or whole-bout proof is claimed.

Run `PYTHONDONTWRITEBYTECODE=1 python3 tools/audit_native_fused_events_v124.py`
to bind the source, exact generated artifacts, builds, tests, prior checkpoint
and unchanged release in `build/native-fused-events-verification-v124.json`.
This validates existing results and hashes; it does not rerun the CPU tests.
Final distribution must remain one padded `PUNCHOUT.UZE` with packrom
`dependency=` embedded assets, no EEPROM and no runtime SD sidecars.
