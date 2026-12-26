# Assembly actor conversion (v81)

`NativeActorRow.s` replaces the complete Referee_Row -> SoloMac_Row ->
DirectCommands_Row conversion in the component producer. It preserves the
eleven-byte result, validation, signed referee coordinates, generic byte wrap
before camera displacement, normal/tired source choice, fallback-X translation,
font-PC limits, right-clip bridge/BX protocol and unchanged output on failure.
Output may partially alias the program or view, as in the original C adapter.

Blank programs use only caller-clobbered registers. Nonblank generic and
referee programs keep the full output in registers; two private blank bytes
and seven saved registers use stack. The referee A bridge uses the exact
linked calibration symbols: A0-2*skip for skip0..2, generic A otherwise. It is
the same result as Referee_BridgePC without a helper call. There are no SPI,
static SRAM or external helper calls in the new converter.

`NativeFightRowsPlaced.s` selects this adapter in the unchanged v80 generated
field coordinator. No mapper, foreground scan, actor selection, fonts, pixels,
palettes, source IDs, game core, movement routine or game clock changed. Find,
glyph classification, background mapper helper and physical predictor still
contain C; all-critical-assembly is not complete.

Each compiler (AVR GCC7.3 and GCC16.1) passes106,541 direct executed C-versus-ASM
conversion cases, additionally checked against an independent coordinate
oracle. There are62,588 accepted and43,953 rejected cases:

- Every stored NR52 predictive vector/exception is walked, not just captured
  gameplay:34,269 row occurrences yield8,643 unique placed programs. Four
  color/viewport combinations produce34,572 comparisons. This is coverage of
  the current catalog, not proof it represents every possible game state.
- All1,576 Mac class/fine programs, both colors:3,152 comparisons.
- All368 referee class/fine choices across14 profiles and both colors:
  10,304 comparisons, including actual heavy source IDs.
- All346 light referee rows at all65 right limits:22,490 comparisons.
- All256 flags,11,520 viewport/color checks;11,520 coordinate-byte checks;
  all256 fallback-X bytes across15 flag types (3,840);675 ID/PC/blank boundary
  cases;8,192 seeded fuzzy cases;258 partial input/output aliases;18 nulls.

All eleven bytes, the entire surrounding program/view/output region, failure
atomicity, callee-saved registers, zero register, read/write bounds and real
AVR stack are checked. No SPI or static writes occur. Standalone converter
stack falls from C14 /13 to9 bytes. Worst standalone call is246 clocks versus
C246 /233: this is not a claim that every individual conversion is faster.
The selected field improves because of its actual mix of blank/actor paths.

Both compilers also pass the unchanged2,022 captured joined row plans, including
six right-clipped referee fixtures, existing SPI/edge/referee/clip/mapper
interruptions, thirteen invalid inputs and six invalid-cache cases. The1,603
whole-row differential fuzz cases still match:1,182 accepted,421 rejected,
1,320 warm calls and122 overlap/endpoints cases. Different private cache
formats retain the v80 per-target failed-output/pre-call comparison rule.

The instruction interruption suite visits1,183 captured-success boundaries:
566 coordinator,181 decoder,182 foreground and254 converter. Epoch and close
at each yield2,366 failed preparations with unchanged public output. Five
explicit output/program-scratch placements still pass. The fault and normal
targets' linked binaries are byte-identical. This does not verify real ISR
nesting or frontend publication after the final admission check.

| Sandman normal or tired, clocks | GCC7.3 | GCC16.1 |
|---|---:|---:|
| v80 Begin plus rows | 394,774 | 389,858 |
| v81 Begin (unchanged) | 40,341 | 40,341 |
| v81 144-row preparation | 348,065 | 344,418 |
| v81 Begin plus rows | **388,406** | **384,759** |

Including setup, this phase improves1.61% /1.31%. Converter work drops from
25,457 /24,188 to19,233 clocks. Row coordination accounts for120,774 clocks
on both compilers; remaining C Find costs32,952 /28,364, and the existing ASM
foreground scan43,078. Further whole-field batching/coordination and admission
work is required. Totals still exceed the optimistic124,440-clock preparation
budget before FG/source-cache preparation, commands, core and interrupts.
This is not a whole-field, full-speed or whole-bout result.

Selected component stack remains140 /139 bytes; broader row fuzz214 /231.
Linked component text is42,712 /43,840 bytes (v80:42,718 /43,806); GCC16 text
grows34 bytes. Extent remains60,942, excluding the reused original drawing
font and complete core/frontend/ISR. No final target flash/SRAM/IRQ fit is
implied. Shared448-byte workspace and SPI payload962 bytes are unchanged.

All fourteen data images remain exactly131,072 bytes; minimum20,791 free,
Sandman30,758. Prior mapper/foreground/decoder/pixel proofs are unchanged.
This turn proves conversion equivalence, not new executed-ROM Mac movement
coverage or122,400 newly executed cached-producer pixel draws.

Goal ACTIVE/INCOMPLETE. Complete native Working/Present/frontend, compact-ID
Get/Push/FG staging/fullISR, final combined font/target link, SRAM/nestedIRQ/
admission, physical field469, live HUD/crowd, every Mac movement against executed
ROM with deterministic fuzz, complete game states/content and normal/SLOW
whole-bout pacing remain required. No external blocker is present.

No new production release. `PO_NATIVE_VIDEO=0` remains selected and distributed
`dist/128k/PUNCHOUT.UZE` remains SHA256
`d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea`.
No EEPROM/runtime sidecars were added. The final deliverable remains one
padded UZE using packrom `dependency=` embedded assets.

`python3 tools/verify_native_v81.py` binds both compilers' direct/normal/fault/
fuzz reports, calibration inputs, sources, prior proofs, this document and
unchanged release. Functional component gates pass; complete timing, movement,
integration and shipping gates remain false.
