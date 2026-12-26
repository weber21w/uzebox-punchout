# Strict core and complete graphics fit probe, v136

This is a real rejected link of retained v135 gameplay objects and the complete
v122 graphics, with LTO, garbage collection, relaxation and normal overlap
checks enabled. It is a sizing diagnostic, not a runnable renderer or cartridge.
The full goal remains active and incomplete.

| Retained component / result | GCC7 | GCC16 |
| --- | ---: | ---: |
| Tested gameplay harness control | 30,610 | 30,888 |
| Complete graphics control | 50,328 | 50,328 |
| Actual joint-link allocated flash | 80,942 | 81,216 |
| Real application limit | 61,440 | 61,440 |
| Excess before producer/frontend/kernel/audio/upper screen | 19,502 | 19,776 |

These joint sizes come from the actual failed link maps, including the two-byte
initialized data load image. They are not sums of standalone binaries. Combined
LTO/relaxation changes the GCC7 result by four bytes relative to that sum.
Changing placements cannot remove this aggregate deficit, although it can alter
branch relaxation and image addresses. This result does not rule out a different
implementation or renderer architecture.

The retained gameplay graph includes the established test entrance initializer,
`PO_CoreTest_Begin`, and its reference-offset table. It is not a minimum production
gameplay footprint. A production public-API link should be measured separately
before interpreting this diagnostic as the irreducible core cost. Neither an
arbitrary removal of initialization nor deletion of opponents is a valid fit fix.

## Controls and failure evidence

`tools/probe_native_core_graphics_fit_v136.py` writes the final reports in
`build/native-core-graphics-fit-{avr,gcc16}-v136-r1`. Original runtime sources,
objects, images and audited checkpoints remain unchanged.

The gameplay control reproduces the entire tested v135 binary byte for byte
using its retained original object order and roots. The graphics control
reassembles the actual 11 complete v122 sources, retains all font/map/bridge
sections under garbage collection, and reproduces all ten allocated sections
byte for byte and address for address, including the 586-byte selector text.
This reuses the complete v122 pixel/77-clock proof through exact binary identity;
it does not claim a new gameplay or physical raster run.

The initial draft accidentally omitted `PO_NativeSoloMac_BridgePC` from its
explicit roots. Garbage collection removed its six-byte entry, so the exact
graphics control correctly failed before any combined link. The final diagnostic
retains that root too. The original failed output directories are preserved;
the corrected runs use new `-r1` directories. On resumption the original process
handles were absent; no live or timed-out process was restarted. Both corrected
processes were observed to finish successfully.

The normal linker rejects the joint `.text`/legacy-font and data/edge-font
overlaps. The maps retain all nine graphics sections at their calibrated
addresses and expected sizes. No overlap check is disabled and no artificial
large text region, linker script, duplicate-symbol allowance, rejected ELF,
combined binary or `.uze` is used. Successful control ELFs are component fixtures.

## Architectural consequences and limits

The current static code layout needs a structural reduction before integration.
The missing producer, native frontend, HUD/crowd/menu, audio and real interrupt
kernel require additional code. A near-64-KiB producer component without the
complete legacy font is not proof that a complete application almost fits.

This flash deficit is distinct from the 131,072-byte SPI RAM limit. All original
14 SPI images remain unchanged. Shader palette LDS anchors and the core's SRAM
globals also still need a reconciled runtime memory ABI; this size probe does
not establish joint execution correctness or nested-interrupt stack fit.

The v133 producer preparation deadline remains unresolved, including its cold
and heavy cases. No field-469 handoff, whole-bout pacing, whole-game-perfect Mac
movement or finished assembly conversion is newly proved here. The v135
executed-ROM movement evidence remains bound by the checkpoint.

`tools/audit_native_core_graphics_fit_v136.py` checks both strict reports,
original input bindings, exact controls, full section retention and rejection
logs, and writes `build/native-core-graphics-fit-verification-v136.json`.

Production `PO_NATIVE_VIDEO` remains zero and no new release is made. The single
padded `dist/128k/PUNCHOUT.UZE` remains unchanged, SHA256
`d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea`.
Final shipping still requires one padded `.uze` with packrom `dependency=`
embedded assets, no EEPROM and no runtime SD sidecars.
