# Bank-3 scheduler/stream data, v33

Generated from the local Rev-A ROM by `tools/generate_bank3_scheduler_data.py`.

## Bald Bull demo/attract

- opponent bank: `$03`
- matchup/record offset: `$00`
- profile block pointer: `$9877`

```text
base $00: 46 9C 8D 9C 00 10 71 38 40 40 80 00 00 00 00 00   ptrs=$9C46/$9C8D next=$00
base $20: 8D 9C 8D 9C 00 10 71 38 40 40 80 00 00 00 00 00   ptrs=$9C8D/$9C8D next=$00
base $40: 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00   ptrs=$0000/$0000 next=$00
base $60: 8D 9C 8D 9C 00 10 71 38 40 40 80 00 00 00 00 00   ptrs=$9C8D/$9C8D next=$00
```

## Mr. Sandman

- opponent bank: `$03`
- matchup/record offset: `$10`
- profile block pointer: `$9CF5`

```text
base $00: 53 9E 8D 9C 00 0A 49 28 FF FF 80 00 00 00 00 00   ptrs=$9E53/$9C8D next=$00
base $20: 8D 9C 9D 9E 00 0A 49 28 FF FF 80 00 00 00 00 00   ptrs=$9C8D/$9E9D next=$00
base $40: 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00   ptrs=$0000/$0000 next=$00
base $60: 8D 9C 8D 9C 00 0A 49 28 FF FF 80 00 00 00 00 00   ptrs=$9C8D/$9C8D next=$00
```

## Bald Bull 2

- opponent bank: `$03`
- matchup/record offset: `$20`
- profile block pointer: `$9937`

```text
base $00: 9F 9C D5 9C 00 0A 41 28 F0 C0 F0 00 00 00 00 00   ptrs=$9C9F/$9CD5 next=$00
base $20: 8D 9C 9C 9C 00 0A 41 28 F0 C0 F0 00 00 00 00 00   ptrs=$9C8D/$9C9C next=$00
base $40: 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00   ptrs=$0000/$0000 next=$00
base $60: E2 9C D5 9C 00 0A 41 28 F0 C0 F0 00 00 00 00 00   ptrs=$9CE2/$9CD5 next=$00
```

## Bald Bull 1

- opponent bank: `$03`
- matchup/record offset: `$30`
- profile block pointer: `$98D7`

```text
base $00: 5B 9C 83 9C 00 0C 59 38 FF FF 80 00 00 00 00 00   ptrs=$9C5B/$9C83 next=$00
base $20: 8D 9C 99 9C 00 0C 59 38 FF FF 80 00 00 00 00 00   ptrs=$9C8D/$9C99 next=$00
base $40: 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00   ptrs=$0000/$0000 next=$00
base $60: 8E 9C 83 9C 00 0C 59 38 FF FF 80 00 00 00 00 00   ptrs=$9C8E/$9C83 next=$00
```

## Candidate stream windows

```text
$9C46: F1 80 80 0F 95 80 20 0F 95 80 C0 01 96 80 20 01
$9C5B: F1 01 96 01 96 80 20 1F 01 F1 8E 0F 95 0F 95 80
$9C83: 92 20 05 8D 9C 92 60 05 8E 9C F0 F1 04 95 04 96
$9C8D: F0 F1 04 95 04 96 01 97 80 10 1F 00 0F 99 F0 0F
$9C8E: F1 04 95 04 96 01 97 80 10 1F 00 0F 99 F0 0F 9A
$9C99: 0F 99 F0 0F 9A F0 F1 01 96 01 96 01 96 01 96 01
$9C9C: 0F 9A F0 F1 01 96 01 96 01 96 01 96 01 99 80 20
$9C9F: F1 01 96 01 96 01 96 01 96 01 99 80 20 1F 01 F1
$9CD5: 92 20 05 8D 9C 92 60 05 E2 9C 01 99 F0 F1 80 18
$9CE2: F1 80 18 01 97 80 40 01 96 80 30 02 97 02 97 80
$9E53: F1 80 3F 01 96 80 2A 01 98 80 2A 01 98 80 2A 01
$9E9D: 81 40 80 81 40 30 01 9F F2 BD 03 15 01 9B F2 BD
```
