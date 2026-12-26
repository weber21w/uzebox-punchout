# Exact referee drawing and right clipping (v76)

Goal ACTIVE / INCOMPLETE. Previous goal turn v75 PROGRESS; v76 PROGRESS.
The selected functional component gates now pass. Full preparation timing,
frontend/Working/Present integration, complete target fit, physical field469,
normal/SLOW whole-bout pacing and whole-game coverage remain unproven.
The distributed `dist/128k/PUNCHOUT.UZE` is unchanged. Deployment must still
be one padded UZE with packrom `dependency=` embedded assets, no EEPROM and
no runtime sidecars. These component ELFs/images are not a release.

## Drawing and immutable selection

`tools/build_native_referee.py` builds all368 fine rows of all46 known referee
classes169..214, using the original CHR models and audited palette roles.
346 light rows deduplicate into226 unrolled assembly functions. Black uses
r3 rather than Mac's tired r16; white uses r18 rather than Mac's skin r17.
Orange/red use the existing global fade registers r19/r20, normally183/23.
The previous mixed Mac/referee register interpretation caused wrong white
and tired-gray pixels. This changes no Mac drawing or movement routine.

`NativeRefereeLookup.s` selects light word-PC/X/span data with real LPM.
For the22 heavy rows, it selects the exact per-match TR47 source ID and
signed X already present in the v75 images. Every selector path is bounded;
it has no saved registers, SPI access or static SRAM. Tests execute5152
selections (14x368), nine malformed selections and1384 original full-row
pixel/register/underlay cases. Maximum selection cost is87 clocks.

`NativeRefereeGuard.c` pairs Find/Decode/Row adapters with the existing
solo-Mac and original composed fallback. It admits a solo referee light
overlay only inside the physical body buffer and without any front sprite
touching the opaque bounding interval. Behind sprites retain FG64's exact
first-owner pixels before the background font is drawn. Heavy SPI source
replacement requires an explicit empty foreground, even for disjoint or
behind sprites: otherwise a replacement would lose the existing source.
Unsafe/mixed/unrepresented inputs retain the old lookup path.

Coordinates are linear signed values, not byte-wrapped onto the opposite
edge. Virtual C000 selections encode glyph/fine. Bytes0 means full row;
bytes1..65 encode a right clip limit0..64. Only the paired decoder/row adapter
consumes the internal program flag32 and clipped-row fields. Failure leaves
public output unchanged; the producer's existing epoch/open checks still
guard the complete result commit. Left-clipped and other unsafe compositions
are not newly authorized by this adapter; their complete game-state coverage
is still required before declaring the whole game correct.

`NativeFightRowsReferee.c` inserts these adapters into the existing edge
producer. `NativeFightRowsMemoReferee.c` uses an exact generated inclusion of
the existing ASM glyph memo, with only the included producer changed. Run
`python3 tools/generate_native_referee_memo.py --check` to verify it.

## Exact clipping without duplicating the font

The first expanded check uncovered more poses partly off the right edge.
Rejecting their full bounding rectangles fell back to the old incorrectly
colored entries. Fixed snapshot/camera exceptions would not implement the
real clipping behavior.

The generated light font now orders its stores from right to left. Every
right-clipped drawing is a suffix of those same instructions.
`NativeRefereeClip.s` inspects the immutable STD Y+q opcodes with LPM and skips
only stores whose normalized X is at or beyond the clip limit. It returns
the new B entry and exact skipped-store count, with atomic format rejection.
No additional glyph copy or SPI record is needed.

The original full B entry costs74 clocks. Skipping k stores costs74-2k.
The A dispatcher supplies3+2k clocks, so every complete path is exactly77:

- k0..2 select fixed three/five/seven-clock dispatchers.
- k3..35 select a computed NOP ladder. BX/r23 supplies the even delay count
  2*(k-3); AX still sets the actual Y drawing origin. The dispatcher itself
  costs9 clocks before its variable NOPs. B retains the original tail delay.

All346 light rows are tested at ALL65 clip limits. That is22490 actual ASM
clip selections and44980 normal/tired drawing/ABI/underlay cases. Exact
original opaque pixels inside the limit are written; all other supplied
pixels remain unchanged. Maximum clipping preparation is1184 clocks;
the drawing always takes77. Nine malformed clip/dispatcher cases pass.

The calibration font uses9070 bytes at9600h..B96Eh. Its2488-byte map is at
C000h..C9B8h. The154-byte dispatcher occupies7E80h..7F1Ah, after the exact
edge font and before the existing high B font. All are below the bootloader
boundary F000h and disjoint from existing calibrated font/maps. These are
not final whole-target relocations or a proof the complete program fits.

## Execution and graphics evidence

The source data remains the exact v75 fourteen131072-byte images:
`build/native-referee-ready-allocated-v75`. Minimum free SPI is20791 bytes;
Sandman has30758. No new SPI/static SRAM allocation is added by this turn.

- `native-referee-guard-v76`:19488 deterministic cases. All5152 class/fine/
  match combinations are admitted at a valid location, plus14336 fuzz cases.
  9284 new rows,4464 old plans preserved,5740 rejections;1944 front-overlap
  rejections,2554 behind-sprite admissions,776 wraparound rejections.9284
  malformed internal programs also preserve output. Geometry/source IDs and
  all inputs are checked against original CHR models and real resident data.
- `native-referee-fight-rows-host-v76`:32256 accepted/0 unresolved,112 captured
  displays/all14 profiles. Actual live glyph/mapper/FG64 data, no frame IDs
  accepted by the runtime producer.
- `native-referee-all-displays-host-v76`:122400 accepted/0 unresolved across
  425 selected displays. Includes EVERY captured display with referee tiles:
  154 defense +165 pressure =319, plus the original roster sample. This is
  broader captured-data coverage, not a fresh whole-game ROM execution.
- `native-referee-fight-pixels-v76`: all32256 sampled body rows MATCH, clearing
  all460 old referee mismatches with no regressions.
- `native-referee-all-fight-pixels-v76`: all122400 expanded body rows MATCH
  the original PPU fetch/all-sprite ownership oracle, including the clipped
  poses. Mac colors use the existing port projection, as in previous tests.
  Every77-clock drawing is executed; this is not a pixel estimate from plans.
- `native-referee-fight-rows-{avr,gcc16}-v76`: each2022 actual AVR row calls,
  all accepted with exact host wire bytes, guards and unchanged OAM/SPI.
  Includes six captured clipped fixtures (all three clipping dispatcher
  categories in both color modes). Two real SPI faults, two edge selector
  interruptions, two referee selector interruptions, two clip interruptions,
  and13 invalid inputs preserve output. Linked font/map/bridge bytes match
  the independent proven assembly component.

The first sampled Sandman body's144x2 rows still match. None of these tests
proves a physical field469 handoff, upper HUD/crowd scanout, the final linked
native ISR, every gameplay state, whole-bout pacing or playable release fit.

## Measured remaining preparation cost

An instruction-level profile of the entire normal Sandman144-row phase
attributes EVERY clock to linked function ranges. The kernel's unsized read
and address routines are bounded from their actual symbols/instructions.
Profile totals exactly equal the measured successful row calls.

| Preparation component | GCC7.3 clocks | GCC16.1 clocks |
| --- | ---: | ---: |
| Row coordinator self/inline work |299718|245086|
| Sprite latch scan |139504|139504|
| Line-high/background logic |106175|98733|
| Foreground key ASM |86962|86962|
| Kernel SPI read routine |60088|60088|
| Kernel SPI address helpers |52218|52218|
| Shadow-read C wrapper |55388|57204|
| Whole row phase |852740|799625|

The phase reads1834 SPI payload bytes. The kernel address helper profile
corresponds to967 read transactions (54 helper clocks each). Repeated small
shadow reads, mapper scans and C coordination dominate this field; predictor
decoding is not the main cost here. The optimistic row-phase allowance is
124440 clocks BEFORE FG/source-cache/commands/core/IRQ, so speed still FAILS.

| Component limit | GCC7.3 | GCC16.1 |
| --- | ---: | ---: |
| Maximum tested stack |213|196|
| Linked component flash |43050|42882|
| Binary address extent |60942|60942|

These figures EXCLUDE reused original drawing functions, full game/core,
frontend and nested IRQ stack. They do not establish final flash/SRAM fit.

Next work should remove repeated per-row mapper/shadow work and move the
validated field coordinator into assembly, guided by this profile. A useful
exact mapper plan is to build per-field sprite-transfer override/value
bitmaps using temporary line counts: for8x16, fewer than eight sprites force
the original dummy-FE high latch; other lines preserve their first-eight
FD/FE effect or inherit background. For8x8 sprites the high latch is unchanged.
This needs implementation plus exhaustive/fuzz comparison to the original
mapper and actual whole-frame lifetime/admission checks; it is not done.

Full frontend/Working/Present, source Get/Push/FG staging with compact IDs,
final font/code relocation, memory+nestedIRQ admission, physical469 and
normal/SLOW controller-only whole bouts remain necessary before shipping
ONE new padded `PUNCHOUT.UZE`.
