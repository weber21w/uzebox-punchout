# Opponent-presentation OAM pose notes

## Confirmed data path

Each 16-byte bank-9 presentation record contains a pointer at offset `+$02`.
That pointer addresses a two-entry table of pose-record pointers. During setup,
`$BD31` and `$BD38` call `$C85C` with selector offsets zero and two, expanding both
records into OAM.

Before expansion, `$BCF2 -> $BEED` applies the two small OAM patch-list blocks
stored immediately after the profile record. The global `$AF4F` seed occupies OAM
entries 0-2 and uses tiles `$FD/$FE` to drive the MMC2 high-pattern-table latch.
The extractor excludes those three hardware/latch sprites from the visible-pose
counts.

## Pose-record structure

The original renderer interprets each pose record through three independent
command streams:

- `$C978`: relative position stream;
- `$CC8B`: palette, priority, and flip attribute stream;
- `$D176`: tile-number stream and tile stepping/control.

The extractor executes the actual Rev-A fixed-bank code instead of duplicating
those compressed formats in Python. This makes the output reusable when the same
rendering machinery is connected to later fight and referee records.

## Results

- 16 presentation profiles;
- 11 canonical pointer/CHR/OAM asset groups;
- 32 profile-pose rows;
- 21 unique pose pointers;
- 276 visible sprites across both poses of the canonical groups;
- 1-30 visible sprites in an individual canonical pose.

The pose CSV records bounding boxes, exact tile sets, palette usage, flips,
priority counts, emulated instruction counts, and an OAM SHA-1 fingerprint. The
sprite CSV records every expanded OAM entry individually.

## Rendering assumptions

Private previews use the profile's initial `$E000` high/FE CHR bank and apply the
exact 11-byte presentation palette patch at `$3F0D-$3F17`. All extracted visible
sprites use palette 0 or 1, both covered by that patch. OAM Y is displayed as the
NES on-screen coordinate `stored_y + 1`.

## Structural finding

The resulting images are deliberately fragmentary. They contain moving OAM
overlays rather than the complete presentation portrait. Large portions of the
opponent, lettering, and framing are background tiles loaded through the profile
`+$00` pointer by `$C105`. The next pass should decode those PPU command lists,
reconstruct their nametable/attribute output, and composite the v95 OAM overlays
at their native screen coordinates.
