# `$B196` pattern VM notes, v8

v8 tightens the C-side pattern-stream VM for fixed-bank `$B196`. The project
still does not emulate the full 6502 engine, but the command families now match
the decoded handler structure much more closely than v6/v7.

## Dispatch gate

The original routine begins with a gate:

```text
$B196: if $38 == 0: RTS
$B19A: if $90 != 1: RTS
$B19F: DEC $39; if $39 != 0: RTS
$B1A3: INC $39; dispatch next stream opcode
```

The scaffold currently uses coarse opponent events, so it does not yet execute
this gate once per original NES frame. It does preserve the timer semantics in
the event durations.

## Implemented command families

```text
0N     set $39=N, load next byte into $90, set $92=1
1N     conditional branch through $AEAB carry behavior
2N     set $39=N, choose one of next eight bytes into $90 using $18&7
80     load following byte into $39
81     choose one of next two bytes into $39 using old $18 sign bit
82-8F  set $39 = lowNibble * 4
90-EF  write lowNibble bytes to absolute RAM and continue
F0     load $0584 and jump through $B139 action-set selection
F1     clear bit 7 of $36 and continue
F2     compare RAM[zp] to immediate and branch/skip
F3     set loop counter $3D
F4     decrement $3D and branch while nonzero
```

## v8 corrections

- A timer byte of `0` is not a one-frame delay. Because `$39` is decremented as
  an 8-bit value, writing zero causes a wrap-length wait. The one-byte scaffold
  represents that as `255` frames.
- `$1N` branch behavior is not `(rng & mask) == mask`. The branch is taken when
  `$AEAB` leaves carry set. Reduced for this VM: branch when `N == $F` or
  `N > ($18 & $0F)`, with equality explicitly skipping.
- `$F4` now wraps the loop counter like an 8-bit decrement.

## Debug fields

The debug renderer shows:

```text
B196: op arg frame off
CLS : provisional gameplay class from $90/frame code
FAM : decoded $B196 command family
ASET: selected action-set index
STR : selected pattern stream pointer
```

`CLS` remains a gameplay approximation. `FAM` is the more trustworthy VM-level
classification.

## Current limitation

The next blocker is not another stream byte parser. It is per-frame integration:
`$B10A/$B139` and `$B196` need to be called in the same cadence/order as the NES
fight loop, and the code that writes `$36/$37/$0580-$058D` during Mac/opponent
interactions still needs to be translated.
