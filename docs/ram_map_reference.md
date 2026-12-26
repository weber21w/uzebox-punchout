# RAM map reference integrated in v17

The project now includes `src/PunchOutRamMap.h`, a named-address layer based on the supplied RAM map.  The C conversion still stores state in a 2 KiB NES-style RAM image, but code can now refer to stable aliases instead of unexplained hex literals.

## Fight/opponent selection

| address | alias | meaning |
|---:|---|---|
| `$0001` | `PO_RAMMAP_CURRENT_MATCH` | Current match ID. Main path uses `$00-$0D`; Another World Circuit uses `$14-$1C`. |
| `$0002` | `PO_RAMMAP_OPPONENT_ROM_BANK` | Opponent body/logic bank: bank 0 is Glass Joe / Don Flamenco. |
| `$0003` | `PO_RAMMAP_OPPONENT_MATCHUP_PART` | Matchup variant: `$00/$10/$20/$30/$40`. |
| `$0004` | `PO_RAMMAP_INITIALIZE_FIGHT` | Fight init state. |
| `$0005` | `PO_RAMMAP_OPPONENT_KNOCKED_DOWN` | Opponent knockdown init/state. |
| `$0006` | `PO_RAMMAP_ROUND` | Current round. |
| `$0019` | `PO_RAMMAP_BUTTON_ID` | Controller 1 button byte. |
| `$0030` | `PO_RAMMAP_OPPONENT_FIGHT_INIT` | Opponent begins fight patterns. |
| `$0036` | `PO_RAMMAP_ACTIONSET_FLAGS` | Selector/control flags used by `$B10A/$B139`. |
| `$0037` | `PO_RAMMAP_ACTIONSET_REQUEST` | Selector request byte. |
| `$0038` | `PO_RAMMAP_OPPONENT_PATTERN_INIT` | Opponent pattern init. |
| `$0039` | `PO_RAMMAP_OPPONENT_ACTION_TIMER` | Opponent action/pattern timer. |
| `$003A` | `PO_RAMMAP_OPPONENT_NEXT_ACTION` | Opponent next action. |
| `$003B` | `PO_RAMMAP_OPPONENT_ACTION_SET` | Opponent action-set ID. |
| `$00BC` | `PO_RAMMAP_MAC_CAN_PUNCH` | Mac punch enable. |

## HUD/fight accounting

| address | alias | meaning |
|---:|---|---|
| `$0300` | `PO_RAMMAP_CLOCK_ACTIVE` | Clock active flag. |
| `$0301` | `PO_RAMMAP_CLOCK_TEMP_STOP` | Temporary clock stop. |
| `$0302/$0304/$0305` | `PO_RAMMAP_CLOCK_MINUTE/TENTHS/SECONDS` | Clock digits. |
| `$0321-$0328` | `PO_RAMMAP_NEXT_HEARTS_*`, `PO_RAMMAP_HEARTS_*`, `PO_RAMMAP_PINK_REMAINING` | Heart display and loss animation state. |
| `$0340-$034A` | `PO_RAMMAP_STAR_*` aliases | Star/uppercut state. |
| `$0390-$039E` | `PO_RAMMAP_MAC_*` and `PO_RAMMAP_OPPONENT_*` health aliases | Mac/opponent health bars, next/current health, loss init, get-up health. |
| `$03B1` | `PO_RAMMAP_MAC_LANDED_PUNCHES` | Landed punch counter. |
| `$03D0/$03D1` | `PO_RAMMAP_MAC_KNOCKDOWNS_FIGHT`, `PO_RAMMAP_OPPONENT_KNOCKDOWNS_FIGHT` | Knockdown totals. |
| `$03D2` | `PO_RAMMAP_WHO_HIT_LAST` | `$81` opponent hit, `$82` Mac hit. |
| `$03E0-$03F6` | `PO_RAMMAP_SCORE_*` aliases | Score change/init/digit/sprite state. |

## VM/control bytes currently under active translation

| address | alias | meaning |
|---:|---|---|
| `$0090` | `PO_RAMMAP_PATTERN_FRAME_CODE` | Pattern/frame code passed through `$C4E7` to `$C550`. |
| `$0091-$009F` | `PO_RAMMAP_FRAMECMD_*` aliases | `$C550` stream state, delay, loop, branch/select, and return pointer bytes. |
| `$00A0-$00A2` | `PO_RAMMAP_FRAMECMD_A*` aliases | Frame-command animation/control outputs. |
| `$00AC/$00D2` | `PO_RAMMAP_FRAMECMD_AC`, `PO_RAMMAP_FRAMECMD_D2` | Still-under-investigation frame/contact state. |
| `$04D0-$04D3` | `PO_RAMMAP_FRAMECMD_TARGET_*`, `PO_RAMMAP_FRAMECMD_STEP_*` | `$A?` handler target/step bytes. |
| `$04FD-$04FF` | `PO_RAMMAP_FRAMEPATH_*` | `$C291/$C4E7` frame-path gate state. |
| `$0580-$0587` | `PO_RAMMAP_ACTIONSET_ROW_*` | Active scheduler row copied by `$B139`. |
| `$05B8-$05BC` | `PO_RAMMAP_FRAMECMD_05B*` aliases | Still-under-investigation frame-command side-effect area. |
