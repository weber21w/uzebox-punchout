# Packed Mac stage with real SPI scripts (v84)

`NativePackedMacFrame.s` implements the native human Mac stage in assembly:
validate pointer/logical size/attract gate, set bank11, select input, execute
the Mac sequence, resolve its pending pose after a successful sequence, and
restore the current opponent bank byte even on downstream error. It uses the
existing packed input ABI and packed sequence/pose functions. Its74-byte body
saves four registers on stack; it allocates no static RAM or SPI data.
The sequence engine and pose resolver remain C. No movement script, graphics,
game clock, coordinate, status or input interpretation changed.

`test_native_mac_packed_movement_avr.py` links this actual dispatcher and input
assembly against the packed native sequence/pose C, current sparse reader,
TrainingRow/CrowdRead epoch retry and actual kernel SPI instructions. The
reference is the packed original C input/MacFrame chain. Both execute against
original ROM $AFC4/$AA87; state is never resynchronized. The linked dispatcher's
call target and the zero-byte original input ABI aliases are checked.

The eight Mac-script pages in EACH of all fourteen existing131,072-byte
allocated images are verified byte-for-byte against the ROM (112 pages,
28,672 bytes). The194 trajectories rotate through all fourteen actual images;
each image runs13 or14 trajectories, not every trajectory on every image.
TableReset uses the image's existing native-map pointer, followed by its real
sparse map and16-byte cache fills. No synthetic replacement script image or
additional SPI allocation is used. Script data is absent from the ELF's flash.

Both AVR GCC7.3 and GCC16.1 pass18,624 updates per build, with dispatch tracing
disabled AND enabled (four full reports). Each has72 staggered diagonals,
42 short/sustained direction holds, two double-Down ducks,46 original-status/
contact-wait cases and32 deterministic random streams, seed0x4698302. All194
trajectories are96 updates. The actual input-driven dodge/guard/duck states,
endpoint poses97/96, scroll153/199 and normal/tired neutral returns retain the
v83 coverage gates. Per-trajectory states, poses, positions and final status
remain in each report. Thirteen additional C-API cases cover null/size gates,
unsupported attract input, invalid command/pose and bank restoration on error.

All816 physical bytes are compared, with the existing packed queue alias at
$62 excluded because original $410 maps there. With production dispatch trace
disabled, unused dispatch scratch $EE/$EF are additionally excluded. A separate
trace-enabled full run compares those bytes too; $4C9 lies outside retained
packed RAM. No gameplay field or first divergent update is skipped. Input
streams are identical across compilers and trace modes; result hashes match
between compilers for each trace mode.

Each full report retries78 deliberately corrupted SPI receive bytes after an
epoch change:22 during map-pointer initialization and56 during script reads,
across the two independent targets. Both targets use monotonic modeled clocks.
All94,084 received payload bytes stay within the actual script/map/header
regions; receive spacing is at least17 clocks. Chip select, transfer completion,
ABI, SP, read/write bounds, packed canaries and unchanged full SPI images pass.
This checks the real read/retry instructions, not hardware raster preemption or
nested interrupt recovery. No SPI store is issued.

GCC16 LTO initially removed the externally named TableByte entry referenced by
the existing naked TableWord assembly. The isolated link now explicitly roots
TableByte, preserving that existing ABI. The two initial GCC7 test processes
were explicitly stopped before changing the test source; all four final runs
were rebuilt and polled to successful terminal status.

| Trace disabled, packed SPI component | GCC7.3 C | GCC7.3 ASM input/dispatch | GCC16.1 C | GCC16.1 ASM input/dispatch |
|---|---:|---:|---:|---:|
| Timed total clocks including per-target reset | 20,364,379 | **15,212,471** | 19,684,597 | **15,015,938** |
| MacFrame maximum clocks | 5,175 | 5,162 | 5,117 | 5,111 |
| MacFrame maximum stack bytes | 78 | **74** | 74 | **70** |

Totals include18,624 updates plus thirteen API guard calls and194 TableResets
per target. They improve25.30%/23.72% for this stage mix, not the whole game.
Trace-enabled savings are24.34%/22.86%. Large relative savings in this packed
comparison include avoiding general packed-address helper work in C input.
The74-byte dispatcher size alone cannot be subtracted from an inlined C
function's size as a whole-link saving. The dual-reference/component ELF text
is5,152/4,990 bytes without trace; .data+.bss is37 bytes including reader/cache,
test globals and the existing discarded-write sink. No final target flash or
SRAM fit is implied.

Renderer preparation remains371,418/373,287 clocks against an optimistic
124,440-clock budget before remaining FG/source-cache/commands/core/IRQ. The
new dispatcher is not yet selected in a complete native frontend. The tests
use explicit equal renderer acknowledgements and contact-wait stimuli; they
omit opponent AI, rewards/contact schedulers, full core, rendered pixels,
physical field469 and normal/SLOW whole-bout pacing. Exhaustion recovery and
all reactions in the final cartridge remain unproven. All performance-critical
code is not yet assembly; full movement mechanics and shipping gates stay false.

Goal ACTIVE/INCOMPLETE. Production remains `PO_NATIVE_VIDEO=0`. No assets,
fonts, palettes, allocations, EEPROM or deployed sidecars changed. No new UZE.
`dist/128k/PUNCHOUT.UZE` remains SHA256
`d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea`.
Final delivery remains one padded UZE with packrom `dependency=` embedded
assets. `python3 tools/verify_native_v84.py` binds the four reports, current
sources, actual allocated images, preceding proofs, this document and release.
