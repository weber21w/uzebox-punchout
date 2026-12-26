# PH48 main-thread triplet encoding

The C encoder and configurable packet raster are tested components, **not a
selected playable frontend**. The shipping `.uze` and the allocated PN45 data
images remain unchanged. In particular, these tests do not establish original
field-469 entry, live OAM/NMI state, full foreground coverage or whole-bout
pacing.

`PunchOutNativePalette.c` maps three four-bit local color IDs to a fixed
triplet code. The local IDs describe pairs of normal/tired RGB values, so a
normal-mode RGB coincidence cannot silently select the wrong tired color.
Unknown triplets use one of the row's two private slots; a third unknown
triplet fails instead of approximating the image.

## PH48 layout

Each match has a 204-byte table that is loaded into persistent SRAM before
encoding. The three existing RGB lookup planes remain separate.

| Offset | Bytes | Meaning |
|---|---:|---|
| 0 | 4 | `PH48` |
| 4 | 2 | Odd 12-bit hash multiplier |
| 6 | 2 | Local semantic-color fingerprint bits |
| 8 | 1 | Local color count, 1..16 |
| 9 | 3 | Zero |
| 12 | 64 | Bucket displacements |
| 76 | 96 | Three 32-byte fingerprint bitplanes indexed by code |
| 172 | 16 | Normal local RGB values |
| 188 | 16 | Tired local RGB values |

For key `first | second<<4 | third<<8`, compute `mixed = key*multiplier &
4095`, bucket `mixed>>6`, and code `(mixed+displacement[bucket]) & 255`.
The builder assigns each fixed triplet directly to this code, avoiding an
additional 256-byte code table. Codes 240 and 241 are always excluded from
fixed assignments. Fixed codes may use 242..255; the raster supports all
eight-bit input values.

RGB verification plus the fingerprint bitplanes establishes exact semantic
membership. The builder two-colors collisions between local normal/tired
RGB values and rejects an unrepresentable collision graph. It never changes
graphics to make the table fit. Fingerprints identify aliases; **they are not
a list of every color that changes when Mac gets tired**. Switching the fixed
RGB planes safely between modes remains frontend work.

`Init` checks the header and ranges and leaves its output unchanged on
failure. It relies on the asset builder's proof of hash and palette contents;
it does not checksum or validate every RGB lookup cell at runtime.

## Partial spans and ownership

`EncodeSpan` accepts 0..80 triplets and a five-byte private-slot state. It
preserves existing row-slot meanings, appends at most two keys, and commits
slot state only on success. Its output is scratch: failure can leave partial
codes. Exact in-place output is supported, but a failed in-place call destroys
that source scratch and requires reconstruction before retry. Other input/
output overlaps are unsupported.

Runs of equal triplets are compared directly as source bytes. Only the first
triplet needs key construction, hashing and palette verification. Every
subsequent equal triplet retains the validated ID range and code.

The table, source pixels, context, private slots and output must remain alive
across interrupts. Fixed lookups never read RGB cells 240/241, which the raster
patches. The encoder performs no SPI writes, front-pointer publication or IRQ
masking. A live producer still needs committed OAM/PPU state, source-derived
opacity/priority, dirty-span tracking, private-slot liveness, inactive-buffer
publication and palette ownership.

## Measured component results

Both GCC 7.3 and GCC 16.1 LTO builds pass all 4,096 keys for all fourteen
profiles in both modes: **114,688 exhaustive AVR lookups per compiler**.
Additional probes change the IRQ-owned private RGB cells, reject invalid
keys/headers/arguments, check existing/overflowing private slots and exercise
exact in-place spans. Host C reproduces all **131,420 normal/tired captured
rows per compiler**. AVR sampling includes complete and cropped spans.

| Final component measurement | GCC 7.3 | GCC 16.1 |
|---|---:|---:|
| Test text, including public roots and 32-byte flash masks | 1,488 B | 1,446 B |
| Maximum sampled span stack | 31 B | 27 B |
| Uniform 22-triplet span | 1,050 clocks | 925 clocks |
| Maximum span in the unit fixture set | 7,251 clocks | 6,519 clocks |

The initial GCC16 unit-fixture maximum was 22,343 clocks. The first repeated-
key cache reduced it to 9,669; direct source-run comparison reduced it to
6,519. This last number is a **sample maximum**, not a bound for every possible
span. The broader C-to-raster pipeline observes a 9,570-clock row.

The configurable raster's local-palette address avoids duplicating the 32
local RGB bytes. The shared-memory pipeline uses the original `po_lines`
range as follows:

| Region | Physical SRAM | Bytes |
|---|---|---:|
| PH48 table | 0xDA5..0xE70 | 204 |
| Shared local RGB values inside that table | 0xE51..0xE70 | 32 |
| Pixel/in-place code scratch | 0xE71..0xF62 | 242 |

The table plus pixel scratch occupies **446 of the old 448 bytes**. This is a
component layout, not a full target SRAM or main-plus-IRQ stack proof.
`PO_PACKET_COLORS` must place all 32 local bytes within one SRAM page. The
assembly rejects a crossing. Six added address instructions replace six wait
clocks, preserving the pixel and HSYNC schedule. The current raster occupies
**564 bytes**, excluding the unchanged mixer and HSYNC.

Six shared-memory fixtures execute the actual AVR C encoder in place, retain
its table and source scratch, then execute the SPI raster in the same SRAM.
They preserve the reserved 256-byte OAM page at 0x400 and compare every pixel,
sync edge and audio output with the existing reference. Source pixels, grid
phase and SPI publication are still host fixtures. Joe/Kaiser have captured
foreground here; Sandman's fixture covers Mac only. Times are relative to
the first HSYNC, not original absolute field entry.

## Timing consequence

Unconditionally rebuilding every body row is not viable. Writing all 144
85-byte body rows costs at least **195,840 SPI clocks**, before address setup,
encoding or game logic. The measured 192-line packet raster costs 349,823
clocks. Even the optimistic nominal 60 Hz budget leaves only 127,450 clocks
outside that raster. The sample 144-row encoding batches alone cost
462,480..653,762 clocks.

Therefore a framebuffer frontend must retain unchanged rows and write changed
spans, with measured cold/warm costs and buffer synchronization. A smaller
raster or a faster isolated encoder does not establish full-speed gameplay.
The proven PN45 candidate stays selected until a complete alternative meets
the original graphics, handoff and pacing requirements.

## Reproduction

```sh
python3 tools/build_native_palette_hash.py \
  --source build/native-framebuffer-dynamic-v47 --output build/palette-hash-check
python3 tools/test_native_palette_avr.py --source build/palette-hash-check \
  --rows build/native-framebuffer-dynamic-v47 --output build/palette-avr-check --lto
python3 tools/test_native_packet_raster.py --source build/native-framebuffer-dynamic-v47 \
  --output build/palette-raster-check --colors-at 0xe51
python3 tools/test_native_palette_pipeline.py --codec build/palette-hash-check \
  --dynamic build/native-framebuffer-dynamic-v47 --c-build build/palette-avr-check \
  --raster build/palette-raster-check --output build/palette-pipeline-check
```

All `.bin`/JSON outputs are build intermediates. Distribution must still be
one padded `.uze` with packrom `dependency=` embedded assets, no runtime
sidecars and no EEPROM.
