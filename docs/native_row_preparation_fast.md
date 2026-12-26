# Assembly row preparation and physical referee placement

Checkpoint v73 continues the full active goal. It does not select a production
frontend, produce a new cartridge, or establish full-speed gameplay.

Two additional hot operations now have actual AVR assembly implementations:

1. `NativeFightGlyphMemo.s` retains the exact glyph ID and first-tile bias for
   each actor within an immutable preparation. The full key includes actor,
   band, full viewport byte, bank, incoming latch and epoch. The new explicit
   Begin resets both entries before a changed OAM/shadow/image, including when
   the caller reuses pointers or an epoch wraps. Entries use twenty bytes in
   the existing shared 448-byte workspace, at offsets 348..367. The metadata
   reader's sixteen bytes remain at offset 400 in these tests. A cached hit
   takes at most 56 clocks, saves no registers and performs no SPI transfer.
   Cold classification still calls the original exact catalog classifier.
2. `NativeRowForeground.s` builds the original ordered five-byte sprite keys
   with one OAM pass when the full 307-byte destination is available. It
   preserves all 61 port sprites, order, flips, 8x16 tile halves, banks,
   phase, attribute mask and X. Smaller capacities use the existing bounded
   C implementation, preserving the atomic destination-failure contract.
   The hot assembly path saves four bytes and allocates no SPI/static SRAM.

`NativeFightRowsMemo.c` joins these with the existing row producer. Callers
must use `PO_NativeFightRows_MemoBegin` before every immutable preparation and
provide at least 368 work bytes. All work remains exclusive to an admitted
preparation; an IRQ touching it must change epoch. This is a frontend contract
to integrate and physically verify, not a substitute for proving admission.

The AVR tests execute the real kernel SPI and sparse table reads, assembly
sprite mapper, LPM glyph lookup and calibrated font/map. Both compilers pass
1008 selected and full-Sandman row calls, with identical semantic outputs to
the host oracle. They also pass ABI/work/image/OAM guards, two actual transfer
faults, and thirteen invalid-input cases. The deterministic standalone tests
per compiler are:

- 7168 ordered-key cases against both executed original C and an independent
  Python semantic oracle; 2695 exercise full capacity, 4473 bounded capacity,
  1024 dense OAM, 1126 empty results, and 2797 invalid/short-buffer results.
- 7168 memo stores/hits and 7168 changed-key/epoch/reset misses, plus eight
  invalid Begin calls. Every key field, both actors, exact work writes,
  destination behavior and the AVR callee ABI are checked.

These are component fuzz tests, not fresh executed-ROM movement fuzz. The
previous executed-ROM movement evidence is preserved by the prior aggregate.

| Sampled Sandman 144-row phase | GCC 7.3 clocks | GCC 16.1 clocks | SPI payload |
|---|---:|---:|---:|
| v72 | 1432867 | 1305870 | 8528 bytes |
| Band memo only | 1005526 | 866403 | 1834 bytes |
| Band memo plus assembly ordered keys | 816099 | 779375 | 1834 bytes |

Normal/tired costs are equal. The combined reduction is 43.0% / 40.3% for this
phase. The remaining costs still exceed the optimistic 124440-clock allowance
before foreground staging, source expansion, command building, gameplay and
physical IRQ effects. This is not a whole-game speedup claim. The next CPU
work should reuse foreground keys and mapper results over their exact OAM
event intervals, rather than rescan the same OAM on every fine row.

Maximum observed component stack for the combined producer is 213 / 189
bytes. Linked component flash is 25026 / 24632 bytes, excluding the reused
original font, full game core and frontend. Calibrated font PCs remain
unrelocated. Neither value proves the whole-target memory limits.

The expanded v72 pixel test also found older referee drawing coordinates
eight pixels left of their physical positions. `NativeSoloMacPhysical.c`
adds eight to decoded legacy A/B offsets; the newer generic solo entries
already include their own physical conversion and remain unchanged. This
improves 116 of the 32256 sampled input/color rows with zero previously
matching rows regressing. The strict final comparison still fails 1580 rows:

- 1120 fixed-left-edge comparisons at display X8..15 / Y80..84, across all
  fourteen profiles. These are actual fixed NT1 tile pixels not supplied by
  the current body producer. They must be rendered, not cropped from the test.
- 460 referee-font comparisons in the final fight, Y136..183. These include
  color and mask differences; 92 tired-only cases use Mac's mutable black
  register where the referee needs stable black. Foreground packed records
  themselves retain the stable-color correction from v72.

The old targeted subset would miss most of these discrepancies. The complete
sampled comparison remains a failing gate, with every difference retained.
Original graphics, field-469 handoff and normal/SLOW whole-bout pacing still
require actual integrated verification. All performance-critical code is not
yet assembly. No production `Working`/`Present` frontend has been added.

`python3 tools/verify_native_v73.py` binds the current evidence and preserves
the negative pixel/deadline/integration gates. The existing release is
unchanged. Any eventual deployment must be one padded `PUNCHOUT.UZE` with
packrom `dependency=` embedded assets, no EEPROM and no runtime SD sidecars.
