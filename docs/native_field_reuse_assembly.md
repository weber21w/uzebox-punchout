# CF01 transaction assembly checkpoint (v107)

The full Init/Probe/Prepare/Commit backend is now AVR assembly in
`src/NativeFieldReuse.s`. The portable `NativeFieldReuseReference.c` remains
unchanged and is the differential oracle. This is a component checkpoint.
Production still selects PO_NATIVE_VIDEO=0. No new UZE is released.

The private protocol and writer/lifetime contract are unchanged: 12-byte state,
32-byte configuration, 448-byte caller work area, two 832-byte SPI slots and
24-byte directory. All scalar, source-range, bank, alias, namespace, phase,
epoch, admission and source-owner checks remain. IO ordering, error precedence,
atomic public output and complete slot bytes are compared to C. A previous
failure still prevents a ready slot from immediately becoming a hit. Init
keeps its output state private until the directory and both reset writes pass.
There is no new static work buffer; descriptor offsets/sizes live in flash.

The shared stack frame and shared guard/transfer routines replace repeated C
code. The backend preserves r2..r17, Y, r1=0 and the original SP. Its private IO
failure unwind removes only the immediate IO caller's return address after all
provider/guard calls return. These tests use real AVR instructions and kernel
SPI, with payload completion at the hardware byte cadence.

## Exact comparisons

`tools/test_native_field_reuse_asm.py` runs the existing suite with the ASM
backend: all 14 images, both buffers, 28 completed slot pairs and 48 provider /
epoch / close / owner faults, including fresh recovery. The complete payload
matches the frozen C/host digest:
`1b17587f7019a1aa203df5e9f2f614b0d57e4eaa83f84fcc55e8bfab2fd2a16d`.

`tools/test_native_field_reuse_fuzz.py` adds direct C/ASM comparisons using the
separately built original C ELF for each compiler. `native_field_reuse_differential.py`
defines 2,616 deterministic cases per compiler. It covers every meaningful
persisted slot byte (802), every current OAM byte (256), every current shadow
byte (211), all 144 source tag words, scalar/word boundaries, five source spans
against range/bank/alias boundaries, prior state, NULLs, directory corruption,
valid-CRC directory address boundaries, output field bytes, seeded configurations,
every provider transfer failure, and epoch/close/owner interruption at the first,
middle and last payload bytes of every successful transfer in all four APIs.

The final direct result digest is
`aa053382fc036603153b140ab54b7fb52571b9328490c1b1903bdc033fc4c468`
on both compilers. Every direct result compares status, all 12 state bytes, all 448 work bytes,
all four output bytes, complete SPI read/write traces, full SPI image hash,
provider count and observed event. ABI, read-only inputs, canaries, SRAM bounds,
completed SPI state and stack checks also run. Malformed-input proof is finite;
it is not an all-game movement or all-state proof.

The first extended run found a real ASM bug: a numeric label inside a guard
macro captured the enclosing comparison loop's backward branch. A changed
configuration could be accepted as an unchanged hit. The macro now uses unique
assembler expansion labels. The initial 41k-clock measurement used that faulty
loop and is invalid. Both final suites rerun the corrected implementation.
A later harness-only report-binding variable collision was also corrected;
failed runs without a completed validation report are not accepted evidence.

## Corrected isolated measurements

| Measurement | GCC 7 | GCC 16 |
| --- | ---: | ---: |
| Probe hit clocks | 47,984–48,084 | 47,452–47,552 |
| Probe clocks saved vs C | 2,298–2,343 | 3,525–3,572 |
| Prepare clocks | 20,968–21,065 | 20,738–20,835 |
| Commit clocks | 21,963–22,063 | 21,549–21,649 |
| Maximum ASM suite stack | 101 bytes | 93 bytes |
| Original C suite stack | 142 bytes | 142 bytes |
| Standalone flash, including data | 2,960 bytes | 2,856 bytes |
| Original C standalone flash | 4,264 bytes | 4,048 bytes |
| Initialized data removed | 20 bytes | 16 bytes |

The isolated probe is below the optimistic 124,440-clock window. Its fixtures
simulate completed producer data. They do not execute the full renderer inside
the cache path, prove a physical deadline, or include a running game/ISR.

## Actual integration remains rejected

The real combined renderer is built with all original calibrated graphics and
normal overlap checks. No invalid image is executed. The input font/map objects
and requested eight graphics section addresses equal the verified v106 pair.

| Combined component | GCC 7 flash | GCC 16 flash |
| --- | ---: | ---: |
| Previous C CF01 | 68,870 | 68,550 |
| ASM CF01 | 67,228 | 67,166 |
| Bytes saved | 1,642 | 1,384 |
| Still above 65,536 | 1,692 | 1,630 |
| Separate shared-C-helper experiment | 67,496 | 66,792 |

Disabling small/once-called C helper inlining regresses GCC 7 by 268 bytes and
saves 374 bytes on GCC 16; both still fail. This experiment is not selected for
production and has no runtime or pacing claim. Records are in
`build/native-field-reuse-asm-fit-v107.json`.

Next work must remove the actual integration gap and place code around the
unchanged graphics, then execute the real paired cached/fallback renderer.
The 41.17% alternating-buffer input-repeat opportunity from v106 is unchanged;
63.25% consecutive repeats still require a separately specified front keeper.
No game/input/HUD/crowd tick may be skipped to obtain cache hits.

Full application flash/SRAM/nested-stack fit, all performance-critical assembly,
perfect Mac movement versus executed ROM, physical field-469 HUD/crowd/handoff,
original raster graphics and normal/SLOW whole-bout pacing remain unproved.
The existing padded dependency= PUNCHOUT.UZE remains unchanged, with no EEPROM
or runtime sidecar packaging changes. The goal remains active and incomplete.
