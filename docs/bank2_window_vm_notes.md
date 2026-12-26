# Bank-2 window VM notes, v28

v28 adds a narrow bank-2 contact-window classifier for Von Kaiser and Great Tiger.

The previous bank-2 path could select `$B196` pattern streams and bind proven `$C550` frame-command streams, but the fight loop still treated the resulting frame codes as broad attack/tell buckets. This pass adds a small layer that turns the normalized `$90` frame code plus selected `$C550` side effects into opponent-facing windows.

## Current frame-code mapping

| Code | Von Kaiser | Great Tiger | Meaning used by C scaffold |
|---|---|---|---|
| `$01` | yes | yes | idle/body-open |
| `$02` | yes | yes | recover/body+head-open |
| `$10` | yes | yes | major tell/body+head-open |
| `$16` | yes | yes | left jab attack |
| `$17` | yes | yes | right jab attack |
| `$18` | no | yes | Great Tiger special attack |
| `$19` | no | yes | Great Tiger special attack |
| `$40` | yes | yes | counter-star tell |
| `$41` | yes | yes | counter-star recover/open |

## Side effects currently watched

The classifier also watches side effects captured by the `$C550` VM:

- `$80 == $08/$10`: reinforce tell/open-window classification.
- `$91 == $82/$83`: reinforce special-attack classification.
- `$52/$53 != 0`: mark pending recover/head-open state.
- `$97 != 0`: mark counter-star state.
- missing/unproven stream results suppress window replacement.

These are still conservative labels. The value is that bank-2 contact windows now have a single replacement point when the exact Von Kaiser / Great Tiger visual-to-hitbox routine is translated.

## Runtime order change

For bank 2 only, the per-frame order is now:

```text
Mac action VM
Opponent `$B10A/$B139/$B196` VM
`$C291/$C4E7/$C550` frame-command VM
bank-2 window classifier
fight contact VM
bank-0 contact bridge
```

Bank 0 keeps the older order so the already-decoded `$B457` body-contact bridge is not delayed by this pass.
