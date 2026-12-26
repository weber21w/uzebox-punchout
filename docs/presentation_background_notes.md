# Opponent-presentation background/PPU command notes

## Confirmed call path

The 16-byte bank-9 presentation record contains its background pointer table at
offset `+$00`. During `$BCBE` setup, the record is copied to `$06E0-$06EF`, then
the fixed bank invokes the PPU command interpreter as follows:

```text
$BD1B  A=$01 -> $C105                 always
$BD20  A=$02 -> $C105 when $03D1>=2  optional overlay
$BD2C  A=$03 -> $C105                 always
```

`$C105` doubles the selector, indexes the pointer table through `$06E0/$06E1`,
and executes the compressed command blocks at `$C140-$C247`. The v96 extractor
runs that original code with a small 6502 interpreter and emulated `$2002/$2006/
$2007` behavior. It does not reimplement the compressed format heuristically.

## Extracted data

The pass exports:

- `docs/presentation_background_profiles.csv`: one summary row per profile;
- `docs/presentation_background_ppu_writes.csv`: every exact PPU write in order;
- `docs/presentation_backgrounds_summary.txt`: canonical-group summary;
- private background-only and background-plus-OAM previews.

Across all 16 records the interpreter produces 942 exact PPU writes. The 11
canonical asset groups finish with 28-110 visible profile-specific nametable
tiles each. All profile regions occupy approximately X=160-239 and Y=32-127,
which matches the opponent portrait area of the presentation screen.

## CHR and palette interpretation

The profile-specific background tiles use the initial low/FE MMC2 bank written
to `$C000`. The records do not include `$FD/$FE` latch-trigger tiles, so the
portrait data is rendered from the FE-selected bank listed in each profile.

The presentation palette patch begins at `$3F0D`:

- `$3F0D-$3F0F`: background palette 3 colors 1-3;
- `$3F11-$3F17`: sprite palettes used by the OAM overlays.

The universal background color at `$3F00` and the common presentation frame are
loaded by the larger setup before/around `$BCBE`; they are not owned by profile
`+$00`. Private v96 previews therefore keep pixel value zero transparent over a
checkerboard. The nonzero portrait colors and OAM colors are exact NES palette
lookups from the selected A/B patch.

## Composite result

Combining the v96 background tiles with the exact v95 OAM expansion produces
recognizable opponent portraits and animation overlays. This confirms the
profile division:

- `+$00`: compressed PPU/nametable portrait body;
- `+$02`: two moving OAM overlay poses;
- `+$0A/+$0C`: presentation palette variants;
- `+$0E/+$0F`: initial high/FE and low/FE MMC2 banks.

Selector 2 remains conditional on `$03D1>=2`. The private montage applies all
three selectors to expose the maximum decoded art; runtime scene reconstruction
must preserve the original condition.

## Remaining presentation work

The opponent-specific portrait layer is structurally decoded. A completely
faithful full-screen presentation still needs the common frame/text/background
commands issued before and after `$BCBE`, the exact universal/base palette state,
scroll state, and scene timing. Those tasks are separate from the profile assets
and no longer block live-fight graphics extraction.
