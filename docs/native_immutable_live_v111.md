# Live immutable renderer integration (v111)

The PN54 prototype now runs its foreground, mapper, glyph, actor selection,
NR54 fallback decoding and immutable command generation together. This is
progress toward the full original-ROM-verified128KiB goal. It is not a new
playable/full-speed release. Production remains PO_NATIVE_VIDEO=0.

`NativeForegroundRowsSRAM.c` uses the existing assembly Events, Key, FG64
matching, checked physical SPI reader and fixed-vector decoder to generate
all144 foreground rows from the displayed OAM. Its432-byte output occupies
SRAM previously used by the obsolete448-byte source hash. It writes no SPI
foreground table or snapshot. A derived PN54 foreground factory retains all
FG64 validation and explicitly rejects PN52. The catalog/source initialization
validates the new source/metadata/mutable extents before this producer runs.

`NativeImmutableFight.c` validates disjoint caller arenas, ID namespaces,
image/reader/index/blank binding and back ownership before mutation. It joins
the new SRAM table to the existing assembly mapper/class/glyph/row traversal,
with physical actor decoding explicitly using the new independent NR54 API.
It keeps natural row order, actor placement, first-row seed, terminal rows,
source IDs and erase policies. Command generation writes only the back1520-byte
buffer; failure invalidates publication and leaves the caller's field output
unchanged. Its C coordination/callback and foreground loop are provisional;
all performance-critical elements have not yet been converted to assembly.

Both GCC7 and GCC16 component links fit below64KiB while preserving all eight
calibrated font/map/bridge sections at their exact existing addresses and
bytes. This excludes complete game/UI/audio/video-IRQ integration and is not
a full application memory-fit claim.

Each compiler executes128 full preparations across all14 catalogs, both Mac
colors, both buffers, narrow/wide erase and the four selected referee fields.
All432 foreground bytes and all144 semantic rows per preparation match the
independent, previously verified original-C fixtures. Every resulting SPI
command byte matches the temporal source/actor expectation, all source pixels
and old front commands remain untouched, and actual atomic publication runs.
The test supplies OAM/shadow snapshots, never an oracle foreground table to
AVR. It observes row outputs without replacing production function calls.

Each compiler additionally tests18 physical read/write epoch/close/owner
interruptions, nine preflight rejections and three fresh-admission production
recoveries. A separate174-case publisher test per compiler starts with both
values of the IRQ enable bit, observes every front-metadata store with IRQs
disabled, and verifies restoration of the incoming IRQ enable bit. It also
checks rejection of invalid phase, owner, epoch, pointer and source state.
This does not execute a physical preempting IRQ. Reported stack includes the component initialization and actual
producer; physical preempting raster/game IRQ and complete SRAM lifetime still
need verification. The new raster is not executed in these tests, so command
and section equality is not presented as a new original-PPU/video proof.
The old original-ROM work is retained; no new original-ROM execution occurs
in this checkpoint.

The timing result remains a failure against the optimistic124,439.67-clock
preparation window. GCC16 Sandman costs498,764..499,742 clocks. Its ordinary
virtual-actor path performs no physical NR54 decoding, so optimizing that
decoder alone cannot solve Sandman's remaining per-row/foreground overhead.
The overlapping referee/Mac field needs35 physical decodes per preparation
and reads4,990 metadata payload bytes. It reaches1,062,444 clocks in GCC16;
its total6563 read bytes plus1520 write bytes alone require129,328 serial
clocks before SPI command/address bytes or any computation. Repeated lookup
traffic must change. The live audit records both compilers' exact ranges and
profiles; no unmeasured whole-bout/full-game timing is inferred.

This prototype deliberately establishes a full-rebuild baseline. It has not
ported the old exact-input foreground/field caches or incremental semantic
row reuse. Rebuilding unchanged fields therefore also loses those old hot
paths. Do not deploy it or call it an across-the-board speed improvement.
The current release UZE is unchanged.

The next data-flow change must combine stable fine-Y groups: resolve the
class/root/foreground match once, fetch each independent vector once, and
reuse the resulting programs for its selected rows. Preserve exceptions,
valid/empty masks, clipping, original byte wrapping and per-row actor/source
operands. Reuse must be invalidated by actual class, viewport/latch, foreground
and image changes. Restore exact-input reuse and conservative dirty-row reuse
so unchanged commands need not be rewritten; this must preserve every game
update and original publication field. Existing RM01 dirty marking and its
OAM/shadow/view/latch proofs are relevant, but its old PN52 source-cache
bindings cannot be used with PN54 without adaptation and new tests.

After that change, measure genuinely changing Sandman/referee/KO frames,
replay the actual raster/HUD/crowd, integrate game/IRQ/audio, execute further
original-ROM movement fuzz and verify field469 and whole bouts. Final shipping
still requires a single padded PUNCHOUT.UZE with packrom dependency= embedded
assets and no EEPROM or runtime SD sidecars.
