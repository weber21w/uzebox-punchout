# Live-fight graphics runtime bridge (v98, extended through v102)

## Scope

v98 moves the exact v97 first-dispatch graphics results into the Uzebox C
runtime. `tools/generate_live_fight_graphics_bridge.py` converts
`docs/live_fight_frame_graphics_states.csv` into a compact flash-resident lookup
used by `src/PunchOutFightGraphics.c`.

The bridge covers all 167 proven `(body bank, matchup, frame code)` bindings:

- 90 entries select an exact `$C890` family, pose-record pointer, and
  `$A0/$A1/$B0/$B1` state;
- 77 entries are explicitly represented as proven first-dispatch no-writes;
- 15 profile bitsets distinguish a proven no-write from an unknown frame code.

## Persistence rule

The original fight renderer keeps graphics state across frame-command
dispatches. A proven no-write dispatch does not mean "blank the opponent". It
means that the presentation state selected by the most recent graphics-writing
dispatch remains active.

`PO_FightGraphics_ApplyFirstDispatch()` therefore updates the persistent state
only for `PO_FIGHT_GFX_RESULT_UPDATED`. Both
`PO_FIGHT_GFX_RESULT_NO_WRITE` and `PO_FIGHT_GFX_RESULT_UNPROVEN` retain the
previous family, pose pointer, and `$A0/$A1/$B0/$B1` bytes while reporting the
lookup result separately.

v102 adds `chr_low_fe_bank` to that persistent state. It resets to `$05`, is
replaced only by an effective selector set action, and is retained by record
keeps, positive nonzero `$A0`, no-write, unproven, and unresolved results.

The core applies this bridge only when the C frame-command VM starts a newly
selected stream. Later `$C550` commands within the same stream remain owned by
the existing frame-command VM and are not incorrectly reinterpreted as another
first dispatch.

## Runtime/debug exposure

`PunchOutRenderState` now exposes:

- whether an exact live graphics state has been selected;
- the source frame code and `$C890` family;
- the exact pose-record pointer;
- the current MMC2 low-pattern FE CHR bank;
- `$A0/$A1/$B0/$B1`;
- the latest lookup result.

The debug screen shows the frame code, family, pose pointer, low FE bank,
`$A0/$A1`, and lookup result. These are renderer inputs, not finished
metasprites.

## Regeneration and validation

```bash
python3 tools/generate_live_fight_graphics_bridge.py
python3 tools/test_live_fight_graphics_bridge.py
```

The test checks all 167 manifest keys, verifies exact values for all 90 update
rows, covers all 556 selector actions and both `$A0` paths, proves persistence,
rejects stale generated files, and host-compiles every C translation unit with
`-Wall -Wextra -Werror`.

## Remaining graphics work

This pass connects exact extracted state to the runtime but does not turn the
44 opponent pose records into standalone sprite sheets. Complete visuals still
require common Mac/referee/effect composition, CHR tile conversion and
placement, and ring/HUD background reconstruction.
