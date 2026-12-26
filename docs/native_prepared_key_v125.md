# Mapper-filtered compact foreground keys, v125

This checkpoint makes progress toward the active goal. It is a producer
component optimization, not a complete game build or a new release.
Tests execute linked AVR instructions and the real kernel SPI routines in
the repository's CPU/SPI model. No physical Uzebox execution is claimed.

Foreground preparation previously ran a separate scan of 61 sprites for every
event group. The new private assembly consumer calls the existing checked
field selector, which uses the mapper's band-group masks, then produces the
same translation-independent compact key. Both foreground fill and partial
patch use this path. The former unfiltered key and its bounded fallback are
garbage-collected from the selected component; their original public source
and ABI remain intact for other consumers.

The field selector retains original sprite order, vertical flip, bank/tile
resolution and priority-aware five-byte sprite records. The compact consumer
computes min/maxX and the first-sprite phase, then discards priority only for
the original foreground-only compact key, exactly as before. It does not
change the later priority-aware composition keys. The two-byte full header is
not part of the compact key. Its validation still checks the paired 0xE0 mapper
cache, source pointer/height/banks/match, epoch and open preparation window.
The full producer retains final owner/epoch/window admission and ready-last
publication. Caller source/OAM must be immutable for that preparation.

The temporary full key occupies work21..327. Its sprite array and the compact
sprite destination both start at work23; consuming each five-byte record before
writing four makes forward in-place compaction safe. The compact header lands
at work18..22, and its maximum length remains 249. Events0..17 and mapper/cache
328..447 remain intact. Vector selection subsequently owns 268..291 as before.
The original patch's narrower private scratch footprint 0..291 is expanded
within the already allocated 432-byte arena; no live foreground memo may exist
during this preparation phase. Full-job alias validation continues to protect
source, OAM, foreground output, commands and caller field. There is no new
static SRAM, caller allocation, SPI data or runtime file.

Both compilers pass 2,023 actual AVR old/new key comparisons against an
independent Python normalization oracle:

- 512 dense cases: all 256 sprite-attribute bytes at both heights, all 61
 contributors, both clipping edges and original ownership order.
- 512 deterministic fuzz cases, 288 cases covering every bodyY at both heights,
 and 691 keys from original-ROM display captures. These reuse existing captured
 ROM evidence; no new original-ROM execution occurs in this checkpoint.
- Two explicitly empty cases, 18 invalid-source cases, seven additional cache/
 epoch/window/work guards, exact source/OAM/event/cache bytes, output guards,
 zero register, saved-register ABI and actual hardware-stack behavior.

The result digest is identical for both compilers:
`714b0e00975389037b0eba3a002500de418a061fa1748f49b9b7b3f2b2a6d44f`.
Captured keys save 519..1340 clocks per call. Synthetic dense 61-sprite keys
cost 466 clocks more, fuzz ranges from 246 extra clocks to 273 saved, and invalid
inputs also cost more. This is not a claim that every possible key is faster.
The prepared consumer's nested stack peak is 20 bytes versus 12 for the prior
standalone key; the full producer's maximum remains 409 G7 / 452 G16 bytes.

Actual kernel-SPI producer tests retain the v124 scope: five G7 and 20 G16 base
fields over profiles 0/11/13, tired 0; G7 buffer 0 / erase 0 and G16 both buffers/both
erase modes. They execute 42/168 canonical preparations plus 9/36 prior sparse
recoveries, with original-C semantic foreground/row oracles and exact SPI
command hashes, dirty modes/masks, transfer counts, old front and source bytes.
Prior admission and adversarial tests remain present. Another nine targeted
actual-instruction fault cases per compiler interrupt prepared-key entry,
the first compact sprite store, and the consumer's RET, each with epoch,
window-close or owner changes. Every site is asserted reached. Failure keeps
front/metadata/caller field intact and publication rejects; all nine fresh
epoch 92 recoveries execute the exact full cold command stream. These are
logical state changes at real instructions, not physical video-ISR preemption.

Component flash shrinks 632 bytes for each compiler: 62608->61976 G7 and
62032->61400 G16. Static SRAM remains 58. All eight calibrated graphics sections
retain the same bytes and addresses. GCC16's allocated-byte sum now falls 40
bytes below 61440, but this is NOT a packageable application: highest load end
still 64688 in boot-reserved addresses, and the full relocated legacy shaders,
actual game/HUD/crowd/menu/audio/kernel dependencies remain missing. G7's load
end remains 64858. Do not substitute an aggregate component sum for a correctly
linked complete application below the real 61440-byte packrom boundary.

Detailed full-producer savings and Sandman32 ranges are in the checkpoint's
`comparison` records. G7 changed preparations save 2131..13573 clocks; its
Sandman32 updates save 2427..2975 clocks and take 165994..179903 clocks. The
best observed GCC16 Sandman32 update is 165462 clocks, still 41023 over the
optimistic 124439-cycle component window. Identical-input hits are unchanged.
Cold and referee paths remain much more expensive. Whole-bout pacing and a
complete preparation deadline remain unproven.

The producer still uses old v119 calibrated PC maps / v113 images for semantic
comparisons. Complete relocated/packed v121/v122 graphics remain a separate
component. Do not mix those data/map PCs with this producer or infer complete
raster pixels from matching command streams. Production `PO_NATIVE_VIDEO`
remains 0; current perfect Mac mechanics, physical field 469 handoff, whole-bout
pacing and complete application fit are not proved. The goal remains active
and incomplete. No new `.uze` is shipped; the existing release hash remains
`d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea`.

Builders/tests: `build_native_prepared_key_renderer_v125.py`,
`test_native_prepared_key_v125.py`, unchanged
`test_native_fused_events_renderer_v124.py`, and
`test_native_prepared_key_faults_v125.py`, under `tools/`. Source selection is
in `generate_native_prepared_key_v125.py`; the private consumer is
`src/NativeForegroundPreparedKey.s`. `audit_native_prepared_key_v125.py` binds
the reports, exact artifacts, previous checkpoint and unchanged release into
`build/native-prepared-key-verification-v125.json`; it checks existing hashes
and results rather than rerunning the CPU tests.

Final distribution must remain one padded `PUNCHOUT.UZE` with embedded assets
through packrom `dependency=`, no EEPROM and no separate runtime SD files.
