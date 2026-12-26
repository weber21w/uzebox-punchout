# Bank-2 contact VM notes, v29

v29 adds `PunchOutBank2ContactVM`, a narrow contact-rule layer for the bank-2 opponents:

- Von Kaiser (`body_bank=$02`, `matchup=$00`)
- Great Tiger (`body_bank=$02`, `matchup=$10`)

v28 already converted bank-2 `$B196/$C550` frame output into coarse tell/open/attack windows. v29 uses those windows when resolving actual contact, so bank-2 no longer shares one generic opponent-hit rule with every other scaffolded opponent.

## What is now centralized

`PunchOutBank2ContactVM` owns these provisional rules:

| Opponent/action | Damage used by scaffold |
|---|---:|
| Von Kaiser jab | 3 |
| Von Kaiser hook | 5 |
| Great Tiger normal jab | 4 |
| Great Tiger normal hook | 6 |
| Great Tiger special window/action | 8 |
| Other bank-2 attacks | base value, currently 4 |

It also owns bank-2 avoid overrides:

| Case | Avoid rule used |
|---|---|
| Great Tiger special | side dodge left/right avoids; duck does not |
| Uppercut-class action | duck avoids |
| Other bank-2 attacks | base Mac-action VM dodge rule |

These values are still provisional. The point of this pass is to stop burying bank-2-specific contact behavior inside the generic fight-contact VM.

## Runtime order

For bank 2, the current logic path is now:

```text
bank-2 window classifier
-> bank-2 contact VM computes avoid override
-> fight contact VM decides hit/whiff/contact
-> bank-2 contact VM computes opponent-hit damage
-> reward/round-flow RAM updates
```

## Debug fields

The render stub now shows bank-2 contact debug fields:

```text
B2C R F D A V
```

Where:

- `R` = contact VM result
- `F` = contact flags
- `D` = damage selected for opponent hit
- `A` = avoid rule
- `V` = final avoid result

The trace file `docs/bank2_contact_vm_trace.csv` mirrors the current C rules.

## Caveat

This is not final Von Kaiser / Great Tiger parity. It is a scaffold-to-VM cleanup pass. Exact parity still needs translation of the original hitbox/contact routines that decide the true contact byte, side, damage, stun, and star-award cases.

## v38 Mac-hit reward hook

This bank now has an `OnMacHit` hook called from `PunchOutCore.c` before `PunchOutRewardVM` applies damage and score. The hook is intentionally provisional, but it gives this bank a single replacement point for counter/special/star damage and score rules instead of relying on the generic body/head/counter/star values.
