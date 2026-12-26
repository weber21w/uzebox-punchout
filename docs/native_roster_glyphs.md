# Executed roster display coverage and missing Mac strips (v54)

The optional native glyph catalog now recognizes every Mac/referee strip in
a new 14-opponent, 14,336-field executed-ROM corpus. The previous catalog
missed 29 real strips. They have distinct original CHR geometry, so they are
explicit additions rather than aliases or substitutes for existing poses.

This is **not a completed native renderer**. The extended class IDs still
need row-program/composition integration, and the direct TR47 raster, whole
target flash/SRAM, field-469 handoff, HUD/crowd, and whole-bout pacing remain
unverified. No shipping UZE or production data selection changed.

## Display state and mapper verification

`capture_native_display.py` executes each original entrance naturally, then
replays the existing bound 512-update defense and pressure streams. It does
not replace RAM at or after handoff. At A644 it records full 2 KiB nametables,
DMA-visible OAM, committed hardware palette and CHR banks, PPU control/mask,
both viewports, mirroring and the geometry shadow. It verifies working OAM
equals visible OAM there and the displayed state stays stable through the
rest of the NMI. DV54 snapshots are deduplicated and compressed per case:
7,806 unique snapshots occupy about 535 KiB, excluding small manifests.

The corpus contains 8,056 fields with 8-pixel sprites and 6,280 with 16-pixel
sprites. Several opponents change mode during a bout; an entrance's fixed
height cannot describe all later fields. The captured scroll high bytes are
normally one, meaning nametable 1; the `scroll_16bit_nonzero` counter records
that normal condition, not a verification failure. Vertical scroll stays zero.

`test_native_display_glyphs.py` independently walks complete sprite and
background pattern addresses and compares the native C mapper/classifier.
Forty representative traces also match the previously verified full MMC2
renderer. Across all fields, 2,752,512 weighted line classifications and
1,865,634 actual C sprite transfers match. Snapshot/query deduplication only
caches deterministic C results; independently derived expected results are
checked for every occurrence. First-eight hardware sprite fetching and
dummy-slot latch changes are included. This does not impose NES sprite
dropout on the port's foreground artwork.

The old catalog has 214 entries and misses 29 strips in this corpus.
`test_native_display_extended.py` repeats the same checks with those additions
and has **zero missing classes**. The full set now has 243 stable IDs.
The early display geometry shadow happens to agree with committed height in
this capture; earlier v50 audits still show why a later shadow/entrance setting
must not replace the actual presentation state.

## Stable extension and allocation

`build_native_glyph_extension.py` retains the original catalog bytes and IDs
1..214, adding a second exact catalog with IDs 215..243. Its 342 bytes occupy
two mapped SPI pages at virtual DA00. All 14 PN52 images remain 131,072 bytes;
minimum free space is **5,579 bytes**. Every opponent's full 8 KiB ROM bank,
audio, pixels, pose programs and NR52 operands remain unchanged, except for
the new allocated pages and their previously unused virtual map entries.

`PunchOutNativeGlyphSelect.inc` factors the existing exact parser so the
base and extension share source. `test_native_glyph_parser_equivalence.py`
links the old archived parser and current base entry with GCC 7.3 and 16.1,
both with and without LTO: all four linked binaries are byte-identical.
The exact old source remains in `native-glyph-baseline-v53` for historical
source bindings. The refactor changes no old catalog behavior.

`PunchOutNativeGlyphExtend` provides optional Select/LineState/State APIs,
trying the base catalog first and preserving physical strip bias on fallback.
It adds no static SRAM. `PlayableNativeGlyphExtend` reads through the actual
cached sparse mapper at DA00, with a six-page upper bound before E000.
Callers must explicitly load a component image containing this extension;
the old row lookup still has 214 classes and rejects the new IDs until its
programs are expanded. Do not select this image with an old frontend.

Both compiler runs of `test_native_glyph_extension_avr.py` check every one
of the 243 IDs on all 14 allocated images, 256 mutated keys, and 662 sampled
line-state cases including all new IDs. Each run executes 3,658 raw selections
and 179 injected epoch faults using real kernel SPI and the production map/
cache/provider. Completed transfers, ABI, stack, source/output guards and
error state are checked. Maximum component stack is 85/83 bytes; linked test
text is 3,690/3,584 bytes. These are component sizes, not full-target deltas.

## Exact drawing templates

`build_native_glyph_templates.py` derives all 232 fine rows of the 29 new
Mac strips from the original CHR data and the executed Mac palette. It uses
the variable Mac color registers, preserving normal/tired recoloring. Fifty-
eight fine rows reuse actual standalone entries in the existing linked font;
154 new distinct shapes plus the conventional blank entry compile to a
2,884-byte standalone font component. The unpadded drawing maximum is only
48 clocks. All reused and new entries execute in exactly **77 clocks**, with
exact pixel/write masks and register preservation (232 reused and 620 new
AVR cases). These are complete drawing templates, not a full foreground
priority/composition or row-program allocation proof. Their final addresses
and size must be established in the new complete target link.

The new capture also retains dynamic palette changes (opponent flashes and
Mac color changes), which a whole-bout frontend must handle. The v53 palette
fix proves the steady handoff palette; it never claimed a fixed palette for
every later field.

The remaining deliverable is unchanged: a playable, verified 128 KiB game
with original movement/graphics, field-469 handoff and whole-bout pacing,
distributed as one padded PUNCHOUT.UZE with packrom `dependency=` assets,
without EEPROM or runtime sidecars.
