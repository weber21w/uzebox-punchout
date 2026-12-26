# Exact actor classes reused inside an immutable field (v97)

NativeFightRowsClassReuse.s selects a derived v96 row body. The new46-byte
NativeClassReuse.s helper lives in the unused tail of .native_fg_key. It uses
existing row-frame and seven-byte key storage, adding no persistent state.

Visit already owns immutable OAM/shadow/image, banks, reader configuration,
source scalars and exclusive SPI access, and advances Y80..223 sequentially.
On fineY1..7 the band is the same as the preceding completed row. If the full
viewport and checked incoming mapper latch also match, both actors have the
same class IDs and physical first-tile origins. The helper retains those
exact bytes and updates only key fineY. FineY0, viewport changes and latch
changes run the unchanged checked classifiers and key builder.

The existing glyph scratch byte1 temporarily holds the new viewport until
the latch query completes. The helper then commits frame viewport36/latch35.
Public checked single-row calls always refresh classes and never use field
reuse. No extra frame, static SRAM, SPI allocation, image data, cross-field
cache or callback rule is added. Program decoding, fine-row actor width,
foreground composition, all144 rows, both visitor phases, reader-error and
admission checks remain. Gameplay/input/clock/handoff code is unchanged.

## Verification

Both compilers execute29,824 helper cases: every Y80..223 with public/field,
viewport-equality and latch-equality gates; all256 viewport values at all8
fine rows with low/high-bit changes; and4,096 seeded gates (0x4699701).
All frame/work writes, preserved registers/SP/r1 and public key isolation
match the independent predicate.2,363 cases reuse; the result digest is
6d4770f0b05ded3d421bd1ea925d88f4507523b6f03a376021b0c898d4431e5d.
The leaf helper adds no stack bytes.

A separate executed v96/v97 whole-field comparison covers56 captured display
states and64 seeded changes to sprite-zero splits, mapper helpers, heights
and fine/coarse viewports (0x4699702). A real compiled callback supplies the
canonical blank fallback and captures complete11-byte rows in caller RAM.
It is placed only in a verified unused flash gap; no production instruction,
call or return is replaced.117 fields complete; three retain the same
rejection and identical partial staging as v96.17,106 completed rows match,
including14,839 reused rows. Both compilers produce digest
1050bebef1387054c80982dc8aa565c20f3acb4789583685dbc54ad0684cd1a9.
Visit stack stays194/194 and207/207 old/new. This isolates traversal; it is
not the native foreground-Fill/command pipeline or new executed-ROM gameplay.

The complete pipeline independently checks native432-byte foreground Fill,
all144 semantic rows, entire final SPI command/cache image and field metadata
against its established C/reference targets. All14 match configurations,
normal/tired, referee screens, all25 batch capacities, packed SRAM, transfer/
callback/CPU faults and1,603 public-row alias/geometry cases pass on both
compilers. Output hashes and SPI traffic match v96. The instrumented full
runs observe the exact reuse predicate,125 reused rows per selected field,
and verify reused rows never call either classifier or the key builder.

Additional CPU faults expire epoch/open at the real helper return on reused
Y81 andY89. Full preparations reject with untouched field output, restored
capacity/SP/ABI and no publication. These sites are selected from actual
completed reuse observations. An initial test assumedY95 would reuse; its
viewport split correctly requires refresh instead, so that test assumption
was corrected without changing production code.

## Performance and remaining work

| Sandman capacity90 | v96 cold | v97 cold | v96 warm | v97 warm |
| --- | ---: | ---: | ---: | ---: |
| GCC7.3 |1,139,348|1,104,808|490,815|456,275|
| GCC16.1 |1,103,178|1,068,151|490,704|455,677|

Savings are34,540/35,027 clocks, warm7.04%/7.14%. Every selected roster case
improves; referee cases save34,442/34,817 clocks. Their worst total remains
1,713,756/1,778,431. Preparation stack remains247/243 for roster and273/288
for referee. SPI traffic is unchanged: Sandman13,994 cold/4,266 warm transfers,
serial floors223,904/68,256 clocks. Actual warm work is still about3.67 times
the optimistic124,440-clock window; cold traffic alone exceeds it.

The component adds54 flash bytes: text28,852/28,970, loaded64,170/63,818,
extent65,308/64,908,data2+BSS35. Calibrated native fonts/maps/bridges remain
byte-identical at fixed addresses. Private gap routines only relocate calls/
jumps to the same named targets, followed by the46-byte new helper. The
64KiB component excludes the complete game/core/original font/frontend/audio/
fullISR/boot and concurrent stack; this is not final application fit.
Performance-critical C remains. More CPU/traffic reduction and actual frontend
integration are still required.

All14 resident images remain131,072 bytes, minimum free20,791/Sandman30,758.
Production PO_NATIVE_VIDEO=0 and dist/128k/PUNCHOUT.UZE remain unchanged;
SHA256 d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea.
Physical field469, live HUD/crowd, original rendered pixels, all movement/game
states and normal/SLOW whole bouts need complete-target verification. Goal
ACTIVE / INCOMPLETE. Final delivery remains one padded PUNCHOUT.UZE with
packrom dependency= assets, no EEPROM or runtime SD sidecars.
