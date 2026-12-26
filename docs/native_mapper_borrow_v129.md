# Mapper recalculation experiments, v129

Two standalone assembly dataflows reproduce the original mapper results but
regress on the measured Sandman transitions. Neither is selected or integrated
into the field producer. This checkpoint records a rejected optimization and
the instruction profile that changed the next implementation target.

The snapshot-seed path takes a previously computed 30-byte latch bitmap and
a conservative mask. It evaluates all 64 current sprites, including invisible
helpers, first-eight saturation, flips, FD/FE triggers and dummy FE fetches,
only for affected lanes. It retains full 240-line results, current foreground
group masks and boundary events. `NativeMapperDirty240.s` compares complete
old/new OAM records and marks both evaluation intervals. A caller must mark
all lines when height, viewport, sprite-zero split or background state changes.
This prototype has no verified IF01 snapshot-protocol integration.

The current-background path computes the current background first, then
evaluates sprites only on background-zero or possible FD-clear lanes. It
avoids borrowing an old snapshot, but preparing the background introduces
work the original dummy/override logic often avoids.

Both compilers pass 823 input pairs: 480 first-eight boundary cases covering
every Y at both heights, 256 deterministic fuzz pairs, 84 adjacent pairs from
existing executed-ROM captures and three explicit Sandman transitions.
Every current full AVR result is checked against independent pattern-fetch
semantics on all 240 lines: 197,520 checks per compiler. Both candidates then
match the full AVR latch bitmap, groups, events and cache metadata. ABI, zero
register, physical stack, input preservation and memory bounds are checked.
Nine metadata guards, six consumer interruptions, six preparation
interruptions and 12 fresh-epoch recoveries pass per compiler. These are
logical mutations in the CPU model. Background lookup is a counted C mock;
there is no kernel SPI, hardware, fresh original-ROM or full-field run here.

Both semantic digests are
`faae6108e8ed213a16b31799dc0761cbb556ef10fdae2639f27456c7398c1bdf`.

| Sandman transition | Full mapper | Mask creation + masked mapper | Current BG + critical lanes |
| --- | ---: | ---: | ---: |
| 46 to 47, G7 | 19,503 | 3,952 + 15,870 = 19,822 | 5,721 + 18,926 = 24,647 |
| 47 to 48, G7 | 19,503 | 3,952 + 15,870 = 19,822 | 5,721 + 18,926 = 24,647 |
| 56 to 57, G7 | 19,503 | 5,452 + 17,831 = 23,283 | 5,721 + 18,926 = 24,647 |

G16 has the same snapshot-seed costs; its background preparation costs 5,751,
so the second candidate regresses by 5,174 rather than 5,144 cycles. The
combined implementation's ordinary full-entry sample costs 20,902 cycles.
Its largest standalone stack is 23 bytes versus 20 for the reference.
The extra data stays within the existing 432-byte workspace, but there is
no complete application fit or stack proof for integrating these candidates.

The original 19,503-cycle instruction profile is identical in these three
Sandman samples and both compilers:

| Region | Cycles |
| --- | ---: |
| Setup | 1,117 |
| Sprite evaluation/counts | 10,989 |
| Background loop | 578 |
| Foreground group construction | 3,847 |
| Foreground boundary events | 2,898 |
| Publication checks | 74 |

The profile sums to the complete measured function cost. In these cases the
background loop does not call the background lookup mock at all. The new
background-first path therefore adds unnecessary work. Constructing another
dirty mask is also too expensive. A different protocol might reuse an
already validated mask, but that is unimplemented and unproved here.

The next candidate combines the original foreground group and event
bookkeeping, which currently costs 6,745 cycles, while retaining the
unchanged full mapper calculation. The v128 producer and all prior sources
remain frozen. The release is unchanged, and the full game goal remains
active and incomplete. Distribution still requires one padded `.uze` with
embedded packrom `dependency=` assets, no EEPROM or runtime sidecars.
