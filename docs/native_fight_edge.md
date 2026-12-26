# Exact fixed fight-edge pixels

Checkpoint v74 is progress toward the unchanged full-game objective. The
production frontend and distributed cartridge remain unchanged.

The missing pixels at display X8..15 / Y80..84 come from the original fixed
NT1 row10 tiles CC/CD. The implementation now selects and draws the exact
CHR bits for the live viewport and incoming high-table bank. All 256 viewport
bytes and banks 0..3 are supported. The preceding fixed FD fetch forces bank0
when appropriate. Regions containing blank FD/FF tiles select a blank draw.

`build_native_fight_edge.py` checks the fixed row, attributes and palette2 in
all 7806 stored original-ROM snapshots. Each opponent's contrast is stable
(95 or 103), with white255 and black0. These pixels use stable colors and do
not acquire Mac's tired gray. Drawing touches only opaque pixels in the first
eight buffer positions; transparent pixels preserve the supplied underlay.

`NativeFightEdgeLookup.s` performs immutable LPM selection without SPI, saved
registers or static SRAM. The generated A functions take exactly77 clocks,
including return. A shared delay ladder reduces their size. Tests execute
114688 selector cases (14 opponents x256 viewports x4 banks x8 fine rows),
seven invalid cases and876 pixel/register cases over219 distinct functions.
The maximum lookup is57 clocks. Normal/tired and arbitrary underlays pass.

The calibrated font occupies3156 bytes at7200h; its map occupies1550 bytes at
E800h. Both avoid the existing calibrated solo-font/bridge locations. They
are not final whole-target relocations or proof that the complete game fits.

`NativeFightRowsEdge.c` inserts the draw inside the existing producer's
validation and atomic result commit. The memoized variant uses a generated
inclusion of the existing memo coordinator; check it with
`python3 tools/generate_native_edge_memo.py --check`. The first prototype used
a second full row wrapper, which added needless checks to every row. The
final version retains one validation/commit path. Epoch/open checks cover
the additional mapper/lookup work. A sprite touching the first eight pixels,
or an unexpected nonblank actor plan in that band, requires explicit
composition and is rejected rather than overwritten.

The final host check resolves32256 input/color rows from112 captured fields,
with actual stable FG64 tables and unchanged 128K images. Both AVR compilers
pass1440 selected/swept row calls, two real SPI transfer faults, two epoch/
close changes at the new assembly selector, thirteen invalid inputs, all
ABI/memory guards, and unchanged OAM/SPI bytes. The linked font/map bytes
match the independently tested font component.

The strict physical comparison executes the drawing instructions and compares
all32256 sampled rows against original PPU fetches and sprite ownership. All
1120 previously missing edge comparisons now match; no previously matching
row regresses. The first sampled Sandman body's144 rows match in both normal
and tired modes. The complete sampled gate still FAILS460 referee rows in the
final fight. This is not a proof of the live HUD/crowd, physical field469,
whole-game graphics, or whole-bout pacing.

| Final component measurement | GCC7.3 | GCC16.1 |
|---|---:|---:|
| Sampled Sandman144-row phase clocks |848498|798327|
| SPI payload bytes |1834|1834|
| Maximum component stack bytes |211|190|
| Linked component flash bytes |30008|29482|

The row phase remains far over the optimistic124440 allowance, before
foreground/source/command preparation, gameplay and IRQ effects. Component
flash excludes the reused original font, full game core and frontend. The
coordinator still contains C. All-critical-assembly conversion, final flash/
SRAM/stack fit and physical SPI admission remain incomplete.

## Full referee representation audit

The next representation is derived from every known referee class, not only
the currently failing sample. `audit_native_referee.py` writes368 exact fine
row models for46 classes from original CHR. Colors are independent of Mac:
red23, white255, black0 and orange183. These color roles also match every
nonblank referee cell in all7806 stored snapshots.

346 rows fit a74-clock B draw plus the existing three-clock A bridge.22 rows
need more writes (up to53 opaque pixels), so they require exact SPI-backed
sources/composition. Simply changing Mac's registers or dropping the final
pixels cannot reproduce these rows.

The audit constructs prospective stable encodings using codes unused by old
body source records, protects codes already chosen for any required triplet,
and checks every old encoded record and its used RGB entries. These code
choices still need a full crowd/font/palette-consumer audit. No runtime
palette or resident image is changed by the audit.

Sandman's existing five-region packet capacity permits only393 extra logical
bytes; the proposed source data needs459 after global span repacking. There
is a concrete lossless way to recover the space: transpose the entrance OAM
into its four64-byte columns, then encode literal/repeat runs. Its complete
292-byte seed becomes174 bytes and reconstructs all32 graphics registers
and all256 OAM bytes exactly. The allocator simulation then fits all22 new
sources in all14 images, with a minimum54 bytes free in Sandman. Other seed
sizes are recorded in the audit; every seed is round-tripped byte-for-byte.

This is an allocation/codec plan. A runtime compressed-seed decoder, actual
new resident images, all consumer safety checks, AVR fault testing, handoff
timing and the referee lookup/draw integration have not been implemented.
The audit explicitly retains those negative gates. It must not be shipped
or used to claim that the complete game is rendered.

The next work is to prove palette-consumer safety, implement and test the
lossless entrance-seed reader, allocate the exact referee sources, and finish
the live referee representation before repeating the full pixel test. The
subsequent full frontend, executed-ROM movement fuzz, physical field469 and
normal/SLOW whole-bout timing gates remain unchanged.

Verification: `python3 tools/verify_native_v74.py`. The report keeps
`all_component_tests_passed=false`, `goal_complete=false` and
`ship_eligible=false`. Deployment remains one padded `PUNCHOUT.UZE` with
packrom `dependency=` embedded assets, no EEPROM and no runtime SD sidecars.
