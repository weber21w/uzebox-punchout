# Native source cache checkpoint (v57)

The single-field cache now fits in every128 KiB bout image and executes with
the hybrid raster. This is a component checkpoint, not a playable native
frontend or a new release. Production DATA remains v45; the release UZE is
unchanged. Original-ROM movement/core proofs remain in the v56 audit chain.

## Allocation and ownership

`allocate_native_source_cache.py` takes v55 PN52 images and retains every
immutable ROM/graphics/audio byte and NR52 operand. It relocates NR52 physical
segments without changing their contents. Each of the14 images is131,072 bytes;
the minimum remaining space is1,308 bytes.

New allocation per image:

- 144 complete22-byte sources:3,168 bytes.
- 144 persistent two-byte TR47 IDs:288 bytes.
- Two152-record command buffers grow from1,368 to1,520 bytes each:304 extra.
- Existing448-byte pose scratch is retained and relocated where necessary.
- A shared22-byte zero source reuses unused EXTRA bytes, without new space.

This consumes3,760 bytes beyond v55. The SC57 directory at EXTRA contains
physical source/tag/zero/command/pose addresses, match, record count, stride,
and a mutable dirty byte at offset28. There is no preload: tags startFFFF.
The original PN52 entry point cannot consume the new10-byte commands.

The C cache owns20 bytes of caller state and borrows448 bytes temporarily:
288 tag bytes,16 hash heads,144 links. The existing direct-record reader owns
another16 bytes. There is no new static cache SRAM. Decoder temporaries use
stack. The frontend must establish actual whole-target state/stack ownership;
these sizes alone do not prove it fits.

## Protocol and interrupted fills

The owner admits preparation only after the old raster retires and before
the next raster can access the SPI bus or source cache. Begin reloads tags
and reconstructs the hash; Probe pins all retained sources before Seal.
Get resolves misses into unpinned slots and pins returned sources. Ready
commits the directory and forbids subsequent Get/Probe calls until Begin.

The first mutation sets the persistent dirty byte before any pixel write.
Tags are written in three chunks only after every requested source is ready;
the dirty byte is cleared last. If preparation fails with dirty set, the next
Begin ignores every persisted tag. If dirty is clear, persisted tags refer to
complete sources. Returned addresses are never evicted within a preparation.
No API call here publishes a front pointer.

Epoch/open checks reject interrupted work; they are not an interrupt deadline
or SPI ownership proof. A caller cannot recover a late frame merely by
declining publication: the old source slots may already have changed.
Actual deadline admission remains required before integration.

Misses now describe the literal once, zero a private22-byte row, and read
the physical literal directly. This avoids the generic packet decoder's
extra staging/callback work. `NativeSourceWrite22.s` supplies a general
nonzero1..255-byte writer plus a compatibility22-byte entry, with17-clock
payload spacing. The provider validates image and bank containment first.

## Executable verification

`test_native_source_cache.py` passes with AVR GCC7.3 and16.1, both with LTO.
Each compiler run includes:

- All38,053 original source IDs across14 images,272 host preparations, and
  38,053 reverse-order retained lookups without source IO.
- 954 partial-write/epoch/window faults with recovery,42 read faults with
  recovery,14 malformed directory rejections, pinning/full-cache and wide-ID
  failures. The fault injector explicitly distinguishes reads from writes.
- Actual AVR code, real kernel reads, the new assembly writer, physical stack,
  ABI and memory guards. Every profile executes cold, hot, and replacement
  preparations of144 source IDs.
- All510 writer combinations of1..255 bytes and both legal SPI bank ends,
  plus four invalid-range rejections. Writes commit only after16 clocks in
  the SPI model; minimum measured read and payload-write gaps are17 clocks.
- An explicit124,440-clock expiry closes admission while cold preparation
  runs. Ready fails after44/49 completed sources. This models deadline
  detection, not actual interrupt preemption or safe raster publication.

Sandman144-source component timings, including hash/pinning/commit:

| Compiler | Cold | Retained | Replace all | Maximum component stack |
|---|---:|---:|---:|---:|
| GCC7.3 |432,434|66,659|513,301|126 bytes|
| GCC16.1 |393,746|63,182|471,724|112 bytes|

Linked test text is5,938/5,252 bytes, including harness and record reader.
These are not whole-target flash deltas. Archived pre-direct-literal timings
were504,685/424,222 cold and137/123 stack bytes. The final change reduces
cold cost about14%/7%, and stack by11 bytes for each compiler. Fully cold
preparation still exceeds even the optimistic available time.

## Cache followed by the actual video ISR

`test_native_cached_video.py` places the actual cache workspace at `po_lines`,
prepares an allocated Sandman image through AVR/SPI calls, commits tags, then
uses the freed workspace to stage120-byte command chunks. All1,520 command
bytes are written by the actual provider. A test driver builds and publishes
the command stream, deliberately outside a deadline; this is not the missing
production C command builder or atomic publication implementation.

Five consecutive192-line fields execute the actual hybrid ISR, mixer,
HSYNC, hidden seed and terminal blank. They compare every RGB value/time,
sync edge, audio value/time and the352,833-clock field total with the old
nine-byte native ISR using full expanded versions of the same source rows.
The raster overwrites the448-byte workspace; the next preparation reloads
tags correctly. Persistent storage is guarded during preparation.

| Sandman fixture | Expanded IDs | Retained hits | Preparation clocks |
|---|---:|---:|---:|
| Cold base pose0 |117|0|383,395|
| Same pose, PCM expiry/wrap |117|117|82,320|
| Pose26,90 masked rows |27|2|137,023|
| Same pose, wide KO and PCM |27|27|52,560|
| Same wide KO pose |27|27|52,560|

Batching and the faster writer reduce the changed-pose preparation from
155,078 to137,023 clocks. This still exceeds the nominal124,440-clock time
outside the ISR, **before** gameplay, original glyph/metadata lookup and outer
IRQ overhead. Even25 new rows cannot yet be assumed to meet the deadline.

These fixtures use original allocated base-pose rows with their neutral
header top, synthetic upper/crowd data, and blank Mac/referee entries.
They prove the cache/raster source handoff, not executed-ROM whole-fight
pixels, original field469, Mac animation rendering, or whole-bout pacing.

## Work remaining

The production frontend still needs exact native composition and incremental
metadata/command preparation; measured cold/changed-source deadlines; actual
atomic publication and interrupt/SPI/workspace ownership; extended-font
relocation; full current flash/SRAM/stack link; and executed-ROM gameplay
comparison through field469, round returns and normal/SLOW whole bouts.

Prewarming must derive from the actual original handoff inputs. Arbitrary
base-pose prewarming or the warm cache timings cannot substitute for that
proof. Two-field storage still fails the v56 capacity bound. All final
distribution must be one padded `PUNCHOUT.UZE`, with packrom `dependency=`
embedded assets, no EEPROM and no runtime sidecars.

Run `python3 tools/verify_native_v57.py` for the source-bound checkpoint audit.
