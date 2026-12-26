# v108 mixed-source assembly experiment

**v109 correction:** the historical OAM corpus used below omitted `$AA6E`
geometry initialization. The synthetic instruction-timing experiment remains
useful, but corpus-derived sizing is not a full-game asset bound. Use the
ROM-backed builder and tests in `spi_video_mode_v109.md` for corrected pixels.

This experiment adds real SRAM literal reads to the flash-background timing
model. It does **not** install a new video mode or prove that a generic runtime
POLS renderer fits. The game's executable still uses the debug renderer.

`tools/generate_spi_span_harness.py` generates AVR instructions for a specified
scanline shape. Span positions are fixed at assembly generation time; pixel
values and tile-row pointers are runtime data. The checked-in example in
`src/PunchOutSpiSpanHarness.inc` has three spans: [3,16), [81,105), [167,194).
These cross tile boundaries and cover 64 pixels in total.

## Source and pointer handling

Background pixels use `LPM r20,Z+`; literals use `LD r20,Y+`. X receives the
next scanline's SPI data into a separate buffer. This uses all three AVR pointer
pairs. Therefore successor flash-row pointers are consumed with `POP` from a
60-byte table on the hardware stack, low byte first. The caller must arrange
and restore SP, disable interrupts, and avoid calls while this table is active.
Those wrapper operations are not included in the experiment's cycle count.

When literals end inside a tile, `ADIW` advances the suspended flash pointer
past the covered background pixels. At tile boundaries `MOVW` replaces Z with
the next tile's byte address. Entirely covered tiles still consume their
successor pointers. Literal bytes are contiguous direct DAC values; POLS
headers have already been removed. Palette-token lookup is not implemented.

Every pixel OUT is at clock `5 + 6*x`, and black is output at clock 1440.
Remaining instruction slots receive/store SPI bytes and load successor pointers.
Transfers have at least 20 clocks from launch to read. The generator supports
fixed incoming sizes of 1 through 67 bytes and never launches an extra byte.
This is not runtime length discovery or blank-run parsing.

The experiment requires 60 pointer bytes, up to 64 current literal bytes and
up to 67 incoming bytes (191 bytes total), excluding POLS metadata, saved
registers, the normal stack, tile map and gameplay RAM. This is a local buffer
count, not a full-game SRAM audit.

## Verification

Run `make spi-span-test`, or `python -B tools/test_spi_span_harness.py`.
Regenerate the checked-in example with
`python -B tools/generate_spi_span_harness.py`.

The independent instruction interpreter checks actual generated assembly,
including the checked-in example, against expected background/literal pixels.
It exercises every position and length of a single 1..64-pixel span, every
distinct recovered corpus shape, short SPI payloads, discontinuous tiles and
pointer carries. Mutations must expose wrong sources, missing pointer advances,
early SPI reads, missing blanking, and extra transfers.

On 2026-10-08, all 13,473 tested shapes passed. The worst specialized body,
including immediate blanking and completion of the 67-byte prefetch, took
1,587 clocks, leaving 233 of the 1,820 clocks before wrapper work. The checked-in
example expands to 2,084 bytes of AVR instructions. These numbers exclude
runtime dispatch and setup; they must not be used as a complete kernel budget.

## What remains unproven

Shape specialization removes runtime dispatch overhead. Keeping a separate
unrolled scanline program for every shape is not a practical final renderer.
The next design must reuse a compact set of routines and charge its branches,
span-header decoding and register setup against the pixel budget. The existing
v107 background macro remains available as a baseline.

Stack/table preparation, literal-buffer preparation, dynamic palette handling,
HSync/audio/controller integration, full-game memory fit and real AVR assembly
and hardware execution remain open. The literals are still synthetic: exact
background/CHR composition and independently moving common layers also need
completion. Passing this model is evidence about mixed-source instruction
scheduling only, not evidence that the finished game runs on Uzebox hardware.
