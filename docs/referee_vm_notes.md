# v20 referee/getup VM notes

`PunchOutRefereeVM.c/.h` isolates the current count/getup/decision rules from
`PunchOutRoundFlow`. This is not final Punch-Out referee parity. It is a clean
landing zone for the eventual translated referee/getup/decision routines.

## Why this module exists

v19 put all count/getup behavior directly inside `PunchOutRoundFlow`. That made
round transitions work, but it mixed flow control with actual rule decisions.
For v20:

```text
RoundFlow owns phase/timer/normal-logic locking.
RefereeVM decides getup/KO/TKO/decision outcomes.
GameplayRam owns health/energy/score/knockdown bytes.
```

That split keeps the logic testable and makes temporary rules obvious.

## v20 opponent knockdown rules

The opponent rule uses the fight knockdown counter at `$03D1`:

```text
1st opponent KD -> get up on count 7 with getup health $30
2nd opponent KD -> get up on count 9 with getup health $20
3rd opponent KD -> TKO path
```

The selected getup health is written to `$039E`, then `PO_GameplayRam_SetOpponentAfterGetup()` restores `$0398-$039A` from that value.

## v20 Mac knockdown rules

The Mac rule uses the fight knockdown counter at `$03D0`:

```text
getup meter needed = min(14, 4 + knockdowns * 2)
input pressed bits in mask $F3 increment the meter
count >= 4 and meter >= needed -> Mac gets up
count >= 10 -> KO
```

The selected getup energy is written to `$0397`, then `PO_GameplayRam_SetMacAfterGetup()` restores `$0391-$0393` from that value.

## v20 decision rule

The provisional v20 rule was:

```text
if opponent knockdowns > Mac knockdowns and score >= 5000 -> Mac decision
else -> opponent decision
```

The current port uses the original ROM routine at $AAC1. The four highest
score digits must meet the selected fighter’s threshold in $05C8–$05CB.
`make referee-decision-test` checks both RAM layouts against the ROM.

## Debug fields

The debug renderer now exposes:

```text
REF result rule owner target
REF meter needed health
```

These values come directly from `PO_RefereeVM`.
