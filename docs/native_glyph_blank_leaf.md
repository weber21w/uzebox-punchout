# Validated blank glyph leaf (v100)

NativeGlyphSelectLeaf.s is generated from the v99 shared catalog parser.
Before allocating the parser frame it checks the glyph, tile and palette
pointers, count <=17, bank <=3, incoming high <=1 and actor <=1. These checks
also apply to count zero. Caller-clobbered registers then scan for a tile
below FD. A completely blank FD/FE/FF strip writes first=count and returns
zero without saving registers, allocating local bytes or reading SPI.
Invalid fields return FFFF without those costs and without changing first.
The palette contents remain unused for a blank strip, as in original C.

A nonblank strip enters the same saved-register/frame body, reusing the
validated count/high. The catalog parser from .Lgs_leading onward is byte-for-
byte identical source. Reads of immutable owned tile RAM in the initial
probe do not change catalog reads, outputs, palette checks or latch behavior.
The two base/extension entry points and ABI stay the same. There is no new
static buffer, caller reservation, SPI allocation or interrupt exclusion.

Both compilers execute a freshly compiled original C reference against the
integrated assembly on actual kernel SPI: 16,532 cases each. The prior 11,902
cases remain, including all catalog keys/all14 images, seeded strips, mutated
catalogs, line states and 29 corrupt-byte epoch retries. New cases cover
4,608 blank strips spanning every legal count, mode, actor, bank and latch,
four blank patterns and valid/invalid unused palettes; 20 invalid configurations
with blank input; and two NULL glyph calls. Exact glyph/scratch/status/error,
complete SPI image/read trace, ABI/SP/r1/bounds/canaries match original C.
The observed 4,612 direct blank and 46 invalid calls use zero stack writes
and zero SPI reads. Result digest:
313fb213a16d8d95c34f7bcd207813bae0f2c9037e180a7da9dc9e8a68941179.

Reference/candidate stack peaks remain85/77 (GCC7.3) and83/79 (GCC16.1),
because nonblank cases still need the full parser. Summed direct-corpus clocks
are40,463,192/38,588,856 and40,596,532/39,012,619. The enlarged corpus differs
from v99; these totals must not be compared directly with v99's smaller one.
These are non-LTO C reference versus integrated ASM, not whole-game timings.

Loaded component sections increase38 bytes to63,294/63,102, text27,986/28,264.
Binary extent remains65,298/64,898; data2+BSS35. Calibrated native fonts/maps/
bridges keep their exact bytes and addresses. Private gap routines retain
bytes except same-target CALL/JMP relocation operands (two GCC7, zero GCC16).

Sandman cap90 cold/warm clocks are1,086,093/437,560 and1,048,982/436,508:
3,203 clocks faster than v99 in each case. SPI remains13,994 cold/4,266 warm,
with floors223,904/68,256. Warm preparation remains about3.52 times the
124,440-clock window. No full-speed claim follows from this optimization.

All22 final matrix jobs returned0. Both compilers pass128 preparations,
18,432 semantic rows and587 injected faults each. All56 roster cases save
3,203..3,208 clocks; all8 referee cases save2,392..2,476 clocks againstv99.
Worst selected referee totals1,696,176/1,759,823; roster/referee stack stays
238/273 or234/288. Whole-field diff repeats120cases,117complete,17,106rows,
14,839reuses; public-row fuzz repeats1,603cases/122alias boundaries.

The final aggregate verifier requires full pipeline equality with independent
C and v99, all14 matches/two color sets, selected referee fields, all25
capacities, packed SRAM and transfer/CPU/callback/class-reuse/leaf-return
faults. It also requires the executed whole-field/public-row differential
suites. These are component proofs, not new original-ROM movement, raster
pixel, physical handoff or whole-bout evidence.

Production PO_NATIVE_VIDEO=0. No new release: dist/128k/PUNCHOUT.UZE stays
SHA256 d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea.
All14 resident images remain131,072 bytes. Full game/core/original font,
frontend/audio/fullISR/boot and concurrent stack are outside this component
fit. All critical routines in ASM, Working/Present integration/exclusive SPI
admission, complete target fit, field469 live HUD/crowd/graphics, all movement
states and normal/SLOW whole-bout pacing still require completion and proof.
Goal ACTIVE / INCOMPLETE. Distribution remains one padded PUNCHOUT.UZE with
packrom dependency= embedded assets, no EEPROM or runtime sidecars.
