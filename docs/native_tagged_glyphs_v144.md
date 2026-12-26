# Typed compact drawing stencils, v144

The current compiled drawing stencils can be represented by 13,410 bytes of
hybrid records, an 11,013-byte complete case directory, and 24 bytes of color
roles: **24,447 bytes** of runtime flash data. This replaces the representation
of those stencils, not the complete game's graphics assets or graphics selector.
The diagnostic record-offset directory is unnecessary at runtime because each
case stores its direct record offset and anchor. No case entries are discarded.

`build_native_tagged_glyphs_v144.py` executes the existing v122 graphics shaders
with three disjoint symbolic input palettes. Each visible write retains its
source role: opponent lookup byte, fixed Mac color register, or immediate color.
The extraction rejects an unrepresented color computation or read of the output
row. Equal normal RGB values never merge different source roles. In particular,
Mac's tired-sensitive black remains distinct from palette-independent black.

There are 3,671 source cases: 1,530 legacy recipes, 1,576 Mac choices, 219 edge
functions and 346 light referee choices. The 22 SPI-backed referee choices and
the opponent/base strips already stored in SPI are outside this compiled-stencil
replacement. The original offscreen scratch writes beyond the visible 224-byte
body are intentionally not part of the output contract. This is not an exact
replacement of every memory side effect of the old shaders.

The compiler minimizes record length using repeated-role runs, transparent
skips, and low-first packed literal roles. Role zero is transparent. Roles 1..15
are opaque even when their resolved output byte is zero; the current catalog
uses twelve. The span and right clip limit bound all output writes. No record
requires a mutable local dictionary or intermediate expansion buffer.

`NativeTaggedGlyph.s` provides three C ABI assembly leaves:

- `BuildPalette` executes the typed flash-role dictionary against supplied
  opponent lookup and five Mac colors, writing a caller-owned aligned page.
- `Draw` interprets one flash record into a caller-owned row with clipping.
- `DrawCase` reads the actual complete flash case directory, then calls `Draw`.

These leaves allocate no static SRAM. Direct drawing and palette construction
save two stack bytes each. Case drawing needs six including its nested call,
before any external caller frame or interrupt context. Input/output nonaliasing
and exclusive ownership are caller obligations. Invalid pointer/case/span guards
are checked; malformed commands or dictionaries may fail after partial writes.
Only a successful output may be published. Trusted catalog data is immutable.

`test_native_tagged_glyphs_v144.py` executes the linked instructions under GCC
7.3 and GCC 16.1. Its expected output comes from independently retained symbolic
point lists and a fresh execution of each old stencil, rather than decoding the
new records to generate their own oracle. Per compiler it compares 58,280 cases:
all non-referee choices with normal, tired and two randomized independent source
palettes, and all 65 referee clip limits with normal and tired colors. Every
source case uses the real flash case directory. The palette page is constructed
by the actual assembly routine; its source lookup/fixed colors are test inputs.

The linked component is 24,810 bytes: 24,447 data bytes, 362 instruction bytes
after call relaxation, and one alignment byte. Palette construction costs 300
CPU clocks for twelve roles. Actual case drawing ranges from 56 to 770 clocks
over the 58,280 comparisons. The old shader entry cost 77 clocks. This compact
representation saves flash; it does **not** establish a faster drawing leaf or
a full-frame CPU budget. Any final producer must account for these real costs,
selection, composition, packet publication, live SPI ownership and scene work.

Additional cases exercise every run role/length, all literal roles, odd literals,
transparent long skips, opaque resolved zero, complete x and clip byte domains,
right-edge clipping, SRAM page crossings, flash pointer zero, malformed spans,
commands and dictionaries, invalid case high bytes, null/unaligned pointers,
and a separately compiled public C caller. Tests check exact visible pixels and
opaque write masks, data/flash read bounds, immutable inputs, whole-memory
guards, stack restoration, zero register and preserved C ABI registers.

Strict joint links retain all public gameplay-core roots, all case/data/role
sections and all three new APIs. They enforce the real **61,440-byte** application
ceiling. A second link adds the unchanged v141 compressed raster. These are
component links: they omit the full frontend/kernel, sprite/OAM/pose selector,
packet publisher, full scene graphics, and complete live SRAM/SPI allocation.
Successful core/catalog links additionally execute every source case with normal
and tired colors at its actual relocated flash addresses. See the compiler
validation reports for measured cycles, allocation, fit rejection and coverage.

Measured core/catalog links allocate 55,286 bytes with GCC 7.3 and 55,700 bytes
with GCC 16.1. Adding the raster in ordinary linker order allocates 61,596 and
63,608 bytes respectively, exceeding the ceiling by **156 and 2,168 bytes**.
The compiler-specific gap includes bank-alignment padding; it must not be
treated as a universal fixed cost. These omissions still leave substantial
integration work even if a future metadata/layout change closes this gap.

The full goal remains incomplete. This work supplies a compact executable
drawing leaf and records its real limits. It does not prove full fight graphics,
live gameplay selection, packet production, physical timing, field-469 handoff,
whole-bout pacing, or perfect full Mac behavior. The inherited executed-ROM
mechanics evidence remains bound, but this iteration adds no new ROM execution.
Production `PO_NATIVE_VIDEO` stays zero. The existing single padded
`dist/128k/PUNCHOUT.UZE` remains unchanged, with embedded data and no runtime
sidecar files; this component result is not a new playable release.
