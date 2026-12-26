# Admission and row-count assembly (v118)

Four more selected critical helpers now run in assembly: immutable command
admission, batch-window checks, shared batch failure handling, and the 18-byte
dirty-row count. Their exact C references remain unchanged. Admission retains
the existing selected providers' three volatile global reads in the same
logical order. No new null, phase or error checks change the helper contracts.
Window failures retain both the command-only failure stores and the following
shared failure stores where the C path performs both. No helper uses stack,
SPI, static RAM, interrupt masking or new caller state.

The count uses a 256-byte aligned flash popcount table. The selected build
places it at 0xCE00..0xCEFF, in the verified free gap between foreground init
and the fixed solo graphics map. The initial unplaced GCC7 attempt correctly
failed an overlap check; overlap checks were not disabled. The selected
`tools/build_native_guard_fast_renderer.py` derives new files from the
frozen guard/delta builders and verifies both table placement and contents.
All eight calibrated graphics sections retain their bytes and addresses.

Selected component flash is 62,800 / 62,074 bytes on GCC7/GCC16, up
262 / 292 bytes from v117. Static data stays 58 bytes. Delta caller state
remains 38 bytes and the workspace remains 448. The same 14 x 131,072-byte
images, minimum free space 2,617 bytes, need no new SPI allocation. Complete
application flash/SRAM/audio/IRQ fit remains unproved.

`tools/test_native_guard_fast_leaves.py` derives the original leaf harness
and executes the original C and the selected new assembly
under both compilers, with C references compiled without LTO:

- 15,936 comparisons each, with ABI, physical stack, arena and write-footprint
  guards; all 256 values for every relevant command/reuse/global byte.
- All 256 failure values, 4,608 mask-byte cases, popcount extremes and 1,024
  seeded cases for each of admission, window and count.
- 48 injected interrupt cases per compiler at logical global-read boundaries,
  checking window close, epoch and owner changes at both buffers. These mutate
  the ISR-visible state; they do not execute a physical preempting ISR.
- Identical result digest:
  `b9bfa63e8b5f19b370f34e0f77f3d1ff9ea462ec449e39fbe0ee48ec6fb35d77`.
  Reference helpers use up to 11 stack bytes; all selected assembly helpers
  use zero. No emitter or admission result is stubbed. The reference providers
  return the same volatile globals as the selected component providers.

The assembly row count takes 171 clocks for every mask. The C reference ranges
from 154 to 1,450 clocks: the all-zero mask is a small local regression, while
populated masks benefit. Non-LTO leaf timings do not establish production
speed; the complete component live comparison measures that independently.

The live test retains v117's scope: Joe, Sandman and match 13, including two
referee fixtures; five base fields and 42 reuse preparations on GCC7, 20 and
168 on GCC16. Only tired=0 is selected. Both buffers and erase modes are
covered on GCC16. Complete original-C rows/foreground/commands, actual complete
production on captured inputs, all SPI read/write byte counts, dirty masks,
owner/window/epoch faults, ready-last recovery and publication must stay exact.
The four-byte delta-tail alias checks remain included. No oracle foreground is
supplied and no movement, input or game tick logic is changed.

The complete-renderer comparison caught a second-buffer performance
regression in the first assembly draft. The selected branch uses
`buffer XOR owner == 1` after the original owner-range check, then selects
the opposite of owner. It saves two instructions without dropping a check.
The direct C/ASM suite was rerun on this selected version, and live tests
are rerun for both buffers before accepting performance results.

See the bound audit for final compiler-specific timing ranges. Exact-input
hits remain unchanged. Changed preparations still exceed the approximately
124,440-clock deadline.

The full goal remains ACTIVE / INCOMPLETE. Other critical coordination, IO and
protocol code still contains C. Full Mac movement parity on AVR, application
fit, physical raster output, original field-469 handoff and whole-bout pacing
are unverified. Production PO_NATIVE_VIDEO remains zero. There is no new
playable/full-speed release; the padded `dist/128k/PUNCHOUT.UZE` stays unchanged,
SHA256 `d3584c9497e66482d4c140782105e3934d1fcbde7243d0d9edf92bd9210de4ea`.
Final deployment remains one padded UZE with `packrom dependency=` embedded
assets, no EEPROM and no runtime sidecars.

Verification entry point: `tools/audit_native_guard_v118.py`;
report: `build/native-guard-verification-v118.json`.
