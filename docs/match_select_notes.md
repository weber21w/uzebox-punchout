# v21 match-select notes

The supplied RAM map distinguishes the raw match ID in `$0001` from the compact
0..13 order the scaffold had been using internally.  v21 adds a separate
`PunchOutMatchSelect` layer so `PO_StartMatch()` can accept the original raw
RAM IDs directly.

## Why this matters

Before v21, debug match advance and `PO_StartMatch()` clamped anything above
`$0D` back to Glass Joe.  That made the demo/attract and Another World Circuit
IDs from the RAM map unusable, and it also meant `$013E` was never written for
Another World entries.

v21 now tracks both values:

```text
current_match   = raw `$0001` value
canonical_match = compact 0..13 scaffold opponent identity
```

The raw match ID is written back to `$0001`.  The canonical match ID is used only
when old placeholder logic still needs to bucket opponents by name.

## Supported raw IDs

See `docs/match_select_trace.csv` for the generated mapping.  The important
extra entries are:

```text
$13 -> Bald Bull demo/attract, body bank $03, matchup $00
$14-$1C -> Another World Circuit entries, `$013E=1`
```

For Another World Circuit, v21 reuses the existing opponent body/matchup records
that match the RAM-map opponent list.  This is enough for direct fight testing;
password/cutscene/circuit presentation still needs a later menu/password layer.

## ROM header handling

`PunchOutRomFacts` now looks up opponent headers by `(body_bank, matchup)` rather
than by compact match index.  That allows `$13` to bind to the bank-3, part-$00
Bald Bull demo record:

```text
bank=$03 record=$00 ptr0=$8040 ptr1=$8D1A ptr2=$8D50 ptr3=$97F7 ptr4=$9877
```

That row comes from the local Rev-A ROM header record and is kept as pointer
metadata only, not copied ROM logic.
