# Exact front-sprite admission cache (v95)

NativeActorAdmission.s accelerates solo-Mac overlay admission inside immutable
field traversal. It uses the exact fine-row width from the existing flash
selector. Other actor combinations retain the original selector; unsupported
solo rows and unsafe overlays retain the original composed lookup. No
foreground sprite or game update is dropped.

For Mac left coordinate L, a front sprite at X occupies [X-16,X-8). Among
sprites with X-8>L, the smallest X-16 determines whether any rectangle
intersects [L,L+width). The implementation stores L+8 and the smallest X-8;
admission is exactly L+8+width <= that minimum. Missing candidates use255.
Bounds remain those of the original selector. Width is tested separately on
every fine row. Priority bit5 still excludes behind sprites, and the original
ordered key is passed intact to any composed fallback.

The query and minimum use the previously unused last bytes of the two
ten-byte glyph memo records: work357 and work367. Every Begin and every
foreground-key replacement invalidates357 with255. Changing Mac position
forces a new scan. No new static buffer, caller state, SPI allocation, image
data or cross-field reuse is added. The two448-byte arenas and31-byte event
context are unchanged.

The private entry accepts only the normalized foreground already produced by
the checked field pipeline. Its use is restricted to field mode. The public
checked row entry continues to call the original selector. The generator
derives dispatch/invalidation changes from unchanged v94 implementations.
Bitmap, key and glyph-record lifetimes remain unchanged.

## Verification

Both compilers execute7,122 direct comparisons against the original selector:
all243 catalog classes/eight fine rows,1,024 geometry/priority cases,
unsupported classes, referee fallbacks and4,096 seeded sequence cases
(seed0x4699501). Sequences change exact widths while retaining key/query.
Status, complete selection and reader error match; ABI, stack, canaries,
immutable keys and unchanged SPI image are checked.

The foreground memo's13,464 direct calls also run with an added assertion:
replacing or forwarding a key sets357 to255; a key hit does not write it.
Original foreground assembly and independent ordered-key/event oracles still
match. Full preparations observe the invalid query at command Begin.

The full native pipeline runs on both compilers across fourteen match
configurations, normal/tired colors, referee displays, all25 batch sizes,
packed SRAM, transfer faults, cached-return CPU expiry and callback failure/
wide-ID tests. The public checked row's1,603 geometry/alias cases are compared
against v94. Native foreground bytes, observed semantic rows, entire final
command/cache SPI image and field metadata match independent references.
All output hashes and SPI traffic are unchanged.

## Performance and limitations

| Sandman capacity90 | GCC7.3 cold | GCC7.3 warm | GCC16.1 cold | GCC16.1 warm |
| --- | ---: | ---: | ---: | ---: |
| v94 preparation clocks |1,174,617|526,084|1,138,374|525,900|
| v95 preparation clocks |1,161,114|512,581|1,124,935|512,461|
| Clocks saved |13,503|13,503|13,439|13,439|

Warm preparation improves2.57%/2.56%. Dispatch overhead makes some
referee-heavy preparations about850 clocks slower. This is not a universal
speedup or whole-bout measurement. Exact original fallback behavior remains
in these cases. Full profiles sum to measured root clocks.

The helper and unchanged C seven-byte row key occupy the formerly unused
.native_fg_key gap. Row-key source changes only placement/noinline attributes.
Native font/map/bridge bytes retain their calibrated addresses. Component
loaded sections are64,032/63,678 bytes, extents65,308/64,908, data2 and BSS35.
This64-KiB model omits complete core/originalfont/frontend/audio/fullISR/
boot/deployment and concurrent stack. It does not prove final target fit.
Performance-critical C remains.

Sandman SPI traffic stays13,994 transfers cold and4,266 warm, with serial
floors223,904/68,256 clocks. Actual warm preparation remains about512,000
clocks, above the optimistic124,440-clock window. Cold traffic alone exceeds
it. Further work/traffic reduction and integration remain needed. No handoff
or game-update timing was relaxed.

All14 images stay131,072 bytes, minimum20,791 free and Sandman30,758 free.
Production still selects PO_NATIVE_VIDEO=0. Prior ROM Mac movement evidence
remains source-current; this adds admission/cache tests, not new ROM gameplay
or pixels. Complete Working/Present/IRQ/SPI admission/target fit, physical469,
live HUD/crowd, original rendered output, all game states and normal/SLOW
whole bouts remain unverified at this scope.

Goal ACTIVE / INCOMPLETE. No release. dist/128k/PUNCHOUT.UZE is unchanged,
SHA256 d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea.
Final distribution remains one padded .uze with packrom dependency= assets,
no EEPROM and no runtime SD sidecars.
