# Bank-0 pattern stream trace

This traces the stream layer consumed by the fixed-bank `$B196` interpreter after `$B069` has populated `$0500`.

## Glass Joe

Initial `$0500` pointer slots after `$B069` setup:

```text
slot 0: $9473
slot 1: $949A
slot 2: $1800
slot 3: $5081
```

### slot 0 stream $9473

```text
9473: F1 clear $36 bit7 and continue
9474: 80 set frame_delay from next byte FF
9476: 1F conditional mask=F, branch/skip target=$01
9478: F1 clear $36 bit7 and continue
9479: 80 set frame_delay from next byte 40
947B: 1A conditional mask=A, branch/skip target=$0F
947D: 04 set subdelay=$39:04, frame_delay=$90:95
947F: 8F set frame_delay=$39 from low*4 => 3C
9480: 04 set subdelay=$39:04, frame_delay=$90:96
9482: 87 set frame_delay=$39 from low*4 => 1C
9483: 04 set subdelay=$39:04, frame_delay=$90:95
9485: 1F conditional mask=F, branch/skip target=$17
9487: 04 set subdelay=$39:04, frame_delay=$90:95
9489: 8F set frame_delay=$39 from low*4 => 3C
948A: 04 set subdelay=$39:04, frame_delay=$90:95
948C: 8F set frame_delay=$39 from low*4 => 3C
```

### slot 1 stream $949A

```text
949A: F0 reselect pattern set through $B139 using $0584
949B: F1 clear $36 bit7 and continue
949C: 80 set frame_delay from next byte 20
949E: 1A conditional mask=A, branch/skip target=$0F
94A0: 04 set subdelay=$39:04, frame_delay=$90:95
94A2: 87 set frame_delay=$39 from low*4 => 1C
94A3: 04 set subdelay=$39:04, frame_delay=$90:95
94A5: 83 set frame_delay=$39 from low*4 => 0C
94A6: 04 set subdelay=$39:04, frame_delay=$90:96
94A8: 1F conditional mask=F, branch/skip target=$17
94AA: 04 set subdelay=$39:04, frame_delay=$90:95
94AC: 87 set frame_delay=$39 from low*4 => 1C
94AD: 04 set subdelay=$39:04, frame_delay=$90:96
94AF: 87 set frame_delay=$39 from low*4 => 1C
94B0: 04 set subdelay=$39:04, frame_delay=$90:95
94B2: 87 set frame_delay=$39 from low*4 => 1C
```

## Don Flamenco 1

Initial `$0500` pointer slots after `$B069` setup:

```text
slot 0: $9782
slot 1: $9798
slot 2: $0F00
slot 3: $3869
```

### slot 0 stream $9782

```text
9782: F1 clear $36 bit7 and continue
9783: 80 set frame_delay from next byte 10
9785: 01 set subdelay=$39:01, frame_delay=$90:98
9787: 81 random-gated delay/select bytes 20 08
978A: 81 random-gated delay/select bytes 10 04
978D: 1F conditional mask=F, branch/skip target=$01
978F: F1 clear $36 bit7 and continue
9790: 01 set subdelay=$39:01, frame_delay=$90:95
9792: 01 set subdelay=$39:01, frame_delay=$90:95
9794: 01 set subdelay=$39:01, frame_delay=$90:95
9796: 1F conditional mask=F, branch/skip target=$01
9798: F1 clear $36 bit7 and continue
9799: 01 set subdelay=$39:01, frame_delay=$90:99
979B: 02 set subdelay=$39:02, frame_delay=$90:97
979D: F2 compare RAM[$BD] with $03, branch/skip
97A0: 03 set subdelay=$39:03, frame_delay=$90:F0
```

### slot 1 stream $9798

```text
9798: F1 clear $36 bit7 and continue
9799: 01 set subdelay=$39:01, frame_delay=$90:99
979B: 02 set subdelay=$39:02, frame_delay=$90:97
979D: F2 compare RAM[$BD] with $03, branch/skip
97A0: 03 set subdelay=$39:03, frame_delay=$90:F0
97A2: F1 clear $36 bit7 and continue
97A3: 80 set frame_delay from next byte 10
97A5: F3 set loop counter $3D=03
97A7: 01 set subdelay=$39:01, frame_delay=$90:96
97A9: F2 compare RAM[$BD] with $04, branch/skip
97AC: 16 conditional mask=6, branch/skip target=$88
97AE: 01 set subdelay=$39:01, frame_delay=$90:95
97B0: 80 set frame_delay from next byte 01
97B2: 18 conditional mask=8, branch/skip target=$0E
97B4: 80 set frame_delay from next byte 40
97B6: 1F conditional mask=F, branch/skip target=$03
```

## Don Flamenco 2

Initial `$0500` pointer slots after `$B069` setup:

```text
slot 0: $97A2
slot 1: $949A
slot 2: $0900
slot 3: $3839
```

### slot 0 stream $97A2

```text
97A2: F1 clear $36 bit7 and continue
97A3: 80 set frame_delay from next byte 10
97A5: F3 set loop counter $3D=03
97A7: 01 set subdelay=$39:01, frame_delay=$90:96
97A9: F2 compare RAM[$BD] with $04, branch/skip
97AC: 16 conditional mask=6, branch/skip target=$88
97AE: 01 set subdelay=$39:01, frame_delay=$90:95
97B0: 80 set frame_delay from next byte 01
97B2: 18 conditional mask=8, branch/skip target=$0E
97B4: 80 set frame_delay from next byte 40
97B6: 1F conditional mask=F, branch/skip target=$03
97B8: F4 loop countdown/branch parameter 05
97BA: 1F conditional mask=F, branch/skip target=$0C
97BC: F1 clear $36 bit7 and continue
97BD: F3 set loop counter $3D=08
97BF: 01 set subdelay=$39:01, frame_delay=$90:99
```

### slot 1 stream $949A

```text
949A: F0 reselect pattern set through $B139 using $0584
949B: F1 clear $36 bit7 and continue
949C: 80 set frame_delay from next byte 20
949E: 1A conditional mask=A, branch/skip target=$0F
94A0: 04 set subdelay=$39:04, frame_delay=$90:95
94A2: 87 set frame_delay=$39 from low*4 => 1C
94A3: 04 set subdelay=$39:04, frame_delay=$90:95
94A5: 83 set frame_delay=$39 from low*4 => 0C
94A6: 04 set subdelay=$39:04, frame_delay=$90:96
94A8: 1F conditional mask=F, branch/skip target=$17
94AA: 04 set subdelay=$39:04, frame_delay=$90:95
94AC: 87 set frame_delay=$39 from low*4 => 1C
94AD: 04 set subdelay=$39:04, frame_delay=$90:96
94AF: 87 set frame_delay=$39 from low*4 => 1C
94B0: 04 set subdelay=$39:04, frame_delay=$90:95
94B2: 87 set frame_delay=$39 from low*4 => 1C
```

