# Event-driven OAM selection, v146

The new assembly selector takes a real 256-byte OAM snapshot and preserves the
first-eight rule across all 64 sprite entries. On the 40 committed original-ROM
snapshots, building its schedule and querying all 241 rows costs **23,080–27,224
CPU clocks**. The flat-scan C benchmark costs roughly **205,000–218,000 clocks**
for the same selection output. The measured improvement is about **8–9×** for
this stage. It does not establish whole-game frame speed.

`NativeOamSchedule_Build` sorts the visible Y/index pairs once. Sprite heights
are uniform within a field, so start and end events share this order; separate
cursors maintain an eight-byte active bitset. `Line` returns the lowest eight
active OAM indices. All active entries remain tracked, including entries beyond
the first eight, so later priority changes cannot lose a previously hidden
sprite. Sorting is stable at equal Y values.

The current selected indices are cached until the next start or end event.
Callers consume the owned eight-byte view at `state +
PO_OAM_SCHEDULE_INDICES_OFFSET` before another call. Cached rows avoid rescanning
the active set and copying its output. The state uses **152 caller-owned bytes**;
the assembly adds **546 flash bytes** (Build 178, Line 368) and no static SRAM,
SPI storage or EEPROM. Each leaf saves two stack bytes. The compiled C consumer
uses four bytes including its nested call.

Y coordinates do not wrap: OAM Y239 can select a sprite on row 240, while Y240,
254 and 255 cannot select one on rows 0..240. The selector supports both 8- and
16-pixel heights, repeated queries and forward jumps. Backward queries, invalid
headers/pointers and unsupported heights reject without modifying the state.
Build reads all 64 Y values; no source pointer is retained. The frontend must
hold the matching immutable OAM snapshot while later stages fetch its tile,
attribute and X values. State ownership excludes concurrent mutation.

The deterministic AVR tests pass under GCC 7.3 and GCC 16.1:

- 2,289 builds and 69,626 valid queries per compiler, including 52,766 cached
  and 16,860 event queries.
- Every Y byte, all 64 priority positions at boundary Y values, 128 randomized
  fields, 32 adversarial fields and 40 committed ROM fixtures from all 14
  opponents. Every complete field queries rows 0..240; repeats and boundary
  jumps are checked too.
- The 40 committed fields also run at their actual relocated addresses in the
  strict core/catalog/raster/selector link.
- Exact active sets, event cursors, next-event boundaries, padded indices,
  source immutability, unused storage, memory bounds, C ABI/stack restoration,
  invalid-input handling and a compiled C consumer of the cached view.

Both compilers produce identical assembly bytes and the same result digest:
`ff1b3311129c10cfed28f9a70b8f9290d2e409ef4d8d833381c4e878b6ea6c70`.
The vector digest is also unchanged from the initial uncached implementation.
The executable benchmark includes the new Build cost plus 241 distinct Line
calls; extra verification repeats and invalid queries are excluded. The C
baseline performs the same geometric selection and padded output, without
sorting, MMC2 transfers or pixels.

| Workload | Build clocks | Build + 241 queries |
|---|---:|---:|
| Committed ROM snapshots | 1,898–2,643 | 23,080–27,224 |
| Randomized fields | 11,521–19,442 | 55,548–71,669 |
| Adversarial fields | 787–32,312 | 15,247–86,245 |

Individual Line calls cost 60–3,005 clocks in the tested domain. These calls run
outside the active raster; this is not a proof that they fit a scanline or the
v143 48-clock work window. The captured-field costs are measured examples, not
a universal bound for all game states or complete field work.

The real strict joint links retain all public gameplay-core roots, the complete
v145 compiled-stencil catalog/APIs, the v141 raster and both new selector APIs.
They allocate **61,218 bytes with GCC 7.3 and 61,216 with GCC 16.1**, leaving
222 and 224 bytes below the 61,440-byte application ceiling. The old graphics
and raster inputs remain unchanged. This component fit excludes the missing
frontend/kernel, pattern-fetch/mapper integration and packet publisher. The
152-byte state still needs an actual full-application SRAM allocation.

This is a runtime selection component verified with executed-ROM captures; no
new original-ROM execution is added here. Pattern reads, read-before-trigger
MMC2 behavior, dummy/prerender fetches, sprite/background pixel priority and
conversion to the renderer's case IDs remain subsequent stages. It does not
publish packets or enable `PO_NATIVE_VIDEO`, which remains zero. Full scene
graphics, field-469 handoff, whole-bout pacing, full Mac fidelity and the complete
128-KiB SPI/SRAM/flash allocation remain open. The old v143 SPI-space and
palette-coverage limitations still apply.

The existing single padded `dist/128k/PUNCHOUT.UZE` is unchanged. The goal remains
active and incomplete; final delivery must keep embedded packrom `dependency=`
assets, with no EEPROM or runtime sidecars.
