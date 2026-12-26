# TR47 rows and the experimental framebuffer raster

These are tested components. They are **not selected by the playable target**.
The shipping `dist/128k/PUNCHOUT.UZE` is unchanged. The current allocated data
candidate remains PN45/NR45, with eight 704-byte crowd cache entries and a
543-byte minimum free region. TR47 cannot be supplied to its existing IRQ
reader. No framebuffer candidate has been allocated, linked or packaged.

## Lossless foreground record storage

`PunchOutNativePacket.c` reconstructs the original 22-byte triplet record,
including its final XOR byte. It removes zero bytes at the beginning and end
of a record, then shares equal/overlapping literal spans. The offline packer
compares savings with the actual old overlap-packed regions, rather than
assuming every old record occupied 22 separate bytes.

The little-endian TR47 blob contains:

| Offset | Bytes | Meaning |
|---|---:|---|
| 0 | 4 | `TR47` |
| 4 | 2 | Nonzero record count |
| 6 | 2 | Directory offset, exactly 12 |
| 8 | 2 | Literal pool offset, exactly `12 + 3*count` |
| 10 | 2 | Entire blob size, including header and directory |
| 12 | `3*count` | Offset16/window8 directory |
| pool | remaining | Shared literal bytes |

A directory offset is relative to the literal pool. For a nonempty record,
the window byte is `prefix*(45-prefix)/2 + length-1`, where the zero prefix
has 0..21 bytes and the literal length has 1..`22-prefix` bytes. Values
0..252 represent all such windows; 253 is an entirely zero record with offset
zero; 254 and 255 are invalid. The decoder bounds-checks each span and commits
its output only after a complete successful read.

All 38,053 per-image unique normal/tired records across the fourteen resident images
round-trip byte for byte. Savings range from 7,062 bytes to 18,535 bytes.
Sandman's old 55,933-byte pool becomes a 44,126-byte blob: **11,807 bytes saved**.
The address-map JSON files are build intermediates. A future initializer must
rebind all descriptor references to this new ABI; these files are not runtime
SD dependencies.

The callback API has ten bytes of caller-owned state on AVR and adds no static
SRAM. Both compiler tests use the real kernel SPI routines and physical AVR
stack. Each covers 39,375 AVR calls, malformed windows/boundaries, aborted
epoch reads, recovery and unchanged output on failure. GCC 7.3 measures a
1,249-clock maximum call and 708-byte test ELF; GCC 16.1 measures 1,152 clocks
and 692 bytes. Both have a 44-byte maximum component stack. These costs are
not a whole-frame composition budget or a main-plus-IRQ watermark.

## Sparse-palette framebuffer component

`native_packet_raster.inc` reads a fixed 85-byte row from SPI:

| Bytes | Meaning |
|---:|---|
| 1 | Grid phase 0..2 in the low two bits; upper bits ignored |
| 4 | Two little-endian local-color triplets, three four-bit IDs per key |
| 80 | Three-pixel lookup codes |

Fixed codes can use every byte value except slots 240 and 241, which
are updated from the row's two literal triplets. Three RGB planes occupy SRAM
0x100..0x3ff. Sixteen normal and sixteen tired local colors at the configurable
`PO_PACKET_COLORS` address supply row patches (the v47 test used 0x400/0x410).
Unused keys must point to a valid blue triplet.
Each row always stores both keys, including rows with no rare triplets.

Phase `p` emits `p` leading blue pixels and then the first `240-p` pixels of
the eighty triplets. This changes the triplet grid while preserving the
physical 240-pixel picture, including its eight-pixel side guards. The last
byte does not launch a speculative read of the next row. The next header is
read after black; all six RGB patch cells are updated after HSYNC and before
visible output. SPI transfers remain pending through HSYNC without touching
the stream in the mixer.

This entry is called by a video engine with interrupts disabled. It is not a
C ABI routine or an initializer. A future publisher must validate the entire
stream, phase 0..2, row count 1..192, mode 0 or 16, and the full physical SPI
range before publishing it. It must keep source buffers and palettes alive
for the call and publish front pointers atomically. The component ends with
the original end HSYNC and an epoch bump; integration still owns the field
flags, entry alignment, HUD/crowd palette ownership and enabled/scene paths.

The v47 component occupied 552 bytes. The current configurable-palette variant
occupies **564 bytes**, excluding the unchanged mixer and HSYNC. Added address
instructions replace wait clocks. The six-clock pixel period, 1,820-clock scanlines, 136-clock HSYNC,
black edge, audio values and audio timestamps are compared with the existing
scene renderer, relative to each call's first HSYNC falling edge. Entry setup
latency and absolute field alignment are different and remain unverified.
The SPI model exposes a received byte only when its 16-clock
transfer completes and rejects collisions, premature reads and premature CS
release. The test also checks physical call frames and unexpected SRAM writes.
Its four-byte stack depth excludes the outer video interrupt's save frame.

The input corpus preserves paired normal/tired semantic colors. A fixed
256-code alphabet across all three grids does not fit Joe; greedy phase
selection reaches 272, and the bounded MILP did not establish a 256-code
solution or prove infeasibility. With at most 240 fixed codes and row patches,
Joe needs at most two rare triplets after choosing a grid. Kaiser needs none
in the measured corpus. There are 65,710 per-profile distinct paired rows: full captured
foreground coverage here is Joe/Kaiser only; the other twelve models contain
Mac coverage. They do **not** prove every opponent's native foreground, and
the existing profile-ten opaque-blue assertion remains enabled.

The corpus is a pixel/lookup component reference. Main-thread preparation,
cold caches, sprite priority/opacity, committed OAM/NMI state, round-two/three
handoff, complete resident allocation and whole-bout pacing remain unverified.
Replacing the unrolled font also requires budgeting its replacement graphics
and compositor. The small raster size alone is not a full-target flash saving.

The PH48 C encoder, shared local palette and measured full-row transfer limit
are documented in [native_palette_encoder.md](native_palette_encoder.md).

## Reproduction

```sh
python3 tools/pack_native_packet_rows.py --help
python3 tools/test_native_packet_avr.py --help
python3 tools/test_native_packet_raster.py --output build/packet-raster-check \
  --source build/native-framebuffer-dynamic-v47
python3 tools/test_native_packet_edges.py --raster build/packet-raster-check \
  --output build/packet-edges-check
```

Only the final complete, playable build may replace the release. Packaging
must use packrom `dependency=` to append all required assets to one padded
`.uze`; no runtime sidecar files and no EEPROM code.
