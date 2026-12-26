# Palette extraction notes

## Scope

v94 extracts the exact byte data loaded into NES palette RAM for each confirmed
fight and the two 11-byte patch variants used by the opponent-presentation table.
It does not attempt to claim one universally correct RGB rendering of the NES
colors; preview RGB values are only a practical visualization aid.

## Fight loader chain

The opponent-selection layer provides:

- `$0002`: PRG body-bank selector;
- `$0003`: matchup/header offset (`$00`, `$10`, `$20`, `$30`, or `$40`).

The relevant fixed-bank sequence is:

```text
$AC22  JSR $AA48       map bank selected by $0002 at CPU $8000-$9FFF
$AF5B  CLC
$AF5C  LDA #$06
$AF5E  ADC $03
$AF60  TAX             X = matchup offset + $06
$AF61  JSR $BF9E       read 16-bit pointer from the mapped opponent header
$AF64  JSR $BED9       copy 32 bytes to $0480-$049F
```

`$AF0B` later writes those 32 bytes to PPU `$3F00-$3F1F`. The extractor validates
the Rev-A opcode signatures before trusting any pointer.

## Extracted fight profiles

The generated CSV contains 15 rows:

- raw matches `$00-$0D`: the complete main fight order;
- raw match `$13`: the Bald Bull attract/demo setup.

Each row records the body bank, matchup offset, pointer, raw bytes, six-bit NES
indices, distinct-color counts, and an approximate Uzebox RRRGGGBB conversion set.
All 15 full palettes are byte-distinct.

## NES high-bit palette values

Several source tables store values such as `$8F`. PPU palette RAM keeps only the
low six bits, so `$8F` displays as `$0F`. The high bit is nevertheless preserved in
`raw_*` CSV columns because the original palette/fade code may use negative values
as update sentinels. The corresponding `nes_*` columns show the actual six-bit
palette index written to the PPU.

## Presentation patches

The bank-9 presentation profile record contains palette pointers at offsets `+$0A`
and `+$0C`. Two confirmed call paths select those variants and use `$BEC9` to copy
11 bytes into `$048D-$0497` (PPU `$3F0D-$3F17`). Both variants are emitted in
`docs/opponent_presentation_palette_patches.csv` for all 16 profile indices.

## Uzebox palette implications

The exact fight palettes use 9-12 unique masked NES indices. A simple nearest
3:3:2 conversion retains the same upper bound. Consequently, the gameplay palette
fits inside Mode 13's 15 usable colors with several slots left for shared effects or
UI accents. Final conversion should still optimize perceptually rather than simply
accepting the automated nearest 3:3:2 values.

This result applies to the core fight palettes. Menus, portraits, intermissions,
and other scenes may use different palette sets and should be analyzed separately.

## Reproduction

```sh
python3 tools/extract_palette_profiles.py \
  "Mike Tyson's Punch-Out!! (USA) (Rev-A).nes" \
  --fight-csv docs/fight_palette_profiles.csv \
  --presentation-csv docs/opponent_presentation_palette_patches.csv \
  --summary docs/palette_profiles_summary.txt \
  --preview-dir build/palette_preview
```

The ROM is an input only and is not copied into the project or output archive.
