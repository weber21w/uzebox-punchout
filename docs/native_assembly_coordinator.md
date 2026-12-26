# Assembly row coordinator (v78)

`NativeFightRowsAssembly.s` replaces the C `MemoMapperBuild` coordinator in the
component target. It preserves the original validation and buffer-overlap
rules, glyph memo, actor band boundaries, exact foreground key, referee/Mac
adapters, edge composition rejection, and final admission before committing
the private row result. It allocates no static SRAM or SPI data. The existing
448-byte workspace and mandatory per-display mapper Begin remain unchanged.
`NativeFightRowsAssemblyABI.c` checks the C structures used by assembly.

The coordinator has a 63-byte local stack frame, versus the former inlined C
frame's 160 bytes. Fixed-size clears and copies are unrolled. External glyph,
priority and graphics adapters remain unchanged; several of them are still C.
This is not yet an all-assembly renderer or a complete native game frontend.

Each compiler (AVR GCC 7.3 and GCC 16.1) passes all 2,022 original captured row
plans, including six clipped referee fixtures, the original SPI/edge/referee/
clip interruption checks, two mapper-cache interruptions, 13 invalid inputs
and six invalid-cache cases. Every accepted row's eleven semantic bytes match
the unchanged C/host reference. ABI, caller input, workspace, SPI image, OAM,
physical stack and failure-output guards pass.

Deterministic differential fuzz executes the previous C coordinator and new
assembly coordinator on real AVR instructions and the kernel SPI provider:

- Seed `0x4697801`; 56 captured display fields across all fourteen profiles,
  plus 64 fields with varied OAM, height, flipped/invisible/helper sprites,
  sprite-zero splits and full viewports.
- 1,603 comparisons per compiler: 1,182 accepted and 421 rejected, all exact;
  1,320 calls use warm memo/reader state and varying row order.
- 122 buffer-overlap and endpoint cases, including legal output-in-work and
  rejected output-in-reader/source/OAM/state, plus invalid arguments, null
  pointers and stale/closed cache admission. Failed calls preserve output.

The instruction-boundary fault suite collects all 536 coordinator PCs visited
by the successful captured fixtures, through the start of final admission.
It injects one epoch change and one admission close at each PC: 1,072 actual
executed interruptions per compiler. All return failure without changing the
private output. These are not tests of IRQ nesting, real deadline admission,
or interrupt-safe frontend publication after the final check. The fault
suite's linked binary is byte-identical to its normal component target.

| Sandman normal or tired, clocks | GCC 7.3 | GCC 16.1 |
|---|---:|---:|
| v77 mapper Begin plus C rows | 515,941 | 470,335 |
| v78 mapper Begin | 36,620 | 36,620 |
| v78 assembly-coordinated 144 rows | 423,000 | 420,195 |
| v78 Begin plus rows | **459,620** | **456,815** |

The complete measured phase improves 10.92% / 2.87% against v77, with the new
setup included. It still exceeds the optimistic 124,440-clock preparation
budget before foreground/source-cache preparation, commands, game core and
interrupts. This is not a full-speed or whole-bout result. SPI payload remains
962 bytes. Stack in these selected row tests is 174 / 191 bytes (previously
213 / 196). Broader differential fuzz reaches 244 / 261 bytes in additional
paths; a full-target SRAM/stack/IRQ lifetime proof is still required.
The same broader tests peak at 250 / 231 bytes in the previous C target:
the new GCC 16 path has a 30-byte stack regression. The coordinator's smaller
local frame does not by itself guarantee smaller total stack, because its
external C adapters now have different call/inlining boundaries. Reducing
those adapter frames is required before making a target-fit claim.

Linked component text is 42,480 / 43,716 bytes (previously 43,622 / 43,472).
GCC 16 loses some C helper inlining across the new assembly call boundary.
Binary extent remains 60,942; this does not include the reused original
drawing font and full frontend/core/ISR or prove final target fit.

The exact instruction profile assigns 120,024 / 119,880 row-phase clocks to
the new assembly coordinator, 86,962 to the existing ASM foreground scanner,
and substantial time to the remaining C Find/Decode/Row adapters. The next
work should reduce repeated per-line scans/admission and adapter work using
the immutable field inputs, retaining all original priority and fallback
rules. Foreground rendering uses all 61 port sprites; the mapper's first-eight
evaluation rule must not be incorrectly substituted for foreground ownership.

The previous v76 graphics proof (122,400 body rows and all right-clip limits)
and v77 mapper proof (425 original-PPU displays) remain unchanged. The new
tests prove coordinator equivalence within their stated scope. They add no
new executed original-ROM Mac movement coverage or full-game content proof.
The goal remains active: exact whole-game movement, physical field-469 handoff,
full HUD/crowd/ISR, original graphics, whole-bout pacing and full-target fit/
admission all remain required before shipping.

All fourteen data images remain exactly 131,072 bytes, minimum 20,791 bytes
free and Sandman 30,758 free. No EEPROM, runtime sidecars or new production
UZE were introduced. Production still selects `PO_NATIVE_VIDEO=0`; distributed
`dist/128k/PUNCHOUT.UZE` remains SHA256
`d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea`.
The final release must be one padded UZE with packrom `dependency=` payload.

`python3 tools/verify_native_v78.py` binds this checkpoint to the prior mapper
proof and both compilers' row, differential fuzz and instruction-fault tests.
It leaves whole-field timing, integration, movement and shipping gates false.
