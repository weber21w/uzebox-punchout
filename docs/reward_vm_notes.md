# v22 Reward VM notes (historical)

The playable core now uses live defense damage, heart loss on misses/blocks,
ROM-profile star countdowns, and star loss on incoming hits. See
[the current playable rules](playable_fight.md). The v22 rules below document
the earlier scaffold, not the current cartridge.

`PunchOutRewardVM` is a narrow isolation layer for reward/scoring behavior. The
point is not to claim final Punch-Out parity yet. The point is to stop burying
hearts, star spending/awards, damage amounts, score increments, and last-reward
debug fields directly in `PunchOutCore.c`.

## Runtime responsibilities

The module owns these provisional rules:

- normal Mac punch start spends one heart through `$0321-$0325`
- star punch start spends one star through `$0342/$034A`
- Mac body/head hit applies 1 damage and 100 points
- Mac counter hit applies 2 damage and 200 points
- Mac star hit applies 8 damage and 500 points
- opponent hit against Mac applies the caller-supplied damage, currently 4
- counter-star award checks `$0347`; stars are awarded only when the landed-punch
  count has reached the threshold and the threshold is not `$FF`

## RAM bytes touched through existing helpers

- `$0321-$0325` hearts and heart-loss init
- `$0342/$0343/$0344/$0347/$034A` star count, animation, threshold
- `$0391-$0394` Mac energy
- `$0398-$039C` opponent health/damage counter
- `$03B1` countable Mac landed punches
- `$03D2` last-hit marker
- `$03E0-$03F6` score digits/increment flags

## Debug fields

The render stub now shows `REW E R D` on the left side:

- `E` = last reward event
- `R` = last reward result
- `D` = last damage amount

Additional fields are retained in `PunchOutRenderState` for logging or future UI:

- score code
- reward flags
- landed-punch count
- star threshold
- resulting health

## Known provisional behavior

The real game has more specific heart, star, block, dodge, and score rules than
this. v22 simply gives those rules one replacement point. Exact translation can
replace `PunchOutRewardVM` without disturbing the selector VM, contact VM,
round-flow VM, or renderer.
