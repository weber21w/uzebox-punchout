# MMC2 CHR register notes

## Register roles

| CPU write register | PPU half | Latch state | CHR bank selected |
|---|---:|---:|---:|
| `$B000` | `$0000-$0FFF` | `$FD` | low 5 bits of value |
| `$C000` | `$0000-$0FFF` | `$FE` | low 5 bits of value |
| `$D000` | `$1000-$1FFF` | `$FD` | low 5 bits of value |
| `$E000` | `$1000-$1FFF` | `$FE` | low 5 bits of value |

PPU accesses to MMC2 latch addresses can switch between the FD and FE register for
each pattern-table half during rendering. A frame may therefore use four configured
4 KiB banks rather than one conventional fixed 8 KiB CHR pair.

## Confirmed `$BF55` helper

```text
$BF55  STA $E000    ; A -> high pattern table, FE latch
$BF58  LDA #$00
$BF5A  STA $D000    ; 0 -> high pattern table, FD latch
$BF5D  STX $B000    ; X -> low pattern table, FD latch
$BF60  STX $C000    ; X -> low pattern table, FE latch
$BF63  STX $00A9    ; low FE-bank shadow
$BF65  RTS
```

## Resolved live-fight setup

The `$AB58` fight initialization path calls `$AF43`, then loads X with `$05`, then
calls `$BF55` at `$AB90`. `$AF43` copies source bytes from `$AF4F` down to Y=0;
the final load leaves A equal to `$AF4F[0]`, which is `$5D`.

MMC2 masks that write to five bits, giving:

```text
$B000 = 05
$C000 = 05
$D000 = 00
$E000 = 1D
```

This is a high-confidence active-fight quartet, not merely an inferred immediate
pair. The audit tool's older blank A value at `$AB90` was conservative because the
value crosses the `$AF43` subroutine boundary.

## Fixed setup catalog

`tools/trace_mmc2_scene_setups.py` verifies ROM signatures and records final
quartets, including post-helper overrides. The fixed rows currently reduce to ten
unique quartets. Notable cases include:

- `$B674`: helper gives `08/08/00/07`, then `$B679` overrides `$B000` to `$04`,
  producing `04/08/00/07`.
- `$B90C`: helper gives `01/01/00/03`, then `$B90F` writes A (`$03`) to `$B000`,
  producing `03/01/00/03`.
- `$B96E`: X is `$04` normally or `$07` when `$03D3==$02`, producing one of two
  confirmed quartets.
- `$BD49`: writes the all-zero `00/00/00/00` setup.

See `docs/mmc2_scene_setups.csv` and `docs/mmc2_scene_setups_summary.txt`.

## Presentation profile loader

`$BCBE` copies one of 16 bank-9 records into `$06E0-$06EF`. `$BD03-$BD18` then
programs:

```text
$B000 = 05
$C000 = $06EF
$D000 = 00
$E000 = $06EE
$A9   = $06EF
```

The records contain 11 unique pointer/CHR/OAM asset groups and five alias variants.
Current evidence identifies this as an opponent-presentation/intro profile table;
it should not be used as the active-fight opponent bank map without additional
caller evidence. See `docs/opponent_presentation_graphics_profiles.csv`.

## NMI dynamic writes

- `$A5D7`: `$A9 -> $C000` when the NMI path enables the low-table FE restore.
- `$A5E7`: `$69 -> $E000` while request `$60` is active/nonnegative.
- Bank-11 token `$FD` reads the following stream byte into `$69`, establishing a
  data-driven high-table FE-bank switch.

These dynamic paths are now the next major obstacle to assembling individual fight poses. The initial `05/05/00/1D` quartet and exact fight palettes are known, but the active FE banks may change as animation/audio-display streams run. OAM/metasprite reconstruction must therefore retain the per-frame bank state rather than assuming one static quartet for an entire bout.

## Reproduction

```sh
python3 tools/audit_mmc2_chr_writes.py \
  "Mike Tyson's Punch-Out!! (USA) (Rev-A).nes" \
  --csv docs/mmc2_chr_register_write_audit.csv

python3 tools/trace_mmc2_scene_setups.py \
  "Mike Tyson's Punch-Out!! (USA) (Rev-A).nes" \
  --csv docs/mmc2_scene_setups.csv \
  --summary docs/mmc2_scene_setups_summary.txt

python3 tools/extract_opponent_presentation_profiles.py \
  "Mike Tyson's Punch-Out!! (USA) (Rev-A).nes" \
  --csv docs/opponent_presentation_graphics_profiles.csv \
  --summary docs/opponent_presentation_graphics_profiles_summary.txt

python3 tools/extract_palette_profiles.py \
  "Mike Tyson's Punch-Out!! (USA) (Rev-A).nes" \
  --fight-csv docs/fight_palette_profiles.csv \
  --presentation-csv docs/opponent_presentation_palette_patches.csv \
  --summary docs/palette_profiles_summary.txt
```

The raw write audit intentionally labels absolute-store matches as candidates.
`trace_mmc2_scene_setups.py` is stricter: it validates the expected Rev-A byte
sequences before emitting resolved setup metadata.
