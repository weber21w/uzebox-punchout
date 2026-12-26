# Bank-3 window/contact VM notes, v34

This pass adds a dedicated provisional window/contact layer for bank 3:

- Bald Bull demo / Bald Bull 1 / Bald Bull 2
- Mr. Sandman

The scheduler, `$B196` pattern VM, frame-path gate, and `$C550` frame-command stream binding were already added in v33. v34 consumes those normalized frame codes and turns them into gameplay-facing opponent windows.

## Window classifier

`PunchOutBank3WindowVM` maps bank-3 normalized `$90` frame codes into:

- idle / body-open
- recover / body+head-open
- major tell
- normal attack
- heavy attack
- Bull Charge / special class

The mapping is intentionally conservative and marked provisional. It is centralized so ROM-translated contact-byte routines can replace it later without touching `PunchOutCore`.

## Current provisional frame-code meanings

For Bald Bull variants:

```text
$01 idle/body-open
$02 recover/body+head-open
$10/$12/$40 charge tell / counter-star class
$15 hook-left
$16 hook-right
$17 heavy uppercut class
$19 uppercut
$1A/$1C Bull Charge / special attack
$41 recover/counter-star class
```

For Mr. Sandman:

```text
$01 idle/body-open
$02 recover/body+head-open
$10/$40 major tell
$15 jab-left
$16 jab-right
$17 hook-left
$18 hook-right
$19 uppercut/heavy
$1A-$1D heavy/special flurry class
$1F/$41 recover
```

## Contact policy

`PunchOutBank3ContactVM` isolates provisional damage/avoid rules:

- Bald Bull hook: 6 Mac damage
- Bald Bull heavy/uppercut: 8 Mac damage
- Bull Charge/special: 12 Mac damage
- Mr. Sandman jab: 6 Mac damage
- Mr. Sandman hook: 8 Mac damage
- Mr. Sandman uppercut: 10 Mac damage
- Mr. Sandman heavy/special: 12 Mac damage

Avoid policy is also isolated:

- Bull Charge: punch-counter-or-side-dodge placeholder
- heavy/uppercut class: duck
- Sandman special class: side dodge
- otherwise: base Mac-action VM avoidance

## Caveat

This is not exact parity. v34 makes bank-3 behavior less generic and gives Bull/Sandman their own replacement point. The next exactness step is to translate the original contact-byte routines that distinguish charge counter, star award, knockdown, and per-opponent vulnerability timing.

## v38 Mac-hit reward hook

This bank now has an `OnMacHit` hook called from `PunchOutCore.c` before `PunchOutRewardVM` applies damage and score. The hook is intentionally provisional, but it gives this bank a single replacement point for counter/special/star damage and score rules instead of relying on the generic body/head/counter/star values.
