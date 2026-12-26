# Extended Mac row programs (v55)

The optional native candidate now supplies all 232 fine-row programs for the
29 Mac classes added in v54. All 14 images remain exactly 131,072 bytes, with
at least **5,068 bytes free**. Original class IDs, opponent records, pose
programs, audio, graphics, and the original NR52 drawing/record operands are
retained. This candidate is not production selected or a new playable release.

## Composition and guarded lookup

`build_native_glyph_occlusion.py` finished its examination of the original
display captures. Across 14,336 fields it checks 14,384 actual C queries and
30,384 weighted rows containing a newly added Mac strip. Original OAM decoding
and an independent decoding of the C-produced sprite key agree on pixel
ownership. A behind-background sprite retains ownership and blocks later
sprites; discarding those sprites before ownership evaluation would be wrong.

The resulting 4,513 semantic cases have no pixels hidden by a front sprite
and no simultaneous referee strip. Of those cases, 462 have no intersecting
sprite rectangle and 4,051 contain only behind-background rectangles. This
does not prove the same geometry for every future gameplay state.

`PunchOutNativeRowExtended_Find` therefore guards the new solo programs using
the complete foreground key. It accepts behind-background sprites and front
rectangles entirely outside the Mac strip. Any front rectangle intersecting
the strip causes an atomic unknown-composition return, even if the particular
pattern might be transparent. It also rejects a simultaneous referee for the
new classes. The caller must handle that result before publishing a field;
it must not publish an incomplete buffer or substitute an unmasked pose.
The base lookup remains unchanged and handles the old classes as before.

These are intentionally conservative unknown cases, not a completed renderer
for all possible native overlaps. A complete frontend still needs their
correct composition and its deadline proof. The separate new
`PunchOutNativeRowMask_Key` retains exact relevant sprite order, priority,
flips, bank, tile, phase, and relative X while omitting palette bits that do
not affect opacity. Its C output is checked against original OAM in the
capture analysis; it is not an additional production renderer or AVR claim.

## Allocation and drawing addresses

`build_native_extended_rows.py` grows each NR52 root and width table from
214 to 243 classes and relocates all structural pointers, including dictionary,
root-list, vector and exception references. Old predictive operands are not
rewritten. The shared appended solo vectors add 511 bytes per image,
including the enlarged prefix tables. The new lookup wrapper is mandatory
for these extended images; the old unguarded entry must not select them.

The drawing PCs are calibrated against the existing linked font and a
separately linked extension at byte address **0x6600**. The builder traverses
all old drawing entries and their helpers before choosing that position.
The original first attempt at 0x6400 collided with old drawing helpers and
failed the instruction test. The corrected overlay has no drawing-code
collision. It deliberately overwrites unrelated old frontend instructions;
it is **only a row calibration overlay, not a complete game ELF**.
Final whole-target relocation and flash fit remain required.

`test_native_extended_rows.py` passes with GCC 7.3 and GCC 16.1, each with LTO.
Each compiler run verifies:

- 313,944 old lookup results unchanged after relocation.
- 25,984 new class/fine/origin queries and all 4,513 captured composition
  cases, representing 30,384 original display rows.
- 57,344 deterministic foreground fuzz queries across all 14 profiles,
  including all 32 banks, flips, priorities, sprite ordering and camera
  positions. The guard accepts 43,982 and rejects 13,362; 448 exact-edge tests
  and 154 malformed inputs also pass, preserving output on failure.
- 928 actual AVR drawing cases: every new fine row, normal/tired colors and
  arbitrary color-register values, exact pixels/write masks, ABI, restored Y,
  and exactly **77 clocks**. Called helpers stay inside their calibrated font.
- 3,850 actual AVR metadata resolutions through the allocated image and real
  kernel SPI, with completed 16-clock transfers and minimum receive gap 17.

The metadata test ELFs are 5,892/7,450 bytes, maximum component stack is
184/199 bytes and maximum call time is 17,812/20,760 clocks. These include
test roots/shared consumers; they are not incremental whole-target costs.
They do not establish a main-plus-IRQ stack or whole-field timing budget.

## Direct record renderer remains open

The rejected v53 masked-raster schedule is unchanged. A new necessary
capacity check, `probe_native_direct_cache.py`, exhausts every original
opponent pose and every ordered pose pair. Full-width TR47 records can be
read directly without a trim mask; blank rows can share a zero source. The
remaining trimmed rows would need an expanded-row cache or another raster.

Base poses alone can require 244 distinct trimmed rows across a pose pair;
Sandman's maximum is 239. At 22 pixel bytes plus a two-byte ID per slot,
Sandman needs 5,736 bytes before replacement/pinning metadata, exceeding its
5,068 free bytes. A blanket 192-slot double-pose cache is therefore
insufficient for arbitrary pose pairs. These are conservative all-pair
capacity bounds, not a claim that each pair is an executed transition.
Native Mac/referee composite records are not included, and cold preparation
time and IRQ/main ownership are not yet measured or implemented.

The remaining objective includes a viable raster/preparation design,
complete native frontend flash/SRAM/stack fit, all unobserved poses and
overlaps, original field-469 handoff with live HUD/crowd/gameplay, round-two
and round-three returns, and normal/SLOW whole-bout pacing. Only then can
the native candidate replace the release as one padded `PUNCHOUT.UZE` with
packrom `dependency=` embedded assets, no EEPROM and no runtime sidecars.

The shipping cartridge is unchanged. Run `python3 tools/verify_native_v55.py`
to audit this checkpoint and its predecessor's source bindings.
