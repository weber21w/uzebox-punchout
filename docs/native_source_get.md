# Assembly sealed source lookup (v69)

Select `NativeSourcePairGetSupport.c` and `NativeSourcePairGet.s` instead of
`PunchOutNativeSourcePair.c`. The public sealed Get entry now performs phase,
ID and owner validation, bounded hash-chain lookup, pinning and full 32-bit
pixel-address calculation in assembly. Misses call the unchanged C fill
policy through `PO_NativeSourcePair_FillSlot`. All other pair operations remain
unchanged. The C Get reference is retained for differential testing; it need
not be a production link root.

The pair remains 42 bytes, with its existing 20-byte cache prefix and 448-byte
shared chain workspace. Get saves six registers, allocates no local buffer,
and adds no static SRAM or SPI allocation. It preserves error precedence,
checks admission before lookup and after pin/fill, and commits the caller's
output only after success. These checks require exclusive physical SPI
admission; they do not make concurrent ISR bus theft safe.

## Current-image verification

Both GCC 7.3 and GCC 16.1 tests use the actual FC67/DP66 images in
`build/native-foreground-cache-allocated-v67`: fourteen 131,072-byte images,
minimum 485 bytes free. No image or release cartridge changed.

Each compiler passes 3,584 direct assembly/C Get comparisons across all
fourteen profiles: 1,546 hits, 778 successful fills and 1,260 rejected inputs.
The deterministic seed is 0x4696901. Comparisons include the complete cache
state, work tags/chains, output, SPI image, read addresses and write trace.
Success pixels are independently restored from PN52 packets. Cases include
wide IDs, invalid phases, null arguments, all-pinned caches, bad owners,
epoch/window failures and malformed/cyclic chains. AVR ABI and memory guards
are checked. A further 168 actual transfer faults per compiler exercise
read/write, epoch/close/owner, transient/persistent cases across all profiles.
Failed outputs remain unchanged and the phase becomes unusable, exactly as
in C.

The full paired-cache SPI/ISR suite also passes: five fields, all fourteen
cold-fill profiles with both owners, 3,584 Push differentials, twelve Push
transfer faults, atomic publication, malformed directories and deadline
rejection. For both old front owners, an actual partial private pixel write
and recovery leave every old-front video, sync and audio event identical.
The five real hybrid ISR fields each take 352,833 clocks. This fixture uses
base-pose graphics and synthetic upper/crowd inputs; it is not a complete
native gameplay framebuffer or physical whole-bout pacing test.

| Compiler | Prior cold preparation | Assembly Get | Saving |
|---|---:|---:|---:|
| GCC 7.3 | 658,150 | 647,103 | 11,047 clocks |
| GCC 16.1 | 619,869 | 610,778 | 9,091 clocks |

Warm retained-source fields bypass Get and remain 223,183 / 215,094 clocks.
Both cold and warm complete preparation still exceed the optimistic 124,440
clock allowance, before the complete live native frontend. Direct fuzz Get
totals are 3,236,140 versus C 3,504,088 clocks (GCC 7.3), and 3,164,550 versus
3,370,782 (GCC 16.1). Observed fixture stack maxima 184/180 bytes are not a
final nested main/IRQ stack bound.

## Masked-source investigation

`audit_native_masked_geometry.py` examines the original first Sandman pressure
display using original OAM and the legacy scalar foreground resolver. Its
108 nonzero rows occupy X106..124. The existing masked fast path requires
X<=68 for normal erase start48, so extending its mask read from 19 to 22
bytes alone would still expand all 108 rows. There is no sample coverage gain.

Under the investigated instruction model, combining the masked path with a
full 44-cell clear needs 197 two-clock operations but only 178 such slots
are available. The constrained 22-byte scheduler returned UNKNOWN. These
are negative experimental results, not a proof that every possible 22-byte
renderer is impossible. The probe tools remain build-only, unselected;
there is no validated 22-byte runtime raster or reclaimed source-cache space.

Aggregate: `python3 tools/verify_native_v69.py`. The full goal remains active:
complete live native composition, current target flash/SRAM fit, font-PC
relocation, physical SPI/IRQ admission, original field-469 handoff, original
graphics and normal/SLOW whole-bout pacing still require proof. Many critical
coordinators and the miss fill remain C. No new cartridge is ship eligible.
Deployment must remain one padded dependency-embedded PUNCHOUT.UZE with no
EEPROM or runtime sidecars.
