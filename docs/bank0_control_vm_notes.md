# Bank-0 control VM notes

V10 adds `PunchOutControlVM.c/.h`, a small bridge between the C contact rules and the ROM-style bank-0 selector state.

This is not the final contact routine translation. Its job is narrower: keep `$36/$37/$39/$90` moving in the same shape expected by `$B10A/$B139` so the pattern VM can leave the initial idle loop when Mac/opponent interaction happens.

## Confirmed selector facts

The fixed-bank frame path includes this order:

```text
$A699: JSR $B069   ; profile loader
$A69C: JSR $B10A   ; action-set selector
$A69F: JSR $C291   ; still untranslated control/contact path
$A6A2: JSR $B196   ; pattern stream VM
$A6A5: JSR $C3D9   ; still untranslated boxer/Mac display/control path
$A6A8: JSR $C4E7   ; still untranslated boxer/Mac display/control path
...
$A6C0: JSR $B457   ; control/contact path containing $B4D1
```

`$B10A` maps low bits of `$36` to selected action-set IDs:

| `$36` bit | selected action set |
|---:|---:|
| bit 0 / `$01` | `$01` |
| bit 1 / `$02` | `$07` |
| bit 2 / `$04` | `$06` |
| bit 3 / `$08` | `$02` |

The direct fixed-bank write at `$B4D1` is confirmed:

```asm
B4CF: A9 02    LDA #$02
B4D1: 85 36    STA $36
```

That means the original control/contact code can force `$36=$02`, and the next selector pass picks action set `$07`.

## V10 provisional C bridge

The C bridge writes clean low-bit requests to `$36`, clears `$37`, and sets `$39/$90` so the selector can run:

| C reason | write to `$36` | selector target |
|---|---:|---:|
| body hit | `$02` | `$07` |
| head hit | `$01` | `$01` |
| counter/star hit | `$04` | `$06` |
| opponent whiff | `$08` | `$02` |
| opponent hit Mac | `$02` | `$07` |

The body-hit mapping is anchored by the `$B4D1` write. The others are deliberately named and exposed in debug so they can be replaced once `$C291/$C3D9/$C4E7/$B457` are translated.

## Debug fields

The stub renderer now shows:

```text
CTL R F Q S
```

Where:

- `R` = last `PO_CONTROL_REASON_*`
- `F` = last `$36` value written by the control VM
- `Q` = last `$37` request value
- `S` = selected action-set hint that `$B10A` should choose

## Next translation target

The next real blocker is translating the contact/control routines around `$B457-$B530` and the frame-path calls to `$C291/$C3D9/$C4E7`. Those should replace the provisional C reason table with exact writes.
