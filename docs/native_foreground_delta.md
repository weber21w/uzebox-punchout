# Incremental foreground preparation (v68)

The goal remains active and incomplete. This is an unselected renderer
component, with no new release. The production Working/Present hooks, full
link and memory/IRQ limits, physical field-469 handoff and whole-bout pacing
still require implementation and verification. Deployment must remain one
padded dependency-embedded PUNCHOUT.UZE, without EEPROM or runtime sidecars.

## Exact changed-row computation

Select `NativeForegroundRowsDelta.c` instead of `NativeForegroundRowsCached.c`
or `PunchOutNativeForegroundRows.c`. Link `NativeForegroundDeltaMark.s` and
the existing exact snapshot comparison assembly. FG64 direct-SPI key/matcher/
decoder selection is unchanged. The FC67/DP66 images from v67 are unchanged:
all fourteen remain 131,072 bytes, with 485 free bytes in Sandman.

The incremental path uses 342 bytes of the already required 448-byte shared
preparation workspace. It adds no static SRAM or SPI allocation. Its layout
is dirty rows0..17, events18..35, key36..284, vector286..309 and batch318..341.
Callers supplying only 324..341 bytes retain the existing exact full-rebuild
cache behavior. Frame tokens remain six bytes. The inherited private-table,
working-OAM stability, exclusive SPI admission and image lifetime contracts
still apply. Every writer of pose scratch must use the selected cache entry
or explicitly invalidate FC67 before writing.

The producer reads the old exact snapshot. For each changed OAM entry it
marks the union of its previous and current vertical coverage in Y80..223,
using the original X clipping rules and current sprite height. Geometry
changes force a full rebuild. Otherwise, changed pattern banks add coverage
only for entries fetching from that bank: eight-pixel sprites use low FE;
sixteen-pixel sprites choose low/high using tile bit0.

Camera scroll is not an input of the source-only Foreground_Key. It belongs
to later composition/coordinates and can change without changing this table.
Likewise, high FE changes cannot change an eight-pixel sprite source. Such
changes still update the exact stored snapshot; they do not rewrite table
rows. This optimization must not be substituted for the priority-bearing
Mac/referee key or their original scroll handling.

Assembly computes changed-entry coverage, changed-bank coverage and bitmap
population. Broad coverage exceeding 64 rows selects the existing complete
resolver; this chooses how to compute the same table. It does not approximate
pixels, skip gameplay updates or move a field deadline. When broad coverage
is discovered early, remaining old snapshot bytes need not be read because
the entire table and snapshot will be replaced.

For a partial rebuild, current sprite events split affected intervals, the
unchanged FG64 resolver computes exact row vectors and only affected rows
are written. Rows outside the affected set remain private, exact old rows.
A full rebuild uses the unchanged complete resolver. Both paths invalidate
FC67 before any table write and commit the new snapshot before validity one.
Unknown keys, malformed input or interrupted transfers leave the frame
unready. The coordinator and cold resolver still contain C; conversion of
all critical work to assembly is incomplete.

## Verification and corrected fixture ownership

The consecutive-field check found that the older interval/cache fixture's
left workspace guard at0x8ff overlapped the last OAM X byte. Its old
reference/candidate comparisons used the same altered byte; those fixture
inputs must not be described as byte-identical ROM snapshots. Archived v63..67
reports remain archived component results, with this input-scope limitation.
This does not affect the separate original-ROM mechanics/core/OAM replay.

The current v68 fixtures place workspace at0x920, separate from OAM0x800..8ff.
The consecutive-field test independently compares the table with a host C
FG62 scalar resolver on its original images and checks the complete original
OAM after every field. No frame ID, pose selector or expected output enters
the AVR producer. The new 22-field corpus also uses the corrected placement.

Both GCC7.3 and GCC16.1 pass:

- 3,548 assembly/C/Python changed-entry cases: all Y values, both heights,
  clipping boundaries, changed/unchanged entries,61-entry inputs, invalid
  arguments, retained bitmap bits, input guards and AVR ABI.
- 4,352 assembly/C/Python bank-coverage cases and4,352 assembly/C bitmap
  counts, including zero, all144 bits and every individual bit. Both assembly
  coverage functions save only two registers. No static SRAM is introduced.
- All22 corrected cold/hit fields across all14 profiles match all432 table
  bytes against the original FG62 scalar AVR implementation.
- 1,792 consecutive captured fields per compiler (all14 profiles, defense and
  pressure,64 fields each) match all432 bytes against the independent host
  scalar FG62 implementation on original FG62 images. The actual row write
  set, all unrelated SPI bytes, OAM, the exact final snapshot, IRQ-workspace
  overwrite and epoch wrap are checked. These are preserved executed-ROM
  inputs, not fresh ROM execution or independent unseen catalog coverage.
- 140 selected324-byte fallback comparisons per compiler produce the same
  complete table. The larger342-byte route retains all token/ABI guards.
- Ten transfer faults per compiler cover snapshot read, invalidation, actual
  partial row write, snapshot write and final commit, each with epoch wrap or
  window closure. Failed frames stay unready; retries recover exact tables.
  Eleven malformed headers reject without writes; seven changed-input cases
  cannot falsely reuse the old snapshot.

The byte/snapshot tests use real kernel SPI in the AVR simulator. Faults are
completed-transfer epoch/window events; a concurrent ISR stealing SPI is
still not simulated or authorized by this protocol.

## Actual timing and limits

The1792-field sequence contains1133 exact input hits,269 changed snapshots
requiring zero table writes,45 partial table updates and345 full rebuilds.
Counts and write sets match under both compilers.

| Foreground stage category | Count | GCC7.3 clocks | GCC16.1 clocks |
|---|---:|---:|---:|
| Exact hit |1133|18,752..18,957|17,871..18,081|
| Snapshot-only change |269|45,421..50,145|43,290..48,187|
| Partial table update |45|57,176..97,204|54,945..95,161|
| Full rebuild |345|135,057..196,812|132,178..194,886|

A controlled16-row Sandman priority change reaches final commit in63,211 /
61,267 clocks under the epoch-at-commit fault fixture; its failed caller is
unready. A normal full cold Sandman stage is164,205 /162,369 clocks. These
are foreground-only measurements, not whole-field/gameplay timing.

1,447 of1792 foreground stages meet the optimistic124,440-clock allowance;
345 exceed it. This EXCLUDES glyphs, commands/cache preparation, the game
core, audio/other IRQs and physical admission. The full-field deadline is not
proved. Broad changes can cost more than the previous early-miss full cache
because deciding incremental coverage adds work. This variant remains
unselected until the complete path meets all required fields.

Observed component stack maxima are159/158 bytes, not nested main/IRQ bounds.
Linked stage-test text is13,852/13,900 bytes, including legacy reference and
small-capacity fallback roots. This is not a whole-target flash delta or fit.
An initial cache still starts invalid, so field469 is not established by
warm-cache measurements. Full composition/font relocation and target flash/
SRAM still need a current final link. No pixels, handoff field or gameplay
clock have been altered to conceal a missed deadline.

Aggregate: `python3 tools/verify_native_v68.py`. The current playable UZE is
unchanged. The entire game, original graphics, physical469 handoff and normal/
SLOW whole-bout pacing remain the completion requirements.
