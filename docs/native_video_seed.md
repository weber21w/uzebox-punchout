# SPI graphics handoff reader (v51)

`PunchOutNativeVideoSeed.{c,h}` loads the exact entrance graphics registers
and working OAM from a PN45 resident image. `PlayableNativeVideoSeed.c` supplies
the actual `PO_NativeVideo_Handoff` adapter. It shares the existing
`PlayableNativeRows.c` physical SPI/epoch backend and allocates no static SRAM.
The caller still owns working OAM and controls when a successful handoff may
be activated. The playable frontend has not selected this path.

## Format and ownership

The directory at `EXTRA+480` is now **NV51**: four-byte magic, two-byte seed
size, one-byte segment count, one-byte match ID, then five bytes per segment
(physical address u24, length u16). At most four segments fit in the reserved
32 bytes. The reader rejects the earlier untagged NV50 directory and any match
ID other than the requested opponent. The original PN45 magic and NR45 lookup
remain unchanged.

The payload remains **VH50**, exactly 292 bytes: four-byte magic, 32 graphics
register values in the documented fixed order, then 256 working-OAM bytes.
The register order is `10,13,14,15,16,17,20,21,63,64,66,67,69,80,81,82,
B0,B1,B2,B3,A0..AB` (hex). Every register is in zero page, whose physical
address is identical in full and 816-byte packed RAM. The size argument is
still the original logical 2,048 bytes. This seed contains no health, hearts,
input history, gameplay scripts, or other gameplay snapshot.

The reader validates both format magics, exact size, match, segment count,
all bounds and bank boundaries, nonempty/nonoverlapping segments, total size,
and coherent entrance geometry. A seed cannot point into the directory/EXTRA,
image header, or crowd cache. The builder independently checks that allocated
segments preserve all old owned bytes and cannot alias any mapped ROM page.

The source image is immutable during the call. Caller RAM, working OAM, and
the reader's private stack must survive video interrupts and must not alias
the source or other active buffers. This code does not grant ownership of the
old crowd hash at `$400` or the old `po_lines` scratch region.

## Failure and interrupt behavior

The reader returns 0 on success; 1 for bad arguments, 2 for format/match,
3 for provider I/O failure, and 4 after exhausted epoch retries. Physical
reads are checked before and after each transfer. An interrupted attempt
restarts the complete load, with at most three attempts. No SPI writes occur.

All 32 register values are staged privately. They are committed only after
all OAM transfers have completed coherently. Every failure leaves **all RAM
unchanged**. OAM may be partially loaded after an I/O or interruption failure;
it must not be published or used to activate gameplay. Once the coherent read
has completed, a later epoch change cannot invalidate the acquired private
bytes, so the final register commit has no subsequent failing operation.

The production adapter latches `po_error=33` on failure and returns the reader
status. Its caller must stop activation after a failed handoff. It does not
clear unrelated existing errors on success. Load the selected SPI image
before starting that match; `PO_Init`'s temporary Joe initialization cannot
read Joe through another opponent's resident image.

## Component verification

`test_native_video_seed.py` checks the actual reader and production adapter.
Both compiler reports include 331 host calls, 44 host epoch faults, all 14
opponents in full/packed RAM, every wrong-match pairing, 23 malformed images,
37 valid synthetic fragmentations (including headers split across segments
and a legal SPI bank boundary), bad arguments, corrupt read retries, permanent
interruption, I/O failure, and epoch wraparound. Guards verify successful
writes are limited to the 32 designated registers and working OAM.

The AVR tests use the real `spiram.s` routines with completed 16-clock SPI
transfers, actual hardware stack, ABI/r1/SP checks, and byte/write guards.
They inject an interrupt at every receive position and at late instruction
boundaries around final validation and RAM commit. Both physical 816-byte
and full 2,048-byte RAM allocations are exercised.

| Report | AVR calls | Late instruction faults | Maximum component stack | Linked test text |
| --- | ---: | ---: | ---: | ---: |
| `native-video-seed-avr-v51` (GCC 7.3, LTO) | 1,161 | 570 | 138 bytes | 1,510 bytes |
| `native-video-seed-gcc16-v51` (GCC 16.1, LTO) | 1,162 | 571 | 133 bytes | 1,518 bytes |

Each compiler sees 327 injected receive faults in total; minimum SPI read gap
is 17 clocks. Maximum measured calls, including fault cases, are 20,573 and
19,380 clocks respectively. These are component observations, not universal
bounds, full-target deltas, or the stack of the core plus outer IRQ. The two
static bytes in the test are the existing provider epoch/error globals; the
reader and adapter add none.

## Core integration and resident layout

`test_native_video_core.py --seed-layouts ...` compiles this real adapter and
reader into the native core. It reads the allocated resident image through a
host physical-read backend, uses the match-tagged seed instead of copying
graphics from the oracle's entry RAM, and initializes only the selected match.
It keeps the separate executed-ROM comparison of gameplay RAM, working and
displayed OAM, mapper/height/scroll, and all 211 Mac/referee tile-shadow bytes.
Other gameplay ROM reads in this host test still use the full ROM provider;
this is not evidence that all gameplay/graphics data is resident in 128 KiB.

Current combined reports using the real seed reader/adapter are
`native-video-seed-core-v51` (28 cases, all 14 opponents, 14,336 updates),
`native-video-seed-core-exhausted-v51` (Joe/Kaiser/Sandman pressure, 1,536),
and `native-video-seed-core-getup-v51` (Kaiser/Sandman one-health pressure,
1,536). All **17,408** updates match executed original-ROM state without
invincibility or mid-bout resynchronization. The source uses selected-match
initialization rather than temporarily starting Joe through the wrong image.
The v50 core's 30,208-update evidence remains scoped to its archived test
harness and unchanged gameplay sources; its older seed/tool aggregates are
historical after the NV51 format and test-tool changes.

`native-video-seed-allocated-v51` contains all fourteen exact 131,072-byte
PN45 component images with NV51 seeds. The minimum free space remains 251
bytes in Sandman. No original data region was removed or moved. The observed
missing OAM table pages still require 3,072 bytes for Sandman, leaving a
2,821-byte gap including the seed. TR47 storage/consumer adoption, complete
native foreground composition, and main-plus-IRQ memory/timing remain work.

Production data selection remains the older v45 PN45/NR45 images. Neither
these component tests nor the host core prove field-469 timing, whole-bout
pacing, or a playable AVR renderer. No new UZE is released. Final distribution
must remain one padded `PUNCHOUT.UZE` with packrom `dependency=` embedded
assets and no EEPROM or runtime sidecars.
