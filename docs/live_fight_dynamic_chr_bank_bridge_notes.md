# Persistent live-fight MMC2 CHR-bank bridge (v102)

## Proven ownership

The fixed-bank `$C890` live-fight renderer can execute a record command at
`$D29B-$D2A0` that copies one record byte into zero-page shadow `$A9`. The next
NMI writes `$A9` to MMC2 register `$C000`, selecting the low-pattern-table FE
4 KiB CHR bank. Active-fight setup initializes this shadow to `$05`.

High-pattern-table FE shadow `$69` is separate. It remains `$1D` in all 556
valid selector probes and all committed ordered baseline states in this pass.

## `$A0` path split

`$C890` begins by copying `$A0` to X and branching on its sign:

```text
$A0 == $00          no renderer call
$A0 & $80 != 0      full record path, including the CHR-command stage
$A0 != $00 positive reduced path, which skips the CHR-command stage
```

Therefore a bank action is not a stateless `(profile,$A1)` property. A selector
can set a bank when `$A0=$80` and preserve the current bank when `$A0=$01`.
The generated bridge first resolves the selector's negative-path action, then
forces the effective action to keep for positive nonzero `$A0`.

## Selector classification

`tools/extract_live_fight_graphics_selector_maps.py` executes every renderer-
valid selector twice on the negative-`$A0` path, once with incoming `$A9=$05`
and once with `$A9=$06`:

- equal outputs classify an explicit set and retain the MMC2-masked bank;
- unchanged `$05/$06` outputs classify a persistent keep;
- any other transform is rejected as unsupported.

The 556 valid selectors comprise 397 sets and 159 keeps. Explicit negative-path
set values are `$00` and every bank from `$08` through `$1F`. Seven invalid
table holes remain unresolved as before.

The selector CSV names these columns
`chr_low_fe_action_a0_negative` and
`chr_low_fe_bank_a0_negative` so their scope is explicit.

## Ordered result

The v101 ordered corpus now commits `$A9/$69` alongside OAM. Among its 939
selector-validated `$C890` calls:

| Effective action | Dispatches |
|---|---:|
| Set low FE bank | 435 |
| Keep previous low FE bank | 504 |

The resulting validated low FE banks are `$05` and `$08-$1F`. `$05` is the
reset value retained by keep paths; the valid `$00`-setting selectors do not
occur in this deterministic ordered baseline. The one Mike Tyson out-of-map
artifact changes `$0B` to `$0A` and remains explicitly unvalidated.

`docs/live_fight_stream_oam_sequences.csv` records before/after raw `$A9`, the
MMC2-masked bank, effective action, and `$69`. The state catalog records each
unique `(256-byte OAM, raw $A9, raw $69)` tuple; it still contains 489 states
including reset.

## Runtime representation

`PO_FightGraphicsState.chr_low_fe_bank` starts at `$05`. Applying a binding:

- replaces it for an effective set action;
- retains it for negative-path record keeps and all positive nonzero `$A0`;
- retains it for no-write, unproven, and unresolved-selector results.

`PunchOutRenderState.fight_graphics_chr_low_fe_bank` publishes the current
value to the renderer/debug layer. This is bank-selection state, not converted
CHR graphics or a finished opponent frame.

## Validation and boundary

`make host-test` checks all 556 selector actions, both `$A0` paths, ordered bank
continuity, all 435/504 effective actions, all 25 resulting banks, invariant
`$69=$1D`, generated freshness, and warning-clean host compilation.

This pass does not yet convert the selected low-pattern CHR banks into Uzebox
tiles or reconstruct the ring/HUD nametable. It also does not compose the
common Mac, referee, and conditional effect OAM contributors around the proven
opponent sequence.
