# Fused paired-palette output and SPI acquisition, v139

The previous goal turn was progress: v138 provided a compact drawing decoder
but rejected full-row RGB rebuilding at an optimistic 2,138 cycles per line.
This turn implements a different output path: palette decoding happens during
the timed output itself, while the same instructions acquire upcoming SPI
bytes. The full goal remains active and incomplete. This is a component,
not a selected video mode or a new playable cartridge.

## Actual assembly and timing

`src/NativePairRaster.s` is generated deterministically by
`tools/generate_native_pair_raster_v139.py`. The complete retained section is
214 bytes, including the preceding two-byte last-pixel loop entry. The active
entry is a custom video-engine ABI described in `src/NativePairRaster.h`,
not a C call. It allocates no static SRAM or internal stack.

The caller supplies a stable 120-byte SRAM row, a separate 61-byte receive
buffer, and a 512-byte two-page palette aligned to 256 bytes. Each source byte
names two four-bit semantic colors. The lookup pages contain each pair's low
and high output colors. Alternating source pairs swap their nibbles; alternating
INC/DEC of the palette page replaces a restore on every pair. All 16 semantic
colors, including opaque DAC zero, remain distinct until final palette lookup.
There is no transparency marker: the input row is already fully composed.

The scheduler interleaves 24 pixels, six SPI services and a long loop branch.
It protects unread color registers, source/palette pointer dependencies and
the 16-cycle SPI completion assumption. A plain short backward conditional
branch cannot span the loop. The generated conditional-exit/RJMP arrangement
keeps both the continuing and final pixel paths at the same timestamps.

For 240 pixels, actual linked instructions produce:

| Event | Active-entry cycle |
| --- | ---: |
| Pixel OUT instruction start | 5 + 6*x |
| End-of-instruction pixel I/O callback | 6 + 6*x |
| Black OUT instruction start / callback | 1,440 / 1,441 |
| Return complete | 1,448 |

Exactly 61 sequential payload bytes are received and stored, with no transfer
left pending. The caller must have primed byte0 before entry. The active loop
leaves chip select owned by the caller; the test wrapper releases it after
completion. There are no SPI RAM writes or EEPROM accesses.

## Linked execution and color fidelity

`tools/test_native_pair_raster_v139.py` compiles and executes both GCC7 and
GCC16 builds. Each passes 708 row cases:

- Every 256 pair codes at every one of the 120 pair positions: 256 rows.
- Palette-page, SRAM source/RX pointer and 64-KiB SPI boundary cases: four rows.
- Sixteen selected historical paired rows for each of 14 profiles, normal and
  tired: 448 rows. Seven selected rows contain coexisting semantic colors that
  share their normal RGB value but differ when tired; they are not merged.

Both compiler outputs have identical active bytes and semantic result digest
`beb8bfc7cacaeb16fa43e3b6f533dbfcba7f53e442badfea0b8f9456f12fd2b4`.
The historical paired-row/PH48 corpus is a color/transport fixture. It does not
extend v138's complete-graphics or committed-ROM tests to a new full renderer.
There is no new original-ROM gameplay execution in this checkpoint.

The full test wrapper executes the existing kernel HSYNC function and unchanged
2A03 mixer, using the existing standalone component address calibration. Every
case compares two sync pulses, PWM samples and final audio state to a separate
original HSYNC/APU entry. Sync edges are exactly 1,820 cycles apart, the pulse
width is 136 cycles, and the audio samples/timestamps match. The standalone
fixture's first video write is 214 cycles after its HSYNC edge. Absolute field
entry and alignment with the complete production video mode are not proved.
The wrapper's observed maximum stack is four bytes. Calibrated audio/parameter
addresses are not a whole-application SRAM layout or fit proof.

Actual SPI-model read gaps are at least 16 cycles, write gaps at least 17.
This uses the existing completed-transfer model's 16-cycle transfer latency;
it does not retain the older conservative 20-cycle spacing at every read.
Physical timing and bus/IRQ integration still require verification.

`tools/test_native_pair_active_contract_v139.py` adds 256 direct custom-entry
tests per compiler. It randomizes preserved registers, dummy TX, final black,
source data, palette and payload. Exact RAM/I/O read and write counts, pointer
advancement by 120/61, preserved palette page/registers, r1 and stack pass.
Its one invalid-prime case verifies that the completed-transfer test model
rejects the unmet precondition. The ASM does not check readiness at runtime.
Both direct-test digests are
`7ae197acc9ee392d2143ec70d2e1a0a73db8c850d51b1a4b91d89a09cfcf5f41`.
That is 1,930 checks combined, including two model-precondition rejections.

## Storage and unsolved row supply

A real normal LTO/GC/relax link of the unchanged public gameplay objects and
this active loop allocates 30,688/GCC7 or 31,104/GCC16 bytes. The linked active
section is byte-identical to the tested standalone section. These links exclude
the old graphics, row producer, full kernel/audio/HUD/crowd/menu and complete
assets. They do not establish complete application fit or graphics replacement.

Per call, source + receive + palette storage is 693 caller-owned bytes before
alignment and other state. The source row is currently supplied by the host.
The 61 upcoming SPI bytes are not yet expanded/placed into the next 120-byte
source row by AVR code. This source-supply step, palette publication and exact
working/present ownership are essential remaining work.

Streaming every uncompressed 120-byte row would itself cost 1,920 SPI cycles
per line at the assumed rate, exceeding 1,820 before other work. Thus the final
design still needs a compressed/sparse representation, reuse, or equivalent
source-supply reduction. The component proves that compact mutable-color output
and useful SPI work can coexist; it does not prove sustained whole-field supply
or that 61 bytes suffice for all game content. Do not select a cropped or
restricted-content version as the final game.

## Reproducibility and gates

Outputs are `build/native-pair-raster-{avr,gcc16}-v139/validation.json` and
`contract.json`. Final row jobs 24115/85298 and contract jobs 42642/31775 were
observed terminal0. Early wrapper builds failed because a single WAIT exceeded
the macro's eight-bit loop counter; it was split without changing its duration.
Test parameters were moved out of a tested palette page. The initial test then
incorrectly applied the C ABI to a documented custom video-engine entry; that
check was replaced by the explicit custom register/access test. Another draft
expected instruction-start timestamps from end-of-instruction I/O callbacks;
the one-cycle convention was corrected. The runtime schedule was unchanged
during those wrapper/test corrections. Final tests were rerun.

`tools/audit_native_pair_raster_v139.py` binds both final reports, direct
contracts, generated source/schedule, inherited v138 evidence, original audio
inputs, exact joint bytes, and the selected semantic-alias rows. Its output is
`build/native-pair-raster-verification-v139.json`.

Complete live graphics, next-row production, full flash/SRAM/SPI layout and
nested ISR stack, physical timing, first field469, whole-bout pacing, perfect
full-game Mac mechanics and all critical assembly implementation remain
unproved. Production `PO_NATIVE_VIDEO` stays0. No new `.uze` is shipped; the
single padded `dist/128k/PUNCHOUT.UZE` remains SHA256
`d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea`.
Final delivery still requires packrom `dependency=` embedded assets, no EEPROM
and no runtime SD sidecars.
