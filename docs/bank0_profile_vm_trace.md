# Bank-0 profile VM trace

This simulates the fixed-bank `$B069` profile-script interpreter using a local Rev-A ROM.

## Glass Joe

profile=$9316 script=$31=$940E table=$33=$9452

```text
00 pc=940E mark=C0 op=FF copy $0500   dst=$0500 count=13 src=$945C data=73 94 9A 94 00 18 81 50
01 pc=9413 mark=FF op=FF copy $0500   dst=$0520 count=13 src=$945C data=73 94 9A 94 00 18 81 50
02 pc=9417 mark=FF op=FF copy $0500   dst=$0520 count=04 src=$9469 data=9A 94 96 94
03 pc=941B mark=FF op=FF copy $0500   dst=$0560 count=13 src=$945C data=73 94 9A 94 00 18 81 50
04 pc=941F mark=FF op=FF copy $0500   dst=$0560 count=02 src=$9471 data=B9 94
05 pc=9423 mark=D0 op=D0 advance/gate gate37=$80
06 pc=9424 mark=98 op=98 wait-marker  gate37=$00
07 pc=9424 mark=98 op=98 wait-marker  gate37=$00
08 pc=9424 mark=98 op=98 wait-marker  gate37=$00
09 pc=9424 mark=98 op=98 wait-marker  gate37=$00
10 pc=9424 mark=98 op=98 wait-marker  gate37=$00
11 pc=9424 mark=98 op=98 wait-marker  gate37=$00
12 pc=9424 mark=98 op=98 wait-marker  gate37=$00
13 pc=9424 mark=98 op=98 wait-marker  gate37=$00
14 pc=9424 mark=98 op=98 wait-marker  gate37=$00
15 pc=9424 mark=98 op=98 wait-marker  gate37=$00
```

`$0500` first 32 bytes after trace:

```text
73 94 9A 94 00 18 81 50 80 FF 80 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00
```

## Don Flamenco 1

profile=$94C3 script=$31=$96CA table=$33=$9745

```text
00 pc=96CA mark=C0 op=FF copy $0500   dst=$0500 count=13 src=$9753 data=82 97 98 97 00 0F 69 38
01 pc=96CF mark=FF op=FF copy $0500   dst=$0520 count=13 src=$9753 data=82 97 98 97 00 0F 69 38
02 pc=96D3 mark=FF op=FF copy $0500   dst=$0520 count=04 src=$9760 data=9A 94 9A 94
03 pc=96D7 mark=FF op=FF copy $0500   dst=$0560 count=13 src=$9753 data=82 97 98 97 00 0F 69 38
04 pc=96DB mark=FF op=FF copy $0500   dst=$0560 count=04 src=$9764 data=8F 97 9A 94
05 pc=96DF mark=D0 op=D0 advance/gate gate37=$80
06 pc=96E0 mark=E0 op=E0 advance/gate gate37=$00
07 pc=96E1 mark=0C op=0C wait-marker  gate37=$00
08 pc=96E1 mark=0C op=0C wait-marker  gate37=$00
09 pc=96E1 mark=0C op=0C wait-marker  gate37=$00
10 pc=96E1 mark=0C op=0C wait-marker  gate37=$00
11 pc=96E1 mark=0C op=0C wait-marker  gate37=$00
12 pc=96E1 mark=0C op=0C wait-marker  gate37=$00
13 pc=96E1 mark=0C op=0C wait-marker  gate37=$00
14 pc=96E1 mark=0C op=0C wait-marker  gate37=$00
15 pc=96E1 mark=0C op=0C wait-marker  gate37=$00
```

`$0500` first 32 bytes after trace:

```text
82 97 98 97 00 0F 69 38 FF FF FF FF 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00
```

## Don Flamenco 2

profile=$9523 script=$31=$96FA table=$33=$974B

```text
00 pc=96FA mark=C0 op=FF copy $0500   dst=$0500 count=13 src=$9768 data=A2 97 9A 94 00 09 39 38
01 pc=96FF mark=FE op=FE write $0500  dst=$050A count=01 src=$9701 data=80
02 pc=9702 mark=FF op=FF copy $0500   dst=$0520 count=13 src=$9768 data=A2 97 9A 94 00 09 39 38
03 pc=9706 mark=FF op=FF copy $0500   dst=$0520 count=04 src=$9775 data=9A 94 CB 97
04 pc=970A mark=FF op=FF copy $0500   dst=$0560 count=13 src=$9768 data=A2 97 9A 94 00 09 39 38
05 pc=970E mark=FF op=FF copy $0500   dst=$0560 count=04 src=$9779 data=8F 97 BC 97
06 pc=9712 mark=D0 op=D0 advance/gate gate37=$80
07 pc=9713 mark=66 op=66 wait-marker  gate37=$00
08 pc=9713 mark=66 op=66 wait-marker  gate37=$00
09 pc=9713 mark=66 op=66 wait-marker  gate37=$00
10 pc=9713 mark=66 op=66 wait-marker  gate37=$00
11 pc=9713 mark=66 op=66 wait-marker  gate37=$00
12 pc=9713 mark=66 op=66 wait-marker  gate37=$00
13 pc=9713 mark=66 op=66 wait-marker  gate37=$00
14 pc=9713 mark=66 op=66 wait-marker  gate37=$00
15 pc=9713 mark=66 op=66 wait-marker  gate37=$00
```

`$0500` first 32 bytes after trace:

```text
A2 97 9A 94 00 09 39 38 80 80 80 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00 00
```

