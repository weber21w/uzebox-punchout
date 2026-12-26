# Semantic row memo: coverage and invalidation reference (v103)

The next substantial preparation optimization is to reuse previously computed
semantic rows when the inputs affecting that row remain unchanged. This
checkpoint supplies a coverage audit and a conservative invalidation reference.
It does not yet add a production cache, allocate SPI memory, publish a field,
or establish a deadline or pixel proof.

The source-bound portable row oracle evaluates every one of the7,806 retained
original-ROM display snapshots, two color variants,144 body rows per snapshot:
2,248,128 accepted rows, zero unresolved. Native foreground IDs/X also match
the independent scalar sprite producer after the established stable/collected
ID remaps. The28 bound defense/pressure streams contain14,336 logical updates.
These are existing executed-ROM captures, not a fresh ROM run or full bouts.

Across14,308 adjacent update pairs and both color variants,4,120,704 row
transitions are compared:3,298,376 (80.04%) have exactly equal semantic rows.
Complete conservative input keys repeat9,068 times (63.38% of transitions).
Those keys include entire OAM,211 mutable shadow bytes,palette and captured
PPU/mapper controls. Equal semantic output alone excludes palette differences
and does not prove that physical source-cache slots retain their pixels.

The portable dirty_rows reference in audit_native_row_invalidation.py marks:

- Every row when configuration/generation tags, sprite height, low-FE or
  high-FE banks differ. The production tag must include match,tired,blank/font
  generation and reader/image identity; reinitializing assets must invalidate
  the memo. The captured corpus compares each tired variant separately.
- The union of old/new visible vertical spans for every changed four-byte OAM
  slot. This covers first-eight sprite selection/priority changes in those
  spans; it does not assume unchanged sprite order or opacity.
- Each affected Mac/referee band from the physical shadow layout, including
  Mac's three-part victory feet and mutable referee palette attributes.
  The unfetched Mac shadow rows28/29 do not affect body Y80..223.
- Every row whose exact incoming mapper latch differs, including changes that
  persist beyond the vertical extent of a changed FD/FF sprite.
- Every row whose original sprite-zero viewport differs, preserving the
  special mixed top/bottom fine-scroll field and16-bit Y254/255 splits.

All4,120,704 row transitions satisfy the conservative rule: every predicted
clean row has identical eleven-byte output. It proves2,998,348 clean rows
(72.76%); another300,028 equal rows are conservatively marked dirty. The
reference masks are written as28 compact bound mask streams. No actual AVR
memo implementation or arbitrary-state proof follows from this finite audit.

Coverage/reuse digest:
27b5b93dad3cc1a4fcea730565aeb3696f8943df2d115fe0095e076a73ccbe7a.
Invalidation mask digest:
b090c6a2d4374f12a9ad8a5a13cf99175da2ba3b0dec2c64939569a4aae6cd78.

## Required implementation and proof

Keep the memo's output semantic: IDs and actor code/coordinates, not physical
cache addresses. Every reused row must still pin/resolve sources during the
current preparation, so eviction between fields cannot corrupt graphics.
Preserve existing checked public row APIs. An internal cached Visit path may
bypass only row production after its complete mask/latch/viewport check.

Use an explicitly reserved region in each131072-byte image. Minimum free
space remains20,791 bytes, but the allocation and overlap proof must precede
runtime use. One semantic row is nine bytes when its validated ID fits16 bits;
retain latch/viewport metadata where required. Transport old inputs in blocks
through existing workspace instead of adding full old/new snapshots to SRAM.

Make cache updates transactional: invalidate before the first mutation and
commit input identity only after the complete field succeeds. Expired epochs,
closed windows, IO errors and partial writes must force a fresh preparation;
no failed field may publish. Asset/reader initialization must clear validity.
A reused semantic row still passes current Push checks and source lifetime.

Implement critical mask/transport/row paths in ASM, compare against this
reference with deterministic edge/fuzz cases, then run the complete C/ASM/SPI
matrix and real original-ROM movement integration. Measure changed fields,
cold cases and complete bouts, not only repeated warm fields. Source lifetime,
packed SRAM/full-target fit, original pixels, field469/live HUD/crowd,
normal/SLOW pacing and real ISR/SPI admission remain required.

The current verified code checkpoint isv102, not a new playable release.
Production PO_NATIVE_VIDEO=0. Existing padded PUNCHOUT.UZE is unchanged,
SHA256 d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea.
Goal ACTIVE / INCOMPLETE. Final distribution remains one padded .uze with
packrom dependency= embedded assets and no EEPROM/runtime sidecars.
