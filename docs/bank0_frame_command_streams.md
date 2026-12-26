# Bank-0 `$C550` frame-command streams

Generated from the local Rev-A ROM by `tools/generate_bank0_framecmd_data.py`.

v16 keeps the raw 64-entry pointer tables for inspection, but only emits
runtime byte streams for codes proven by frame/contact traces or by
normalized bank-0 $B196 emissions.

Important: $B196 emits visual codes such as $95-$99. $C4E7 clears bit7
before $C550 dispatch, so those emissions prove $15-$19 bindings.

`$C4B3-$C4BD` selects a stream pointer using `$90`:

- `$90 < $40`: use opponent record `ptr1`.
- `$90 >= $40`: subtract `$40` and use opponent record `ptr2`.
- selected pointer is written to `$94/$95`; `$93` is the byte index consumed by `$C550`.

## Pointer table anchors

| matchup | low table | high table | proven frame codes |
|---:|---:|---:|---|
| `$00` | `$8AEF` | `$8B23` | `$01` `$02` `$10` `$15` `$16` `$19` `$40` `$41` |
| `$10` | `$8B27` | `$8B5B` | `$01` `$02` `$10` `$15` `$16` `$17` `$18` `$19` `$40` `$41` |
| `$20` | `$8B27` | `$8B5B` | `$01` `$02` `$10` `$15` `$16` `$17` `$18` `$19` `$40` `$41` |

## Proven bindings

| matchup | code | table | index | pointer |
|---:|---:|---:|---:|---:|
| `GLASS`/`$00` | `$01` | `$8AEF` | `$01` | `$8B71` |
| `GLASS`/`$00` | `$02` | `$8AEF` | `$02` | `$8E93` |
| `GLASS`/`$00` | `$10` | `$8AEF` | `$10` | `$901F` |
| `GLASS`/`$00` | `$15` | `$8AEF` | `$15` | `$8C4D` |
| `GLASS`/`$00` | `$16` | `$8AEF` | `$16` | `$8BC2` |
| `GLASS`/`$00` | `$19` | `$8AEF` | `$19` | `$905B` |
| `GLASS`/`$00` | `$40` | `$8B23` | `$00` | `$90FD` |
| `GLASS`/`$00` | `$41` | `$8B23` | `$01` | `$91BA` |
| `DON1`/`$10` | `$01` | `$8B27` | `$01` | `$8B5F` |
| `DON1`/`$10` | `$02` | `$8B27` | `$02` | `$8E93` |
| `DON1`/`$10` | `$10` | `$8B27` | `$10` | `$901F` |
| `DON1`/`$10` | `$15` | `$8B27` | `$15` | `$8C44` |
| `DON1`/`$10` | `$16` | `$8B27` | `$16` | `$8BB9` |
| `DON1`/`$10` | `$17` | `$8B27` | `$17` | `$8CE3` |
| `DON1`/`$10` | `$18` | `$8B27` | `$18` | `$8B97` |
| `DON1`/`$10` | `$19` | `$8B27` | `$19` | `$909E` |
| `DON1`/`$10` | `$40` | `$8B5B` | `$00` | `$90A3` |
| `DON1`/`$10` | `$41` | `$8B5B` | `$01` | `$91BA` |
| `DON2`/`$20` | `$01` | `$8B27` | `$01` | `$8B5F` |
| `DON2`/`$20` | `$02` | `$8B27` | `$02` | `$8E93` |
| `DON2`/`$20` | `$10` | `$8B27` | `$10` | `$901F` |
| `DON2`/`$20` | `$15` | `$8B27` | `$15` | `$8C44` |
| `DON2`/`$20` | `$16` | `$8B27` | `$16` | `$8BB9` |
| `DON2`/`$20` | `$17` | `$8B27` | `$17` | `$8CE3` |
| `DON2`/`$20` | `$18` | `$8B27` | `$18` | `$8B97` |
| `DON2`/`$20` | `$19` | `$8B27` | `$19` | `$909E` |
| `DON2`/`$20` | `$40` | `$8B5B` | `$00` | `$90A3` |
| `DON2`/`$20` | `$41` | `$8B5B` | `$01` | `$91BA` |

## Runtime stream windows

These are 96-byte windows around proven bank-local starts, not complete proof of final stream extent.

- `$8B5F`
- `$8B71`
- `$8B97`
- `$8BB9`
- `$8BC2`
- `$8C44`
- `$8C4D`
- `$8CE3`
- `$8E93`
- `$901F`
- `$905B`
- `$909E`
- `$90A3`
- `$90FD`
- `$91BA`
