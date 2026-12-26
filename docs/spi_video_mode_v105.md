# Punch-Out SPI video mode — v105 latch-aware design

## Result

v105 closes the largest correctness gap left by the v104 structural proof:
MMC2 CHR selection cannot be resolved from the persistent OAM state alone.
Punch-Out deliberately drives the mapper from both sprite and background
pattern fetches.  The production video mode therefore uses a two-stage asset
pipeline rather than approximating the latch state.

The important outcome is that the Uzebox raster itself still does **not** need
to emulate MMC2.  Mapper behavior is replayed offline when assets are built.

## Stage A: POSC latch-candidate stream

`tools/compile_spi_fight_latch_candidates.py` compiles all 489 recovered OAM
states to `data/spi/fight_scanlines_latch_candidates.posc`.

A record is six bytes:

```
source_x
flags
FD candidate bank
FE candidate bank
tile
resolved 8x16 row
```

The flags carry:

- sprite palette 0..3;
- behind-background priority;
- low/high pattern-table half;
- post-fetch latch action: none / FD / FE;
- visible-vs-control-only status;
- source horizontal flip.

This is deliberately the same width as the ROM-finalized candidate form:

```
source_x
flags
FD plane0
FD plane1
FE plane0
FE plane1
```

so replacing bank/tile metadata with real pixel rows changes no stream offsets
or SPI timing.

### Exact sprite-fetch behavior represented

The compiler now models these hardware details:

1. all 64 OAM entries are evaluated before the first-eight limit is applied;
2. an invisible/cropped sprite is retained if its pattern fetch toggles MMC2;
3. a triggering row is read from the **old** bank and the latch changes only
   after that row fetch;
4. on MMC2, low-table triggers are only `$0FD8` and `$0FE8`;
5. high-table triggers cover `$1FD8-$1FDF` and `$1FE8-$1FEF`.

The three fixed first OAM entries are byte-identical in all 489 recovered states:

```
5D 00 20 FC
00 FD 20 00
00 FE 20 00
```

The `$FE` control sprite supplies a low-table FE trigger at the top of the
frame, and the `$FD` sprite supplies high-table FD triggers when its lower 8x8
half is fetched.  They are not drawn by the Uzebox mode, but their mapper side
effects cannot be discarded.

## POSC corpus measurements

Across the complete recovered corpus:

- 489 OAM states;
- 109,536 state/scanline combinations;
- 195,226 visible sprite-row records;
- 4,401 additional invisible latch-control records;
- 199,627 total encoded records;
- 1,237,596 compressed stream bytes;
- 1,245,444 bytes including the state directory;
- maximum 8 encoded records on a scanline.

Worst-case line payload is:

```
1 control byte + 8 * 6-byte records = 49 bytes
```

At the conservative 20-clock SPI cadence this is 980 serial clocks.  A
240-pixel visible interval at 6 clocks/pixel is 1,440 clocks, so the candidate
fallback consumes 68.1% of the visible interval's serial capacity.  Double
buffering requires 98 SRAM bytes.

This format fits a 2 MiB SPI part, but it is a correctness/fallback format, not
the desired final raster representation.

## Stage B: exact background latch schedule

Punch-Out uses blank `$FD/$FE` background tiles to change MMC2 banks on the
fight screen.  Correct emulation must include the PPU's off-screen pattern
fetches as well as visible tile columns.

`tools/resolve_spi_fight_with_bg_latches.py` accepts an extracted background
fetch CSV containing exactly 34 logical pattern-tile fetches for every visible
scanline:

```
scanline,fetch_index,tile,fine_y,pattern_table
```

`fetch_index` is 0..33 in logical left-to-right order.

For mapper-latch purposes, the PPU sequence can be represented as:

```
sprite fetches for line y
34 logical background fetches for line y
sprite fetches for line y+1
```

The first two background tiles were physically prefetched at the end of the
previous PPU scanline and the remaining 32 are fetched while line y is being
rendered, but no sprite pattern fetch occurs between those pieces.  Grouping
the 34 logical fetches this way therefore preserves latch ordering.

`tools/test_mmc2_latch_schedule.py` includes a regression proving that fetch
#33 can change the latch; omitting the two off-screen PPU fetches is not valid.

## Stage C: POSR final raster stream

Once the fight background's exact fetch schedule is extracted, the resolver can
choose the actual FD/FE pixel row for each visible sprite fetch and discard all
mapper-only control records.

Final POSR record:

```
source_x
palette/priority flags
plane0
plane1
```

This returns to the v104 four-byte target:

```
1 control byte + 8 * 4-byte rows = 33 bytes worst case
```

The raster sees only final pixels.  It does not know about NES tile numbers,
MMC2 banks, FD/FE latches, or CHR addressing.

Horizontal flip is also applied offline so no bit reversal is required in the
cycle-critical renderer.

## Per-bout loading instead of all-opponent residency

The 489 states are the union of all recovered opponents and should not all be
loaded for a fight.  The v105 compiler derives the unique state set for each
bout from `live_fight_stream_oam_sequences.csv` and always includes reset state
0.

Largest POSC stream working sets currently are:

```
Mike Tyson       68 states  255,923 bytes
Piston Honda 2   64 states  216,953 bytes
Piston Honda 1   62 states  207,787 bytes
Soda Popinski    52 states  188,291 bytes
Super Macho Man  52 states  167,770 bytes
```

Several early opponents need only about 25-35 KiB.  Therefore even the robust
six-byte candidate representation can be loaded per bout instead of consuming
1.25 MiB permanently.  The resolved four-byte representation will be smaller.

The exact per-profile measurements are generated in
`docs/spi_fight_latch_candidate_profiles.csv`.

## ROM-backed tools

The source package intentionally contains no original CHR-ROM pixels.

With the user's own mapper-9 Rev-A ROM:

```
python3 tools/finalize_spi_fight_pixels.py \
  "Mike Tyson's Punch-Out!! (USA) (Rev-A).nes"
```

creates a same-size dual-candidate pixel POSP file.

After an exact fight-background fetch schedule has been extracted:

```
python3 tools/resolve_spi_fight_with_bg_latches.py \
  "Mike Tyson's Punch-Out!! (USA) (Rev-A).nes" \
  build/fight_bg_fetches.csv \
  --prove-initial-independent
```

can produce the four-byte POSR asset.  `--prove-initial-independent` tests all
four possible incoming low/high latch pairs and refuses to claim a state is
self-contained if visible pixels still depend on the preceding frame's latch
state.

## Next implementation step

The next concrete extraction task is the live-fight background/scroll state:

1. recover the ring/HUD nametable and attribute state;
2. recover PPUCTRL pattern-table selection and fine/coarse scroll for the fight;
3. generate the 34 pattern fetches for each output scanline, including the two
   normally off-screen fetches;
4. run the POSR resolver and check whether every recovered OAM state becomes
   independent of the incoming frame latch state;
5. use the resulting exact four-byte rows for the AVR timing harness.

This is preferable to writing the raster assembly now because it fixes the
bytes the raster must consume before cycle scheduling is frozen.
