# Bank-2 scheduler/stream data, v26

Generated from the local Rev-A ROM by `tools/generate_bank2_scheduler_data.py`.

## Von Kaiser

- opponent bank: `$02`
- matchup/record offset: `$00`
- profile block pointer: `$9263`

```text
base $00: AF 93 C1 93 00 1E C2 38 D0 FF 50 00 00 00 00 00   ptrs=$93AF/$93C1 next=$00
base $20: C8 93 A8 93 00 1E C2 38 D0 FF 50 00 00 00 00 00   ptrs=$93C8/$93A8 next=$00
base $40: 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00   ptrs=$0000/$0000 next=$00
base $60: B9 93 C1 93 00 1E C2 38 D0 FF 50 00 00 00 00 00   ptrs=$93B9/$93C1 next=$00
```

## Great Tiger

- opponent bank: `$02`
- matchup/record offset: `$10`
- profile block pointer: `$93C9`

```text
base $00: 2D 95 C8 93 00 16 A2 30 FF FF FF 00 00 00 00 00   ptrs=$952D/$93C8 next=$00
base $20: C8 93 48 95 00 16 A2 30 FF FF FF 00 00 00 00 00   ptrs=$93C8/$9548 next=$00
base $40: 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00   ptrs=$0000/$0000 next=$00
base $60: 42 95 C8 93 00 16 A2 30 FF FF FF 00 00 00 00 00   ptrs=$9542/$93C8 next=$00
```

## Candidate stream windows

```text
$93A8: F1 8F 04 96 87 1F 02 F1 0C 96 1F 01 F1 02 96 1F
$93AF: F1 0C 96 1F 01 F1 02 96 1F 01 F1 88 0C 97 0C 97
$93B9: F1 88 0C 97 0C 97 1F 01 84 08 97 08 97 F1 84 F0
$93C1: 84 08 97 08 97 F1 84 F0 F0 F0 F0 10 20 00 77 11
$93C8: F0 F0 F0 F0 10 20 00 77 11 11 77 33 33 77 33 33
$952D: F1 8F 8F 08 96 87 1F 02 F1 8F F3 05 01 97 01 98
$9542: F1 84 0F 97 1F 02 01 99 F1 8C F0 00 00 00 00 00
$9548: 01 99 F1 8C F0 00 00 00 00 00 00 00 00 00 00 00
```
