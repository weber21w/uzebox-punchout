# v109 ROM-backed fight pixels

King Hippo now renders as a complete large boxer in an offline preview. This
milestone produces real pixel assets; it does not install a Uzebox video mode.

## Corrected source extraction

The original fight setup executes `$AB65 -> $AA6E` using profile RAM `$05CC`.
This sets `$80/$81/$82` to `08/01/FF` for 8x8 sprites or `10/02/FE` for 8x16
sprites. The old extraction baseline copied profile RAM but omitted this call.
Its zero vertical and tile strides collapsed poses into horizontal strips.

`extract_live_fight_graphics_states.make_memory()` now executes that ROM routine.
A signature check pins both the code and the two geometry tuples. The new
builder traces each selected opponent's original `$C550 -> $C890` sequences
afresh, using existing validated selector metadata only for command provenance.
It never obtains pixels from the historical OAM CSVs.

The historical 489-state corpus, POSL/POSC/placeholder POLS files and their
reports have not been silently replaced. Their tests remain fixture consistency
checks. Their asset maxima are not guarantees for the corrected full game.
The v107/v108 assembly experiments remain timing experiments, independently of
whether those original pose bytes were correct.

## Background and mapper reconstruction

The builder runs the original `$C118` selectors 1 and 2 with PRG bank 12 mapped,
as called by `$AB58`. They perform 2,048 writes and define both full nametables,
including attributes. `$AA0A` and the `$ABA0` setup establish vertical mirroring,
zero Y scroll, nametable 1 and X scroll `$B0` for 8x8 profiles. Their pre-split
and post-split X values are identical; no split boundary is approximated.

Each row processes all hardware-selected sprite fetches, including cropped
MMC2 helpers, then 34 logical high-table background fetches. Triggering pattern
rows read the old bank before updating the latch. First-eight selection uses
the profile's actual height. In 8x8 mode an odd tile number is an ordinary tile
number, not an 8x16 pattern-table selector.

Frame entry includes pre-render latch priming. With zero vertical scroll and
vertical mirroring, the pre-render line's 32 active background fetches traverse
row zero's logical columns 2..33. The two offscreen `$FD` tiles establish high/FD
before frame-zero prefetch. In this mode sprite/dummy fetches use the low table.
Skipping this step corrupts the first visible row when starting high/FE. Every
built state is checked with all four incoming latch combinations after priming.

Composition preserves sprite/background priority, sprite/sprite priority,
transparency, flips and the horizontal NES crop of 8 pixels per side. An opaque
sprite hidden behind the background still prevents a later sprite from showing
through it. This is tested separately from the ROM extraction.

## Outputs and reproduction

```
make spi-fight-pixels
make spi-fight-assets-test
```

Equivalent direct commands:

```
python -B tools/build_spi_fight_assets.py assets/punchout.nes
python -B tools/test_spi_fight_assets.py --rom assets/punchout.nes
python -B tools/test_spi_fight_asset_files.py
```

Use `--opponent "Glass Joe" --out build/fight-assets/glass-joe` to select another
supported profile. Supported profiles are Glass Joe, Von Kaiser, Don Flamenco 1,
King Hippo, Great Tiger and Don Flamenco 2. Other profiles fail explicitly until
their 8x16-mode split-scroll timing is traced.

Each output directory contains:

- `fight.tokens.pols`: actual NES palette-slot tokens, 0..31.
- `fight.dac.pols`: the same spans mapped to direct Uzebox 3:3:2 DAC bytes.
- `background.dac.tiles` and `background.map`: deduplicated 8x8 flash tiles
  and a 30x28 byte-index tile map, in row-major order.
- Palette files, nametables, the 34-fetch-per-row CSV, fresh OAM/dispatch traces,
  a JSON manifest and PNG previews.

State IDs are local to each opponent asset. Use its `dispatches.csv` to resolve
them; do not substitute the historical global IDs.

The POLS v1 wire layout is unchanged. Header flag `0x10` identifies palette
tokens and `0x20` direct DAC pixels; placeholder flag `0x01` is clear. Flag `0x40`
marks pixel trimming. The builder removes unchanged span ends and empty spans
without increasing span count. It compares palette-slot tokens, preserving
differences that may become visible after palette changes. Interior holes retain
their correctly composed background pixels. Full-rectangle flag `0x02` is clear.

King Hippo's 43 rebuilt states require at most two spans, 54 literal pixels and
57 encoded bytes on a line after trimming. His stream payload shrank from
151,438 to 116,937 bytes; the complete DAC POLS including its directory is
117,649 bytes. That file fits in 128 KiB by itself. Common moving layers and
other SPI consumers still need their own storage budget. The setup background
uses 92 tiles (5,888 bytes) plus an 840-byte tile map.

## Validation and remaining integration

Every generated frame is reconstructed independently from the background and
its decoded POLS spans and compared with the compositor, in both token and DAC
form. Asset-file validation checks directories, span limits, palettes, tile maps
and actual corrected shapes in the v108 six-clock instruction model.

The 2026-10-08 run built and checked 228 states / 51,072 scanlines across the six
supported profiles. All 1,377 distinct trimmed shapes passed the specialized
instruction interpreter with a conservative 67-byte prefetch. The worst body
took 1,587 clocks, leaving 233 before wrapper work. This still excludes runtime
dispatch, so it does not establish a finished kernel's timing.

| Profile | Rebuilt states | Maximum line bytes | DAC POLS file bytes |
| --- | ---: | ---: | ---: |
| Glass Joe | 42 | 36 | 70,370 |
| Von Kaiser | 31 | 42 | 47,133 |
| Don Flamenco 1 | 36 | 36 | 56,257 |
| King Hippo | 43 | 57 | 117,649 |
| Great Tiger | 40 | 42 | 64,738 |
| Don Flamenco 2 | 36 | 36 | 56,257 |

The preview includes the normal setup HUD; live score/health/timer patches and
Mac/referee/effect composition remain open. Direct DAC assets use the initial
palette, so palette animation needs conversion/update support. RGB previews and
DAC quantization use the project's approximate reference NES palette.

Runtime span dispatch, a bounded runtime stream reader, SPI buffer preparation,
the HSync/audio/controller wrapper, full SRAM/flash fit and AVR/hardware execution
remain unfinished. The runtime stream reader originally considered for this
pass was deferred when the supplied ROM exposed the prerequisite geometry bugs.
