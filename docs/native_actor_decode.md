# Assembly actor decoder and program scratch lifetime (v79)

`NativeActorDecode.s` replaces the Mac/referee/physical program decoding
adapter in the component renderer. It retains the exact current virtual
address domains, class bounds, calibrated font and bridge PCs, signed referee
origins, heavy source IDs, right clipping and byte-wrapped physical A/B crop
placement. Physical predictor decoding still uses the original atomic C
predictor and real scattered metadata reader. There is no new graphics data,
static SRAM or SPI allocation.

Virtual decoding uses an eight-byte local frame. The physical path preserves
the output pointer across the predictor and adjusts A/B only after success;
the predictor already guarantees unchanged output on failure. This removes
the old wrapper's redundant second sixteen-byte program copy. Referee and Mac
Find/Row adapters, glyph classification and the physical predictor remain C.
The complete all-critical-assembly requirement is still incomplete.

`NativeFightRowsActor.s` selects the new decoder in a generated variant of the
v78 assembly coordinator. `generate_native_actor_rows.py --check` verifies the
only other transformations: move the program to work0..15 after classification
has finished using work0..33, retain the per-actor memo epoch in saved r12,
and reduce the ordinary local frame from 63 to 45 bytes. Foreground keys,
glyph keys, memo, mapper and reader keep their previous locations in the same
448-byte caller arena. No helper needs glyph scratch after this transition.

The API permits output inside work. When the eleven-byte output intersects
work0..15, the program uses private stack scratch instead (61-byte frame).
This preserves the existing output overlap behavior and avoids a new write
to public output during failed preparation. Y stays fixed for every local
object; the epilogue releases either private-frame size. Begin is still
mandatory for every immutable display, even with the same pointer and epoch.

Each compiler (AVR GCC 7.3 and GCC 16.1) passes:

- The same 2,022 captured row plans, including six clipped referee fixtures,
  original SPI/edge/referee/clip and mapper interruptions, 13 invalid inputs
  and six invalid-cache cases. Every eleven-byte row is exact.
- 1,603 deterministic executed C-versus-assembly fuzz comparisons: 56 captured
  fields across all fourteen profiles, 64 synthetic OAM/height/viewport fields,
  1,320 warm calls, and 122 buffer-overlap/endpoints cases. All 1,182 accepted
  and 421 rejected results match the C reference; failed output is unchanged.
- 746 captured-success instruction boundaries: 565 coordinator PCs including
  private-stack scratch, plus 181 actor-decoder PCs. Epoch and close at each
  produces 1,492 failed preparations with unchanged output. Five explicit
  output/scratch overlap placements are also exact. This does not prove real
  IRQ nesting or frontend publication after final admission.
- 34,686 direct executed C-versus-assembly decoder cases: all 4,104 Mac
  glyph/fine addresses through class512; all 5,152 referee class/fine/match
  combinations; all 23,920 nonzero referee clip requests; invalid/null/error/
  class/count/address boundaries; and 1,332 physical program cases. The latter
  include 552 resident samples across all profiles, 128 seeded synthetic
  programs with byte-wrap coordinates, and 640 malformed variants. Physical
  successful output additionally matches the independent predictive-byte
  oracle, with crop placement applied. All thirteen legal flag shapes occur.
  There are 29,900 accepted and 4,786 rejected cases per compiler.

| Sandman normal or tired, clocks | GCC 7.3 | GCC 16.1 |
|---|---:|---:|
| v78 Begin plus rows | 459,620 | 456,815 |
| v79 mapper Begin | 36,620 | 36,620 |
| v79 144-row preparation | 400,897 | 395,981 |
| v79 Begin plus rows | **437,517** | **432,601** |

This phase improves 4.81% / 5.30% against v78, including setup and the overlap
check. It remains above the optimistic 124,440-clock preparation budget before
foreground/source-cache preparation, commands, game core and interrupts. SPI
payload remains 962 bytes. This is not a whole-field, full-speed or whole-bout
result.

Peak stack in the selected row tests falls from 174 / 191 to 140 / 139 bytes.
Broader fuzz falls from 244 / 261 to 214 / 231; the C reference reaches
250 / 231. The previous GCC16 thirty-byte regression is removed in this test
scope. It does not establish the full target's SRAM/stack/IRQ lifetime fit.
Standalone decoder tests peak at 149 / 166 bytes, versus C161 / 178, including
real metadata SPI reads. Linked component text is 42,476 / 43,564 bytes;
binary extent is 60,942. These exclude the reused original drawing font and
complete core/frontend/ISR and are not a final target link or fit result.

The normal-field instruction profile still assigns 120,918 clocks to the
coordinator, 86,962 to the repeated ASM foreground scanner, 32,952 / 28,364 to
C Find, and 25,457 / 24,188 to C Row. The new assembly decoder takes 11,709
clocks versus the old C decoder's 34,721 / 36,961. Remaining repeated field
work and C adapters are measured future targets. Preserve all61 foreground
sprite ownership; do not replace it with the mapper's first-eight rule.

All fourteen data images remain exactly 131,072 bytes; minimum free space is
20,791 bytes and Sandman 30,758. Previous v76 body-pixel and v77 PPU mapper
proofs remain unchanged. This turn proves decoder/coordinator equivalence,
not new executed original-ROM Mac movement coverage or complete game states.

The full objective remains incomplete: native Working/Present/frontend,
compact-ID Get/Push/FG staging and full ISR, final font/target flash link,
SRAM/nested IRQ/admission, physical field469, live HUD/crowd, all original-ROM
movement mechanics with deterministic fuzz, complete content and normal/SLOW
whole-bout pacing still require verification. No external blocker is present.

No production release was generated. `PO_NATIVE_VIDEO=0` remains selected and
`dist/128k/PUNCHOUT.UZE` remains SHA256
`d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea`.
No EEPROM or runtime sidecars were added. The final deliverable must be one
padded UZE using packrom `dependency=` for its embedded payload.

`python3 tools/verify_native_v79.py` binds this checkpoint, both compilers'
normal/fault/fuzz/direct-decoder reports, generated source and prior proofs.
Functional component tests pass; complete integration, speed, movement and
shipping gates remain false.
