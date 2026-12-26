# v121: executable current fight graphics dependencies

This is progress toward the original goal, which remains **active and incomplete**.
The previous goal checkpoint v120 was progress. The intervening requested disk
cleanup preserved all 29,261 protected files and the existing release.

`tools/build_native_complete_graphics_v121.py` now links the current PN54/NR54
fight drawing dependencies into an executable graphics component. It creates
new images and maps; none of the previous calibrated inputs were rewritten.
This component is not a running game, a cartridge, or a complete inventory of
the game's HUD, crowd, menus, audio, interrupt kernel and gameplay code.

The selected outputs are `build/native-complete-graphics-avr-v121` and
`build/native-complete-graphics-gcc16-v121`. Both builds and their tests ended
successfully. The checkpoint audit is `tools/audit_native_complete_graphics_v121.py`.

## Legacy drawing graph and paired relocation

Enumerating every reachable vector and exception payload in all 14 current
images found 34,269 decoded records and 1,296 distinct legacy drawing entry
points. These include the 744 entry points used by the earlier Mac-only
relocation, but require more code: **11,502 instructions / 24,354 bytes**, versus
13,520 bytes in v120. This is 10,834 additional required instruction bytes.

The graph includes all static call/jump/branch/skip paths. Its 71 indirect
tail-dispatch sites are each `movw r30,r24; ijmp`; their B operands are taken
from the physical records and relocated alongside A. All 11,502 static
instructions execute in the actual linked-instruction tests; every indirect
site and all 103 B target entry points are exercised.

The new `.native_complete_legacy_font` occupies byte addresses 0x800..26402.
Its 1,296 public word PCs are all positive and below 16384. Absolute CALL/JMP
instructions retain their original four-byte widths using literal opcodes
and `R_AVR_16_PM`; relative targets are relabeled. Linker relaxation is enabled.

All 14 new images remain exactly **131,072 bytes**. Only drawing-PC words in
NR54 payloads and the NR54 header's blank PC change. Independent record
lengths, flags, coordinates, source IDs, graph offsets, dictionaries and all
other SPI bytes remain unchanged. Stream/image SHA-256 values are updated in
the new layout JSON files. Original front/back command buffers are verified
empty and both IF01 reuse slots invalid, so there are no initialized commands
or reusable snapshots retaining old PCs. Minimum SPI free space remains 2,617
bytes. No new allocation, sidecar runtime requirement or EEPROM is introduced.

The Mac map now uses linker relocations for every legacy PC. New dual Mac,
edge and referee code stays at its prior calibrated addresses; their seven
unchanged font/map/bridge sections are compared byte-for-byte with v119.
The changed Mac map and the new images belong to the **same graphics ELF**.
They cannot be mixed with the old producer ELF or the unchanged release.

## Actual instruction verification, per compiler

| Check | Cases |
|---|---:|
| Physical old/new drawing pixels, write masks, timing and register ABI | 6,120 |
| Relocated Mac LPM selections | 1,576 |
| Mac pixels against the original models | 6,304 |
| Edge pixels against original models | 876 |
| Edge LPM selections, all profiles/scroll bytes/banks/fines | 114,688 |
| Referee LPM selections, including heavy SPI records | 5,152 |
| Clipping bridge PC selections | 22,490 |
| Referee pixels, every light row and clipping limit, normal/tired Mac | 44,980 |

Total: **202,186 cases per compiler**, including **58,280 drawing cases**.
The physical comparison deduplicates to 1,530 drawing recipes and tests each
with normal, tired and two deterministic random palettes. All drawing calls
take exactly **77 clocks**, preserve the required register ABI and restore
the physical stack. Maximum draw stack usage is four bytes. Pixels left
transparent retain their original underlying values. Both compilers produce
identical graphics bytes, relocation maps, images and result digests.

These tests execute linked AVR instructions using the existing bounded
instruction interpreter. They do not execute the physical video ISR or a
new original-ROM gameplay campaign. Existing ROM behavior evidence remains
bound and unchanged; no new claim of perfect complete Mac mechanics is made.

## Full-target implications

The combined current fight graphics component allocates **52,120 bytes**:
24,354 legacy font + 27,244 existing eight graphics sections + 522 selector
instruction bytes. Its sections do not overlap; the highest load end is
60,942, below packrom's actual **61,440-byte** application limit. The remaining
aggregate application capacity is **9,320 bytes**, before the rest of the
renderer, gameplay, audio and interrupt kernel.

Adding the missing legacy font to the v119 component's allocated totals gives
87,208 bytes (GCC 7) or 86,482 bytes (GCC 16), before any missing gameplay,
audio or kernel code. These are sums of the existing separate components,
**not linked full-target layouts or infeasibility lower bounds**. Sharing,
recompilation, metadata changes and rendering architecture changes can alter
them. The evidence now rules out treating the old 64 KiB component checks or
Mac-only font extraction as proof of a complete packageable game.

The next implementation needs structural footprint reductions across the
actual renderer and graphics dependency set, with paired map/image/PC changes
and these pixel/cycle checks retained. Complete HUD/crowd/menu/kernel/game
dependencies also need inclusion in the real layout. CPU preparation still
has the v119 gap: best measured Sandman 32-row preparation is 170,966 clocks,
over the optimistic 124,439.67-clock component window. No new CPU preparation,
physical field-469 handoff or whole-bout pacing result is established here.

Production `PO_NATIVE_VIDEO` remains zero. No new release is shipped. The
existing single padded `dist/128k/PUNCHOUT.UZE` is unchanged:
`d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea`.
Final distribution must still be one padded `.uze` with embedded assets via
packrom `dependency=`, with no EEPROM or separate runtime data files.
