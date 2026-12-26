# Assembly table reader and ROM core integration (v102)

NativeTableByte.s replaces locate/PO_TableByte for the native sparse-map
configuration. The 16-byte byte cache, cached match/range/base, four-byte block
key and native map retain their existing 32-byte footprint. A valid range and
block hit is a leaf with no stack writes or SPI access. Refills, native page
lookups and low-address directory traversal use assembly and the real kernel
SPI reader, retrying the complete transfer on epoch change. There is no new
static, caller or SPI allocation and no added interrupt exclusion.

The implementation preserves unsigned 16-bit range/base behavior, high-page
FFFF/hi-wrap behavior, 32-bit directory arithmetic, lookup failure's error
followed by block-zero lookup, exact complete cache state, and original byte
read order. The generated NativeTableStorage.c exposes the existing state to
ASM and removes only the old locator/byte function and its unused address
helper. Other C providers remain unchanged. Compile guards reject unsupported
packed/different-reader configurations; the original source remains a reference.

Both compilers pass18,660 original-C/ASM direct cases:12,544 sparse-page edges
(all128 pages,14 images),336 directory edges,4,096 seeded cache states,1,024
forced leaf hits,140 page bounds,256 mutated directories,64 full-base directory
hits,72 received-byte corruption/epoch retries and128 reset cases. Exact cache
state, return/error, complete physical read trace and SPI image, ABI/SP/r1 and
memory guards agree. There are3,838 zero-stack/IO hits and214,402 physical
payload reads per compiler. Digest:
e374c45b7a01f599646560728b70e3529dee207da36820d0528df6678fa59c88.
Direct C/ASM stack28/24 or30/24; corpus clocks9,855,821/9,560,769 or
9,989,446/9,560,769. Those compare fresh non-LTO C with integrated ASM.

Synthetic refills stay within the allocated128K provider contract. Full-width
base arithmetic is also checked with matching cached blocks, preserving the
strict SPI model. The first harness attempted an out-of-allocation refill in
both original C and ASM; it was corrected without changing either provider or
loosening SPI bounds. A second run passed comparisons but its report writer
failed because a loop variable shadowed argparse; that harness variable was
renamed and the complete final corpus reran successfully. No production
mismatch was hidden by those harness fixes.

Both parser/line corpora also pass16,532 comparisons, same prior digest
313fb213a16d8d95c34f7bcd207813bae0f2c9037e180a7da9dc9e8a68941179.
C/ASM stack85/65 or83/66. The unchanged raw physical glyph loader retains its
v101 proof; its separate direct corpus was not rerun because it does not use
TableByte. Current line and full pipeline tests execute it in the new binary.

The full native matrix again requires128 preparations,18,432 semantic rows and
587 injected faults per compiler:all14/two colors,referee,all25 capacities,
packed SRAM and real transfer/CPU/callback/class/leaf faults. Commands, complete
cache SPI, semantic rows and field metadata match independent C andv101. The
whole-field comparison repeats120cases/117complete/3same rejections,
17,106rows/14,839reuses; public-row fuzz repeats1,603cases/122aliases.
Visit peaks194/207, public-row220/235, full roster238/234 andref273/288 remain
unchanged; direct-corpus reductions do not establish a full-game stack saving.

The reader is also joined with real packed PO_Frame and existing assembly Mac
input/sequence mechanics. Both compilers repeat8,896 updates each:3,072
recovery,2,240 all-roster defense and3,584 staggered-direction fuzz updates.
The test compares all816 packed bytes plus21 compatibility mirrors against
original C every update, and38 gameplay field groups against the executed
original ROM. Recovery events, complete case results and entry/input bytes
matchv86 exactly. There is no invincibility or mid-bout resynchronization.
These are finite logic corpora, not a claim of all possible movement states.

New packed-core builds use the native component's explicit kernel SPI/retry
provider; the C reference retains scene_read. All other production flags and
core scheduling remain. Packed logic totals fall67,458,530->63,407,633 clocks
(GCC7) and66,916,788->63,263,961 (GCC16), about6.00%/5.46%. Measured core stack
123->116 or132->125; core flash43,160/43,374. There is no live raster/audio/
ISR timing or whole-bout pacing proof in that harness.

Native component Sandman cold/warm is1,078,617/430,077 or1,040,792/428,311:
6,536/6,543 or7,238/7,245 clocks belowv101. All selected roster and referee
cases improve. SPI stays13,994cold/4,266warm, floors223,904/68,256 clocks.
Warm preparation is still about3.45 times the124,440-clock window; cold serial
traffic alone exceeds it. Loaded component63,320/63,174, text28,012/28,336,
extent65,298/64,898; data2+BSS35. Fonts/maps/bridges are byte/address exact.
Private gaps differ only in same-target8/12 CALL/JMP operands, plus17 GCC16
LDS operands relocated to the same epoch/open variables after BSS reordering.

The interruption/environment restart removed temporary process logs. Final
passed reports remained, all recorded inputs still match, and no runs remain
live. build/native-table-recovered-v102.json records that evidence explicitly;
exit codes were not recovered or invented. tools/verify_native_v102.py binds
and audits the completed reports and current files together.

Goal ACTIVE / INCOMPLETE. Production PO_NATIVE_VIDEO=0, no new release;
dist/128k/PUNCHOUT.UZE SHA stays
 d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea.
All14 resident images remain131,072 bytes. This64KiB component excludes full
core/original font/frontend/audio/fullISR/boot/concurrent stack. All-critical
ASM, final target fit, Working/Present/exclusive SPI admission, physical469
live HUD/crowd/original pixels, complete movement/game states and normal/SLOW
whole bouts still need completion and proof. Distribution remains one padded
PUNCHOUT.UZE with packrom dependency= assets and no EEPROM/runtime sidecars.
