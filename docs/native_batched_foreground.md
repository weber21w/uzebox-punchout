# Batched native foreground reads (v90)

`NativeFightPlanBatched.c` replaces `NativeFightPlan.c` in the complete native
preparation component. Its generator derives the replacement from the retained
reference source. Public APIs, the 13-byte plan, the 21-byte preparation job,
the 448-byte workspace and all resident image allocations stay unchanged.
There is no new static SRAM buffer or SPI allocation. A 25-byte flash table
selects the partition for each supported command-batch capacity, 10 through
250 bytes in steps of 10.

During staging, foreground input occupies the tail of the existing command
batch; nine-byte row-plan output occupies its beginning. The private limit
byte packs the input chunk size and output rows per flush. Input chunks are
powers of two; the last read stops at the end of the 432-byte foreground
table. Capacities 10 and 20 retain the original direct three-byte stack read.
Every row is still composed. Consume and command generation retain their
original behavior. This change does not advance gameplay, publish fields,
change assets, or establish an interrupt admission window.

At capacity 90, eight foreground rows use 24 bytes at offsets 66..89. Seven
output rows use 63 bytes at offsets 0..62. Foreground reads fall from 144
transactions to 18, while row-plan writes rise from 15 to 21. Removing 120
four-byte transaction headers saves exactly 480 SPI byte transfers per pass.
Payload bytes and final output stay identical.

## Verification

Both GCC 7.3 and GCC 16.1 execute the complete native foreground-to-command
pipeline, using the independent direct C command reference in its separate
v88 ELF. Checks cover all foreground bytes, all semantic row plans, and the
entire final command/source-cache SPI image. The native producer supplies the
foreground table; it is not injected by the test.

- All 14 match configurations, both normal/tired colors, cold and same-epoch
  warm: 56 preparations and 8,064 row plans per compiler.
- Four referee display/color pairs, cold/warm: eight preparations and 1,152
  rows per compiler.
- All 25 batch capacities with the real pipeline, cold/warm, exact configured
  buffer-tail canaries and transfer traces: 50 preparations and 7,200 rows per
  compiler. Twelve epoch/close faults per capacity give 300 failure checks.
- Separate Sandman bus and segmented-packet guard replays: four preparations
  and 54 additional failure checks across the four main suites per compiler.
- The unchanged packet guard also passes its 6,504 independent-oracle cases
  per compiler, including 4,096 seeded mutations and all physical segments.

The aggregate verifier checks actual transaction counts at every capacity,
not just the chosen layout table. Foreground payload remains 432 bytes;
staged rows remain 1,296 bytes; final commands remain 1,520 bytes. Final hashes
match the previous checkpoint for corresponding main-suite cases. Packet
guard results and calibrated native font/map/bridge bytes are unchanged.

## Measured result and limits

| Sandman, capacity 90 | GCC 7.3 cold | GCC 7.3 warm | GCC 16.1 cold | GCC 16.1 warm |
| --- | ---: | ---: | ---: | ---: |
| v89 preparation clocks | 1,383,456 | 736,098 | 1,319,748 | 708,227 |
| v90 preparation clocks | 1,357,219 | 709,969 | 1,309,846 | 698,755 |
| Clocks saved | 26,237 | 26,129 | 9,902 | 9,472 |

| Actual SPI traffic | Cold | Warm |
| --- | ---: | ---: |
| Read payload | 6,471 | 3,410 |
| Write payload | 6,423 | 2,816 |
| Read transactions | 793 | 276 |
| Write transactions | 286 | 38 |
| Total byte transfers | 17,210 | 7,482 |
| 16-clock serial floor | 275,360 | 119,712 |

The warm transfer count falls 6.03%; total preparation clocks fall 3.55% and
1.34% in the two builds. This is a component improvement, not a full-game
speed claim. The warm serial floor is now below the optimistic 124,440-clock
window by only 4,728 clocks, before other CPU work or gameplay. Actual
preparation remains far above that window. Cold traffic alone still exceeds
it, and the smallest buffers also exceed it warm. Further instruction work
and reductions in repeated preparation/traffic remain necessary.

The component layouts have 63,966/63,732 loaded section bytes and binary
extents 65,480/65,096, two data bytes and 35 BSS bytes. These are component
links in a 64-KiB program model, excluding the complete game core, original
font, frontend/audio/full ISR, deployment/boot constraints and concurrent
stack. They do not prove a final application fits. Roster stack remains
206/211 bytes; referee stack remains 283/299 bytes. Performance-critical C
still remains; the all-critical-assembly goal is incomplete.

All 14 resident SPI images remain 131,072 bytes, with minimum 20,791 free and
Sandman 30,758 free. Production still selects `PO_NATIVE_VIDEO=0`. No new
rendered-pixel, executed-ROM gameplay, physical field-469, normal/SLOW
whole-bout or full-game coverage proof was added by this component change.
The earlier source-bound ROM movement proof remains current.

Goal ACTIVE / INCOMPLETE. The release is unchanged, SHA256
`d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea`.
Final distribution must remain one padded `.uze` with packrom `dependency=`
assets, no EEPROM and no runtime SD sidecars.
