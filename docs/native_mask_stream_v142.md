# Timed SPI-to-next-row streaming, v142

The previous goal turn was progress: v141 rendered compressed pairs directly,
but only measured how many bytes it acquired. This checkpoint connects those
bytes to the following row under the real unchanged HSYNC/2A03 instructions.
The full goal remains active and incomplete. This is an experimental renderer
transport, not a selected video mode, complete game renderer or new release.

## Actual assembly pipeline

`src/NativeMaskStream.s` adds 164 bytes of pure ASM and no static SRAM. Its
owned-register contract is in `src/NativeMaskStream.h`; it is not a C ABI.
The caller supplies two disjoint buffers, a stable length table, palette,
17-bit SPI address and row count. Only the first complete packet is seeded.
Every later packet used for pixels is obtained through actual timed SPI reads.
The old v141 raster and all earlier audited source remain unchanged.

Before each HSYNC, the streamer copies fifteen current-mask bytes onto its
owned hardware stack, sets the literal/palette/receive state and issues a real
SPI read command. It then executes the original HSYNC/APU and tail-enters the
v141 raster. There is no full 120-byte expansion. The masks are below HSYNC and
audio call frames, which return before the raster consumes them. Peak observed
stack is 21 bytes; a production caller/IRQ context is additional.

After rendering, the streamer raises chip select and compares the acquired byte
count against trusted next-packet length metadata. It publishes the receive
buffer only when the entire required packet is present. Otherwise it returns
failure before copying or rendering the incomplete next row. Successful rows
swap front/back and advance to the next 128-byte SPI slot modulo 131,072 bytes.
Variable acquisition may read padding, which is discarded when a new read
command selects the following slot. Chip select is high and the bus idle on
both success and failure.

The last requested row also fetches and validates a terminal packet. Length
metadata must be truthful and stable. The stream does not yet recover an
underflow with caching or additional work; that recovery is required before
production selection. Dense current rows still render without truncation,
and insufficient next-row supply is reported explicitly. There is no hidden
historical-shape or literal-count admission rule for the final game.

## Executed timing and data ownership

`tools/test_native_mask_stream_v142.py` compiles both AVR toolchains and runs
the linked instructions using the completed 16-cycle SPI model. The full runs
pass 422 cases each, 844 combined, with seed `0x46914201`:

- 128 deterministic eight-row streams and all 256 incoming pair codes.
- Twenty-eight synthetic 224-row sequences: all 14 historical profiles in both
  normal and tired modes. Each begins with its least productive acquisition
  row followed by its largest packet, and includes all three alignments.
- Exact 76-byte next-packet supply; explicit failures for a 77-byte next packet,
  the dispersed 38-literal/48-byte acquisition case, failure after a successful
  publication, and dense initial-row underflow.
- SRAM page crossings, 64-KiB and 17-bit SPI wrap, maximum 255 rows, and a zero-row
  call that performs no bus or memory access.

Each compiler renders 8,105 rows, including 7,684 later rows whose masks and
literals are supplied by SPI. For every read of a streamed mask or literal,
the test checks an earlier SPI store of the same row generation. Stale data
from an older use of the buffer cannot satisfy this check. It also checks exact
pixels, pointer advancement, stack balance, publication, read/write bounds,
immutable palette/metadata/SPI image, and guards over the entire test memory.

Every continuing row has HSYNC edges 1,820 clocks apart and a 136-clock pulse.
The first pixel is 214 clocks after the edge and black is at 1,649, matching
v139's component placement. Pixels remain six clocks apart. The v141 active
call remains 1,463 clocks. Original HSYNC and 2A03 code execute in both the
stream and a separate reference entry: audio sample timestamps/values and final
audio state match, including noise and crowd PCM paths. Minimum modeled SPI
read gap is sixteen clocks. No physical bus/IRQ/video measurement is claimed.

Both final semantic result digests are
`b517f67f5d9537c5da24b856d7b6ec518f896b92c293dcd3afaf4dc6e7542fe2`.
Both complete standalone binaries are 8,448 bytes and have SHA256
`abe5798b4e44cd92a1fc44310d092ef11d1b7dcd38dccf045404cf0c3108a733`.
The binary includes alignment, raster, streamer and sync/audio/reference code;
it is not the flash usage of a complete application.

## Scope and next work

These are synthetic historical row sequences, not complete current fight
frames or a new executed-ROM bout. Packets and length metadata are prepared
by the host; only their timed transfer and consumption are now live on AVR.
The component uses a 131,072-byte SPI model per case, but does not allocate
the complete game, code-bank data, row caches and graphics together in that
space. Existing audio symbol addresses calibrate the standalone fixture and
are not a reconciled whole-application SRAM layout. The audio fixture also
allocates two bytes for `sound_enabled` and `mixer`; the test palette is
disjoint from those bytes and verifies they remain unchanged. The new streamer
and unchanged raster themselves allocate no static SRAM.

The live AVR packet producer, complete current graphics/HUD/crowd/menu,
resident image/flash/SRAM/stack allocation, producer CPU budget, physical
timing, field-469 entry, whole-bout pacing and perfect full Mac mechanics
remain unproved. The line schedule fits tightly; an older producer budget
must not be assumed still available. A complete solution may need cached dirty
rows or useful producer work during otherwise blank output, measured against
the real field schedule. Underflow must be handled for all actual content.

Production `PO_NATIVE_VIDEO` remains zero. No application source, original
assets or release is changed. Final delivery must still be one padded
`PUNCHOUT.UZE` containing its packrom dependency payload, with no EEPROM or
runtime SD sidecars.

## Reproduction

```sh
PYTHONDONTWRITEBYTECODE=1 python3 tools/test_native_mask_stream_v142.py --compiler avr
AVR_BIN=/home/datastream/toolchains/avr-gcc-16.1.0-x64-linux/bin PYTHONDONTWRITEBYTECODE=1 python3 tools/test_native_mask_stream_v142.py --compiler gcc16
PYTHONDONTWRITEBYTECODE=1 python3 tools/audit_native_mask_stream_v142.py
```

The aggregate is `build/native-mask-stream-verification-v142.json`. Draft
relative calls initially exceeded range because the sync fragment was in the
default text section before the aligned raster banks; the unchanged fragment
now resides in an adjacent named section. The first reference wait loop also
had unequal continuing paths; the final reference is balanced at 1,820 clocks.
Both three-row smoke runs then passed. Full suites passed, and were rerun after
adding generation-specific read-after-SPI-store checks. All final processes
were observed terminal success; none was restarted for an observation timeout.
The first aggregate audit caught the audio fixture's two reserved bytes at the
initial default palette address. Final fixtures move the palette to a disjoint
page and rerun both complete suites; streamer code and timing remain unchanged.
