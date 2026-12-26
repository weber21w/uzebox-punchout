# Reduced-frame streaming callback (v98)

NativeFightStreamDispatch.s replaces the v97 saved callback without changing
its ABI, phase/error/row validation, batch partitions, SPI order or Push
semantics. Successful cached phase0 calls now use only volatile registers and
are leaf calls. They read the same tail record at batch+capacity-3*(count-index).

Block prefetch saves only context/row register pairs and a two-byte input
address. Direct three-byte reads save the same pairs plus three local bytes,
addressed through SP without saving Y. The original clipped tail length,
32-bit foreground address and pre/post window/provider-error priority remain.
Every nonzero phase still calls checked Push, checks the window and advances
the same row counter; that path saves only the context pair. All borrowed
registers and SP/r1 are restored, including failures. No static/caller/SPI
allocation or semantic/layout/timing rule changes.

The component retains the public source-write provider as an explicit link
root. V97's unused callback write branch kept it visible to LTO; removing that
branch otherwise changed inlining and caused a calibrated section overlap.
The root keeps every executable/data byte before the callback identical to
v97. No unreachable write branch or duplicate callback is shipped.

## Verification

Both GCC7.3 and GCC16.1 execute11,837 old/new ASM callback comparisons, with
all25 capacities/all144 rows/both phases, argument boundaries, range failures
and4,096 seeded cases (0x4699101). Complete callback/command/row/batch RAM,
SPI image and byte trace, return status, ABI, canaries and SP agree. There are
7,673 rejections. The result digest is
c942426d477bb126a41e19cd7769ec2a0119bb0c19012645915b4b13ab1d3550.
This fixture deliberately leaves Push unready, so successful phase1 behavior
is proved by the full native pipeline separately. This is executed old/new
ASM, not a newly executed C callback. Direct-test stack peaks fall29->25 and
24->19 bytes; summed callback clocks fall2,430,439->1,807,800 and
2,397,973->1,775,334.

Full native preparation on both compilers covers all14 match configurations,
normal/tired, selected referee screens, all25 batch capacities, packed SRAM,
transfer faults and callback rejection/expiry/wide IDs. Complete native432B
foreground Fill, all144 semantic rows, entire final SPI command/cache image
and field metadata match the independent C/reference pipeline and v97.
Foreground sources remain native rather than supplied by the host oracle.

CPU failure tests expire epoch/open at the actual cached-input leaf RET on
Y81, after its real payload writes. The surrounding Visit/Run checks reject,
leave output metadata untouched, restore capacity/SP/ABI and forbid publishing.
Existing class-reuse-return, foreground-memo-return and callback failure checks
also pass. These are detection tests, not physical IRQ/SPI scheduling proof.

All production bytes before the callback entry remain exact, including .text,
all calibrated fonts/maps/bridges, class reuse and metadata/glyph helpers.
The previous v97 public-row and whole-field class fuzz therefore remain bound
to unchanged code; these unrelated routines are not rerun solely for a new
version. NativeFightRows_Visit still calls both callback phases on every row.
This adds no original-ROM movement/raster-pixel/whole-bout coverage.

## Performance and limits

| Sandman capacity90 | v97 cold | v98 cold | v97 warm | v98 warm |
| --- | ---: | ---: | ---: | ---: |
| GCC7.3 |1,104,808|1,089,310|456,275|440,777|
| GCC16.1 |1,068,151|1,052,653|455,677|440,179|

Savings15,498 clocks; warm3.40%/3.40%. Peak roster preparation stack falls
247->238 and243->234. Referee peaks remain273/288 because the unchanged
row-decode path, rather than the callback, determines their maximum. SPI traffic
stays13,994 cold/4,266 warm, with serial floors223,904/68,256 clocks.
Actual warm work still exceeds the124,440-clock window by about3.54 times;
cold serial traffic alone exceeds it. Fullspeed is not established.

Callback code shrinks440->430 bytes. Loaded sections64,160/63,808, binary
extent65,298/64,898, text28,852/28,970, data2+BSS35. Callback entry addresses
0xfd64/0xfbd4 are unchanged. This64KiB component excludes the full game/core,
original font/frontend/audio/fullISR/boot and concurrent stack, and does not
prove final application fit. Performance-critical C remains.

All14 resident images remain131,072 bytes, minimum free20,791/Sandman30,758.
Production PO_NATIVE_VIDEO=0; existing dist/128k/PUNCHOUT.UZE remains unchanged,
SHA256 d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea.
Real Working/Present/fullISR/SPI admission, complete target fit, physical469,
live HUD/crowd, original pixels, all movement/game states and normal/SLOW
whole bouts remain required. Goal ACTIVE / INCOMPLETE. Final delivery remains
one padded PUNCHOUT.UZE with packrom dependency= assets, no EEPROM/SD sidecars.
