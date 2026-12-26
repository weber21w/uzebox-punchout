# Complete live-fight selector maps (v100)

## Scope

v99 could resolve only the 68 profile-local `$A1` values observed in the 90
graphics-writing first dispatches. Live `$C550` streams can emit other values
after startup, including family-1 transforms and later family-2 overlays. v100
extracts the complete selector tables behind every confirmed Rev-A fight
profile and makes the validated result available to the C runtime.

## Extraction

`tools/extract_live_fight_graphics_selector_maps.py` starts from each opponent
header's graphics root and its three pointer families:

- family 0 (`$A1=$00-$7E`): full expansion;
- family 1 (`$A1=$80-$BE`): relative transform;
- family 2 (`$A1=$C0-$FE`): relative/overlay record.

Family-0 and family-1 lengths are exact because their next family pointers
bound the tables. Family 2 stops at the first pointer outside the mapped
`$8000-$9FFF` body-bank window. Every in-range candidate then runs through the
original fixed-bank `$C890` code with a 400,000-instruction guard. A selector is
usable only when the original routine returns and consumes `$A0`.

v102 additionally runs every valid selector twice on the negative-`$A0` path,
with incoming `$A9=$05` and `$06`. This classifies 397 selectors that explicitly
set the low-pattern FE bank and 159 that preserve it. The CSV fields are named
`chr_low_fe_action_a0_negative` and `chr_low_fe_bank_a0_negative`; positive
nonzero `$A0` bypasses this record-command stage and is always a keep.

The extraction result is:

| Item | Count |
|---|---:|
| Fight profile keys | 15 |
| Shared graphics maps | 11 |
| Candidate selector slots | 563 |
| Renderer-valid selectors | 556 |
| Invalid/non-renderer holes | 7 |
| Valid family-0 selectors | 428 |
| Valid family-1 selectors | 28 |
| Valid family-2 selectors | 100 |

The extractor also cross-checks all 90 graphics-writing first-dispatch rows
against the expanded maps. Family and pose-record pointers match exactly.

Generated metadata:

- `docs/live_fight_graphics_selector_profiles.csv`
- `docs/live_fight_graphics_selectors.csv`
- `docs/live_fight_graphics_selectors_summary.txt`

## Runtime representation

The 15 `(body bank, matchup)` keys alias 11 shared graphics maps. Each map stores
three start/count pairs into one dense 563-entry pose-pointer array. `$A1`
selects its family by range and its slot by dividing the family-relative offset
by two. Odd values, values beyond a family count, invalid table holes, and
unknown profiles return `PO_FIGHT_GFX_RESULT_UNRESOLVED_SELECTOR`.

Two renderer-valid records resolve to pose pointer `$0000`, so zero cannot be an
invalid marker. The generated table uses `$FFFF`, which is outside every mapped
body-bank window, for the seven explicit holes.

All prior persistence rules remain unchanged. Only `UPDATED` replaces the
active graphics binding; `NO_WRITE`, `UNPROVEN`, and `UNRESOLVED_SELECTOR`
retain the last valid pose and live state bytes.

The v102 runtime stores a parallel negative-path bank-action byte for every
selector slot. `PO_FightGraphics_LookupState()` converts that action to keep
when `$A0` is positive, and `PO_FightGraphics_ApplyState()` updates the
persistent bank only for an effective set.

## Validation

`make host-test` verifies:

- all 167 proven first-dispatch bindings (90 updates and 77 no-writes);
- all 556 unique valid map selectors;
- 769 valid selector lookups after expanding shared maps across profile aliases;
- all nine invalid-hole lookups after those same aliases;
- odd, out-of-range, and unknown-profile rejection;
- raw `$A0/$A1/$B0/$B1` propagation and persistent-state behavior;
- all 397/159 negative-path bank actions and the positive-`$A0` keep override;
- generated-file freshness and warning-clean compilation of every C source.

Reproduce the ROM extraction from the project root with:

```sh
python3 tools/extract_live_fight_graphics_selector_maps.py \
  "Mike Tyson's Punch-Out!! (USA) (Rev-A).nes"
```

The available development environment does not include `avr-gcc`, so AVR
flash, link, RAM, and cycle measurements remain a device-toolchain task.

## Remaining graphics work

The selector corpus and its low-pattern FE bank actions are complete for the
discovered profile tables, but a pose record is still only one contributor to
persistent OAM. Complete frames require the common Mac, opponent, referee, and
effect builders to execute in original per-frame order. CHR tile conversion,
ring/HUD reconstruction, asset placement, and the final Uzebox renderer also
remain open.
