# v19 round/knockdown flow notes

`PunchOutRoundFlow.c/.h` adds a small RAM-backed flow controller for fight phase, clock expiry, knockdown counts, between-round state, and fight-over results.

This is not yet a direct translation of the original referee/count/decision routines. It is a structural layer so the scaffold stops treating knockdowns as ordinary stun timers.

## Phases

```text
0 fight active
1 opponent knockdown count
2 Mac knockdown count
3 between rounds
4 fight over
```

## Results

```text
0 none
1 clock expired
2 next round started
3 opponent got up
4 Mac got up
5 opponent TKO
6 Mac KO
7 decision pending
```

## RAM writes

The flow controller writes through the RAM map rather than adding new parallel state:

```text
$0004 initialize fight
$0005 opponent knocked down
$0006 round
$001C fight start sequence
$0300 clock active
$0301 temporary clock stop
$0302/$0304/$0305/$0306 clock digits/sub-frame
$0308 round-one display flag
$0391-$0394 Mac energy after getup
$0398-$039B opponent health after getup
$03D0-$03DF knockdown counters are still updated by PunchOutGameplayRam
$03E0 score-change gate
```

## Current provisional behavior

- Clock ticks only during phase `fight active`.
- Opponent knockdown stops normal boxer logic and clock until count resolution.
- Mac knockdown stops normal boxer logic and clock until getup or KO.
- Opponent currently gets up at count 8 unless the opponent knockdown total is already 3, which is treated as a TKO.
- Mac can get up after count 4 by pressing A/B/START. No real mashing/getup-strength formula exists yet.
- Clock expiry enters a short between-round state, then starts the next round. Round 3 expiry enters `decision pending`.

## Why this matters

Before v19, the scaffold did this:

```text
health == 0 -> action = KNOCKDOWN for 90 frames
```

That made the RAM map less meaningful and let the boxer VM continue to behave like an isolated timing demo. v19 instead gives the fight loop a clear high-level gate:

```text
RoundFlow frame
-> normal boxer/Mac/contact logic only if RoundFlow allows it
-> RAM-backed clock/round/count state is mirrored into RenderState
```

This creates a clean place to replace provisional count/getup/decision behavior with direct routine translations later.

## Next targets

- Translate the real referee count/getup routines.
- Add opponent knockdowns per round if the original game stores/derives that separately.
- Replace the provisional Mac getup input rule with the original mashing/count formula.
- Translate score/decision result logic instead of using the `decision pending` placeholder.
