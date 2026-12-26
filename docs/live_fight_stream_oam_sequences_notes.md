# Ordered live-fight stream/OAM sequences (v101)

**Historical OAM snapshot:** v109 discovered that the original extractor left
`$80/$81/$82` zero instead of running `$AA6E`. The committed v101/v102 OAM CSVs
therefore contain collapsed geometry/tile stepping. Selector and command-stream
provenance remains useful, but these OAM bytes must not be used as final graphics.
`make_memory()` now performs the missing initialization; re-extraction changes
the state corpus. The v109 asset builder creates fresh per-opponent OAM traces
from the local ROM under `build/fight-assets`, with local state IDs.

## Scope

v101 moves beyond first-dispatch pose selection and records the ordered OAM
effects of every currently proven `$C550` frame-command stream. Each binding is
started from its exact Rev-A fight profile and reset OAM baseline. The extractor
then repeats this original-code path:

```text
current ($94/$95,$93) command cursor
  -> original $C550 dispatcher
  -> record $92 and $A0/$A1/$B0/$B1
  -> if $A0 != 0, original $C890 renderer
  -> preserve the resulting 256-byte OAM and $A9/$69 for the next command
```

A trace stops before executing the first repeated command cursor. This yields
one reachable control-flow cycle without guessing how many display frames each
`$92` delay represents.

## Result

| Item | Count |
|---|---:|
| Proven frame-code/stream bindings | 167 |
| Complete baseline command cycles | 164 |
| Baseline-state-dependent stops | 3 |
| Ordered `$C550` dispatches | 1,412 |
| Dispatches that invoke `$C890` | 940 |
| Selector-map-validated renderer calls | 939 |
| Labeled out-of-map baseline artifacts | 1 |
| Unique post-render 256-byte OAM states | 488 |
| Exact OAM + FE-bank states including reset | 489 |
| Validated low FE bank sets | 435 |
| Validated low FE bank keeps | 504 |
| Maximum dispatches in one trace | 28 |

The 940 renderer calls comprise 477 family-0 full expansions, 63 family-1
relative transforms, and 400 family-2 relative/overlay operations. This is the
first committed corpus that preserves their order and applies relative records
to the OAM produced by earlier commands.

v102 extends the state identity to `(OAM,$A9,$69)`. The 939 validated calls
resolve to 435 effective low-pattern FE bank sets and 504 keeps. Negative `$A0`
uses the selector record action, while positive nonzero `$A0` always keeps the
bank because `$C890` bypasses the record CHR-command stage. Resulting banks are
`$05` and `$08-$1F`; `$69` remains `$1D`.

## Baseline-dependent paths

Three frame `$1B` bindings share stream `$8DAE` and branch on live combat state
that is intentionally unset in the deterministic reset/profile baseline:

- Mike Tyson stops after `$C550` follows the baseline branch to `$0000`.
- Piston Honda 1 stops when the baseline path selects an invalid `$FA` record
  and `$C890` reaches its instruction guard.
- Piston Honda 2 stops at the same `$FA` renderer guard.

Mike Tyson's baseline path invokes `$C890` once with `$A1=$FA` before the later
control-flow stop. The zero-filled RAM happens to let that raw call return, but
`$FA` is outside the profile's validated selector map. The dispatch is retained
as an observed baseline artifact and is not presented as a valid pose record.
The other 939 successful renderer calls cross-check against the v100 maps.

## Generated manifests

- `docs/live_fight_stream_oam_sequences.csv` contains every ordered command,
  before/after cursor, delay, graphics state, selector classification, renderer
  instruction count, low/high FE bank state, effective set/keep action, OAM
  state ID, byte delta, and stop diagnostic.
- `docs/live_fight_stream_oam_sequence_summary.csv` contains one row per proven
  binding with cycle boundaries and coverage totals.
- `docs/live_fight_stream_oam_states.csv` stores every unique exact 256-byte OAM
  image as 512 hexadecimal digits plus its raw/masked `$A9/$69` state. State 0
  is the fight reset baseline (`$A9=$05`, `$69=$1D`).
- `docs/live_fight_stream_oam_summary.txt` is the compact extraction report.

`tools/test_live_fight_stream_oam_sequences.py` validates all counts, command
cursor continuity, cycle boundaries, exact OAM state uniqueness, reset latch
sprites, per-update byte deltas, visible-sprite counts, and selector-map
agreement without requiring the ROM. v102 also validates all bank actions,
before/after continuity, 25 resulting banks, and invariant `$69=$1D`.

## Reproduction

From the project root:

```sh
python3 tools/extract_live_fight_stream_oam_sequences.py \
  "Mike Tyson's Punch-Out!! (USA) (Rev-A).nes"
make host-test
```

The ROM is an input only and is not included in the project archive.

## Reconstruction boundary

This corpus captures command order and persistent opponent-profile OAM effects;
it is not a complete NMI timeline. `$92` delays are recorded but not expanded
into repeated display frames, and unrelated live combat RAM remains at reset.
The common Mac, referee, latch/effect, and conditional fight layers still need
to be composed in the fixed-bank NMI order. Selected CHR banks still require
tile conversion and placement; ring/HUD conversion and the final Uzebox
renderer also remain open.
