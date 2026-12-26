# `$C4B3` frame-command stream initializer

v14 binds the previously dormant `$C550` frame-command VM to the bank-0 opponent data path.

The fixed-bank path around `$C491-$C4BD` does this:

```text
Y = $03                       ; opponent matchup record offset
A = $90                       ; frame code / animation command family
if A < $40:
    X = A
    $E0/$E1 = [$8002 + Y]      ; opponent record ptr1
else:
    X = A - $40
    $E0/$E1 = [$8004 + Y]      ; opponent record ptr2
Y = X * 2
$94/$95 = [($E0),Y]            ; stream pointer for $C550
```

For bank 0, the relevant table anchors are:

| matchup | opponent | ptr1 table | ptr2 table |
|---:|---|---:|---:|
| `$00` | Glass Joe | `$8AEF` | `$8B23` |
| `$10` | Don Flamenco 1 | `$8B27` | `$8B5B` |
| `$20` | Don Flamenco 2 | `$8B27` | `$8B5B` |

`src/PunchOutBank0FrameCommands.c` now contains generated lookup tables for that path plus 64-byte windows for candidate stream starts. The live core calls `PO_Bank0FrameCommandsRunTrigger()` when the modeled `$C4E7` gate fires, rather than ticking `$C550` blindly every frame.

This is still not full parity. Some ptr2 table entries quickly leave the clean bank-local pointer range or appear to be code/data bytes when interpreted as 16-bit pointers. The generated data is therefore treated as candidate stream windows, not proof that every entry is a valid complete stream.
