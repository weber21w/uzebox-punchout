# v107 tiled-background instruction harness

The v106 average CPU budget now has a concrete tiled-background implementation
in `src/PunchOutSpiRasterHarness.inc`. This is an assembly include for a future
AVR video wrapper, not an installed kernel mode. The game still uses its debug
display. The harness deliberately exercises the fixed 67-byte stress case;
it does not parse POLS or output replacement spans yet.

## Active video

The macro emits 30 eight-pixel flash tile rows. Every DAC OUT is at clock
`5 + 6*x`, including tile boundaries, for exactly 1,440 active clocks.
The wrapper provides the initial flash byte pointer in Z and a 60-byte SRAM
table in Y containing the next 29 row pointers plus one safe sentinel.
Pointers are byte addresses, not AVR program-counter word addresses.

Each eight-pixel block schedules these operations:

| Pixel | Work before DAC output | Clocks including output |
| --- | --- | --- |
| 0 | IN SPDR, OUT SPDR, LPM | 6 |
| 1 | ST received byte, LPM | 6 |
| 2 | LD next row low pointer, LPM | 6 |
| 3 | LD next row high pointer, LPM | 6 |
| 4 | IN SPDR, OUT SPDR, LPM | 6 |
| 5 | ST received byte, LPM | 6 |
| 6 | two NOPs, LPM | 6 |
| 7 | LPM current row's last pixel, MOVW next pointer, NOP | 6 |

Rows contain direct DAC bytes. Palette lookup, VRAM descriptor decoding, and
preparation of the row-pointer table belong outside this active macro.
No contiguous-tile assumption is required. The pending pointer uses r22/r23,
leaving Z on the current row until its last pixel has been loaded.

Sixty SPI bytes are received during active video. The read/launch pair is at
clocks 0/1, then 24/25, and so on. The caller primes the first byte before entry;
the final active launch starts byte 60. SPI must be configured to finish within
the conservative 20-clock launch-to-read bound, with chip select held for the
sequential read. SPI flags are not polled by this straight-line harness.

## Tail and blanking

The tail immediately outputs black at clock 1,440, then receives the remaining
seven bytes. Tail reads are at 1,441, 1,462, ... 1,567. Six reads launch a
successor; the final read does not launch another transfer. All 67 bytes are
stored exactly once, and SPI ends idle rather than overreading the stream.

The tail uses 21 clocks per byte. This tightens v106's abstract 20-clock slot:
an IN followed by an OUT starts the next transfer one clock after the read,
so 21 clocks between reads gives a full 20 clocks from launch to next read.
After the black write and seven slots, execution reaches clock 1,588, leaving
**232 clocks** of the 1,820-clock line for the wrapper. A RET, if used, must be
charged separately; these macros do not return or preserve registers.

The expanded macros occupy 1,962 flash bytes before wrapper code. Their SRAM
inputs are a 60-byte row-pointer table and a 67-byte receive buffer. The future
full compositor also needs the current literal buffer; the existing 134-byte
double-buffer contract remains relevant. This is not a full-game SRAM audit.

## Reproducible verification

Run `make spi-raster-test`, or invoke
`python -B tools/test_spi_raster_harness.py` directly. It reads and expands the
actual assembly source, then executes its supported instruction subset with
classic AVR cycle counts. All 224 synthetic rows check correct output pixels,
discontinuous tile addresses, pointer carries, all SPI bytes and timestamps,
immediate blanking, and no extra transfer. Mutated early-read and overread
schedules must fail.

Cycle costs follow the AVRe/classic AVR column of the
[Microchip instruction manual](https://onlinedocs.microchip.com/oxy/GUID-0B644D8F-67E7-49E6-82C9-1B2B9ABE6A0D-en-US-23/GUID-BA59618D-4850-490B-B176-0BCC3D9438A1.html):
LPM is 3 clocks, LD/ST are 2, and IN/OUT/MOVW/NOP are 1.
This model is not an AVR assembler, linked-machine-code trace, emulator run,
or hardware capture. AVR compilation remains unverified on this host.

## Next integration work

1. Add literal-source switching without disturbing the six-clock DAC cadence,
   and exercise span starts/ends at every pixel phase.
2. Implement variable-length POLS prefetch, blank-run handling, and SPI
   termination so short lines cannot consume bytes belonging to later lines.
3. Prepare row pointers and handle HUD updates within the actual per-line/frame
   budget; integrate HSync, wrapper register ownership and controller timing.
4. Recover exact fight background pixels and fill the placeholder literals,
   then assemble and run the new mode on an AVR emulator or Uzebox hardware.
