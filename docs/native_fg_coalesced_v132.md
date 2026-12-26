# Bounded foreground key reads, v132

The private streaming matcher now reads matching key data in chunks of up to
32 bytes instead of 16. It uses the unused tail of the already owned foreground
arena for its read buffer. Stored header lengths remain checked before key
reads, keeping unnecessary traffic down on bucket-length mismatches. Complete
key/index validation, hash comparison, fixed-vector decoding and final atomic
output/epoch behavior remain intact. This is a component checkpoint; production
selection remains off and there is no new game release.

Only the generated streaming coordinator calls the private matcher. Its output
must point at arena+307. Scratch 349..382 contains 32 read bytes and a separate
two-byte vector pointer. The original 20-byte match stack allocation is removed.
Persistent streaming state remains 349 bytes; temporary scratch raises peak
arena use to 383 of 432 allocated bytes. Input keys, output vectors and all live
job/source/cache metadata remain disjoint. No new static, caller or SPI RAM
allocation is introduced, and no persistent cache or image-format change is
needed. The fixed finish/initializer still use C.

Both compilers pass 974 differential cases against the original linked AVR
matcher with actual kernel SPI routines in the CPU/SPI model:

- 188 distinct observed queries from the unchanged v130 producer.
- 512 deterministic key mutations.
- 122 successful synthetic keys covering all 61 sprite counts and two phases.
- 61 bucket collisions and 61 short end-region cases.
- Key-length/index/null guards and 12 SPI epoch interruptions, including wrap.

Returns, index state, all 24 output bytes and live private arena metadata match.
Only the 34-byte scratch region may differ. No SPI writes or source-image
changes occur. Caller registers, zero register, memory bounds and physical
stack behavior pass. Both semantic digests are
`904a903a9310bc7255a99f8844d5df054cea27db62e27297fd8e6e19daddf24c`.
Direct maximum stack remains 79 bytes because the unchanged C finish is the
larger path. Captured query savings are 73..271 cycles in GCC7 /72..270 in GCC16.

The unchanged full-producer verifier passes five GCC7 /20 GCC16 base fields,
profiles 0/11/13, tired 0, GCC7 buffer 0/erase 0 and GCC16 both buffers/both erase modes.
It checks 42/168 canonical preparations plus 9/36 sparse-fault recoveries.
Every actual foreground result before composition matches the original host-C
oracle, as do semantic rows, exact command bytes/addresses/order, modes, dirty
counts, write counts, source pixels and old front buffers. Existing fault
counters remain exact. Input-equal hits are unchanged.

Read transaction boundaries change. A 32-byte comparison chunk can read more
of a nonmatching same-length key than the former 16-byte chunk; measured
preparations read 0..39 additional payload bytes. These are bounded reads of
immutable metadata. Read counts are intentionally not required to equal the
reference. No extra runtime files, image storage or EEPROM are introduced.

Nine targeted producer faults per compiler cover matcher entry, the actual
sixth byte of a key chunk and fixed-finish entry, crossed with epoch, window
and owner changes. Each injection must execute, the field and publication must
fail, caller output/front metadata/commands must remain unchanged, and nine
fresh-epoch cold recoveries must reproduce all 144 original foreground rows
and commands. Prior unchanged coordinator/metadata proofs remain bound; those
targeted suites were not rerun. This is logical CPU/SPI modeling, not physical
ISR preemption, SPI theft or a real Uzebox run.

| Measurement | GCC7 | GCC16 |
| --- | ---: | ---: |
| Changed-preparation savings vs v130 | 688–4,030 | 684–4,014 |
| Sandman 32-row preparation cycles | 160,073–174,275 | 159,599–173,818 |
| Sandman 32-row savings vs v130 | 688–1,084 | 684–1,080 |
| Component flash bytes | 62,218 | 61,648 |
| Flash bytes saved vs v130 | 82 | 80 |

All measured changed preparations also improve over v125, by 2398..7966 GCC7
/498..7908 GCC16 cycles. This applies to the covered cases, not all game states.
The best Sandman 32 update remains 35,160 cycles above the optimistic 124,439-cycle
component window. Cold/heavy fields remain much further above that window.
Full producer stack stays 409/452, with 58 bytes of static data.

Both components still exceed the real 61,440-byte application limit, and
highest load ends remain 64,858/64,688 in boot-reserved addresses. All eight
calibrated graphics sections retain exact bytes and addresses. This producer
still uses old v119 PC maps/v113 images and lacks the full relocated legacy
shader set. The separate complete v122 packed graphics component is not
integrated. Matching foreground and command results do not prove the missing
complete raster or full application graphics/game/audio/kernel fit.

Original-ROM-perfect Mac mechanics with fresh deterministic fuzz, field 469,
whole-bout pacing, physical raster timing and the complete 128 KiB game remain
unfinished. `PO_NATIVE_VIDEO` stays 0. The release remains unchanged, SHA256
`d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea`.
The full goal remains active. Final distribution still requires one padded
`PUNCHOUT.UZE` with packrom `dependency=` embedded assets and no EEPROM or
runtime SD sidecars.

Sources: `tools/generate_native_fg_coalesced_v132.py` and
`tools/build_native_fg_coalesced_v132.py`. Tests:
`tools/test_native_fg_coalesced_v132.py`, the frozen v126 producer driver and
`tools/test_native_fg_coalesced_faults_v132.py`. Audit:
`tools/audit_native_fg_coalesced_v132.py`, binding results in
`build/native-fg-coalesced-verification-v132.json`.
