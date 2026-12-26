# Paired source ownership and checked-read assembly (v66)

Goal active/incomplete. No production frontend is selected and no new UZE is
shipped. The final requirement remains one padded dependency-embedded
PUNCHOUT.UZE, with no EEPROM or runtime sidecars. These are component images
and tests, not a playable/full-speed release or a field469 handoff proof.

## Actual 128KiB allocations

`allocate_native_source_pair.py` adds a second3168-byte pixel region and288-byte
tag region, retaining144 slots per cache. All14 images remain131072 bytes.
Sandman has534 bytes free, after repacking its unchanged NR52 lookup stream
into five bank-contained segments. Other profiles use at most three segments.
All graphics/source IDs, original ROM banks, glyph metadata operands, audio,
first cache and command buffers are retained byte-exactly. Only NR52 physical
placement/directory, new mutable regions and a reserved extension change.

DP66 is at EXTRA+48,28 bytes: magic,match,144,22,version1; three-byte addresses
for pixelsA,tagsA,pixelsB,tagsB,dirtyA,dirtyB; dirtyB byte and reserved0.
DirtyA stays at SC57's EXTRA+28; dirtyB is DP66+26. The original SC57 directory
still describes A. The allocator itself does not select a runtime protocol.
Intermediate images are never deployment sidecars.

The real AVR NR52 reader now checks every logical byte of every repacked
stream:106338 bytes over14 profiles, including Sandman's five segments, under
both compilers. It uses the required704-byte crowd-slot compile option.
Minimum completed SPI receive lead is17 clocks. This proves relocated lookup
bytes/operands, not final relocated font PCs or gameplay composition.

## Ownership implementation

`PunchOutNativeSourcePair.c/.h` implements caller-owned pair state. Its first
member is the original20-byte cache; the42-byte state adds both region sets,
selected dirty address and front/back cohort. This preserves the existing
probe/command assembly prefix and costs22 additional caller SRAM bytes.
The frontend must also own one volatile source-front byte. No static buffers
are introduced; complete4KiB main/IRQ budgeting is still unproved.

Init validates DP66/SC57 agreement, both cache ranges, independent dirty
locations, all mutable-region pairwise separation and disjointness from the
index, packet and NR52 segments. It is atomic on failure. Host allocation
proofs retain the remaining immutable-region whitelist; runtime Init is not a
complete arbitrary-image integrity checker. Resident data/state must remain
stable until the next match initialization.

Begin selects the opposite cache from the current published owner, loads
that cache's tags and handles that cache's dirty flag. Every pixel/tag IO
checks admission, epoch and the captured owner. An abandoned dirty cache
rebuilds empty; committing the peer never clears the displayed cache's flag.
The old pin/eviction/tag algorithm is retained. Fill/coordination remain C.
The assembly probe operates on the unchanged20-byte prefix.

`NativeSourcePairBridge.c` binds the old cache entry names to the pair API for
this link variant. NEVER use it with a standalone20-byte cache object or
alongside the original cache C implementation. Pass the first cache member of
an initialized42-byte Pair. The default production builder is unchanged.

`NativePairCommands.c` is the pair-specific50-byte command coordinator. It
rejects preparation into the front command buffer and verifies current owner
on IO. Its Native basename keeps it out of generic PunchOut*.c source globs.
`NativePairCommandPush.s` adds early/late owner guards to the existing assembly
Push, preserving validation/error ordering. `NativePairCommandPushABI.c` adds
the same guard to the metadata-miss adapter. A new owner-fault test exposed the
missing adapter guard; the final suite verifies the corrected behavior.
`NativeSourcePairIsCurrent.s` implements the pure owner check without saved
registers/static SRAM. Its C reference remains in the pair source for tests.

`PlayableNativePairCommands.c` publishes command pointer, trim, erase gap and
source owner together with interrupts disabled, then closes preparation.
It requires completed source/tag/command preparation in the same current
cohort/epoch, and preserves the caller's I flag. Only the combined publisher
may change the owner during normal operation; there is one preparation
instance per admitted window. Ready alone never publishes a new field.

## Actual cache/raster verification

Both compiler variants execute the following in the same AVR fixture:

- Five complete prepared/published fields, alternating cache and command
  owners, with actual nonblank actor routines, hiddenY80, masked/full sources,
  wide KO, PCM wrap and workspace reload after each raster. Every RGB value
  and output timestamp, sync and audio trace matches the original nine-byte
  native ISR. Each displayed field takes352833 clocks.
- For EACH owner, fail after a real private pixel write; reject publication;
  rebuild from the peer's dirty state; compare all private data and source
  IDs. The old front's pixels,tags,commands,dirty flag and metadata remain
  unchanged. Execute the old full ISR before failure, after failure and after
  recovery:46272 video writes and all sync/audio events remain identical.
- 28 cold source fills (both private regions on all14 profiles), using real
  descriptor/SPI code. Each fill/commit changes exactly312 bytes, all in the
  selected private pixel/tag/dirty regions, and returns the exact source22.
- 3584 assembly/C Push differentials across14 profiles, with malformed input,
  batch seams, cache hits/misses and deliberately stale owners. Twelve
  transfer-fault cases cover read/write x epoch/window/owner x transient/
  permanent injection. Five front-buffer Begin attempts and20 invalid/stale/
  duplicate publication attempts reject. Fifteen corrupt DP66 descriptors
  reject without changing state/image.
- 5108 assembly/C owner checks cover every byte-valued front field, expected
  back slot, active owner and null state. The assembly valid-owner path is23
  clocks, matching GCC7's C path and one clock below GCC16's.

These tests inject epoch/window/owner changes into completed-transfer models;
they do NOT run a concurrent ISR stealing the SPI bus. Pairing prevents
already-written private cache pixels from corrupting old-front sources under
the exclusive-window contract. It does not prove actual IRQ/SPI admission or
turn a missed deadline into correct graphics/pacing. The full frontend must
establish that contract and meet every required field deadline.

## Checked-read assembly and actual cost

`NativeForegroundVectorReadChecked.s` matches the generic C checked-read
provider API, including full32-bit wrap arithmetic, logical/physical/bank
bounds, pre/post epoch checks, IO error precedence and partial failed reads.
Both compilers pass2894 differentials, including failing providers. This
variant is NOT selected for performance: its real preparation path regressed
on GCC7 because a C provider rechecks bounds and cannot inline across ASM.

`NativeForegroundVectorReadSPI.s` is the actual hardware-provider variant.
It validates once, directly calls SpiRamReadInto with the required16-bit
count high byte cleared, and reads the volatile epoch before/after. This is
exactly the behavior of the current always-success physical provider on valid
SPI transfers; generic failing backends use the other variant. It saves only
three bytes and has no local frame/static SRAM. Never link both variants.

The real-kernel unit suite passes998 C/ASM differentials per compiler,102
actual read-triggered epoch changes, boundaries and count255; SPI traces,
partial destinations, state and ABI match. Minimum receive lead17 clocks.
The matcher additionally passes1157 differentials/477 byte faults on this
linked variant, with atomic result failure and27 malformed FG64 headers.

On both the original FG64 and new paired images, ALL22 sampled fields match
all432 staged row bytes against the original FG62 scalar implementation on
its original image. Same OAM/guards/other SPI contents; six malformed staging
layouts still reject. No foreground semantics or graphics tables change.

| Initial stage | GCC7 v65 -> direct SPI | GCC16 v65 -> direct SPI |
|---|---:|---:|
| Joe |127045 ->123037 |131644 ->122076 |
| Sandman |147172 ->142380 |153062 ->141628 |
| Macho |144740 ->140095 |150295 ->139212 |

Only6/22 GCC7 and7/22 GCC16 foreground stages fit the optimistic124440 clocks.
This EXCLUDES glyphs, source-cache work, commands, game core and other IRQs.
Paired command/cache preparation in the five-field fixture is also still far
over budget (first cold658150/619869, changed357830/341347, warm223183/215094).
Those are component-only synthetic/base-pose inputs, not live gameplay speed.
Observed pair-preparation stack184/180 and NR52 reader stack116/131 bytes are
not nested main/IRQ bounds. No frame469 or full-bout pacing claim is made.

Next priority is a complete native frontend and current full-target link,
with further complete-path optimization and safe hardware admission. The
latest whole-target diagnostic is still historicalv46,69406/61440 bytes, not
this frontend. Dynamic gameplay/Mac/ref/HUD/crowd/palette composition, unseen
ROM fuzz/catalog coverage, all game content, physical field469 and normal/
SLOW whole-bout pacing remain requirements. The release remains unchanged.

Aggregate: `python3 tools/verify_native_v66.py`.
