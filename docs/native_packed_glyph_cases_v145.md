# Packed case metadata and component flash fit, v145

The unchanged gameplay core, complete compiled-stencil catalog, assembly
decoder and v141 compressed raster now link below the real **61,440-byte**
application limit with both compilers. They allocate **60,672 bytes with GCC
7.3** and **60,670 bytes with GCC 16.1**, leaving 768 and 770 bytes respectively.
These are component results, not a complete-game fit or a new playable release.

The v144 case directory used three bytes per case. Its four families need
different numbers of bits for their direct record offsets and drawing anchors:

| Family | Cases | Offset bits | Anchor bits | Packed bytes |
|---|---:|---:|---:|---:|
| Legacy | 1,530 | 14 | 8 | 4,208 |
| Mac | 1,576 | 14 | 5 | 3,743 |
| Edge | 219 | 11 | 3 | 384 |
| Referee | 346 | 14 | 6 | 865 |

The complete directory is 9,200 bytes plus three guard bytes, a net saving of
**1,810 bytes**. Each assembly lookup reads four immutable bytes, including at
the last entry, and extracts exactly the original offset/anchor. No entries are
removed or approximated. The 13,410-byte glyph stream and 24-byte typed color
dictionary are byte-identical to v144. Runtime data totals 22,637 bytes.

`NativePackedGlyphCase.s` implements the packed C ABI lookup and calls the
unchanged `NativeTaggedGlyph_Draw` leaf. The new routine is 224 bytes before
relaxation. With the retained drawing/palette leaves, the linked component is
23,170 bytes, **1,640 bytes smaller** than v144 after accounting for lookup code
and alignment. It allocates no static SRAM or EEPROM. Maximum case-call stack
is eight bytes including its nested draw, before external callers or IRQ context.

Packing costs CPU time: actual case draws measure **121–867 clocks**, compared
with v144's 56–770 and the old shader's fixed 77. The palette leaf still takes
300 clocks. This closes a flash gap; it does not establish a full-field speed
improvement. The final live producer must budget lookup, selection, composition,
packet publication, scene work and SPI ownership using actual gameplay traces.

Ordinary input ordering places the aligned raster before the core's instruction
sections. All public core roots and catalog APIs/data remain retained, and the
normal linker enforces the 61,440-byte ceiling. No overlap checks are bypassed,
flash regions enlarged or cases discarded. Other ordinary orders have different
padding costs, including rejected GCC 16 links. The committed verification uses
the same explicit first-object order for both compilers.

`test_native_packed_glyph_cases_v145.py` executes every packed lookup and
compares the result against fresh executions of the old compiled stencils.
Per compiler it performs 58,280 normal/tired/random-color/referee-clip
comparisons, retaining v144's deterministic seed and exact output digest.
Additional primitive, invalid-case, pointer, malformed-data, zero-opacity,
memory/flash-boundary and compiled-C-caller checks are retained. All 3,671 cases
also execute with normal and tired colors at their actual relocated addresses
in both strict core-only and core-plus-raster links: 7,342 cases per link.

`test_native_packed_glyph_raster_v145.py` adds the original small test harness
to the same strict joint link. For every case, the packed assembly leaf writes
semantic roles into a 240-pixel row with a synthetic blue background and the
224-pixel body inset by eight. Actual assembly builds the normal/tired color
roles. Host code serializes the resulting row into v141 packets and expands
the DAC palette. The relocated raster then executes every stencil in both
modes: 7,342 raster rows per compiler, 14,684 combined.
The strict links including that test harness allocate 60,738 and 60,736 bytes,
respectively; these too remain below the application ceiling.

The raster checks all 240 output pixels, opaque DAC zero, exact six-clock pixel
cadence, 1,463-clock active interval, source/stack/whole-memory guards, expected
SPI reads and received bytes, 17-bit wrapping, exclusive selected-bus ownership
and preserved custom registers. This is a component seam test. Packet creation
and the blue background are explicitly host fixtures; it is not live OAM
selection, a full fight frame, sustained new producer timing or physical video.

The inherited ROM mechanics evidence remains bound; this iteration adds no new
original-ROM execution. Full Mac fidelity, field-469 handoff, whole-bout pacing,
complete scene graphics, frontend/kernel/producer integration and the complete
flash/SRAM/128-KiB-SPI allocation remain open. In particular, a sub-1-KiB margin
for this component set cannot be claimed to accommodate those missing parts.
The catalog cohort still excludes SPI base/opponent strips and the 22 SPI-backed
referee choices, just as v144 does. `PO_NATIVE_VIDEO` remains zero.

The goal remains active and incomplete. The existing single padded
`dist/128k/PUNCHOUT.UZE` is unchanged; the eventual release must continue to use
packrom `dependency=` for embedded payloads, with no EEPROM or runtime sidecars.
