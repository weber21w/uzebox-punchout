# Native fight palette correction (v53)

The native foreground projection now uses the same **steady fight palette**
as the existing playable atlas builder. The ROM changes Don Flamenco's rose
palette at the end of his entrance. Using the entrance palette afterward was
incorrect for both Flamenco fights, especially profile 10 (Flamenco II).

For profile 10, entrance sprite palette slots 13/14 are NES `$16/$1A`, which
convert to RGB332 23/40. The executed handoff instead contains `$26/$30`,
RGB332 95/255. The old helper tried to project color 40 into a palette whose
nearest color was the ring blue 160, triggering the opaque-color assertion.
The correct source color is white 255 and already exists exactly in the
playable atlas. No replacement color was invented, the opacity guard remains,
and existing atlas pixels, palette tables, geometry, and UZE files are unchanged.

`native_port_palette.profile` now calls `fight_sprite_palette`, already used
by `build_playable_assets.py`. `test_native_fight_palette.py` independently
executes all 14 original-ROM entrances and compares all 224 sprite palette
entries at the live handoff, both committed PPU palette and CPU shadow. Only
profiles 3 and 10 differ from the entrance palette, at slots 13/14. The test
also checks exact atlas colors remain exact and opaque colors remain opaque.
This is an executed handoff palette check, not a whole-bout dynamic-palette
or full native renderer verification.

The previous helper is retained under
`build/native-palette-baseline-v52/native_port_palette.py`. Older dispatch
reports that bind that helper are historical. `native-row-dispatch-v53` is
rebuilt with current sources: 8,566 captured fields, 1,233,504 semantic row
observations, and zero key conflicts. Its groups and plans are byte-identical
to the old v42 data, so existing row operands and graphics need no relocation.

`test_native_row_packed.py --foreground-fuzz-all` enables 4,096 deterministic
synthetic foreground queries per opponent, with all 32 sprite banks. Its
optional `--dispatch` accepts a freshly built dispatch only after groups and
plans compare byte-for-byte with those bound by the metadata input. Source
guards are retained; a stale helper hash is not silently replaced.

The C lookup wrapper runs this expanded pixel check against allocated PN45
images, then samples actual AVR/SPI lookups and predictor streaming/abort
recovery with both compilers. These tests cover synthetic foreground metadata
on all profiles; the executed gameplay/PPU foreground corpus is still only
Joe and Kaiser. They do not prove all other opponents' fight frames or pacing.
The v52 PN52 direct-ID rebind and exhaustive record tests remain separately
current; this check does not select the old physical-pointer ABI for PN52.

## Renderer experiment not selected

The archived `native-direct-raster-rejected-v53` experiment attempts to keep
the 1,523-clock body and its exact six-clock output schedule while clearing
implicit TR47 bytes through a flash mask and a ten-byte command. A shorter
KO mask calculation frees work slots, but this particular greedy schedule
still stalls around byte 14/15: two-clock operations cannot execute in the
middle region's single-clock work slots. It schedules only 48 of 64 RGB
stores and no metadata bytes. It is incomplete and must not be linked into
a frontend. This is a rejection of that schedule, not a proof that all
possible compressed rasters are impossible.

A separate full-record repack of Sandman's 3,223 records produces 55,913
bytes, saving only 20 bytes over its existing expanded pool. That does not
cover the missing-table space required by the old uncompressed approach.
Neither experiment changes the production renderer or data selection.

The remaining goal is unchanged: a complete native frontend, matching pixels,
all movement and game states, original field-469 handoff, measured normal/SLOW
whole-bout pacing and main/IRQ memory, then one padded PUNCHOUT.UZE with
packrom `dependency=` embedded assets and no EEPROM/runtime sidecars.
