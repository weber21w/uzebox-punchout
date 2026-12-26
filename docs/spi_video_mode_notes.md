# Punch-Out SPI scanline video mode (v104 structural proof)

## Why a normal SPI framebuffer is a poor fit

A 240x224 2-bpp framebuffer is 13,440 bytes. Streaming it is possible in raw
bandwidth terms, but updating large moving fighters while the video core owns
SPI would leave too little useful bus time and would throw away the structure
already recovered from the NES renderer.

Punch-Out has a better property to exploit: its fight graphics are already an
OAM/CHR composition, and NES sprite evaluation renders only the first eight
in-range sprites on a scanline. The extracted persistent fight OAM corpus can
therefore be reduced to a hard, bounded scanline workload.

## Proposed mode: tiled BG + SPI sprite-row display lists

Target raster:

- 240x224, matching the useful Mode-3-sized Uzebox viewport;
- 6 CPU clocks per pixel at 28.63636 MHz;
- 1,440 visible clocks inside the existing 1,820-clock line budget;
- crop the NES source by 8 pixels on each side instead of rescaling 256 -> 240.

The renderer has two independent layers.

### 1. Background layer: local/flash tiles

The ring, ropes, crowd/HUD, timer, score, and other fight background graphics
should remain an ordinary 8x8 tile plane. They change rarely and do not justify
SPI pixel streaming.

The preferred first implementation is:

- 30x28 tile viewport;
- one compact tile descriptor per cell;
- fight-common background tile graphics in AVR flash;
- palette selection packed into the descriptor when the fight background can
  be kept to <=64 tiles (`6-bit tile + 2-bit palette`);
- if more than 64 background tiles are genuinely needed, split the screen into
  fixed regions/banks instead of immediately widening every VRAM entry.

This preserves fast deterministic background rendering and leaves SPI bandwidth
for the graphics that actually need external storage.

### 2. Dynamic layer: SPI scanline sprite records

Do **not** make the active renderer chase NES OAM records, CHR banks, and tile
indices independently. At asset-build/load time, compile every recovered pose
state into scanline records.

The preferred record is four bytes:

```
byte 0  X position (NES X minus 8-pixel crop)
byte 1  palette/priority/flip flags
byte 2  packed 2-bpp pixels 0..3
byte 3  packed 2-bpp pixels 4..7
```

Each scanline list contains at most eight records and is already in NES OAM
priority order. A critical v104 correction is that the first-eight evaluation
must scan **all OAM entries 0..63**. Punch-Out installs three MMC2 latch-control
sprites at OAM 0..2. They are not visually emitted by this mode, but they still
consume hardware sprite slots. Filtering them before evaluation changes the
eighth visible sprite on 2,183 recovered state/scanline combinations. v104
therefore selects the hardware first eight first, then removes OAM 0..2 and
horizontally cropped records.

Transparent source value 0 will be skipped once CHR rows are resolved. The
structural proof currently retains tile/row metadata instead of ROM pixels.

For a 16-pixel-high NES sprite, the asset compiler emits the correct row into
each affected line list. H/V flips and the current MMC2 CHR bank are resolved
when the list is generated, not during the raster.

The encoded stream adds one control byte to a nonblank line, so the true
worst-case transfer is 33 bytes (`1 + 8*4`). At the conservative 20-clock
launch-to-read spacing that occupies 660 clocks of serial transfer time. This
should **not** be treated as 660 clocks of exclusive CPU work: the AVR SPI
shifter runs while the video core performs useful instructions.

The preferred pipeline is one-line lookahead. Two 33-byte SRAM buffers alternate:
while line N is rendered from one buffer, SPI sequentially fetches line N+1 into
the other. A 1,440-clock visible interval can sustain about 72 bytes at the
conservative 20-clock cadence, more than twice the 33-byte worst case. The first
visible line is primed during vertical blank. This removes same-line fetch
latency even for a sprite beginning at the left edge.

## Why this is unusually well matched to Punch-Out

The v102 extraction already gives us:

- 489 exact persistent live-fight OAM states;
- exact low/high MMC2 CHR-bank state;
- exact palettes;
- exact selector -> pose state transitions;
- OAM ordering, attributes, flips, and priority.

That means the custom mode does not need a generic sprite engine. We can compile
those exact states into a much cheaper raster representation while keeping the
C fight logic and selector bridge unchanged.

## Runtime state model

The fight core should publish a small renderer state ID rather than redraw a
framebuffer. A pose/state change updates the active SPI display-list base.
No-write frame commands retain the previous display-list base, matching the
existing persistent graphics semantics.

Mac, referee, stars, impact effects, and other common OAM layers should use the
same record format. They can be composed as separate small scanline streams and
merged in original OAM priority order. If necessary, a build-time tool can
pre-compose common opponent+Mac combinations later, but that should not be the
first implementation.

## SPI RAM layout

A practical initial external layout is deliberately sequential rather than a
224-entry random-access line table:

```
[state directory]
  state -> stream base/size + CHR state metadata

[state 0 scanline stream]
  blank-run or count, records...
[state 1 scanline stream]
  blank-run or count, records...
...

[future presentation/cutscene assets]
```

`0x01..0x08` encode one nonblank line's record count. `0x80..0xFF` encode a
1..128-line blank run. The current 489-state corpus occupies 815,517 stream
bytes, or 823,365 bytes including the 16-byte/state directory. Sequential
parsing avoids an SPI seek on every raster line and still fits comfortably in a
2 MB external RAM target. Cross-state/dictionary compression can be explored
later only if capacity becomes more valuable than deterministic access.

## Important implementation rule

SPI ownership during visible video must remain deterministic. Gameplay code
must not touch SPI while the raster is active. The fight renderer changes only
base pointers/state IDs during the frame; larger asset uploads happen during
initialization, between scenes, or through an explicitly scheduled safe window.

## v104 implementation status

Completed in this pass:

1. Correct all-64 OAM first-eight evaluation, including latch sprites 0..2.
2. Offline compilation of all 489 recovered states into 224-line sequential
   structural streams.
3. Blank-run compression and a versioned POSL binary/state directory.
4. Exhaustive ROM-free round-trip tests over all 109,536 state/line pairs and
   all 195,226 emitted records.
5. A host structural coverage compositor for crop/order/parser inspection.
6. One-line-lookahead/double-buffer raster plan (66 bytes SRAM).

Next implementation milestone:

- resolve actual CHR row bytes from a user-supplied Rev-A ROM while faithfully
  modeling the MMC2 latch-control sprites;
- replace structural `tile,row` bytes with final `plane0,plane1` bytes;
- write a minimal AVR timing harness that outputs a fixed flash-tile background
  while double-buffering one selected SPI sprite stream;
- measure whether the background loop leaves enough instruction slots to service
  SPI at the required worst-case cadence before integrating the game core.

Regenerate/validate the current assets with:

```
python3 tools/compile_spi_fight_scanlines.py
python3 tools/analyze_spi_video_mode.py
python3 tools/test_spi_fight_scanlines.py
python3 tools/render_spi_fight_reference.py --state 10
```
