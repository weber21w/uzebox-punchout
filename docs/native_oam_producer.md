# Original working sprite-buffer producer (v49)

`src/PunchOutNativeOAM.{c,h,inc}` implements the original ROM's `$C890`
working-OAM routine and its reachable helpers in native C. It has no runtime
opcode fetch or 6502 interpreter. `tools/generate_native_oam.py` translates the
fixed ROM control-flow graph and rejects unrecognized instructions. Its output
is reproducible byte for byte: 2,156 reachable instructions, 15 helper entry
points, and 19 structurally checked repeated sequences folded into native
loops. Register values and NZ/carry flags are retained across helper calls.

This is a component, **not an integrated playable frontend or a new release**.
The game core still uses its old graphics-state acknowledgement. The new
producer does not yet replace that acknowledgement or publish visible sprites.

## Memory contract

The caller supplies persistent working OAM (256 bytes), RAM, a ROM-data
callback, and callback context. The component allocates no static SRAM. With
`PO_NATIVE_OAM_PACKED=1`, the RAM buffer is the existing 816-byte packed map;
the public logical size argument remains 2,048. Unretained data accesses fail
with status 3. Status 1 denotes invalid arguments, and status 2 denotes the
bounded malformed-control guard. Failure can follow earlier working mutations.

Working OAM must survive between calls. Relative records transform preceding
sprites; clearing it for each pose changes the game. Absolute `$02xx,X`
accesses retain their carry into `$0300`, which is gameplay/clock RAM. They
must not wrap at the end of the OAM page. Native calls do not reproduce the
6502 hardware return-stack page, nor do they support PPU/APU/MMIO data reads.
The reader must return exact ROM bytes without changing RAM/OAM.

## Executed-ROM evidence

`native-oam-access-host-v49` and `native-oam-access-packed-host-v49` each pass
28 persistent replays: defense and pressure for all 14 opponents, 512 fight
updates per replay. Each compares 14,587 C890 calls over 14,336 fight updates,
with 144,815 ROM data reads. Native RAM/OAM is initialized once. Other original
ROM stages relay scalar writes; native state is never resynchronized between
calls. Comparison occurs immediately on the original routine's return, before
an external write could hide a difference. This isolates C890; it is not a
complete native-core replay. Dead 6502 stack bytes are excluded. The packed
test also excludes unretained addresses and original `$62`, whose physical
byte stores retained logical `$410`.

`native-oam-selectors-v49` expands coverage beyond the short fight traces.
It exercises four flag values (0, 1, 128, 129), four deterministic OAM/position
patterns, all 14 profiles plus the demo, and the historical selector catalogue.
It compares 12,072 successful calls in **each** RAM layout and records 25
distinct absolute accesses crossing from OAM into `$0300`. Its exported 3,819
fixtures retain every reset case and every successful crossing case.

The historical catalogue's `ok` means that a zero-filled diagnostic emulator
call returned; it does not prove a genuine ROM graphics record. Two unique
catalogue slots have null pointers. Other candidates dereference unretained
RAM (including the hardware stack) or run past the instruction limit. The
new report lists 177 unretained-data cases and 7 instruction-limit cases
separately, and verifies the packed producer rejects them. These cases are
**not** counted as fidelity passes or evidence that every catalogue slot is
gameplay-valid. No game-core selector was changed to avoid them.

## Actual AVR and SPI cost

Both compilers replay all 3,103 persistent-fight fixtures through the actual C
producer, real kernel `spiram.s`, and the timed SPI model. RAM is physically
816 bytes, OAM is a separate page, and the ROM provider has a 16-byte cache in
a 21-byte caller context. The test verifies physical stack, ABI, r1, canaries,
allowed writes, and four invalid-argument cases.

| Report | Linked test text | Largest measured call | Maximum component stack |
| --- | ---: | ---: | ---: |
| `native-oam-access-packed-avr-v49` (GCC 7.3, LTO) | 10,126 bytes | 58,943 clocks | 59 bytes |
| `native-oam-access-packed-gcc16-v49` (GCC 16.1, LTO) | 9,888 bytes | 45,023 clocks | 68 bytes |

These are fixture maxima and standalone test links, not universal bounds or
full-target deltas. The provider reads a direct SPI ROM-data window, not the
selected resident PN45 sparse map. No video interrupt, SPI epoch recovery,
outer IRQ stack, DMA-visible state, full-frame budget, or whole-bout pacing is
proved by these measurements. The extended selector AVR run is recorded
separately as `native-oam-selectors-packed-gcc16-v49`: all 3,819 fixtures,
53,496-clock measured maximum, 68-byte stack, the same 9,888-byte test text.
Its samples cover all 14 opponents plus raw profile 19 (demo); consequently
the older tool's strict `represented == set(range(14))` flag is false.

## Resident data and remaining integration

`native-oam-data-selectors-v49` replays saved persistent and selector fixtures
through actual C with a tracing ROM callback, verifies every already-mapped
byte against the original ROM, and inventories missing pages in the selected
PN45 images. It observes 284,879 ROM reads. Sandman needs 3,072 additional
page-granular bytes with only 543 free; Joe needs 2,560 with 2,328 free. This
coverage is observed, not an exhaustive proof of every future table access.
No pages were allocated and no old region was removed.

The TR47 codec's previously proved storage savings could fund these pages,
but adoption requires rebinding records/descriptors and replacing the old
fixed-clock consumer. Its address-map JSON is an intermediate, never a
runtime sidecar. Do not add only the bytes seen in a short fight trace or
remove legacy data while its consumer is still live.

Next integration must establish original NMI ordering: DMA-visible OAM is
the preceding working buffer, with the original `$17` commit flag, previous
`$A9` low-FE and display scroll, and post-field `$69` high-FE. A possible
pre-C890 preparation hook needs executed-ROM verification before selection.
The handoff must initialize OAM and graphics geometry as well as gameplay
RAM. Existing SRAM page `$400` belongs to the old crowd hash, and old
`po_lines` is cleared by the old renderer; neither can be reused while that
consumer remains active.

The v48 rejection of unconditional full-body framebuffer rewrites still
applies. A retained-row/changed-span or native-command frontend must fit
flash, main-plus-IRQ SRAM/stack, and complete field timing while preserving
all graphics. Full foreground coverage, later-round field-469 handoff,
live HUD/crowd, and normal/SLOW whole-bout pacing remain unproved.

Distribution remains one padded `PUNCHOUT.UZE` with packrom `dependency=`
embedded assets, no EEPROM and no runtime sidecars. No new playable UZE was
produced at this checkpoint.
