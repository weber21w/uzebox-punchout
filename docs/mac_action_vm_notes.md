# v23 Mac action VM notes

`PunchOutMacActionVM` owns the local Little Mac action state that had been embedded in `PunchOutCore.c`:

- action ID
- action timer
- once-per-punch connection latch
- punch active window classification
- input priority
- `$00BC` can-punch writes
- calls into `PunchOutRewardVM` when a punch or star punch starts

The old numeric action IDs are intentionally preserved so existing render/debug code does not need to change:

```text
0 neutral
1 dodge left
2 dodge right
3 duck
4 block/reserved
5 left body
6 right body
7 left head
8 right head
9 star punch
10 hitstun
11 knockdown
```

Input priority in v23 is still provisional, but now isolated:

```text
left/right/down dodge movement
up + B/A = head punch
B/A = body punch
START = star punch
```

The active punch windows are still the same scaffold values from earlier versions:

```text
normal punch: timer 8..12
star punch:   timer 11..16
```

The important structural change is that punch availability is now written through RAM byte `$00BC` by `PO_MacActionVM_UpdateCanPunch()`. The render/debug mirror still keeps `mac_action`, `mac_action_timer`, and `mac_punch_connected`, but those are now derived from the VM.

Remaining accuracy work:

- translate the original Mac input/action routines instead of using the current priority table
- replace provisional punch active windows with original frame metadata
- model blocking separately from duck/dodge
- connect exact heart-loss/star-spend timing to original HUD animation bytes
