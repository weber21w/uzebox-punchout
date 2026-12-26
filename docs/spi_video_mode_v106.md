# Punch-Out SPI video mode — v106 literal-span raster proof

## Result

v106 changes the preferred **runtime** representation.  POSC/POSR remain useful
as correctness/intermediate formats, but the AVR does not need to composite NES
sprite rows at all.

The offline builder can render the original first-eight sprite result against
the recovered fight background, then replace only the horizontal intervals
covered by those selected sprite rows.  The scanline renderer becomes:

1. render the ordinary static/tile background;
2. when X reaches a precompiled replacement span, output the literal bytes for
   that span instead;
3. resume the background at the end of the span.

MMC2 state, CHR selection, transparency, sprite/sprite priority, sprite/background
priority, clipping and flips are all asset-build problems rather than raster-time
problems.

## ROM-free conservative proof

`tools/compile_spi_fight_literal_spans.py` does not need original CHR pixels.
For every recovered state it starts from the already-correct NES all-64 / first-8
selection in the v105 candidate compiler and treats the **entire clipped 8-pixel
rectangle** of every visible selected sprite row as literal.

This is intentionally pessimistic.  A pixel-aware finalizer may discover that
some of those pixels are transparent and can return to the normal background
path, but it can never require a wider union than this proof.

Across all 489 recovered persistent OAM states / 109,536 state-scanlines:

- maximum covered width on one line: **64 pixels**;
- maximum separate horizontal spans: **3**;
- only 20 state/scanlines need 3 spans;
- 76,009 state/scanlines contain no visible replacement span;
- worst line: one 64-pixel span;
- worst 8-bit literal encoding: **67 bytes** (`count + X + length + 64 pixels`);
- double-buffering two complete worst-case lines: **134 bytes SRAM**.

At the conservative 20-clock SPI launch-to-read spacing:

- 67 bytes = **1,340 clocks**;
- 240 visible pixels at 6 clocks/pixel = **1,440 clocks**;
- serial occupancy of visible time = **93.1%**;
- one complete Uzebox scanline = **1,820 clocks**;
- serial occupancy of the whole line = **73.6%**.

The visible-only margin is intentionally tight (100 clocks), so the final
prefetch scheduler must use porch/sync time as well as active video.  The whole
line still leaves 480 clocks before subtracting fixed sync/audio work.  v106
therefore proves storage/bandwidth shape, not yet a cycle-exact kernel core.

## POLS v1 proof format

`data/spi/fight_scanlines_literal_spans.pols` is a byte-accurate sizing stream.
Literal bytes are deterministic placeholders so stream offsets, line-buffer
sizes and parser behavior are already real.

A nonblank line is:

```
span_count
x0, length0, literal[length0]
x1, length1, literal[length1]
...
```

Blank lines retain the 1..128-line compressed run opcode used by the earlier
formats.

The complete conservative corpus is 1,288,780 stream bytes, or 1,296,628 bytes
including the state directory.  As before, a fight should load only the selected
opponent's state set rather than all 489 states.  The largest conservative
working set is Mike Tyson at 255,694 stream bytes.

## Why literal pixels are attractive

The previous four-byte POSR record still leaves the AVR responsible for turning
bitplanes into pixels and resolving overlaps/background priority.  POLS moves
all of that work offline.

The intended final literal byte can be either:

- a direct Uzebox DAC byte, for the cheapest possible replacement loop; or
- an 8-bit color token looked up through a small RAM palette table, allowing the
  original dynamic palette/outline effects without rebuilding the SPI asset.

The second option is likely preferable for Punch-Out.  A replacement pixel can
potentially use a tightly scheduled `load token -> load mapped color -> OUT`
sequence while mapper and composition logic remain absent from the raster.
The exact register/palette-table arrangement belongs in the assembly timing pass.

A 4-bit packed-token fallback would reduce the 64-pixel worst line from 67 to
35 bytes, but costs unpacking cycles.  It is retained as a bandwidth escape hatch
rather than the primary path.

## Relaxed SPI service schedule

The byte-maximum proof can be scheduled less aggressively than the raw 20-clock
SPI limit.  `tools/analyze_spi_literal_raster_schedule.py` services one sequential
SPI byte every four output pixels during active video: 60 bytes at a 24-clock
cadence.  Exhaustive scheduling of all 109,536 recovered state/scanlines shows:

- **109,512 lines** fit entirely in those 60 active-video byte slots;
- only **24 lines** exceed 60 bytes;
- each of those lines is the 67-byte maximum, requiring exactly 7 tail bytes;
- 7 tail bytes at 20 clocks/byte consume 140 of the 380 nonvisible clocks;
- the worst line therefore leaves **240 nonvisible clocks** before HSync/audio/wrapper work.

A synthetic 224-line frame in which every line is the 67-byte worst case also
passes, so this is a sustained-throughput schedule rather than an average-case
argument.  At an assumed four CPU instructions/clocks of service overhead per
active byte (`IN SPDR`, `ST X+`, `OUT SPDR`), 60 active transfers consume 240
CPU clocks and leave an average **5.00 CPU clocks/pixel** for background generation
and pixel output.  That final background/output budget is now the main assembly
problem; SPI serial bandwidth itself is no longer the dominant uncertainty.

The schedule is intentionally conservative about blank lines: it charges one
byte to every blank line even though POLS blank-run opcodes amortize one byte over
up to 128 lines.

## Background/split facts recovered while preparing v106

The public Punch-Out disassembly confirms two details useful for the next
background extractor:

- the normal PPU setup selects background pattern table `$1000`;
- the fixed-bank `$A09A` path waits for the sprite-0 hit and then writes X scroll
  from RAM `$15`, Y scroll zero, and the nametable bits from `$16` into PPUCTRL.

The active-fight startup calls `$AB58` before enabling the game engine.  We still
need the exact fight values/nametable produced by that setup from the user's
Rev-A ROM (or an equivalent exact trace); v106 does not guess them.

Reference disassembly:
`https://github.com/nmikstas/mike-tysons-punch-out-disassembly`

## New reproducible commands

```
make spi-video-spans
make host-test
```

The host test exhaustively proves the merged interval union for every recovered
state/scanline, POLS binary round trips, the 64-pixel / 3-span maxima, the
67-byte worst line, and the 134-byte double-buffer requirement.

## Next step

There are now two independent tasks that can proceed without changing the
runtime format again:

1. finish the exact fight background/scroll extraction and use it with the CHR
   ROM to fill POLS literals with final composition/color tokens;
2. build a cycle-exact 240x224 AVR raster harness around the 67-byte worst-line
   contract, including SPI service during active video/porches and the static
   background path.

The second task no longer needs to wait for every background pixel to be known,
because the worst-case sprite replacement workload is already bounded.
