# Eight-lane sprite evaluation (v116)

The native mapper now evaluates up to eight scanlines per mask operation in
assembly. Four 30-byte bitplanes replace 240 individual saturated counters.
The fourth plane records eight selected sprites; later OAM entries cannot
increment those lanes or change their trigger latch. The first three planes
implement a masked binary increment. All 64 OAM entries retain their original
order, including invisible-X helpers.

A 16-high sprite spans at most three byte masks. FD/FF triggers retain their
original active half, vertical flip and last-trigger behavior. Eligibility is
computed before incrementing the counter. Missing evaluation slots still fetch
FE. Height-eight behavior, coarse-scroll background fetches, group admission,
published latch bits, cache header and epoch/window checks are unchanged.
Work bytes 120..239 are no longer touched by Begin. The caller still supplies
the same 448-byte workspace; no additional RAM allocation or reuse is claimed.

`src/NativeFieldBitplanes.s` and its generated include are new selected files.
`tools/generate_native_field_bitplanes.py` derives them from the frozen original
`NativeFieldBandBase.inc`. `tools/build_native_bitplanes_renderer.py` derives
new component builds from v115. Original source files, generators, binaries and
verification reports remain unchanged.

Both actual AVR compiler builds pass 1,883 mapper fields: 143 distinct original
ROM captures, 256 seeded fuzz fields, 960 first-eight boundary fields, all 256 Y
bytes at both heights, and full-61 foreground cases. Each build checks 451,920
scanline latch results against the original pattern-fetch model, 22,510 query
calls, 11,639 complete foreground keys and 33,894 group-mask bytes. The test also
reconstructs all 240 saturated counts from the new bitplanes for every field,
asserts the unused 120 bytes stay untouched, checks invalid inputs, epoch/close
faults, cache versions, same-pointer reinitialization, ABI and arena guards.
This reuses captured original-ROM inputs; it does not execute a fresh NES ROM.

Selected components add eight flash bytes: GCC7 62,368 and GCC16 61,772. All
eight calibrated graphics sections retain identical bytes and addresses;
normal nonoverlap and 64-KiB link checks remain enabled. Static data remains
58 bytes. The original 14 allocated IF01 images remain exactly 131,072 bytes,
with minimum free space 2,617 bytes. No SPI bytes or state structures are added.

The live comparison retains the v115 scope: Joe, Sandman and match 13, including
two referee fixtures; five base fields / 42 additional preparations on GCC7,
20 base fields / 168 preparations on GCC16. It executes the actual new complete
foreground/mapper/row/command pipeline, compares frozen original-C rows and
foreground output, and compares every cold/changed preparation with complete
production on immutable captured inputs. Command hashes, SPI byte counts,
dirty masks, owner/window faults, ready-last failure recovery and publication
must remain exact. See the bound v116 audit for final measured ranges.

On GCC7 Sandman's measured mapper cost falls from 18,676 to 16,469 clocks.
Its three tested 32-row updates fall by exactly 2,207 clocks to
198,294 / 192,718 / 194,414. Joe's height-eight paths save 600 clocks from the
smaller initialization alone. This is a useful mapper saving, but does not
close the changed-field deadline of approximately 124,440 clocks.

The full objective remains ACTIVE / INCOMPLETE. Production PO_NATIVE_VIDEO
remains zero. Complete application flash/SRAM/audio/IRQ fit, every Mac mechanic,
physical raster output, field-469 handoff and whole-bout pacing are unproved.
Critical protocol, shared IO and coordination paths still contain C. There is
no new playable or full-speed release. The existing padded
`dist/128k/PUNCHOUT.UZE` remains unchanged with SHA256
`d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea`.
Final deployment must remain one padded UZE with `packrom dependency=` embedded
assets, no EEPROM and no runtime sidecars.

Verification entry point: `tools/audit_native_bitplanes_v116.py`;
report: `build/native-bitplanes-verification-v116.json`.
