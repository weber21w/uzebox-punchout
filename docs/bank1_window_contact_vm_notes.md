# v31 bank-1 King Hippo window/contact VM notes

v31 adds a narrow King Hippo-specific window/contact layer on top of the bank-1
scheduler/`$B196` stream path added in v30.

This is still provisional, but it is intentionally isolated so the eventual ROM
contact-byte translation can replace only `PunchOutBank1WindowVM` and
`PunchOutBank1ContactVM`.

## Current modeled behavior

- Hippo is guarded by default.
- Normalized frame code `$19` is treated as the mouth-open tell.
- During mouth-open frames, only head/star punches are exposed through the
  generic fight-contact VM.
- A successful mouth/head hit opens a belly vulnerability timer for 90 modeled
  frames.
- While the belly timer is nonzero, body/star punches are allowed and use
  Hippo-specific damage overrides.
- Normal body/head openings from other opponents are not reused for Hippo.

## Provisional frame-code mapping

```text
$15 guarded / idle
$16 guarded recover
$17 attack / hook-like
$18 guarded recover
$19 mouth open tell
$1A special / heavy attack
```

The mapping comes from normalized `$B196` emissions. It does not claim exact NES
hitbox timing yet.

## Contact policy

```text
mouth-open head/star hit -> 0 damage, opens belly timer
belly-open body hit      -> 6 damage, 300 score
belly-open star hit      -> 8 damage, 500 score
Hippo special attack     -> 8 Mac damage, side-dodgeable
Hippo uppercut class     -> 6 Mac damage, duckable
hook-like attack         -> 5 Mac damage
```

The 0-damage mouth hit is deliberate. In the current model it is a state-change
hit that opens the belly window rather than direct health damage.

## Debug fields

The render stub now shows bank-1 values in the same debug area previously used
mostly for bank-2:

```text
B1W window class/source/frame code/belly timer
B1C contact result/flags/damage/avoid/final-avoid
```
