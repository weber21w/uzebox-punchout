# Combined foreground group and event pass, v130

The mapper's foreground group masks and boundary events now share one assembly
pass. The full 240-line mapper calculation remains unchanged. The rejected
v129 snapshot-seed and background-first prototypes are not linked into this
producer. Production selection remains off; this is a component checkpoint,
not a new release.

The pass derives the event byte/fine bit and group extent once per eligible
sprite. Interior body bands use unrolled writes; the clipped path preserves
top and bottom boundaries. A fine-zero final event starts the next group, so
that event byte receives no coverage bit for the preceding sprite. All 61
port sprites, natural OAM order, X clipping, both heights, event 80 and existing
cache tags remain unchanged. Mapper bits, counts, callback order, scratch
ownership and ready-last publication retain their original contracts.

Both compilers pass the retained 1,883-field unit suite, including 451,920
independent pattern-fetch latch comparisons, 11,639 foreground key checks,
33,894 group-mask checks, 1,894 event copies, invalid-cache/argument checks,
logical epoch/window faults and same-pointer/epoch refreshes. The unit executes
actual AVR instructions and stack behavior with a bounded background mock.
It does not execute kernel SPI or a physical video interrupt. Maximum mapper
stack stays 20 bytes; read-only latch queries remain 84 cycles.

The full producer executes actual linked AVR and kernel SPI routines in the
repository model. It covers five GCC7 /20 GCC16 base fields, profiles 0/11/13,
tired 0, GCC7 buffer 0/erase 0 and GCC16 both buffers/both erase modes. It verifies 42/168
canonical preparations plus 9/36 sparse-fault recoveries. Actual streamed
foreground results are compared with the original host-C oracle before
composition. Semantic rows, exact command streams, dirty masks, modes,
transfer counts, original source pixels and old front buffers match v128
and v125. Input-equal hits remain unchanged.

Twelve targeted producer faults per compiler cover actual event and group
stores, landed cache-ready state and event-copy stores, each crossed with
epoch, window and owner changes. Every site must be reached. Failed fields
cannot publish, caller output/front metadata/commands stay unchanged, and
12 fresh-epoch cold recoveries reproduce all 144 original foreground results
and exact commands. Existing broad fault counters are retained. Prior v128
coordinator fault proofs remain bound; that unchanged coordinator's targeted
suite was not rerun for this metadata-only change. These tests model logical
mutations, not physical hardware ISR preemption.

| Sandman 32-row preparation | v128 | v130 |
| --- | ---: | ---: |
| GCC7 cycles | 162,963–177,040 | 161,157–175,234 |
| GCC16 cycles | 162,485–176,578 | 160,679–174,772 |

These updates save 1,806 cycles each. The mapper preparation in the Sandman
samples falls from 19,503 to 17,697 cycles. The best total still exceeds the
optimistic 124,439-cycle component window by 36,240 cycles; cold/heavy fields
remain much slower. This does not establish real-time gameplay or bout pacing.

Component flash grows by 30 bytes to 62,300 GCC7 /61,728 GCC16, both above the
actual 61,440-byte application limit. Static data remains 58 bytes and full
producer stack remains 409/452. No new caller allocation or SPI storage is
introduced. All eight calibrated graphics sections retain their exact bytes
and addresses. Highest load ends remain 64,858/64,688 in boot-reserved space.
The producer still uses v119 PC maps/v113 images and lacks the complete
relocated legacy shader set. Separate v122 complete packed graphics remain
unintegrated; matching commands do not prove the missing complete raster.

The full application, graphics, HUD, crowd, menu, audio and kernel fit is
unproved. Fresh original-ROM verification of perfect Mac mechanics, actual
field 469, full raster, real deadlines and whole-bout pacing remain incomplete.
`PO_NATIVE_VIDEO` stays 0. The release remains unchanged, SHA256
`d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea`.
The active goal is not complete. Final distribution remains one padded
`PUNCHOUT.UZE` using packrom `dependency=` embedded assets, with no EEPROM
or runtime SD sidecar files.

Generation/build: `tools/generate_native_event_groups_v130.py` and
`tools/build_native_event_groups_v130.py`. Tests:
`tools/test_native_event_groups_v130.py`, frozen v126 streaming producer,
and `tools/test_native_event_groups_faults_v130.py`. The source-bound audit
`tools/audit_native_event_groups_v130.py` checks these reports and prior
checkpoints in `build/native-event-groups-verification-v130.json`.
