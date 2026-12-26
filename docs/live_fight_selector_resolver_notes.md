# Live-fight selector resolver (v99)

## Scope

v98 applied exact graphics state only when a newly selected `$C550` stream ran
its first dispatch. v99 keeps that exact first-dispatch path and adds resolution
for later graphics-writing commands in the same active stream.

The v97 extraction corpus contains 90 writing rows. Grouping them by
`(body bank, matchup, $A1)` produces 68 unique selectors with zero conflicting
family or pose-pointer mappings. The generator emits those selectors beside the
existing first-dispatch table and proven-frame masks.

## Runtime behavior

`PO_FightGraphics_LookupState()` accepts the current `$A0/$A1/$B0/$B1` bytes.
For a nonzero `$A0`, it resolves `$A1` inside the active fight profile and
returns the exact `$C890` family and bank-local pose-record pointer. The raw
state bytes are copied into `PO_FightGraphicsBinding` for the renderer.

The core calls `PO_FightGraphics_ApplyState()` only after translated `$C550`
handlers that arm graphics work through `$A0`:

- handler 0: set `$A0/$A1`;
- handler 1: set `$A0/$A1/$B0/$B1`;
- handlers 4 and 5: the corresponding `$A2` variants;
- handlers 6 and 7: step/repeat writes that set `$A0` and `$B0`.

Other command families do not trigger a selector lookup.

## Persistence and result codes

Presentation state changes only after a resolved selector:

| Result | Meaning | Active pose |
|---|---|---|
| `UPDATED` | Profile and `$A1` resolve exactly | Replace with resolved pose and live bytes |
| `NO_WRITE` | `$A0` is zero, or a proven first dispatch does not write | Preserve |
| `UNPROVEN` | First-dispatch profile/frame key is absent | Preserve |
| `UNRESOLVED_SELECTOR` | A later profile/`$A1` pair is not in the exact corpus | Preserve |

Keeping unresolved writes non-destructive avoids guessing a pose while making
the missing selector visible through the existing debug result field.

## Validation

`make host-test` checks:

- all 167 proven first-dispatch bindings;
- all 68 unique live selectors and their exact family/pose mappings;
- live raw-byte propagation;
- pose persistence for no-write, unproven, and unresolved-selector events;
- generated-file freshness;
- every C translation unit with `-Wall -Wextra -Werror`.

The available environment does not include `avr-gcc`, so device-size, link, and
cycle validation still require the Uzebox AVR toolchain.

## Remaining graphics work

This resolver extends runtime timing coverage but does not add new pose records.
Complete live visuals still require the common Mac, opponent, referee, and
effect OAM builders to execute in original order, plus dynamic MMC2 bank
tracking, ring/HUD reconstruction, asset conversion, and the final renderer.
