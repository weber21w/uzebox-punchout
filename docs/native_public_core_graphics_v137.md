# Public gameplay API and complete graphics sizing, v137

Removing the comparison harness does not close the flash gap. The same retained
v135 input objects were linked with public game exports instead of any test
entry point. LTO and garbage collection discard every `PO_CoreTest_*` function
and `po_core_offsets`. The resulting component still includes match start,
initialization, controller input, frame update, optional render-state output
and public RAM access. Actual assembly input, Mac sequence and owned frame
cache remain selected.

| Actual link result, bytes | GCC7 | GCC16 |
| --- | ---: | ---: |
| Public gameplay API control | 30,472 | 30,890 |
| Complete graphics retained | 50,328 | 50,328 |
| Actual joint-link allocation | 80,804 | 81,218 |
| Application capacity | 61,440 | 61,440 |
| Excess, excluding producer/frontend/kernel/audio/upper screen | 19,364 | 19,778 |
| Reduction versus v136 tested-harness joint link | 138 | -2 |

The measurements use real public roots from `PunchOutCore.h`: `PO_Init`,
`PO_StartMatch`, `PO_SetInput`, `PO_Frame`, `PO_RamRead8`, `PO_RamWrite8`, plus
`PO_TableReset` and `PO_TableByte`. Public `PO_Frame` retains its non-null
render-state path too; the tested harness previously passed null. Public API
retention and LTO changes explain why test removal is not equivalent to deleting
the entire old initializer's symbol size. This is the measured public API
configuration, not a theoretical minimum possible gameplay implementation.

Both controls retain two initialized static bytes and 35 BSS bytes, unchanged
from v135. That does not include caller-owned core storage, video buffers,
frontend state or nested interrupt stack. There is no new SPI allocation.

## Method and verification

`tools/probe_native_public_core_graphics_v137.py` derives the exact input graph
from the frozen v136 audit and relinks the original v135 object files without
source transforms or replacing gameplay functions. The normal standalone
public-core link succeeds. Its actual symbol table proves all required exports,
absence of every test export/offset table, selection of the original two ASM
mechanics entry points and presence of the private ASM frame cache. It is a
component ELF, not a playable game.

The strict joint link adds the exact 11 v136 graphics objects, whose separate
graphics control reproduced all v122 allocated sections byte for byte and
address for address. Explicit roots retain the full graphics graph under GC.
Normal overlap checks reject the combined text/legacy-font and data/edge-font
overlaps. Failed maps retain every fixed graphics section at the exact expected
address and size. Actual allocated sections, including initialized-data load
bytes, yield the totals above; no standalone sums are used as link evidence.
GCC7 changes by four bytes relative to its standalone sum.

No rejected joint ELF, binary or `.uze` is produced. No larger linker region,
overlap suppression, duplicate-definition allowance or custom placement script
is used. Both diagnostic processes were observed to terminate successfully.
The reports are in `build/native-public-core-graphics-{avr,gcc16}-v137`.
`tools/audit_native_public_core_graphics_v137.py` verifies both reports and
their inherited source graphs, writing
`build/native-public-core-graphics-verification-v137.json`.

These links are size evidence, not executed-ROM or physical raster verification
of the public API graph. The prior v135 executed-ROM tests stay bound; their
claims are not extended to new initialization or optional render-state paths.
The complete public gameplay plus complete fight graphics alone exceed the
application capacity by about 19 KiB. The present static implementation needs a
structural reduction; changing section placement or blaming only harness code
does not address this deficit. Other implementations remain possible.

The v133 producer still exceeds its preparation window. Runtime palette SRAM
anchors still conflict with isolated core globals and require an explicit
combined ABI. Full game content, exact complete Mac movement, field-469 handoff,
whole-bout pacing, physical SPI/video timing, full flash/SRAM/stack fit and the
remaining critical assembly implementation remain unfinished. No new pixel,
ROM, timing or playable-cartridge claim follows from these rejected links.

The goal remains active and incomplete. `PO_NATIVE_VIDEO` is still zero and
no new release is made. The existing single padded `dist/128k/PUNCHOUT.UZE`
remains SHA256
`d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea`.
Final distribution still requires packrom `dependency=` embedded assets in one
padded `.uze`, no EEPROM and no runtime SD sidecar files.
