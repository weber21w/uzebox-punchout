# Conditional private snapshot commits (v117)

The selected native component now skips snapshot transfers only after a full
Probe validated the previous IF01 snapshot and compared all current inputs.
Unchanged configuration and OAM need no writes. If the 211-byte RAM shadow is
unchanged, its validated sum also avoids the commit's reread and rewrite.
Latch bytes, field/checksum metadata and final ready publication remain
unconditional. Invalidation still precedes command and snapshot writes.

`PO_NativeDeltaReuse` in `src/NativeDeltaReuse.h` owns 38 bytes: the unchanged
34-byte core, a 16-bit shadow sum, changed-input flags and a verified byte.
Selected callers must allocate the entire object and pass its core pointer.
Every existing assembly offset and core field remains unchanged. The selected
runner's alias admission uses all 38 bytes, including the new tail. This adds
four caller-owned bytes, not four static globals. Complete application SRAM
fit is still unproved.

The same Run precondition remains essential: cfg, OAM, shadow and catalog are
immutable through the transaction. The copied cfg is on the runner's stack;
the game update owns the OAM/shadow lifecycle. This change does not authorize
another game tick while a field is being prepared. It adds no frame skip or
new buffer publication behavior.

Probe resets the new tail before checking the snapshot. Critical namespace
changes, a cold cache, a prior error or an invalid snapshot cannot authorize
skipped writes. A shadow that changed still takes the existing read/sum/write
path. A complete Commit writes 538 payload bytes; separate invalidation adds
one, for 539 snapshot transaction bytes. Failed transactions must force a cold
rebuild even when their final ready byte physically reached SPI RAM.

`tools/build_native_delta_renderer.py` derives new sources and links from the
frozen v116 generator. No previous source, image or report is changed. The
selected conditional protocol/coordination is still C; its checksum routine,
mapper, dirty marking, foreground patch and row batching retain their tested
assembly implementations. The goal that all critical code be in assembly is
not yet met.

Both compilers pass the final protocol suite:

- 3,224 actual AVR calls each, including the original IF01 protocol cases and
  seeded dirty masks.
- All eight cfg/OAM/shadow input classes in all 14 images: 112 commits checked
  against complete expected SPI images, exact write addresses and read counts,
  followed by successful checksum-validated hits.
- 348 actual interrupted commits each: read and write transfer starts,
  midpoints and ends; epoch, window close and owner changes; final ready stores.
  Every failure is followed by a full cold commit and a validated hit. No
  interrupted partial snapshot becomes reusable.
- Identical result digest across GCC7/GCC16:
  `8944d66e631b7a7e9d9e2ff89c1390e030df6e61453a8ee3b812bc850649b213`.
  This digest covers core34 and image contents; explicit arena guards cover
  the new tail. Protocol stack maxima are 110 / 107 bytes.

The selected component has 62,538 / 61,782 flash bytes and 58 static data bytes
on GCC7/GCC16. All eight calibrated graphics sections retain their exact bytes
and addresses, with normal link overlap and 64-KiB checks enabled. The same
14 x 131,072-byte images are used, with minimum free space 2,617 bytes and no
new SPI allocation.

Live verification retains the existing three-profile scope: Joe, Sandman and
match 13, including two referee fixtures. GCC7 checks five base fields and 42
reuse preparations; GCC16 checks 20 and 168, with both buffers and erase modes.
Only the existing tired=0 fixtures are selected here. Complete original-C row,
foreground and command comparisons, real full-production comparisons on ROM
captures, publication and interruption/recovery checks remain. Four extra
alias rejections per base field cover each tail byte crossing the foreground
arena boundary. This reuses captured ROM inputs; it is not new ROM execution,
physical raster output or full-bout gameplay verification.

On GCC7 Sandman's tested 32-row updates change from
198,294 / 192,718 / 194,414 clocks to 197,322 / 182,503 / 184,199.
The latter two skip 211 reads and 243 writes each and save 10,215 clocks.
The first saves 32 writes and 972 clocks. Cold/hit paths pay a small fixed
bookkeeping cost; the bound audit records the exact compiler-specific ranges.
Changed fields still miss the approximately 124,440-clock deadline.

The full goal remains ACTIVE / INCOMPLETE. Complete Mac movement parity on
AVR, complete application flash/SRAM/audio/IRQ fit, real-time changed fields,
physical field-469 handoff, original fight raster output and whole-bout pacing
are not verified. Production PO_NATIVE_VIDEO stays zero and no new release is
shipped. The current padded `dist/128k/PUNCHOUT.UZE` remains unchanged, SHA256
`d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea`.
Final packaging remains one padded UZE using `packrom dependency=` embedded
assets, no EEPROM and no runtime sidecars.

Verification entry point: `tools/audit_native_delta_v117.py`;
report: `build/native-delta-verification-v117.json`.
