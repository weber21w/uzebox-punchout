# Compact assembly drawing transport, v138

The previous goal turn was progress: v136/v137 established a real joint flash
deficit of about19KiB before the producer and other systems. This turn implements
and tests a data-driven drawing candidate instead of attempting another small
change to the oversized static font layout. The full goal remains active and
incomplete; this is not a new cartridge or a selected complete renderer.

## Implemented decoder and ownership

`src/NativePackedSpriteRows.s` implements the public declaration in
`src/NativePackedSpriteRows.h`. It uses196 flash bytes, no static SRAM and two
saved-Y stack bytes. Caller return frames are additional. There are no globals,
palette anchor addresses, SPI accesses, C drawing helpers or EEPROM accesses.

Each record is five SRAM bytes: original NES X followed by four low-nibble-first
pixel-pair bytes. Token0 preserves the destination; tokens1..15 select opaque
entries from a caller-owned16-byte palette. Opaque DAC zero works independently
of transparency. The palette must start at a256-byte-aligned address. Only16
palette bytes are read, but whole-program placement must account for alignment.

The caller owns disjoint immutable records/palette and a263-byte row buffer.
Writes never wrap horizontally: X255 can reach byte262, while the240-pixel
viewport remains source columns8..247. The generic call accepts0..32 records;
hardware first-eight sprite transport uses at most8. Caller storage for that
case is263+40+16=319 bytes. A prospective pair of rows/packets and one palette
uses622 bytes before alignment, other video work or IRQ stack. None is yet
allocated in a complete application or a new131072-byte SPI image.

Invalid counts, null row/palette, unaligned palette, and a null nonempty record
pointer reject without reads/writes through those pointers. Zero records allow
a null record pointer. Standard AVR zero-register and callee ABI are preserved.

ANDI's zero flag survives LD, CPSE and ST. That permits a balanced branch using
ST X+ for opaque pixels and ADIW for transparent pixels, giving nine clocks per
pixel after packed-byte acquisition. SWAP adds one clock for each second nibble.
Actual linked-instruction timings are independent of pixel values:

| Records | Cycles |
| --- | ---: |
| 0 | 17 |
| 1 | 123 |
| 8 | 774 |
| 16 | 1,518 |
| 32 | 3,006 |

For nonempty calls the measured formula is30+93*n. This is a different drawing
ABI from the old77-clock shader slot; it cannot be dropped into that slot.

## Executed comparisons

`tools/test_native_packed_sprite_rows_v138.py` builds and runs the actual ASM
with both GCC7 and GCC16. Each final report passes135,439 cases,270,878 combined:

| Case family | Per compiler |
| --- | ---: |
| Separately compiled caller using the public C header | 1 |
| Every65,536 low/high2-bpp plane pair | 65,536 |
| All palette/flip variants for256 deterministic plane cases | 2,048 |
| All counts, overlap, horizontal edges, transparent/opaque/fuzz data | 132 |
| Invalid count guards | 223 |
| Unaligned palette guards | 255 |
| Null guards and valid empty/null-record case | 4 |
| Every1,530 physical legacy drawing recipe with four palettes | 6,120 |
| Every Mac choice with normal/tired/random palettes | 6,304 |
| Every edge function with four palettes | 876 |
| Every light referee row/right clipping limit, normal/tired | 44,980 |
| Committed original-ROM snapshot sprite rows | 8,960 |

The decoder's exact pixels, opaque write addresses, unchanged guards, all memory
outside allowed writes, input/palette preservation, callee registers, r1 and
physical stack pass. All32 nonempty record counts plus empty calls have measured
cycle equality. The seed is`0x46913801`; both compilers produce identical196-byte
decoder code and the same semantic result digest:
`c6a3da520c78a8a7bda02d8139376be17efa1201c814ef1bc48262787e16fa33`.

The58,280 old-graphics comparisons execute the complete v122 graphics ELF,
extract each resulting opaque stencil, encode its visible224 body pixels as
data, and execute the new decoder. They include actual clipping bridge/suffix
entries and preserve visible pixels and transparency in normal/tired/random
settings. Per comparison the extracted visible stencil requires at most four
distinct opaque colors. That is not proof of a single field-wide palette or a
resident asset layout. The old shader ABI permits invisible writes into larger
scratch padding;1,372 such write events are deliberately not reproduced in the
new buffer ABI. New decoder write masks exactly match its supplied records.
No claim of old77-clock timing, identical hidden scratch writes, class selection
or a complete replaced graphics pipeline follows from these comparisons.

The sprite tests use40 committed DV54 snapshots across all14 pressure cases.
They cover5,376 eight-pixel-height rows and3,584 sixteen-pixel-height rows.
Hardware height comes from each snapshot's PPU control, including mode changes.
The older structural stream's fixed8x16 assumption is not used. An independent
offline Python prototype in`tools/packed_sprite_rows_v138.py` evaluates all64
OAM entries, selects the first eight, reads original CHR, resolves flips and
incoming MMC2 latches with read-then-flip ordering and dummy8x16 transfers, and
resolves foreground/background priority while retaining hidden winning claims.
Its outgoing latches and final pixels compare with the existing Mesen-checked
complete MMC2 model. The model's documented prerender override profile is used;
display rows8..231 are compared. This reuses executed-ROM captures; it does not
execute a new gameplay campaign, a new Mesen run or physical hardware. The
Python packet producer is not an AVR implementation.

## Actual component links and a rejected raster design

The196-byte decoder is also linked with the unchanged public v135 gameplay
objects using the v137 public API roots and normal LTO/GC/relaxation. The linked
decoder bytes match its standalone tested code exactly. Actual allocations are
30,670/GCC7 and31,086/GCC16. These links exclude the old graphics library and
all missing background/producer/kernel/audio/HUD/crowd code; they are not proof
of complete graphics replacement or complete application fit.

`tools/check_native_packed_rows_budget_v138.py` rejects a particular prospective
double-row design even under optimistic CPU accounting:

| Work on an eight-record line | Minimum cycles |
| --- | ---: |
| Measured SRAM decoder | 774 |
| Output240 SRAM pixels: LD+OUT | 720 |
| Stage41 SPI bytes: IN+ST+OUT | 164 |
| Reinitialize next240 background pixels: ST alone | 480 |
| Total | **2,138** |

A scanline has1,820 cycles. This exceeds it by318 before background source
reads/generation, SPI waiting, sync, audio, parsing or wrappers. Operations here
are staged and separate; no fusion saving is assumed. This rejects the full-row
rebuild design, not all compact renderers. An illustrative constant-background
restore of only64 touched pixels leaves merely34 cycles before other work and
is also not a timing proof. A complete background/output strategy and producer
must be implemented and measured before adopting this drawing representation.

## Reproducibility and remaining gates

Final reports are`build/native-packed-sprite-rows-{avr,gcc16}-v138/validation.json`.
Both final handles87852/61284 were observed terminal0. Initial development runs
were deliberately cancelled for test-source revisions, not observation
timeouts. Whole-memory guard checking was made faster without weakening its
scope. A draft stencil check incorrectly demanded reproduction of invisible
old scratch writes beyond the new row; that failure was corrected to compare
the actual visible224-pixel body and retain strict new-buffer guards. A known
offscreen line240 background lookup was corrected before the final runs.
The runtime ASM did not change during those test corrections.

The budget report is`build/native-packed-rows-budget-v138.json`. The aggregate
source-bound verifier is`tools/audit_native_packed_sprite_rows_v138.py`, writing
`build/native-packed-sprite-rows-verification-v138.json` and retaining v137 and
its inherited executed-ROM/core/graphics proofs.

Complete resident data production, original field scheduling, Mac background
and viewport rendering, the full SRAM ABI, physical SPI/ISR/audio timing,
field469, whole-bout pacing, perfect entire-game Mac mechanics, complete content
and a finished critical ASM implementation remain unproved. No image layout or
runtime frontend is selected. Production`PO_NATIVE_VIDEO` stays0. No new `.uze`
is shipped; the single padded`dist/128k/PUNCHOUT.UZE` stays SHA256
`d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea`.
Final shipping still requires packrom`dependency=` embedded assets, no EEPROM
and no runtime SD sidecars.
