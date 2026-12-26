# One assembly parser for both glyph catalogs (v99)

NativeGlyphSelect.s replaces the two copies of PunchOutNativeGlyphSelect.inc
that were inlined into the extended line classifier. The base and extension
entries share the exact parser. The generated NativeGlyphAsmExtend.c changes
only the extension-parser definition to an external assembly call; the
original LineState/Load/extension-validity logic remains C and is unchanged.
The original C sources are retained as independent references.

The parser preserves validation order, leading FD/FE latch normalization,
physical first-tile bias, trailing blanks, palette uniformity/packing, sparse
bitmap/rank lookup, variant matching and original error behavior. Only
glyph.first is written, at the same normalization point. The original16-bit
offset wrap, byte-sized rank wrap and unbounded id+variant sum are retained.
The base reader adds D200 modulo16 bits; the extension rejects offsets>=1536
with po_error32. Catalog reads occur in the original order. A base-word fast
path avoids duplicate reader dispatch; palette validation reuses its already
validated first byte. No pixels, catalog IDs or allocation formats change.

The parser has18 saved registers and8 local bytes, no static/caller/SPI
allocation. It preserves all ABI registers, SP and r1. Glyph loading and the
extended line wrapper remain C, so this does not complete the all-critical-ASM
requirement. This checkpoint primarily reduces program space.

## Verification

Both compilers freshly compile the unchanged original C parser/reference and
execute it against the integrated assembly candidate on real kernel SPI.
11,902 comparisons cover all243 keys in both catalogs on all14 resident
images (6,804 calls),4,096 seeded strip/palette/FD/FE mutations,26 field-boundary
cases,512 randomized catalog payload mutations, and464 sampled line states.
The line sample includes each represented result plus256 seeded queries.
Seed0x4699901;29 read-epoch changes corrupt a received byte and verify the
provider discards/retries it. Glyph/scratch/status/error, entire SPI image and
complete payload-read trace agree. Registers, SP, r1, memory bounds and
canaries pass. The digest is
d903e2156fa5eb2000b5bcf55f95ec526bbf3d7c2e50bdb5b146a31f923a42e4.

Reference/candidate stack peaks are85/77 (GCC7.3) and83/79 (GCC16.1). Direct
corpus clocks are38,945,620/37,863,706 and39,081,900/38,287,469. Those compare
fresh non-LTO C references with the integrated candidate; they are not a
whole-game speed measurement. Pointer tests use owned RAM arrays or actual
NULLs. An initial test accidentally made a register-file pointer by clearing
only one byte; that generator error was corrected without relaxing bounds.

The full native pipeline again checks all14 match configurations, both color
sets, selected referee screens, all25 batch capacities, packed SRAM and all
transfer/callback/CPU failure tests. Actual foreground Fill, every semantic
row, complete final command/cache SPI image and field metadata match the C
reference and v98. Input and mapper/glyph lifetime rules are unchanged.

The executed v98/new whole-field comparison repeats56 captured and64 seeded
fields:117 complete and the same three rejections,17,106 matching completed
rows including14,839 reused rows; digest
1050bebef1387054c80982dc8aa565c20f3acb4789583685dbc54ad0684cd1a9.
Visit stack stays194/194 or207/207. This uses the same real callback in an
unused flash gap with a canonical blank fallback, isolating traversal from
command generation. Public-row fuzz repeats1,603 cases/122 alias boundaries,
with1,182 accepted and421 rejected, stack220/235 unchanged. These add no new
original-ROM movement, raster pixels, handoff or whole-bout proof.

## Space, timing and remaining work

Loaded component sections fall64,160->63,256 bytes (GCC7.3), and
63,808->63,064 (GCC16.1): savings904/744 bytes. Text27,948/28,226, binary
extent65,298/64,898, data2+BSS35. All calibrated native font/map/bridge bytes
and addresses are identical. Private gap routines only relocate calls/jumps
to the same named targets. All14 SPI images remain131,072 bytes, minimum
free20,791/Sandman30,758.

Sandman preparation is essentially flat: GCC7 cold1,089,296/warm440,763
(14 clocks faster); GCC16 cold1,052,185/warm439,711 (468 faster). All selected
roster cases improve by14..33 or468..490 clocks. GCC7 referee cases cost
310..321 extra clocks; GCC16 referee cases improve101..718. This is not a
uniform speedup. Worst selected referee totals1,698,568/1,762,215. Preparation
stack stays238/234 for roster and273/288 for referee.

Sandman SPI traffic stays13,994 cold/4,266 warm, floors223,904/68,256 clocks.
Actual warm work is still about3.54 times the124,440-clock window; cold traffic
alone exceeds it. The64KiB component excludes full game/core/original font,
frontend/audio/fullISR/boot and concurrent stack; final application fit remains
unproved. The flash saving is useful but does not establish target fit.

Production PO_NATIVE_VIDEO=0; dist/128k/PUNCHOUT.UZE is unchanged, SHA256
d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea.
Real Working/Present/fullISR/SPI admission, complete target fit, physical469,
live HUD/crowd, original pixels, all movement/game states and normal/SLOW
whole bouts remain required. Goal ACTIVE / INCOMPLETE. Final delivery remains
one padded PUNCHOUT.UZE using packrom dependency=, no EEPROM/SD sidecars.
