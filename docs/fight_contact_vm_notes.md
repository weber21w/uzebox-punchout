# v24 fight-contact VM notes

`PunchOutFightContactVM.c/.h` owns the current provisional collision/contact decision between Little Mac and the opponent.

It does not apply damage by itself.  Instead, it classifies the current frame into one of these events:

```text
none
Mac hit opponent
opponent whiffed
opponent hit Mac
suppressed/lockout
```

The core still applies the result through the existing modules:

```text
FightContactVM classification
-> RewardVM damage/score/hearts/stars
-> ControlVM/B457 contact path
-> RoundFlow knockdown/count path
-> MacActionVM hitstun/knockdown action
```

This removes the direct hit-rule decision tree from `PunchOutCore.c` and exposes the result on the debug screen as:

```text
HIT E R F K C O
```

Where:

```text
E = event
R = result
F = contact flags
K = reward hit kind
C = bank-0 control reason
O = opponent flags used for the decision
```

Important v24 correction: `PunchOutMacActionVM.h` had stale mirrored opponent open-window constants.  Body/head window checks now use the same bit values as `PunchOutOpponents.h`:

```text
major tell  = $04
body open   = $08
head open   = $10
```

The VM is still a scaffold-level classifier.  Exact parity still requires translating the original contact/upstream hit routines that choose contact bytes and hit windows.
