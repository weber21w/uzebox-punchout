# Fused command/mask preparation and compact slots, v143

The previous goal turn was progress: v142 connected timed SPI data to subsequent
pixels under the original HSYNC/APU. This turn overlaps mask preparation with
command transfers and verifies compact row slots. The full goal remains active;
this does not establish a playable complete-game 128 KiB image.

## Assembly and timing

`src/NativeMaskStreamFused.s` adds a 170-byte custom video entry described by
`src/NativeMaskStreamFused.h`. It retains v142's guarded publication and the
unchanged v141 raster. Each of the four command-transfer gaps performs three
LD/PUSH mask pairs (twelve clocks) and three NOPs. Twelve pairs therefore run
while command bytes are in flight. The remaining three pairs follow priming.

This consolidates 48 clocks into a contiguous CPU window before HSYNC. Tests
observe all 24 command-overlapped LD/PUSH instructions completing within their
actual pending transfers, and measure the window at exactly 48 clocks on every
drawn row. The current window is a balanced wait; it is not a packet producer
or a speedup of the fixed video cadence. Future bounded ASM work may use CPU
and SRAM there while preserving stream/mask/palette ownership. It cannot use
SPI while the selected read owns the bus. No new static SRAM is allocated.

Sync remains 1,820 clocks per continuing row, pulse width 136, first pixel 214
after the edge, black at 1,649, and six clocks per pixel. The v141 active call
remains 1,463 clocks. Original HSYNC/APU instructions execute, and audio sample
values/timestamps and final state match the separate original reference. Peak
fixture stack remains 21 bytes, with external caller/IRQ context additional.
The audio fixture has two reserved BSS bytes, kept disjoint from its palette.

## Compact slots and preserved vectors

The caller now supplies r4 as 64 or 128, both SPI dummy and row stride. It must
choose a slot large enough for each complete encoded packet. A 64-byte packet
is tested in both modes; a 65-byte packet is retained in 128-byte slots. There
is no blanket 64-byte or historical-shape admission rule for game content.
Insufficient acquisition still returns failure before publishing the next row.
Recovery from that failure is not yet implemented for production.

A compact row can receive up to 76 bytes, reading twelve bytes into the next
slot. Those bytes are discarded; the next read command selects the exact next
address. Tests verify the complete address trace, 17-bit wrap, unchanged image,
same-generation SPI stores before mask/literal reads, and buffer reuse.

`tools/test_native_mask_stream_fused_v143.py` passes 845 cases per compiler,
1,690 combined, with 16,213 rendered rows and 15,370 later SPI-supplied rows per
compiler. This includes 56 synthetic historical 224-row sequences per compiler:
all 14 profiles in normal/tired modes, using both strides. It retains all v142
vectors and adds exact 64-byte and larger 65-byte packets. Each compiler checks
67,340 bytes of read-ahead beyond compact slot ends and 778,224 command-overlap
preparation clocks. All memory/IO/ABI, pixel, audio and publication checks pass.

The entire original 128-byte-stride vector set retains v142's digest
`b517f67f5d9537c5da24b856d7b6ec518f896b92c293dcd3afaf4dc6e7542fe2`.
The extended 128-byte digest is
`057fcb872abe2418a41d5a4aabaf6e5990a7c8158df55ea9d672a12a279222d5`;
the compact digest is
`617fc8016bed1000ab0ebd13f4fe83b518077b13237a6925397c20aefc3e1dc3`.
Both standalone binaries are 8,454 bytes, SHA256
`85a99f410aab70210582fc4a22ee1ddf6a246eb8cacf8de72b016c1af39d495e`.
They include alignment and the fixture/reference, not the full application.

## Measured image constraints

For a 224-row field plus terminal slot, two compact slot arrays total 28,800
bytes instead of 57,600. Conservatively reserving each array's final read-ahead
requires 28,824 bytes. For a 144-row body plus terminal, the compact arrays need
18,560 bytes, or 18,584 with those guards. These are component cache sizes,
not a verified full-game layout or a claim that every current row fits 64 bytes.

`tools/probe_native_mask_slot_budget_v143.py` reads all fourteen existing v122
images and checks their byte hashes, live-region bounds, disjointness and used
totals without changing them. None has two existing contiguous free spans large
enough for either compact cache configuration. Only one has sufficient total
free bytes for the 224-row case; four have enough for the 144-row case. Profile
12 has only 2,617 free bytes. Adding a new cache to the old formats is therefore
insufficient; actual data replacement/repacking and producer implementation
are still required without losing graphics or content.

The probe also inventories the existing fixed opponent palette plus five fixed
Mac color-register identities. Their union has 8..10 semantic normal/tired pairs
per profile. The old historical palette has only five pairs for profiles 2..13
and omits some of these opponent colors. This confirms that historical streaming
tests are not full current-graphics coverage. The inventory does not include
all referee, HUD, crowd, entrance, palette effects or other scenes and cannot
establish one complete-scene palette. Full composition must still be verified.

## Remaining requirements

Packets and metadata still originate in host fixtures. No live AVR packet
producer, whole-game SRAM/flash/SPI allocation, new original-ROM run, complete
current fight frame, physical bus/IRQ validation, field-469 handoff or whole-bout
gameplay proof is added here. The CPU window is reserved, not filled with
producer work. The smaller slots do not solve the old image packing by themselves.

Production remains unchanged (`PO_NATIVE_VIDEO=0`), as does the existing padded
`dist/128k/PUNCHOUT.UZE`. Final delivery still requires a single padded UZE with
embedded packrom dependency assets, no EEPROM and no runtime SD sidecars. The
full objective remains active and incomplete.

## Reproduction

```sh
PYTHONDONTWRITEBYTECODE=1 python3 tools/test_native_mask_stream_fused_v143.py --compiler avr
AVR_BIN=/home/datastream/toolchains/avr-gcc-16.1.0-x64-linux/bin PYTHONDONTWRITEBYTECODE=1 python3 tools/test_native_mask_stream_fused_v143.py --compiler gcc16
PYTHONDONTWRITEBYTECODE=1 python3 tools/probe_native_mask_slot_budget_v143.py
PYTHONDONTWRITEBYTECODE=1 python3 tools/audit_native_mask_stream_fused_v143.py
```

Earlier sources/results remain frozen. Both smoke runs and both full suites
passed without runtime or test failures. No process was restarted for an
observation timeout. The aggregate is
`build/native-mask-stream-fused-verification-v143.json`.
