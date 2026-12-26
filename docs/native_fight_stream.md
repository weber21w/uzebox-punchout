# Direct native field streaming (v92)

`NativeFightStream.c/.h` removes the intermediate compact SPI row plan. The
native foreground producer and mapper prepare one 448-byte row arena. The
source cache uses a second, disjoint caller-owned 448-byte hash arena. Each
exact row is passed directly from the existing assembly row coordinator to
the existing assembly command Push. Finish still resolves misses only after
all future sources have been pinned. No command is published by this API.

This changes the workspace lifetime, not the graphics selection, source-ID
namespace, command format, cache eviction order or gameplay clock. No SPI
allocation, image byte, static SRAM buffer or EEPROM code is added. It does
require 448 more concurrent caller-owned workspace bytes than the old shared
arena path. The stream context is 13 bytes and the caller job is 21 bytes.
The older shared-arena implementation and its proofs remain unchanged.

## Arena and batch lifetimes

The legacy frontend reserves a 912-byte SRAM command array at `0x200..0x58f`.
Native commands already reside in SPI RAM. A native frontend can therefore
reclaim this old command storage after the legacy raster retires. One test
places the cache hash at `0x200..0x3bf` and the maximum 250-byte batch at
`0x3c2..0x4bb`, retaining two independent canary bytes between them. Both fit
inside the old reservation. The row arena remains separate. This executes a
candidate memory layout; it does not prove complete frontend/IRQ/stack fit.

The existing command batch also supplies bounded foreground prefetch at its
tail. During Visit, command emission uses a smaller capacity rounded to ten
bytes; its output cannot overwrite prefetched input. At capacity 90, eight
input rows occupy offsets 66..89 and the command emitter uses offsets 0..59.
The original command capacity is restored on every admitted exit, including
transfer faults. A generated 25-byte flash table covers capacities 10..250.
The direct three-byte stack-read path remains available for small buffers.

The callback is assembly, derived from the v91 verified foreground reader.
Only its phase-one body changes: it calls checked assembly Push directly and
advances the private row count on success. Compile-time assertions bind all
accessed layouts. The checked SC57 initializer is derived from the retained C
plan initializer; Stage/Consume and their assembly callback are not linked.
Descriptor and arena validation runs in a separate function so its temporary
arrays are released before entering the deep row/cache call graph.

The runner checks all descriptor/arena/batch overlaps before touching either
arena. Failure leaves field output unchanged and forbids publication. Cache
and command writes can be partial on an interrupted admitted preparation.
Exclusive retired-raster ownership, immutable input, physical SPI admission,
IRQ-safe storage and a sufficient deadline remain caller requirements.

## Verification

Both GCC 7.3 and GCC 16.1 execute real AVR instructions and kernel SPI:

- All 14 match configurations, both normal/tired colors, cold and same-epoch
  warm: 56 preparations and 8,064 exact semantic rows per compiler.
- Four referee display/color pairs cold/warm: eight preparations and 1,152
  rows per compiler.
- All 25 capacities cold/warm: 50 preparations, 7,200 rows and 350 epoch/close
  failure checks per compiler, with exact configured batch-tail canaries.
- Separate Sandman bus replay, segmented-packet/arena guards and maximum-batch
  packed-SRAM replay. Each repeats two preparations; these are not new bouts.

An instruction observer reads each actual phase-one semantic row before Push;
it does not intercept or replace a call. All 144 observed rows match the
resident host oracle. Native foreground Fill supplies the actual 432-byte
table, also checked against the independent resident-ID mapping. The entire
resulting command/source-cache SPI image and field metadata match canonical
rows fed into C Push/Finish in a separate bound v88 reference ELF. The C
reference starts from the same pre-Begin image and reinitializes its globals
and objects. It does not inherit a candidate row plan or repair candidate RAM.

Main-suite command/semantic/field hashes remain identical to v91. Original
source and OAM, command capacity, completed SPI transactions, ABI, guards and
permitted RAM accesses are checked. Failures cover foreground read/write,
cache Begin reads, streaming foreground reads/command writes and Finish reads/
writes. Guard replays add later-segment collisions, null/invalid arguments,
arena intersections and descriptor/batch/reader-cache aliases. Each early
argument rejection preserves owned RAM and performs no SPI transfer.

Old report column names `stage_clocks` and `consume_clocks` now mean the span
from command Begin through row Visit, and Finish through final return.
`real_staging_and_compact_consume` is explicitly false. Instruction profiles
sum exactly to root clocks. These are preparation tests, not new rendered
pixels, executed-ROM movement fuzz, complete game-state coverage or bouts.

## Measured improvement and remaining limits

| Sandman capacity 90 | GCC 7.3 cold | GCC 7.3 warm | GCC 16.1 cold | GCC 16.1 warm |
| --- | ---: | ---: | ---: | ---: |
| v91 total clocks | 1,340,726 | 692,191 | 1,297,521 | 684,942 |
| v92 total clocks | 1,222,725 | 574,192 | 1,187,238 | 574,764 |
| Clocks saved | 118,001 | 117,999 | 110,283 | 110,178 |

Warm preparation improves 17.05%/16.09%. Cold improves 8.80%/8.50%. These are
complete selected preparation components, not full-game speed measurements.
Observed roster stack is 216/221 bytes; referee stack is 284/301 bytes.

| Actual SPI trace, both compilers | Cold | Warm |
| --- | ---: | ---: |
| Read payload | 5,175 | 2,114 |
| Write payload | 5,127 | 1,520 |
| Read transactions | 649 | 132 |
| Write transactions | 274 | 26 |
| All byte transfers | 13,994 | 4,266 |
| 16-clock serial floor | 223,904 | 68,256 |

Removing the compact plan saves 1,296 read and 1,296 write payload bytes,
144 read transactions and 21 stage-write transactions. The smaller command
batch adds nine command-write transactions. Net savings are 3,216 transfers
or a 51,456-clock serial floor per pass. Warm traffic falls 42.98%.

The warm serial floor now has more room under the optimistic 124,440-clock
window, but actual warm preparation is still about 575,000 clocks. Cold
traffic alone exceeds the window. Important remaining warm costs include
the row coordinator (~94k), ordered foreground (~43k), mapper Begin (~40k),
callback (~40k), Push (~37k) and metadata/glyph work. Further reuse and
assembly conversion, including cold foreground/cache behavior, remain needed.

Component loaded sections are 62,892/62,550 bytes; extents are 65,308/64,908,
with two initialized data bytes and 35 BSS bytes. Original calibrated native
font/map/bridge bytes are unchanged. The links use a 64-KiB component model
and omit the complete game core, original font, frontend/audio/full ISR,
deployment/boot constraints and concurrent stack. They do not prove final
application fit. Guard/orchestration, metadata and other hot paths still have
C; the all-performance-critical-assembly goal remains incomplete.

All 14 SPI images stay 131,072 bytes, minimum 20,791 free and Sandman 30,758
free. Production still selects `PO_NATIVE_VIDEO=0`. The prior source-bound
original-ROM Mac movement evidence remains current. Full Working/Present,
IRQ/SPI admission, complete target fit, physical field 469, live HUD/crowd,
original rendered output, all game states and normal/SLOW whole-bout pacing
remain unverified at this scope.

Goal ACTIVE / INCOMPLETE. No new release. `dist/128k/PUNCHOUT.UZE` remains
SHA256 `d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea`.
Final distribution must be one padded `.uze` with packrom `dependency=`
assets, no EEPROM and no runtime SD sidecars.
