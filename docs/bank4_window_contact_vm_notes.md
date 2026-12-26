# Bank-4 Soda Popinski / Super Macho Man window-contact VM, v35

v35 adds a gameplay-facing interpretation layer for opponent bank 4. The ROM-derived scheduler, `$B196` pattern stream, and `$C550` frame-command binding provide normalized frame codes. `PunchOutBank4WindowVM` converts those codes into provisional opponent windows, and `PunchOutBank4ContactVM` owns provisional damage/avoid policy.

## Bound normalized frame codes

Soda Popinski:

```text
01 02 10 15 16 17 18 19 1A 40 41
```

Super Macho Man:

```text
01 02 10 15 17 18 19 1A 1B 40 41
```

## Current provisional mapping

```text
Soda Popinski:
01      idle/body-open
02/41   recover/body+head-open
10/40   tell/counter-star class
15/16   hooks
17/18   heavy/uppercut class
19      rush/special class
1A      hook/rush continuation

Super Macho Man:
01      idle/body-open
02/41   recover/body+head-open
10/40   tell/counter-star class
15/17   hooks
18      heavy/uppercut class
19-1B   spin/special class
```

## Contact policy

```text
Soda hook          -> 6 Mac damage
Soda uppercut      -> 8 Mac damage, duckable
Soda rush/special  -> 10 Mac damage, block-or-side-dodgeable

Macho hook         -> 8 Mac damage
Macho uppercut     -> 10 Mac damage, duckable
Macho spin/special -> 14 Mac damage, side-dodgeable
```

This is intentionally conservative. The exact bank-4 contact-byte routine still needs translation before claiming parity.

## v38 Mac-hit reward hook

This bank now has an `OnMacHit` hook called from `PunchOutCore.c` before `PunchOutRewardVM` applies damage and score. The hook is intentionally provisional, but it gives this bank a single replacement point for counter/special/star damage and score rules instead of relying on the generic body/head/counter/star values.
