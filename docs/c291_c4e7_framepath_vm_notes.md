# V12 `$C291/$C4E7` frame-path VM notes

V12 adds `PunchOutFramePathVM.c/.h`, a narrow model of the fixed-bank frame-path gates around `$C291` and `$C4E7`.

This is not a full translation of all animation/collision logic in bank `$C000`. The goal is narrower: stop using the old ad-hoc post-contact `$39/$90` bridge and preserve the timing/control bytes that the original routines gate:

- `$90`: frame/action code used by both selector and display/control paths
- `$92`: latch/timer decremented by `$C4E7`
- `$04FD`: delayed frame-path countdown used by `$C291`
- `$04FE`: secondary countdown used by `$C291`
- `$04FF`: selected/armed frame-path index; high bit is significant
- `$A0/$A1`: animation/control request bytes written by the `$C4E7` side path

## Confirmed disassembly anchors

```asm
C291: A5 90       LDA $90
C293: F0 64       BEQ $C2F9
C295: C9 81       CMP #$81
C297: F0 E2       BEQ $C27B
C299: C9 01       CMP #$01
C29B: D0 5A       BNE $C2F7
...
C2E5: CA          DEX
C2EC: 8E FD 04    STX $04FD
```

```asm
C4E7: A5 90       LDA $90
C4E9: F0 64       BEQ $C54F
C4EB: 30 F7       BMI $C4E4
...
C4FA: C6 92       DEC $92
C4FC: D0 51       BNE $C54F
C4FE: C9 01       CMP #$01
C502: AD FF 04    LDA $04FF
C507: 29 7F       AND #$7F
C509: 8D FF 04    STA $04FF
C50C: A9 82       LDA #$82
C515: 85 A1       STA $A1
C517: A9 81       LDA #$81
C519: 85 A0       STA $A0
C535: E6 92       INC $92
```

## How v12 wires contact to frame path

When the translated `$B457` contact VM reaches the confirmed `$B4D1` write of `$36=$02`, v12 now calls:

```c
PO_FramePathVM_ArmContact(&po->bank0_framepath_vm, po->ram, PO_RAM_SIZE);
```

That arm step writes:

```text
$90   = $01
$92   = $01
$04FD = $00
$04FE = $00
$04FF |= $80
```

This matches the byte shape needed for the modeled `$C4E7` gate to fire on the next frame, clear `$04FF` high bit, and expose `$A0/$A1` in debug.

## Remaining limitations

`$C291` is still only a narrow model. The full version needs the exact callers/meaning of `$AC/$50/$D2/$05B8-$05BC`. `$C4E7` is also narrow; it does not yet run the later `$C550+` command table. This is still progress because the temporary v11 direct post-contact `$39/$90` poke has been replaced by a named frame-path VM with visible state.
