# v18 gameplay RAM backing

v18 moves the scaffold's visible gameplay quantities toward the original NES RAM map.

The C struct still keeps cached fields for `PunchOutRenderState`, but these values are now refreshed from the 2 KiB RAM image after gameplay mutations:

- Mac energy: `$0391-$0394`
- opponent health: `$0398-$039B`
- opponent damage counter: `$039C`
- opponent get-up health: `$039E`
- hearts: `$0321-$0324`
- stars: `$0340-$034A`
- landed-punch counter: `$03B1`
- knockdown counters: `$03D0-$03D1`, `$03DD-$03DF`
- last-hit marker: `$03D2`
- score digits and score-change flags: `$03E0-$03F6`
- clock digits: `$0300-$030E`

New source files:

```text
src/PunchOutGameplayRam.c
src/PunchOutGameplayRam.h
```

## Why this matters

Earlier scaffold versions kept health/hearts/stars/score as ordinary `PunchOutCore` fields. That made debugging easy, but it diverged from the original logic path. The fixed-bank and opponent-bank routines we are translating read and write specific RAM bytes, so those bytes need to become the stable authority.

v18 keeps the renderer-friendly fields, but treats them as mirrors:

```text
RAM image -> cached C fields -> PunchOutRenderState -> renderer
```

Damage and scoring now go through helper functions such as:

```c
PO_GameplayRam_DamageMac(...)
PO_GameplayRam_DamageOpponent(...)
PO_GameplayRam_AddMacStar(...)
PO_GameplayRam_SpendMacStar(...)
PO_GameplayRam_RecordMacKnockdown(...)
PO_GameplayRam_RecordOpponentKnockdown(...)
PO_GameplayRam_AddScore(...)
```

## Still approximate

The new helpers are RAM-shaped, not final Punch-Out parity. The exact upstream routines for these effects still need to be translated:

- exact heart loss rules
- exact score increment amounts
- exact opponent get-up health per knockdown/opponent
- exact star-award conditions
- referee count / TKO / decision rules

The point of this pass is to remove the worst parallel-state problem before those routines are translated.
