# Bank-0 command trace/classification

This document records the current v4 classification layer for the bank-0 `ptr3` command rows.

The table bytes are ROM-derived. The class/action/duration values are still provisional and exist so the Uzebox C fight loop can run deterministically while the original 6502 consumer routine is being found and translated.

Class IDs:

```text
0 unknown/family mismatch
1 attack/action marker $8F
2 tell/counter marker $36
3 recovery/open marker $08
4 other open-window fallback
```

Generated with:

```sh
python3 tools/trace_bank0_commands.py "Mike Tyson's Punch-Out!! (USA) (Rev-A).nes"
```

```text
Glass Joe
  0: 11 30 38 8F class=1:attack  action=JAB_LEFT   dur=12 flags=ROM_DERIVED|BANK0_PROFILE|CAN_HIT_MAC
  1: 11 16 38 8F class=1:attack  action=JAB_RIGHT  dur=14 flags=ROM_DERIVED|BANK0_PROFILE|CAN_HIT_MAC
  2: 11 30 26 8F class=1:attack  action=JAB_LEFT   dur=10 flags=ROM_DERIVED|BANK0_PROFILE|CAN_HIT_MAC
  3: 11 2A 8F 36 class=2:tell    action=TELL       dur=20 flags=ROM_DERIVED|BANK0_PROFILE|CAN_BE_HIT|BODY_OPEN|HEAD_OPEN|MAJOR_TELL|COUNTER_STAR
  4: 11 35 30 08 class=3:recover action=IDLE       dur=30 flags=ROM_DERIVED|BANK0_PROFILE|CAN_BE_HIT|BODY_OPEN|HEAD_OPEN
  5: 11 35 16 08 class=3:recover action=IDLE       dur=36 flags=ROM_DERIVED|BANK0_PROFILE|CAN_BE_HIT|BODY_OPEN|HEAD_OPEN
  6: 11 16 30 08 class=3:recover action=IDLE       dur=30 flags=ROM_DERIVED|BANK0_PROFILE|CAN_BE_HIT|BODY_OPEN|HEAD_OPEN
  7: 11 35 27 08 class=3:recover action=IDLE       dur=21 flags=ROM_DERIVED|BANK0_PROFILE|CAN_BE_HIT|BODY_OPEN|HEAD_OPEN
Don Flamenco 1
  0: 1A 30 32 8F class=1:attack  action=HOOK_LEFT  dur= 6 flags=ROM_DERIVED|BANK0_PROFILE|CAN_HIT_MAC
  1: 1A 16 32 8F class=1:attack  action=HOOK_RIGHT dur= 8 flags=ROM_DERIVED|BANK0_PROFILE|CAN_HIT_MAC
  2: 1A 30 27 8F class=1:attack  action=HOOK_LEFT  dur=11 flags=ROM_DERIVED|BANK0_PROFILE|CAN_HIT_MAC
  3: 1A 2C 8F 36 class=2:tell    action=TELL       dur=22 flags=ROM_DERIVED|BANK0_PROFILE|CAN_BE_HIT|BODY_OPEN|HEAD_OPEN|MAJOR_TELL|COUNTER_STAR
  4: 1A 26 30 8F class=1:attack  action=HOOK_LEFT  dur=10 flags=ROM_DERIVED|BANK0_PROFILE|CAN_HIT_MAC
  5: 1A 26 22 8F class=1:attack  action=HOOK_RIGHT dur= 8 flags=ROM_DERIVED|BANK0_PROFILE|CAN_HIT_MAC
  6: 1A 22 30 8F class=1:attack  action=HOOK_LEFT  dur= 6 flags=ROM_DERIVED|BANK0_PROFILE|CAN_HIT_MAC
  7: 1A 16 1A 8F class=1:attack  action=HOOK_RIGHT dur=14 flags=ROM_DERIVED|BANK0_PROFILE|CAN_HIT_MAC
Don Flamenco 2
  0: 1C 30 3A 8F class=1:attack  action=HOOK_LEFT  dur=14 flags=ROM_DERIVED|BANK0_PROFILE|CAN_HIT_MAC
  1: 1C 16 3A 8F class=1:attack  action=HOOK_RIGHT dur=14 flags=ROM_DERIVED|BANK0_PROFILE|CAN_HIT_MAC
  2: 1C 30 27 8F class=1:attack  action=HOOK_LEFT  dur=11 flags=ROM_DERIVED|BANK0_PROFILE|CAN_HIT_MAC
  3: 1C 2A 8F 36 class=2:tell    action=TELL       dur=20 flags=ROM_DERIVED|BANK0_PROFILE|CAN_BE_HIT|BODY_OPEN|HEAD_OPEN|MAJOR_TELL|COUNTER_STAR
  4: 1C 26 30 8F class=1:attack  action=HOOK_LEFT  dur=10 flags=ROM_DERIVED|BANK0_PROFILE|CAN_HIT_MAC
  5: 1C 26 2B 8F class=1:attack  action=HOOK_RIGHT dur=14 flags=ROM_DERIVED|BANK0_PROFILE|CAN_HIT_MAC
  6: 1C 2B 30 8F class=1:attack  action=HOOK_LEFT  dur=14 flags=ROM_DERIVED|BANK0_PROFILE|CAN_HIT_MAC
  7: 1C 16 1A 8F class=1:attack  action=HOOK_RIGHT dur=14 flags=ROM_DERIVED|BANK0_PROFILE|CAN_HIT_MAC
```

## Important caution

The `$8F` marker appears heavily in Don Flamenco rows. That does not mean every row is known to be an active hit frame. In v4, it means the row belongs to the current action-side scheduler bucket. Exact startup, active, recovery, vulnerability, and animation timing still need to come from the original routine.
